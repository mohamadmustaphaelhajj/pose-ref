"""Import the men's 61 kg Group A results from a saved IWF event page."""

import argparse
import csv
from html import unescape
from pathlib import Path
import re

MEET = "2024 IWF World Championships"
RESULTS = (
    "https://iwf.sport/results/results-by-events/"
    "results-by-events-2018-2025/?event_id=616"
)
REPLAY = "https://weightliftinghouse.tv/programs/m-61-a-world-championships-2024-2c93bc"
LIFTS = ("snatch", "clean_and_jerk")
FIELDS = [
    "meet", "division", "group", "athlete_id", "athlete", "lift",
    "attempt", "kg", "official_verdict", "results_url", "replay_url",
    "video_status", "start_s", "end_s", "camera_view", "obstructions",
    "down_signal", "bar_return", "verdict_cues", "judgeable",
    "failure_phase", "failure_observation", "footage_reuse",
]


def parse_attempts(html):
    division = html.split("<h3>61 kg Men</h3>", 1)[1].split("<h3>67 kg Men</h3>", 1)[0]
    snatch, clean_and_jerk = division.split("<p>Clean&Jerk</p>", 1)
    for lift, section in [("snatch", snatch), ("clean_and_jerk", clean_and_jerk)]:
        for card in section.split('<div class="card">')[1:]:
            if not re.search(r"Group: </span>A\b", card):
                continue
            values = re.findall(r"[123]: </span><strong>(.*?)</strong>", card)
            if not values:
                continue
            if len(values) != 3:
                raise ValueError(f"Expected three attempt slots, got {values!r}")
            athlete_id = re.search(r'&id=(\d+)"', card)[1]
            name = re.search(r'not__cell__767">\s*<p>\s*([^<]+?)\s*</p>', card)[1]
            for attempt, value in enumerate(values, start=1):
                if value == "---":
                    continue
                match = re.fullmatch(r"(\d+)|<strike>(\d+)</strike>", value)
                if not match:
                    raise ValueError(f"Unknown result for athlete {athlete_id}: {value!r}")
                yield {
                    "meet": MEET, "division": "Men 61 kg", "group": "A",
                    "athlete_id": athlete_id, "athlete": unescape(name),
                    "lift": lift, "attempt": attempt, "kg": match[1] or match[2],
                    "official_verdict": "good_lift" if match[1] else "no_lift",
                    "results_url": RESULTS, "replay_url": REPLAY,
                    "video_status": "pending", "footage_reuse": "unverified",
                }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Saved IWF event results page")
    parser.add_argument("csv", type=Path, help="Output path for a fresh, unannotated CSV")
    args = parser.parse_args()
    rows = list(parse_attempts(args.html.read_text(encoding="utf-8")))
    keys = {(row["athlete_id"], row["lift"], row["attempt"]) for row in rows}
    if len(rows) != 58 or len(keys) != len(rows):
        raise ValueError("Expected 58 unique attempts from the selected session")
    rows.sort(key=lambda row: (int(row["athlete_id"]), LIFTS.index(row["lift"]), row["attempt"]))
    with args.csv.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
