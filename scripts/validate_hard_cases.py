"""Check the clean-and-jerk case/control manifest against the source splits."""

import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

from prepare_pilot_clips import read_split

DATA = Path(__file__).resolve().parents[1] / "data"
SOURCES = {
    "clean-jerk-train-v2.csv": "train",
    "clean-jerk-rio-v1.csv": "development",
    "clean-jerk-london-v1.csv": "repeat",
    "clean-jerk-london-m94-v1.csv": "repeat",
}
SESSION = ("meet", "division", "group", "replay_url")
CASE_TYPES = {"completed_looking", "unsettled_finish"}
VIEWS = {"near_front", "side_oblique"}


def load_sources():
    clips = {}
    athlete_roles = {}
    for filename, role in SOURCES.items():
        for row in read_split(DATA / filename):
            clip = row["clip_id"]
            expected_split = "train" if role == "train" else "test"
            if clip in clips or row["lift"] != "clean_and_jerk" or row["split"] != expected_split:
                raise ValueError(f"Unexpected source clip {clip} in {filename}")
            athlete = row["athlete_id"]
            if athlete_roles.setdefault(athlete, role) != role:
                raise ValueError(f"Athlete {athlete} occurs in more than one role")
            clips[clip] = (role, row)
    return clips


def validate(path):
    clips = load_sources()
    cases, controls = set(), Counter()
    by_role, by_type = Counter(), Counter()
    same_athlete = 0
    with path.open(encoding="utf-8", newline="") as handle:
        for pair in csv.DictReader(handle):
            case_id, control_id = pair["case_clip_id"], pair["control_clip_id"]
            if case_id not in clips or control_id not in clips:
                raise ValueError(f"Unknown clip in pair {case_id}, {control_id}")
            role, case = clips[case_id]
            control_role, control = clips[control_id]
            if case_id in cases or case["official_verdict"] != "no_lift" or control["official_verdict"] != "good_lift":
                raise ValueError(f"Expected a unique no lift and a good lift for {case_id}")
            if role != pair["role"] or role != control_role:
                raise ValueError(f"Roles disagree for pair {case_id}, {control_id}")
            if any(case[field] != control[field] for field in SESSION):
                raise ValueError(f"Session mismatch for pair {case_id}, {control_id}")
            if pair["case_type"] not in CASE_TYPES or pair["finish_view"] not in VIEWS:
                raise ValueError(f"Unknown evidence category or camera view for {case_id}")
            start, end = Decimal(pair["case_focus_start_s"]), Decimal(pair["case_focus_end_s"])
            duration = Decimal(case["end_s"]) - Decimal(case["start_s"])
            if not (start.is_finite() and end.is_finite() and 0 <= start < end <= duration):
                raise ValueError(f"Evidence window falls outside clip {case_id}")
            if not pair["observation"].strip():
                raise ValueError(f"Missing visual observation for {case_id}")
            cases.add(case_id)
            controls[control_id] += 1
            by_role[role] += 1
            by_type[pair["case_type"]] += 1
            same_athlete += case["athlete_id"] == control["athlete_id"]
    if not cases:
        raise ValueError("Expected at least one pair")
    return {
        "pairs": len(cases),
        "distinct_clips": len(cases) + len(controls),
        "distinct_good_lift_controls": len(controls),
        "reused_controls": sum(count > 1 for count in controls.values()),
        "same_athlete_pairs": same_athlete,
        "pairs_by_role": dict(by_role),
        "no_lifts_by_case_type": dict(by_type),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path, nargs="?", default=DATA / "clean-jerk-hard-cases-v1.csv")
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.pairs), indent=2))
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
