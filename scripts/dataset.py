"""Validate attempt manifests, report coverage, or assign evaluation splits."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

from iwf_attempts import LIFTS

VERDICTS = ("good_lift", "no_lift")
KEY_FIELDS = ("meet", "division", "group", "athlete_id", "lift", "attempt")
SPLIT_FIELDS = (
    "split", "meet", "division", "group", "athlete_id", "athlete", "lift",
    "attempt", "kg", "official_verdict", "results_url", "replay_url", "start_s",
    "end_s", "training_permission_ref",
)


def attempt_key(row):
    return tuple(row[field] for field in KEY_FIELDS)


def clip_id(row):
    key = json.dumps(attempt_key(row), ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(key.encode("ascii")).hexdigest()[:20]


def valid_url(value):
    parsed = urlparse(value)
    return parsed.scheme in {"https", "http"} and bool(parsed.netloc)


def validate_row(row):
    if any(not row[field].strip() for field in (*KEY_FIELDS, "athlete", "kg")):
        raise ValueError("Missing a required attempt field")
    if row["lift"] not in LIFTS or row["official_verdict"] not in VERDICTS:
        raise ValueError("Unknown lift or official verdict")
    if row["attempt"] not in {"1", "2", "3"}:
        raise ValueError("Attempt must be 1, 2, or 3")
    kg = Decimal(row["kg"])
    if not kg.is_finite() or kg <= 0:
        raise ValueError("Weight must be finite and positive")
    if not valid_url(row["results_url"]):
        raise ValueError("An official results URL is required")

    video_status = row["video_status"]
    if video_status not in {"matched", "pending", "unavailable"}:
        raise ValueError(f"Unknown video status {video_status!r}")
    if video_status == "matched":
        start, end = Decimal(row["start_s"]), Decimal(row["end_s"])
        if not (start.is_finite() and end.is_finite() and 0 <= start < end):
            raise ValueError("A matched replay needs a positive interval")
        if not valid_url(row["replay_url"]):
            raise ValueError("A matched replay needs a source URL")
    elif row["start_s"] or row["end_s"]:
        raise ValueError("Replay offsets require a matched attempt")
    permission = row["footage_reuse"]
    if permission not in {"unverified", "training_allowed", "training_disallowed"}:
        raise ValueError(f"Unknown footage reuse status {permission!r}")
    if permission == "training_allowed" and not row.get("training_permission_ref", "").strip():
        raise ValueError("Record the license or permission reference for training_allowed")


def read_manifests(paths):
    attempts = {}
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for number, row in enumerate(csv.DictReader(handle), start=2):
                try:
                    validate_row(row)
                    key = attempt_key(row)
                    if key in attempts:
                        raise ValueError(f"Duplicate attempt {key}")
                except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
                    raise ValueError(f"{path}:{number}: {exc}") from exc
                attempts[key] = row
    if not attempts:
        raise ValueError("No attempt records found")
    intervals = defaultdict(list)
    for row in attempts.values():
        if row["video_status"] == "matched":
            intervals[row["replay_url"]].append(
                (Decimal(row["start_s"]), Decimal(row["end_s"]), attempt_key(row))
            )
    for url, windows in intervals.items():
        ordered = sorted(windows)
        for previous, current in zip(ordered, ordered[1:]):
            if previous[1] > current[0]:
                raise ValueError(f"Overlapping replay intervals for {previous[2]} and {current[2]}: {url}")
    return sorted(attempts.values(), key=attempt_key)


def eligible(row):
    return row["video_status"] == "matched" and row["footage_reuse"] == "training_allowed"


def report(rows):
    counts = Counter((row["lift"], row["official_verdict"]) for row in rows)
    matched = Counter(
        (row["lift"], row["official_verdict"])
        for row in rows if row["video_status"] == "matched"
    )
    cleared = Counter(
        (row["lift"], row["official_verdict"])
        for row in rows if eligible(row)
    )
    print("Lift | Verdict | Official labels | Matched to replay | Matched and cleared")
    print("--- | --- | ---: | ---: | ---:")
    for lift in LIFTS:
        for verdict in VERDICTS:
            key = lift, verdict
            print(f"{lift} | {verdict} | {counts[key]} | {matched[key]} | {cleared[key]}")
    print(f"**Total** | | **{len(rows)}** | **{matched.total()}** | **{cleared.total()}**")


def split_attempts(rows, validation_meets, test_meets):
    if validation_meets & test_meets:
        raise ValueError("Validation and test meets must be distinct")
    usable = [row for row in rows if eligible(row)]
    if not usable:
        raise ValueError("No matched attempts with documented training permission")
    eligible_meets = {row["meet"] for row in usable}
    absent = (validation_meets | test_meets) - eligible_meets
    if absent:
        raise ValueError(f"Holdout meets without eligible clips: {', '.join(sorted(absent))}")

    cohorts = {
        "test": [row for row in usable if row["meet"] in test_meets],
        "validation": [row for row in usable if row["meet"] in validation_meets],
        "train": [row for row in usable if row["meet"] not in validation_meets | test_meets],
    }
    return keep_disjoint_athletes(cohorts)


def keep_disjoint_athletes(cohorts):
    retained = []
    prior_athletes = set()
    excluded = Counter()
    for split, cohort in cohorts.items():
        kept = [row for row in cohort if row["athlete_id"] not in prior_athletes]
        if not kept:
            raise ValueError(f"No eligible {split} attempts remain after grouping by meet and athlete")
        prior_athletes.update(row["athlete_id"] for row in kept)
        excluded[split] = len(cohort) - len(kept)
        retained.extend({**row, "split": split} for row in kept)
    return retained, excluded


def write_split(rows, path, validation_meets, test_meets):
    assigned, excluded = split_attempts(rows, validation_meets, test_meets)
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=SPLIT_FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(assigned)
    for split in ("train", "validation", "test"):
        print(f"\n{split} ({excluded[split]} attempts excluded for athlete overlap)")
        report([row for row in assigned if row["split"] == split])


def pilot_split(rows, train_meet, test_meet):
    if train_meet == test_meet:
        raise ValueError("Training and test meets must be distinct")
    matched = [
        row for row in rows
        if row["video_status"] == "matched" and row["footage_reuse"] != "training_disallowed"
    ]
    # Reserve the entire test cohort before excluding any overlapping train athletes.
    cohorts = {
        "test": [row for row in matched if row["meet"] == test_meet],
        "train": [row for row in matched if row["meet"] == train_meet],
    }
    assigned, excluded = keep_disjoint_athletes(cohorts)
    return [{**row, "clip_id": clip_id(row)} for row in assigned], excluded


def write_pilot_split(rows, path, train_meet, test_meet):
    assigned, excluded = pilot_split(rows, train_meet, test_meet)
    fields = ("clip_id", *SPLIT_FIELDS, "footage_reuse", "verdict_cues", "failure_observation")
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(assigned)
    for split in ("train", "test"):
        cohort = [row for row in assigned if row["split"] == split]
        print(f"\n{split} ({excluded[split]} attempts excluded for athlete overlap)")
        report(cohort)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    coverage = subcommands.add_parser("report")
    coverage.add_argument("manifest", type=Path, nargs="+")
    split = subcommands.add_parser("split")
    split.add_argument("manifest", type=Path, nargs="+")
    split.add_argument("--validation-meet", action="append", required=True)
    split.add_argument("--test-meet", action="append", required=True)
    split.add_argument("--output", type=Path, required=True)
    pilot = subcommands.add_parser("pilot-split", help="Freeze a two-meet pilot, including unverified footage")
    pilot.add_argument("manifest", type=Path, nargs="+")
    pilot.add_argument("--train-meet", required=True)
    pilot.add_argument("--test-meet", required=True)
    pilot.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        rows = read_manifests(args.manifest)
        if args.command == "report":
            report(rows)
        elif args.command == "pilot-split":
            write_pilot_split(rows, args.output, args.train_meet, args.test_meet)
        else:
            write_split(rows, args.output, set(args.validation_meet), set(args.test_meet))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
