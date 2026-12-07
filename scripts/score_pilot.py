"""Score good lift, no lift, and abstention predictions on the frozen Rio holdout."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from dataset import VERDICTS
from iwf_attempts import LIFTS

PREDICTIONS = {*VERDICTS, "needs_review"}


def read_predictions(path):
    predictions = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = row["clip_id"]
            verdict = row["predicted_verdict"]
            if not key or key in predictions or verdict not in PREDICTIONS:
                raise ValueError(f"Invalid or duplicate prediction for clip {key!r}")
            predictions[key] = verdict
    return predictions


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def metrics(rows, predictions):
    counts = Counter((row["official_verdict"], predictions[row["clip_id"]]) for row in rows)
    abstained = sum(counts[label, "needs_review"] for label in VERDICTS)
    correct = sum(counts[label, label] for label in VERDICTS)
    good_lifts = sum(counts["good_lift", prediction] for prediction in PREDICTIONS)
    no_lifts = len(rows) - good_lifts
    false_passes = counts["no_lift", "good_lift"]
    false_rejects = counts["good_lift", "no_lift"]
    return {
        "attempts": len(rows),
        "official_good_lifts": good_lifts,
        "official_no_lifts": no_lifts,
        "correct": correct,
        "abstentions": abstained,
        "decision_coverage": ratio(len(rows) - abstained, len(rows)),
        "accuracy_all_attempts": ratio(correct, len(rows)),
        "accuracy_when_decided": ratio(correct, len(rows) - abstained),
        "false_passes": false_passes,
        "false_pass_rate": ratio(false_passes, no_lifts),
        "false_rejects": false_rejects,
        "false_reject_rate": ratio(false_rejects, good_lifts),
    }


def score(split, predictions):
    with split.open(encoding="utf-8", newline="") as handle:
        held_out = [row for row in csv.DictReader(handle) if row["split"] == "test"]
    ids = {row["clip_id"] for row in held_out}
    if not ids or len(ids) != len(held_out):
        raise ValueError("Expected a nonempty holdout with unique clip IDs")
    if ids != predictions.keys():
        missing = ids - predictions.keys()
        unexpected = predictions.keys() - ids
        raise ValueError(f"Expected exactly the holdout clips ({len(missing)} missing, {len(unexpected)} unexpected)")
    if any(row["official_verdict"] not in VERDICTS or row["lift"] not in LIFTS for row in held_out):
        raise ValueError("Unexpected verdict or lift in the official results")
    completed_no_lifts = [
        row for row in held_out
        if row["official_verdict"] == "no_lift"
        and "completed-looking" in row.get("failure_observation", "").casefold()
    ]
    return {
        "test_meets": sorted({row["meet"] for row in held_out}),
        "overall": metrics(held_out, predictions),
        "by_lift": {
            lift: metrics([row for row in held_out if row["lift"] == lift], predictions)
            for lift in LIFTS
        },
        "annotated_completed_looking_no_lifts": metrics(completed_no_lifts, predictions),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    try:
        result = score(args.split, read_predictions(args.predictions))
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
