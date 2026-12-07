"""Cut the frozen Paris/Rio pilot into silent local model inputs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from decimal import Decimal, InvalidOperation
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

from dataset import clip_id

PARIS = "https://archive.org/download/weightlifting-paris-olympics-2024/"
RIO = "https://archive.org/download/2016_Rio_Olympics_Weightlifting/"
MEN = PARIS + quote("Weightlifting Paris Olympics 2024/Men/Weightlifting - Men's 102kg.ia.mp4")
WOMEN = PARIS + quote("Weightlifting Paris Olympics 2024/Women/Weightlifting - Women's 59kg Final.mp4")
RIO_WOMEN = RIO + "Rio.Olympics.2016.08.06.Weightlifting.Womens.48kg.Group.A.720p.NBC.WEBRip.AAC2.0.H.264-BTW.mp4"
REPLAYS = {
    MEN: ("sha256", "7fad4d242427b11504615532b36646516104ce96d7b8b0f570b337740c50f35e"),
    WOMEN: ("sha1", "7b589c7a183a274727904867e26b0f2249333dd3"),
    RIO_WOMEN: ("sha1", "2d04882155b162c3d2bc3da3816e4a01a8240422"),
}

PARIS_MASK = "drawbox=x=iw*86/854:y=ih*429/480:w=iw*194/854:h=ih*30/480:color=black:t=fill"
RIO_MASK = "drawbox=x=58:y=322:w=190:h=24:color=black:t=fill"


def read_split(path):
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or len({row["clip_id"] for row in rows}) != len(rows):
        raise ValueError("Expected unique clip IDs in a nonempty pilot split")
    for row in rows:
        if row["clip_id"] != clip_id(row) or row["split"] not in {"train", "test"}:
            raise ValueError("Invalid clip ID or split in the pilot manifest")
        if row["replay_url"] not in REPLAYS:
            raise ValueError(f"Unknown replay {row['replay_url']}")
        start, end = Decimal(row["start_s"]), Decimal(row["end_s"])
        if not (start.is_finite() and end.is_finite() and 0 <= start < end):
            raise ValueError(f"Invalid offsets for {row['clip_id']}")
    return rows


def check_replay(path, url):
    algorithm, expected = REPLAYS[url]
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, algorithm).hexdigest()
    if digest != expected:
        raise ValueError(f"{path} is a different cut of the replay. Use the audited source file.")


def cut(row, source, path):
    duration = Decimal(row["end_s"]) - Decimal(row["start_s"])
    url = row["replay_url"]
    mask = RIO_MASK if url == RIO_WOMEN else PARIS_MASK
    detail = "output duration differs from the manifest"
    for retry in range(1 if source is not None else 3):
        # A fresh query avoids reusing an incomplete HTTP range response.
        address = str(source) if source is not None else f"{url}?pose-ref={row['clip_id']}-{retry}"
        try:
            result = subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y",
                    "-threads", "2", "-filter_threads", "2", "-ss", row["start_s"],
                    "-i", address, "-t", str(duration), "-map", "0:v:0", "-an",
                    "-map_metadata", "-1", "-map_chapters", "-1",
                    "-vf", f"{mask},fps=24,scale=-2:'min(ih,480)'",
                    "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
                ],
                capture_output=True, text=True, timeout=60,
            )
        except subprocess.TimeoutExpired:
            detail = "video extraction timed out"
            continue
        if result.returncode:
            detail = result.stderr.strip()
            continue
        measured = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)], text=True,
        ).strip()
        if abs(Decimal(measured) - duration) <= Decimal("0.10"):
            return
        detail = "output duration differs from the manifest"
    raise ValueError(f"Could not extract {row['clip_id']} from {url}: {detail}")


def prepare(split, output, sources, workers, fetch_paris_women):
    rows = read_split(split)
    for url in {row["replay_url"] for row in rows}:
        source = sources[url]
        if source is not None:
            check_replay(source, url)
        elif url != WOMEN or not fetch_paris_women:
            raise ValueError(f"Provide a local source file for {url}")
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")

    with TemporaryDirectory(prefix=".pilot-", dir=output.parent) as tmp:
        packet = Path(tmp) / "clips"
        for name in {row["split"] for row in rows}:
            (packet / name).mkdir(parents=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [
                pool.submit(cut, row, sources[row["replay_url"]], packet / row["split"] / f"{row['clip_id']}.mp4")
                for row in rows
            ]
            for job in jobs:
                job.result()
        packet.rename(output)
    print(f"Prepared {len(rows)} silent clips in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--paris-men", type=Path, required=True)
    parser.add_argument("--rio", type=Path, required=True)
    women = parser.add_mutually_exclusive_group(required=True)
    women.add_argument("--paris-women", type=Path)
    women.add_argument("--fetch-paris-women", action="store_true", help="Seek the five women's clips directly from the indexed replay")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("Workers must be positive")
    sources = {MEN: args.paris_men, WOMEN: args.paris_women, RIO_WOMEN: args.rio}
    try:
        prepare(args.split, args.output, sources, args.workers, args.fetch_paris_women)
    except (ValueError, OSError, KeyError, InvalidOperation, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
