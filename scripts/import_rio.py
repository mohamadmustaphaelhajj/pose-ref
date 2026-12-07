"""Import the Rio 2016 women's 48 kg Group A official attempt results."""

import argparse
import csv
from pathlib import Path

from iwf_attempts import FIELDS, read_division

RESULTS = "https://iwf.sport/results/results-by-events/results-by-events-upto2018/?event_id=362"
REPLAY = (
    "https://archive.org/download/2016_Rio_Olympics_Weightlifting/"
    "Rio.Olympics.2016.08.06.Weightlifting.Womens.48kg.Group.A.720p.NBC.WEBRip.AAC2.0.H.264-BTW.mp4"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Saved IWF Rio results page")
    parser.add_argument("csv", type=Path, help="New output CSV")
    args = parser.parse_args()

    html = args.html.read_text(encoding="utf-8")
    section = html.split("<h3>48 kg Women</h3>", 1)[1].split("<h3>53 kg Women</h3>", 1)[0]
    results = list(read_division(section))
    keys = {(row["athlete_id"], row["lift"], row["attempt"]) for row in results}
    if len(results) != 69 or len(keys) != len(results):
        raise ValueError("Expected 69 unique attempts in the Rio Group A results")
    with args.csv.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in results:
            writer.writerow({
                **row, "meet": "Rio 2016 Olympic Games", "division": "Women 48 kg",
                "results_url": RESULTS, "replay_url": REPLAY,
                "video_status": "pending", "footage_reuse": "unverified",
            })


if __name__ == "__main__":
    main()
