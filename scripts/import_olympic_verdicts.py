"""Index the published Yuichi Abe Olympic results workbook for clip matching."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re

import openpyxl

SOURCE = "https://doi.org/10.5281/zenodo.21047602"
VERDICTS = {"GL": "good_lift", "NL": "no_lift"}
LIFTS = {"SN": "snatch", "CJ": "clean_and_jerk"}
FIELDS = [
    "meet", "year", "division", "athlete", "country", "medal", "lift", "attempt",
    "kg", "verdict", "source_url", "source_sheet", "source_row", "reconstructed_confidence",
]


def index_workbook(path):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        cells = workbook["Data_Entry"].values
        fields = next(cells)
        for row_number, values in enumerate(cells, start=2):
            row = dict(zip(fields, values))
            verdict = row["Result"]
            if verdict in (None, "NA"):
                continue
            if verdict not in VERDICTS:
                raise ValueError(f"Unexpected verdict {verdict!r} at workbook row {row_number}")
            category = {"Male": "Men", "Female": "Women"}[row["Gender"]]
            confidence = re.search(
                r"\b(moderate-high|moderate|high) confidence\b",
                row["Source_Notes"] or "", re.IGNORECASE,
            )
            yield {
                "meet": f"{row['Olympics']} {row['Year']} Olympic Games", "year": row["Year"],
                "division": f"{category} {row['Category_kg']} kg", "athlete": row["AthleteName"],
                "country": row["Country"], "medal": row["Medal"], "lift": LIFTS[row["Technique"]],
                "attempt": row["Attempt"], "kg": row["AttemptedWeight_kg"],
                "verdict": VERDICTS[verdict], "source_url": SOURCE,
                "source_sheet": "Data_Entry", "source_row": row_number,
                "reconstructed_confidence": confidence[1].lower() if confidence else "",
            }
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("csv", type=Path, help="New output CSV")
    args = parser.parse_args()
    records = list(index_workbook(args.workbook))
    counts = Counter(row["verdict"] for row in records)
    if counts != {"good_lift": 1240, "no_lift": 515}:
        raise ValueError(f"Verdict counts differ from the published release: {counts}")
    with args.csv.open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"Indexed {len(records)} workbook verdicts.")


if __name__ == "__main__":
    main()
