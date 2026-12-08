"""Compare clean-and-jerk verdict models using joints, phases, and plate geometry."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch

from clean_jerk_features import BAR_CHANNELS, PHASE_CHANNELS, POSE_CHANNELS, extract_features
from score_pilot import metrics
from train_pilot import LABELS, MIN_POSE_COVERAGE, PoseCNN, fit, predict, read_split

VARIANTS = {"pose": 0, "phase": PHASE_CHANNELS, "phase_and_bar": PHASE_CHANNELS + BAR_CHANNELS}
SEEDS = (42, 43, 44)


def load_cohorts(manifests):
    cohorts = []
    for manifest, required_split in zip(manifests, ("train", "test", "test"), strict=True):
        rows = read_split(manifest)
        if not rows or any(row["lift"] != "clean_and_jerk" or row["split"] != required_split for row in rows):
            raise ValueError(f"Expected only clean-and-jerk {required_split} rows in {manifest}")
        cohorts.append(rows)
    for first, second in ((0, 1), (0, 2), (1, 2)):
        for key in ("meet", "athlete_id"):
            if {row[key] for row in cohorts[first]} & {row[key] for row in cohorts[second]}:
                raise ValueError(f"Cohorts overlap on {key}")
    return cohorts


def extract_tracks(cohorts, directories, weights, output):
    tracker = PoseCNN(weights)
    all_features, coverage, starts, centers = [], [], [], []
    for name, rows, directory in zip(("train", "development", "repeat"), cohorts, directories, strict=True):
        for i, row in enumerate(rows, start=1):
            path = directory / f"{row['clip_id']}.mp4"
            duration = float(row["end_s"]) - float(row["start_s"])
            features, visible, first_events, locations = extract_features(tracker, path, duration)
            all_features.append(features)
            coverage.append(visible)
            starts.append([index if index is not None else -1 for index in first_events])
            centers.append(locations)
            if i % 10 == 0 or i == len(rows):
                print(f"{name}: tracked {i}/{len(rows)} clips", flush=True)
    np.savez_compressed(
        output, clip_ids=[row["clip_id"] for rows in cohorts for row in rows],
        features=torch.stack(all_features).numpy(), coverage=coverage, phases=starts, bar_centers=centers,
    )


def ranked(probabilities, visibility, center=0.5):
    return sorted(
        (index for index, visible in enumerate(visibility) if visible >= MIN_POSE_COVERAGE),
        key=lambda index: (-abs(probabilities[index] - center), index),
    )


def decisions(rows, probabilities, selected, center=0.5):
    decided = set(selected)
    return {
        row["clip_id"]: LABELS[probabilities[i] >= center] if i in decided else "needs_review"
        for i, row in enumerate(rows)
    }


def benchmark(args, cohorts):
    identifiers = [row["clip_id"] for rows in cohorts for row in rows]
    with np.load(args.tracks, allow_pickle=False) as tracks:
        if tracks["clip_ids"].tolist() != identifiers:
            raise ValueError("Track IDs do not match the benchmark manifests")
        lengths = np.cumsum([len(rows) for rows in cohorts])[:-1]
        features = [torch.from_numpy(array) for array in np.split(tracks["features"], lengths)]
        visibility = np.split(tracks["coverage"], lengths)
        bar_coverage = np.isfinite(tracks["bar_centers"][:, :, 0]).mean(axis=1)
        print(f"Plate pair coverage across all sampled frames: {bar_coverage.mean():.1%}", flush=True)
    train, development, repeat = cohorts
    eligible = visibility[0] >= MIN_POSE_COVERAGE
    labels = torch.tensor([LABELS.index(row["official_verdict"]) for row in train])
    if len(torch.unique(labels[eligible])) != len(LABELS):
        raise ValueError("Expected both verdicts among the usable training clips")
    print(f"Training with {eligible.sum()}/{len(train)} usable clips", flush=True)

    results = []
    with (args.output / "verdicts.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("variant", "seed", "policy", "clip_id", "predicted_verdict"))
        for variant, extra in VARIANTS.items():
            for seed in SEEDS:
                torch.manual_seed(seed)
                model = PoseCNN(args.weights, extra_channels=extra)
                channels = POSE_CHANNELS + extra
                print(variant, seed, flush=True)
                fit(model, features[0][eligible, :channels], labels[eligible], seed=seed)
                dev_prob = predict(model, features[1][:, :channels])
                repeat_prob = predict(model, features[2][:, :channels])
                dev_rank = ranked(dev_prob, visibility[1])
                if len(dev_rank) < args.development_decisions:
                    raise ValueError("The development coverage target exceeds usable clips")
                threshold = abs(dev_prob[dev_rank[args.development_decisions - 1]] - 0.5)
                repeat_rank = ranked(repeat_prob, visibility[2])
                if len(repeat_rank) < args.repeat_decisions:
                    raise ValueError("The repeat coverage target exceeds usable clips")
                policies = {
                    "development_matched": (development, dev_prob, dev_rank[:args.development_decisions]),
                    "repeat_fixed": (repeat, repeat_prob,
                                     [i for i in repeat_rank if abs(repeat_prob[i] - 0.5) >= threshold]),
                    "repeat_matched": (repeat, repeat_prob, repeat_rank[:args.repeat_decisions]),
                }
                report = {"variant": variant, "seed": seed, "development_margin": threshold}
                for policy, (rows, probabilities, selected) in policies.items():
                    outcome = decisions(rows, probabilities, selected)
                    report[policy] = metrics(rows, outcome)
                    writer.writerows((variant, seed, policy, key, value) for key, value in outcome.items())
                results.append(report)
    (args.output / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("development", type=Path)
    parser.add_argument("repeat", type=Path)
    parser.add_argument("tracks", type=Path, help="Local NPZ of video-derived pose and plate tracks")
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--clips", nargs=3, type=Path, metavar=("TRAIN", "DEVELOPMENT", "REPEAT"),
                        help="Extract tracks from these clip directories")
    parser.add_argument("--output", type=Path, help="Run the comparison and write local results")
    parser.add_argument("--development-decisions", type=int, default=29)
    parser.add_argument("--repeat-decisions", type=int, default=25)
    args = parser.parse_args()
    if args.clips is None and args.output is None:
        parser.error("Provide clip directories to extract tracks or an output directory to compare models")
    try:
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        cohorts = load_cohorts((args.train, args.development, args.repeat))
        if args.clips is not None:
            if args.tracks.exists():
                raise FileExistsError(f"Choose a new track file: {args.tracks}")
            extract_tracks(cohorts, args.clips, args.weights, args.tracks)
        if args.output is not None:
            for count, rows in zip((args.development_decisions, args.repeat_decisions), cohorts[1:], strict=True):
                if not 1 <= count <= len(rows):
                    raise ValueError("Decision coverage targets must be positive and at most the cohort size")
            args.output.mkdir(parents=True)
            benchmark(args, cohorts)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
