"""Summarize a completed scorecard against its coordinator key."""

import argparse
from collections import Counter
import csv
from pathlib import Path

VERDICTS = {"good_lift", "no_lift", "needs_review"}


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = {}
        for row in csv.DictReader(handle):
            clip_id = row["clip_id"]
            if not clip_id or clip_id in rows:
                raise ValueError(f"{path}: blank or duplicate clip ID {clip_id!r}")
            rows[clip_id] = row
    return rows


def summarize(scorecard, key):
    if not key or scorecard.keys() != key.keys():
        raise ValueError("The scorecard must contain the same clip IDs as the coordinator key.")

    groups = {}
    missing_evidence = []
    for clip_id, attempt in key.items():
        rating = scorecard[clip_id]
        verdict = rating["verdict"].strip().lower()
        recognized = rating["recognized_attempt"].strip().lower()
        if verdict not in VERDICTS or recognized not in {"yes", "no"}:
            raise ValueError(f"{clip_id}: provide a valid verdict and recognized_attempt value.")
        reason = rating["missing_evidence"].strip()
        if verdict == "needs_review" and not reason:
            raise ValueError(f"{clip_id}: describe the missing evidence.")

        official = attempt["official_verdict"]
        counts = groups.setdefault((attempt["lift"], official), Counter())
        counts["total"] += 1
        if recognized == "yes":
            counts["recognized"] += 1
        elif verdict == "needs_review":
            counts["needs_review"] += 1
            missing_evidence.append((clip_id, reason))
        else:
            counts["judgeable"] += 1
            counts["agreed"] += verdict == official

    overall = sum(groups.values(), Counter())
    print("Lift | Official verdict | Total | Recognized | Judgeable / eligible | Agreement / judgeable")
    print("--- | --- | ---: | ---: | ---: | ---:")
    for (lift, verdict), counts in [*sorted(groups.items()), (("All", "All"), overall)]:
        eligible = counts["total"] - counts["recognized"]
        print(
            f"{lift} | {verdict} | {counts['total']} | {counts['recognized']} | "
            f"{counts['judgeable']}/{eligible} | {counts['agreed']}/{counts['judgeable']}"
        )
    if missing_evidence:
        print("\nMissing evidence")
        for clip_id, reason in missing_evidence:
            print(f"- {clip_id} — {reason}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scorecard", type=Path)
    parser.add_argument("coordinator_key", type=Path)
    args = parser.parse_args()
    try:
        summarize(read_rows(args.scorecard), read_rows(args.coordinator_key))
    except (ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
