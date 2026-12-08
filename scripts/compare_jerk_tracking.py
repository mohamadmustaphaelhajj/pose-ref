"""Compare dense jerk tracking with the existing overhead-control model."""

import argparse
import csv
import json
from pathlib import Path
import subprocess

import numpy as np
import torch

from compare_clean_jerk import decisions, load_cohorts, ranked
from compare_overhead_control import control_features, fit_probabilities, read_tracks
from jerk_tracking import FPS, WINDOW_S, extract_window, feature_vector, window_start
from score_pilot import metrics
from train_pilot import LABELS, MIN_POSE_COVERAGE, PoseCNN

BASE = ("overhead_s", "longest_s", "extended_s", "height", "straightness")
SPARSE = ("sparse_gain", "sparse_relock")
DENSE = ("dense_gain", "dense_relock")
PLATES = ("bar_range",)
FIELDS = ("clip_id", "coverage", *BASE, *SPARSE, *DENSE, *PLATES,
          "start_s", "frames", "plates", "overhead_frames")
VARIANTS = {"overhead": BASE, "sparse_arms": BASE + SPARSE,
            "dense_arms": BASE + DENSE, "dense_arms_and_plates": BASE + DENSE + PLATES}
NAMES = ("train", "rio", "london", "london_m94")
COUNTS = (29, 25, 24)


def cohorts_for(args):
    train, rio, london = load_cohorts((args.train, args.rio, args.london))
    _, _, m94 = load_cohorts((args.train, args.rio, args.london_m94))
    if {r["athlete_id"] for r in london} & {r["athlete_id"] for r in m94}:
        raise ValueError("London repeat cohorts share an athlete")
    return train, rio, london, m94


def extract(args, cohorts):
    train, rio, london, m94 = cohorts
    coarse, coverage = read_tracks(args.coarse[0], train + rio + london)
    extra, extra_coverage = read_tracks(args.coarse[1], train + rio + m94)
    start_m94 = len(train) + len(rio)
    coarse = np.concatenate((coarse, extra[start_m94:]))
    coverage = np.concatenate((coverage, extra_coverage[start_m94:]))
    extract_features(cohorts, args.clips, coarse, coverage, args.weights, args.features)


def extract_features(cohorts, directories, coarse, coverage, weights, output):
    if output.exists():
        raise FileExistsError(f"Choose a new feature file: {output}")
    tracker = PoseCNN(weights, require_in_frame=True)
    features = []
    offset = 0
    for directory, rows in zip(directories, cohorts, strict=True):
        for i, row in enumerate(rows):
            clip = row["clip_id"]
            duration = float(row["end_s"]) - float(row["start_s"])
            points = coarse[offset + i]
            start = window_start(points, duration)
            pose, bar = extract_window(directory / f"{clip}.mp4", start, min(WINDOW_S, duration - start), tracker)
            arms, plate, found, overhead = feature_vector(pose, bar)
            sparse = feature_vector(pose, bar, stride=4)[0]
            features.append((
                clip, coverage[offset + i], *control_features(points, duration), *sparse, *arms, *plate,
                start, len(pose), found, overhead,
            ))
            if (i + 1) % 10 == 0 or i + 1 == len(rows):
                print(f"{directory.name}: tracked {i + 1}/{len(rows)} clips", flush=True)
        offset += len(rows)
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(FIELDS)
        writer.writerows(features)


def read_features(path, rows):
    with path.open(encoding="utf-8", newline="") as handle:
        cached = list(csv.DictReader(handle))
    if [r["clip_id"] for r in cached] != [r["clip_id"] for r in rows]:
        raise ValueError(f"Feature cache and manifests have different clip IDs or order in {path}")
    return cached


def score(args, cohorts, fresh):
    rows = sum(cohorts, [])
    cached = read_features(args.features, rows)
    if fresh:
        cached += read_features(args.fresh_features, fresh)
    with args.pairs.open(encoding="utf-8", newline="") as handle:
        pairs = list(csv.DictReader(handle))
    case_by_id = {row["case_clip_id"]: row for row in pairs}
    controls = {row["control_clip_id"] for row in pairs}
    coverage = np.array([float(r["coverage"]) for r in cached])
    manifests = [*cohorts, fresh] if fresh else cohorts
    bounds = np.cumsum([len(cohort) for cohort in manifests])[:-1]
    visibility = np.split(coverage, bounds)
    labels = np.array([LABELS.index(row["official_verdict"]) for row in cohorts[0]])
    results, predictions = {}, []
    for name, fields in VARIANTS.items():
        samples = np.array([[float(r[field]) for field in fields] for r in cached])
        if not np.isfinite(samples).all():
            raise ValueError(f"Nonfinite features for {name}")
        scores = [part.tolist() for part in np.split(
            fit_probabilities(samples, labels, visibility[0] >= MIN_POSE_COVERAGE, len(labels)), bounds
        )]
        orders = [ranked(prob, vis) for prob, vis in zip(scores[1:], visibility[1:], strict=True)]
        if any(len(order) < count for order, count in zip(orders[:len(COUNTS)], COUNTS, strict=True)):
            raise ValueError("A decision coverage target exceeds the usable clips")
        margin = abs(scores[1][orders[0][COUNTS[0] - 1]] - 0.5)
        results[name] = {"rio_margin": margin}
        names = (*NAMES[1:], "fresh") if fresh else NAMES[1:]
        targets = (*COUNTS, None) if fresh else COUNTS
        for cohort, manifest, prob, order, count in zip(names, manifests[1:], scores[1:], orders, targets, strict=True):
            policies = {"rio_cutoff": [i for i in order if abs(prob[i] - 0.5) >= margin]}
            if count is not None:
                policies["matched"] = order[:count]
            results[name][cohort] = {}
            for policy, chosen in policies.items():
                verdicts = decisions(manifest, prob, chosen)
                record = {"all": metrics(manifest, verdicts)}
                for kind in ("completed_looking", "unsettled_finish"):
                    subset = [row for row in manifest if case_by_id.get(row["clip_id"], {}).get("case_type") == kind]
                    record[kind] = metrics(subset, verdicts)
                record["good_lift_controls"] = metrics([row for row in manifest if row["clip_id"] in controls], verdicts)
                results[name][cohort][policy] = record
                predictions.extend((name, cohort, policy, row["clip_id"], verdicts[row["clip_id"]], p)
                                   for row, p in zip(manifest, prob, strict=True))
    args.output.mkdir(parents=True)
    (args.output / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    with (args.output / "predictions.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("variant", "cohort", "policy", "clip_id", "predicted_verdict", "good_lift_score"))
        writer.writerows(predictions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*NAMES, "pairs", "features"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--coarse", nargs=2, type=Path, metavar="NPZ")
    parser.add_argument("--clips", nargs=4, type=Path, metavar="DIR")
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fresh-manifest", type=Path)
    parser.add_argument("--fresh-features", type=Path)
    parser.add_argument("--fresh-inputs", nargs=2, type=Path, metavar=("CLIPS", "COARSE_NPZ"))
    args = parser.parse_args()
    if args.clips and (args.weights is None or args.coarse is None):
        parser.error("Extracting features requires pose weights and two coarse track caches")
    if (args.fresh_manifest is None) != (args.fresh_features is None):
        parser.error("Provide both the fresh manifest and its feature cache")
    if args.fresh_inputs and (args.weights is None or args.fresh_manifest is None):
        parser.error("Fresh extraction requires its manifest, feature cache path, and weights")
    if not args.clips and not args.fresh_inputs and args.output is None:
        parser.error("Provide clip directories to extract features or an output directory to score them")
    try:
        torch.set_num_threads(1)
        cohorts = cohorts_for(args)
        fresh = []
        if args.fresh_manifest:
            _, _, fresh = load_cohorts((args.train, args.rio, args.fresh_manifest))
            for key in ("meet", "athlete_id"):
                if {r[key] for r in fresh} & {r[key] for cohort in cohorts[2:] for r in cohort}:
                    raise ValueError(f"Fresh cohort overlaps London on {key}")
        if args.clips:
            extract(args, cohorts)
        if args.fresh_inputs:
            directory, path = args.fresh_inputs
            train, rio = cohorts[:2]
            points, coverage = read_tracks(path, train + rio + fresh)
            offset = len(train) + len(rio)
            extract_features((fresh,), (directory,), points[offset:], coverage[offset:], args.weights, args.fresh_features)
        if args.output:
            score(args, cohorts, fresh)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
