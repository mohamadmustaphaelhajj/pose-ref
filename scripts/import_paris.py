"""Import all Paris 2024 attempt candidates from saved IWF and replay metadata."""

import argparse
import csv
import json
from pathlib import Path
import re
from urllib.parse import quote

from iwf_attempts import FIELDS, read_division

MEET = "Paris 2024 Olympic Games"
RESULTS = (
    "https://iwf.sport/results/results-by-events/"
    "results-by-events-2018-2025/?event_id=604"
)
ARCHIVE_ID = "weightlifting-paris-olympics-2024"
DIVISIONS = {
    "Men": ("61", "73", "89", "102", "+102"),
    "Women": ("49", "59", "71", "81", "+81"),
}


def import_attempts(html, archive, existing):
    if archive["metadata"]["identifier"] != ARCHIVE_ID:
        raise ValueError("Unexpected replay collection")
    files = {item["name"] for item in archive["files"]}
    sections = re.split(r"<h3>(\+?\d+ kg (?:Men|Women))</h3>", html)[1:]
    sections = dict(zip(sections[::2], sections[1::2]))
    if any(row["meet"] != MEET for row in existing):
        raise ValueError("Pilot manifests must belong to the Paris Olympic Games")
    known = {
        (row["division"], row["athlete_id"], row["lift"], row["attempt"]): row
        for row in existing
    }
    if len(known) != len(existing):
        raise ValueError("Duplicate attempts in the Paris pilot manifests")
    seen = set()
    result = []
    for category, weights in DIVISIONS.items():
        for weight in weights:
            heading = f"{weight} kg {category}"
            division = f"{category} {weight} kg"
            subject = f"Weightlifting Paris Olympics 2024/{category}/Weightlifting - {category}'s {weight}kg"
            replay = next(
                (subject + suffix for suffix in (".ia.mp4", " Final.mp4", ".mp4") if subject + suffix in files),
                None,
            )
            if replay is None:
                raise ValueError(f"No replay file found for {division}")
            url = f"https://archive.org/download/{ARCHIVE_ID}/{quote(replay)}"
            for row in read_division(sections[heading]):
                key = division, row["athlete_id"], row["lift"], str(row["attempt"])
                if key in seen:
                    raise ValueError(f"Duplicate attempt: {key}")
                seen.add(key)
                if key in known:
                    previous = known[key]
                    if (row["kg"], row["official_verdict"]) != (previous["kg"], previous["official_verdict"]):
                        raise ValueError(f"Pilot result differs from IWF source: {key}")
                else:
                    result.append({
                        **row, "meet": MEET, "division": division,
                        "results_url": RESULTS, "replay_url": url,
                        "video_status": "pending", "footage_reuse": "unverified",
                    })
    if set(known) - seen:
        raise ValueError("Some pilot attempts are missing from the IWF result page")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Saved IWF Paris event page")
    parser.add_argument("archive", type=Path, help="Saved Internet Archive collection metadata JSON")
    parser.add_argument("csv", type=Path, help="New output CSV")
    parser.add_argument("--pilot", type=Path, nargs="+", required=True, help="Existing Paris manifests")
    args = parser.parse_args()
    existing = []
    for path in args.pilot:
        with path.open(encoding="utf-8", newline="") as handle:
            existing.extend(csv.DictReader(handle))
    rows = import_attempts(
        args.html.read_text(encoding="utf-8"),
        json.loads(args.archive.read_text(encoding="utf-8")),
        existing,
    )
    with args.csv.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Imported {len(rows)} Paris attempts alongside {len(existing)} existing rows.")


if __name__ == "__main__":
    main()
