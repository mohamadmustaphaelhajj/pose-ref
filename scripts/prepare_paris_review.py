"""Prepare a local referee review packet from the audited Paris replay."""

import argparse
import csv
import hashlib
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory

DATA = Path(__file__).resolve().parents[1] / "data"
REPLAY_SHA256 = "7fad4d242427b11504615532b36646516104ce96d7b8b0f570b337740c50f35e"
# Cover the broadcast's attempt and verdict lower third. Keep the down lamp.
OVERLAY_MASK = "drawbox=x=86:y=429:w=194:h=30:color=black:t=fill"
SCORECARD_FIELDS = [
    "clip_id", "lift", "verdict", "missing_evidence", "recognized_attempt", "notes",
]


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def prepare(replay, output):
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")

    with replay.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != REPLAY_SHA256:
        raise ValueError("The replay differs from the audited file. See data/referee-review.md.")

    with (DATA / "paris-2024-m102a.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        manifest_fields = reader.fieldnames
        attempts = list(reader)
    random.SystemRandom().shuffle(attempts)

    with TemporaryDirectory(prefix=".paris-review-", dir=output.parent) as tmp:
        packet = Path(tmp) / "packet"
        reviewer = packet / "reviewer"
        clips = reviewer / "clips"
        clips.mkdir(parents=True)
        scorecard = []
        answer_key = []
        for index, attempt in enumerate(attempts, start=1):
            clip_id = f"clip-{index:02d}"
            duration = float(attempt["end_s"]) - float(attempt["start_s"])
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-loglevel", "error", "-xerror",
                    "-ss", attempt["start_s"], "-i", str(replay),
                    "-t", f"{duration:.3f}", "-map", "0:v:0", "-an",
                    "-map_metadata", "-1", "-map_chapters", "-1",
                    "-vf", OVERLAY_MASK, "-c:v", "libx264", "-preset", "fast",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(clips / f"{clip_id}.mp4"),
                ],
                check=True,
            )
            scorecard.append({"clip_id": clip_id, "lift": attempt["lift"]})
            answer_key.append({"clip_id": clip_id, **attempt})
        write_csv(reviewer / "scorecard.csv", SCORECARD_FIELDS, scorecard)
        write_csv(packet / "coordinator-key.csv", ["clip_id", *manifest_fields], answer_key)
        instructions = (DATA / "referee-review.md").read_text(encoding="utf-8")
        reviewer_instructions = instructions.split("<!-- reviewer instructions -->")[1]
        (reviewer / "instructions.md").write_text(reviewer_instructions.strip() + "\n", encoding="utf-8")
        packet.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path, help="Audited replay MP4")
    parser.add_argument("output", type=Path, help="New packet directory with an existing parent")
    args = parser.parse_args()
    prepare(args.replay.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
