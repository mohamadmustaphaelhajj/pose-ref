"""Evaluate a regularized verdict model built from visible overhead control."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch

from compare_clean_jerk import decisions, load_cohorts, ranked
from score_pilot import metrics
from train_pilot import JOINTS, LABELS, MIN_POSE_COVERAGE


def visible_arms(points):
    return (points[:, 1:7, 2] >= 0.5).all(axis=1)


def longest_run(mask):
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    starts, stops = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    if not len(starts):
        return slice(0, 0)
    best = (stops - starts).argmax()
    return slice(starts[best], stops[best])


def control_features(points, duration):
    """Summarize raised wrists and projected arm extension in torso units."""
    visible = visible_arms(points)
    shoulders, elbows, wrists = [points[:, start:start + 2, :2] for start in (1, 3, 5)]
    rise = (shoulders[:, :, 1] - wrists[:, :, 1]).min(axis=1)
    overhead = visible & (rise > 0.30)
    hold = longest_run(overhead)
    seconds_per_frame = duration / len(points)
    extension = np.linalg.norm(wrists - shoulders, axis=2)
    arm_length = np.linalg.norm(wrists - elbows, axis=2) + np.linalg.norm(elbows - shoulders, axis=2)
    straightness = (extension / np.maximum(arm_length, 1e-6)).min(axis=1)
    return (
        overhead.sum() * seconds_per_frame,
        (hold.stop - hold.start) * seconds_per_frame,
        (overhead & (straightness >= 0.90)).sum() * seconds_per_frame,
        float(np.median(rise[hold])) if hold.stop > hold.start else 0.0,
        float(np.median(straightness[hold])) if hold.stop > hold.start else 0.0,
    )


def read_tracks(path, rows):
    with np.load(path, allow_pickle=False) as data:
        if data["clip_ids"].tolist() != [row["clip_id"] for row in rows]:
            raise ValueError(f"Track IDs do not match the manifests in {path}")
        pose = data["features"][:, :3 * len(JOINTS)].transpose(0, 2, 1)
        return pose.reshape(*pose.shape[:2], len(JOINTS), 3), data["coverage"]


def fit_probabilities(samples, labels, eligible, train_count):
    train = torch.as_tensor(samples[:train_count][eligible], dtype=torch.float64)
    y = torch.as_tensor(labels[eligible], dtype=torch.float64)
    if len(y.unique()) != len(LABELS):
        raise ValueError("Expected both verdicts in the usable training clips")
    mean, scale = train.mean(dim=0), train.std(dim=0, unbiased=False).clamp_min(1e-6)
    normalized = (train - mean) / scale
    parameters = torch.zeros(normalized.shape[1] + 1, dtype=train.dtype, requires_grad=True)
    optimizer = torch.optim.LBFGS([parameters], max_iter=100, line_search_fn="strong_wolfe")

    def closure():
        optimizer.zero_grad()
        logits = normalized @ parameters[:-1] + parameters[-1]
        loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, y)
        loss = loss + 0.05 * parameters[:-1].square().sum()
        loss.backward()
        return loss

    optimizer.step(closure)
    with torch.no_grad():
        features = (torch.as_tensor(samples, dtype=train.dtype) - mean) / scale
        return (features @ parameters[:-1] + parameters[-1]).sigmoid().tolist()


def calibrate(rows, scores, coverage, count, false_pass_budget):
    """Choose separate no-lift and good-lift cutoffs on the development meet."""
    order = sorted(ranked(scores, coverage), key=lambda i: (scores[i], i))
    if len(order) < count:
        raise ValueError("The development coverage target exceeds usable tracks")
    values = [scores[i] for i in order]
    labels = [rows[i]["official_verdict"] for i in order]
    candidates = []
    for rejects in range(count + 1):
        passes_from = len(order) - (count - rejects)
        false_passes = labels[passes_from:].count("no_lift")
        if false_passes > false_pass_budget:
            continue
        if rejects and rejects < len(order) and values[rejects - 1] == values[rejects]:
            continue
        if 0 < passes_from < len(order) and values[passes_from - 1] == values[passes_from]:
            continue
        low = -1.0 if rejects == 0 else (
            1.0 if rejects == len(order) else (values[rejects - 1] + values[rejects]) / 2
        )
        high = 2.0 if passes_from == len(order) else (
            0.0 if passes_from == 0 else (values[passes_from - 1] + values[passes_from]) / 2
        )
        errors = false_passes + labels[:rejects].count("good_lift")
        candidates.append((errors, false_passes, abs(low + high - 1.0), low, high))
    if not candidates:
        raise ValueError("No development cutoffs meet the false-pass and coverage targets")
    *_, low, high = min(candidates)
    return low, high


def measure(cohorts, tracks, development_decisions, repeat_decisions, false_pass_budget=None):
    train, development, repeat = cohorts
    points, coverage = tracks
    rows = train + development + repeat
    samples = np.array([
        control_features(pose, float(row["end_s"]) - float(row["start_s"]))
        for row, pose in zip(rows, points, strict=True)
    ])
    train_count = len(train)
    repeat_start = train_count + len(development)
    labels = np.array([LABELS.index(row["official_verdict"]) for row in train])
    scores = fit_probabilities(samples, labels, coverage[:train_count] >= MIN_POSE_COVERAGE, train_count)
    dev_scores, repeat_scores = scores[train_count:repeat_start], scores[repeat_start:]
    dev_visibility = coverage[train_count:repeat_start]
    if false_pass_budget is None:
        center = 0.5
        dev_order = ranked(dev_scores, dev_visibility)
        if len(dev_order) < development_decisions:
            raise ValueError("The development coverage target exceeds usable tracks")
        margin = abs(dev_scores[dev_order[development_decisions - 1]] - center)
        low, high = center - margin, center + margin
    else:
        low, high = calibrate(development, dev_scores, dev_visibility, development_decisions, false_pass_budget)
        center = (low + high) / 2
        dev_order = ranked(dev_scores, dev_visibility, center)
    repeat_order = ranked(repeat_scores, coverage[repeat_start:], center)
    if len(dev_order) < development_decisions or len(repeat_order) < repeat_decisions:
        raise ValueError("The coverage target exceeds the number of usable tracks")
    policies = {
        "development_matched": (development, dev_scores, dev_order[:development_decisions]),
        "repeat_matched": (repeat, repeat_scores, repeat_order[:repeat_decisions]),
        "repeat_fixed": (
            repeat, repeat_scores, [i for i in repeat_order if repeat_scores[i] <= low or repeat_scores[i] >= high]
        ),
    }
    summaries, outcomes = {}, {}
    for name, (manifest, probabilities, selected) in policies.items():
        outcomes[name] = decisions(manifest, probabilities, selected, center)
        summaries[name] = metrics(manifest, outcomes[name])
    return {"no_lift_cutoff": low, "good_lift_cutoff": high, **summaries}, outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "development", "repeat", "lite_tracks", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--full-tracks", type=Path, help="Optional cache from MediaPipe Full")
    parser.add_argument("--development-decisions", type=int, default=29)
    parser.add_argument("--repeat-decisions", type=int, default=25)
    parser.add_argument("--development-false-pass-budget", type=int, default=1)
    args = parser.parse_args()
    try:
        torch.set_num_threads(1)
        cohorts = load_cohorts((args.train, args.development, args.repeat))
        counts = (args.development_decisions, args.repeat_decisions)
        if any(not 1 <= count <= len(rows) for count, rows in zip(counts, cohorts[1:], strict=True)):
            raise ValueError("Coverage targets must be positive and at most the cohort size")
        rows = sum(cohorts, [])
        lite, lite_coverage = read_tracks(args.lite_tracks, rows)
        variants = {"lite": (lite, lite_coverage)}
        if args.full_tracks:
            full, full_coverage = read_tracks(args.full_tracks, rows)
            more_visible = np.array([
                visible_arms(full_pose).sum() > visible_arms(lite_pose).sum()
                for lite_pose, full_pose in zip(lite, full, strict=True)
            ])
            use_full = (full_coverage >= MIN_POSE_COVERAGE) & (
                (lite_coverage < MIN_POSE_COVERAGE) | more_visible
            )
            variants["more_visible_arms"] = (
                np.where(use_full[:, None, None, None], full, lite),
                np.where(use_full, full_coverage, lite_coverage),
            )
        if args.development_false_pass_budget < 0:
            raise ValueError("The false-pass budget must be nonnegative")
        results = {}
        for name, tracks in variants.items():
            results[name] = measure(cohorts, tracks, *counts)
            results[f"{name}_calibrated"] = measure(
                cohorts, tracks, *counts, false_pass_budget=args.development_false_pass_budget
            )
        args.output.mkdir(parents=True)
        (args.output / "summary.json").write_text(
            json.dumps({name: result[0] for name, result in results.items()}, indent=2) + "\n", encoding="utf-8"
        )
        with (args.output / "verdicts.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(("variant", "policy", "clip_id", "predicted_verdict"))
            for name, (_, by_policy) in results.items():
                for policy, by_clip in by_policy.items():
                    writer.writerows((name, policy, clip, verdict) for clip, verdict in by_clip.items())
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
