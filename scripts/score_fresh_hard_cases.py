"""Score paired completed-looking attempts with the fixed Rio review cutoff."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import unicodedata

import numpy as np
import torch

from compare_clean_jerk import decisions, load_cohorts, ranked
from compare_overhead_control import control_features, fit_probabilities, read_tracks
from dataset import clip_id, read_manifests
from prepare_pilot_clips import read_split
from score_pilot import metrics
from train_pilot import LABELS, MIN_POSE_COVERAGE, JOINTS, PoseCNN, extract

DATA = Path(__file__).resolve().parents[1] / "data"
BASE = ("clean-jerk-train-v2.csv", "clean-jerk-rio-v1.csv", "clean-jerk-london-v1.csv")
PREVIOUS = (*BASE, "clean-jerk-london-m94-v1.csv", "clean-jerk-tokyo-m109-v1.csv")
LITE_SHA256 = "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
RIO_DECISIONS = 29


def name_key(name):
    text = unicodedata.normalize("NFKD", name).casefold()
    return tuple(sorted("".join(c if c.isalnum() else " " for c in text if not unicodedata.combining(c)).split()))


def check_fresh(rows, previous):
    prior_meets = {row["meet"].strip().casefold() for row in previous}
    prior_ids = {row["athlete_id"] for row in previous}
    prior_names = {name_key(row["athlete"]) for row in previous}
    prior_sources = {(key, row[key].strip()) for row in previous for key in ("results_url", "replay_url")}
    for row in rows:
        if (row["meet"].strip().casefold() in prior_meets or row["athlete_id"] in prior_ids
                or name_key(row["athlete"]) in prior_names
                or any((key, row[key].strip()) in prior_sources for key in ("results_url", "replay_url"))):
            raise ValueError(f"Prior meet or athlete in fresh cohort: {row['athlete']} ({row['meet']})")


def read_fresh(path):
    rows = read_manifests((path,))
    by_id = {row["clip_id"]: row for row in rows}
    if any(row["clip_id"] != clip_id(row) or row["lift"] != "clean_and_jerk"
           or row["split"] != "test" or row["video_status"] != "matched" for row in rows):
        raise ValueError("Expected matched clean-and-jerk test clips with canonical clip IDs")
    cases = [r for r in rows if r["official_verdict"] == "no_lift"]
    controls = [r for r in rows if r["official_verdict"] == "good_lift"]
    if not cases or not controls:
        raise ValueError("Fresh evaluation needs both completed-looking no lifts and good-lift controls")
    paired = set()
    for case in cases:
        other = by_id.get(case["control_clip_id"])
        if (case["case_type"] != "completed_looking" or not case["failure_observation"].strip()
                or not case["finish_view"].strip() or other is None or other["official_verdict"] != "good_lift"
                or any(case[field] != other[field] for field in ("meet", "division", "group", "finish_view"))):
            raise ValueError(f"Invalid completed-looking case or control for {case['clip_id']}")
        paired.add(other["clip_id"])
    if paired != {row["clip_id"] for row in controls}:
        raise ValueError("Each good-lift control must be linked to at least one case")
    check_fresh(rows, [row for name in PREVIOUS for row in read_split(DATA / name)])
    return rows


def overhead_samples(points, rows):
    return np.array([control_features(pose, float(row["end_s"]) - float(row["start_s"]))
                     for pose, row in zip(points, rows, strict=True)])


def check_clip_lengths(directory, rows):
    for row in rows:
        path = directory / "test" / f"{row['clip_id']}.mp4"
        measured = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
            "-of", "csv=p=0", str(path),
        ], text=True, timeout=15).strip())
        expected = float(row["end_s"]) - float(row["start_s"])
        if not np.isfinite(measured) or abs(measured - expected) > 0.12:
            raise ValueError(f"Prepared clip duration differs from its audited interval: {path}")


def score(coarse_path, rows, new_points, coverage):
    train, rio, london = load_cohorts(tuple(DATA / name for name in BASE))
    historical, historical_coverage = read_tracks(coarse_path, train + rio + london)
    n = len(train)
    train_and_rio = train + rio
    samples = np.concatenate((overhead_samples(historical[:len(train_and_rio)], train_and_rio),
                              overhead_samples(new_points, rows)))
    labels = np.array([LABELS.index(row["official_verdict"]) for row in train])
    probabilities = fit_probabilities(samples, labels, historical_coverage[:n] >= MIN_POSE_COVERAGE, n)
    rio_scores = probabilities[n:len(train_and_rio)]
    ordered = ranked(rio_scores, historical_coverage[n:len(train_and_rio)])
    if len(ordered) < RIO_DECISIONS:
        raise ValueError("The historical cache cannot reproduce the Rio review cutoff")
    margin = abs(rio_scores[ordered[RIO_DECISIONS - 1]] - 0.5)
    scores = probabilities[len(train_and_rio):]
    selected = [i for i in ranked(scores, coverage) if abs(scores[i] - 0.5) >= margin]
    verdicts = decisions(rows, scores, selected)
    cases = [row for row in rows if row["official_verdict"] == "no_lift"]
    controls = [row for row in rows if row["official_verdict"] == "good_lift"]
    return {
        "rio_margin": margin,
        "overall": metrics(rows, verdicts),
        "completed_looking_no_lifts": metrics(cases, verdicts),
        "matched_good_lifts": metrics(controls, verdicts),
        "by_meet": {meet: metrics([r for r in rows if r["meet"] == meet], verdicts)
                    for meet in sorted({r["meet"] for r in rows})},
    }, verdicts, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "clips", "coarse", "weights", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        rows = read_fresh(args.manifest)
        if args.output.exists():
            raise FileExistsError(f"Choose a new output directory: {args.output}")
        with args.weights.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != LITE_SHA256:
                raise ValueError("The benchmark requires the same Pose Landmarker Lite weights as the original run")
        check_clip_lengths(args.clips, rows)
        torch.set_num_threads(1)
        features, coverage = extract(PoseCNN(args.weights), rows, args.clips, "test")
        points = features.numpy().transpose(0, 2, 1).reshape(len(rows), -1, len(JOINTS), 3)
        summary, verdicts, scores = score(args.coarse, rows, points, coverage)
        args.output.mkdir(parents=True)
        (args.output / "scores.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        with (args.output / "predictions.csv").open("x", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(("clip_id", "predicted_verdict", "good_lift_score", "pose_coverage"))
            writer.writerows((r["clip_id"], verdicts[r["clip_id"]], p, v)
                             for r, p, v in zip(rows, scores, coverage, strict=True))
        print(json.dumps(summary, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
