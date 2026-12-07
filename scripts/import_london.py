"""Index the IWF Group A results for the reserved London replay sessions."""

import argparse
import csv
from pathlib import Path
from urllib.parse import quote

from iwf_attempts import FIELDS, read_division

RESULTS = "https://iwf.sport/results/results-by-events/results-by-events-upto2018/?event_id=214"
ARCHIVE = "https://archive.org/download/2012_London_Olympics_Weightlifting/"
SESSIONS = {
    "w75": ("75 kg Women", "+75 kg Women", "Women 75 kg",
            "London.2012.Weightlifting.Women.75kg.Final.720p.HDTV.MP2.0.x264-NTb/"
            "London.2012.Weightlifting.Women.75kg.Final.720p.HDTV.MP2.0.x264-NTb (SD converted).mp4"),
    "m77": ("77 kg Men", "85 kg Men", "Men 77 kg", "weightlifting 77kg men.mp4"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("session", choices=SESSIONS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    header, next_header, division, replay = SESSIONS[args.session]
    html = args.html.read_text(encoding="utf-8")
    try:
        section = html.split(f"<h3>{header}</h3>", 1)[1].split(f"<h3>{next_header}</h3>", 1)[0]
        results = list(read_division(section))
    except (IndexError, ValueError) as error:
        parser.error(f"Could not read the IWF attempt table for {division}: {error}")
    if not results:
        parser.error(f"Expected Group A attempts for {division}")
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            dict(row, meet="London 2012 Olympic Games", division=division, results_url=RESULTS,
                 replay_url=ARCHIVE + quote(replay), video_status="pending", footage_reuse="unverified")
            for row in results
        )


if __name__ == "__main__":
    main()
