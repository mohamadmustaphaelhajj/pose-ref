"""Import the men's 61 kg Group A results from a saved IWF event page."""

import argparse
import csv
from pathlib import Path

from iwf_attempts import FIELDS, LIFTS, read_division

MEET = "2024 IWF World Championships"
RESULTS = (
    "https://iwf.sport/results/results-by-events/"
    "results-by-events-2018-2025/?event_id=616"
)
REPLAY = "https://weightliftinghouse.tv/programs/m-61-a-world-championships-2024-2c93bc"

def parse_attempts(html):
    division = html.split("<h3>61 kg Men</h3>", 1)[1].split("<h3>67 kg Men</h3>", 1)[0]
    for row in read_division(division):
        yield {
            **row, "meet": MEET, "division": "Men 61 kg",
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
