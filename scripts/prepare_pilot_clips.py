"""Cut the frozen Paris/Rio pilot into silent local model inputs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from decimal import Decimal, InvalidOperation
import hashlib
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

from dataset import clip_id

PARIS = "https://archive.org/download/weightlifting-paris-olympics-2024/"
RIO = "https://archive.org/download/2016_Rio_Olympics_Weightlifting/"
MEN = PARIS + quote("Weightlifting Paris Olympics 2024/Men/Weightlifting - Men's 102kg.ia.mp4")
WOMEN = PARIS + quote("Weightlifting Paris Olympics 2024/Women/Weightlifting - Women's 59kg Final.mp4")
WOMEN_49 = PARIS + quote("Weightlifting Paris Olympics 2024/Women/Weightlifting - Women's 49kg Final.mp4")
WOMEN_81 = PARIS + quote("Weightlifting Paris Olympics 2024/Women/Weightlifting - Women's 81kg Final.mp4")
PARIS_WOMEN = {WOMEN, WOMEN_49, WOMEN_81}
RIO_WOMEN = RIO + "Rio.Olympics.2016.08.06.Weightlifting.Womens.48kg.Group.A.720p.NBC.WEBRip.AAC2.0.H.264-BTW.mp4"
LONDON = "https://archive.org/download/2012_London_Olympics_Weightlifting/"
LONDON_MEN_77 = LONDON + quote("weightlifting 77kg men.mp4")
LONDON_MEN_94 = LONDON + quote("OG2012.Weightlifting.Men.94kg.BBCSportHD.1080i.h264 (SD converted).mp4")
LONDON_WOMEN_75 = LONDON + quote(
    "London.2012.Weightlifting.Women.75kg.Final.720p.HDTV.MP2.0.x264-NTb/"
    "London.2012.Weightlifting.Women.75kg.Final.720p.HDTV.MP2.0.x264-NTb (SD converted).mp4"
)
LONDON_REPLAYS = {LONDON_MEN_77, LONDON_MEN_94, LONDON_WOMEN_75}
TOKYO_MEN_109 = (
    "https://archive.org/download/olympiakisat-tokio-2021-miesten-painonnosto-109kg-a-ryhma/"
    + quote("Olympiakisat Tokio 2021 Miesten Painonnosto 109kg A-ryhmä.mp4")
)
REPLAYS = {
    MEN: ("sha256", "7fad4d242427b11504615532b36646516104ce96d7b8b0f570b337740c50f35e"),
    WOMEN: ("sha1", "7b589c7a183a274727904867e26b0f2249333dd3"),
    WOMEN_49: ("sha1", "9c3a948b05fd8e368c8616db660b80c550cb211e"),
    WOMEN_81: ("sha1", "578fe2db3cde0835e4f1d2c022972bf9c9658ead"),
    RIO_WOMEN: ("sha1", "2d04882155b162c3d2bc3da3816e4a01a8240422"),
    LONDON_MEN_77: ("sha1", "f0056210dd66d3c3592f94787f7370b79edfaa72"),
    LONDON_MEN_94: ("sha1", "21c0182bef5be243e29ed6ca6d0dab173712cd69"),
    LONDON_WOMEN_75: ("sha1", "d2ae507c2a1c44a56681d52036e1bcfdcc74dc44"),
    TOKYO_MEN_109: ("sha1", "27732c5b2610b6cf538b4133a666891613543100"),
}

PARIS_MASK = "drawbox=x=iw*86/854:y=ih*429/480:w=iw*194/854:h=ih*30/480:color=black:t=fill"
RIO_MASK = "drawbox=x=58:y=322:w=190:h=24:color=black:t=fill"
LONDON_MASK = "drawbox=x=iw*78/480:y=ih*236/270:w=iw*154/480:h=ih*24/270:color=black:t=fill"
TOKYO_MASK = "drawbox=x=iw*52/640:y=ih*430/480:w=iw*192/640:h=ih*39/480:color=black:t=fill"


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
    masks = {RIO_WOMEN: RIO_MASK, TOKYO_MEN_109: TOKYO_MASK, **dict.fromkeys(LONDON_REPLAYS, LONDON_MASK)}
    mask = masks.get(url, PARIS_MASK)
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


def prepare(split, output, sources, workers, fetch_paris_women, reuse_clips=None, reuse_version=1):
    rows = read_split(split)
    original = {}
    if reuse_clips is not None:
        original = {
            row["clip_id"]: row
            for row in read_split(Path(__file__).resolve().parents[1] / "data" / f"pilot-split-v{reuse_version}.csv")
        }
    fresh = []
    reused = []
    for row in rows:
        if row["clip_id"] in original:
            if row != original[row["clip_id"]]:
                raise ValueError(f"Reused clip {row['clip_id']} differs from the original manifest")
            reused.append(row)
        else:
            fresh.append(row)
    for url in {row["replay_url"] for row in fresh}:
        source = sources[url]
        if source is not None:
            check_replay(source, url)
        elif url not in PARIS_WOMEN or not fetch_paris_women:
            raise ValueError(f"Provide a local source file for {url}")
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")

    with TemporaryDirectory(prefix=".pilot-", dir=output.parent) as tmp:
        packet = Path(tmp) / "clips"
        for name in {row["split"] for row in rows}:
            (packet / name).mkdir(parents=True)
        for row in reused:
            relative = Path(row["split"]) / f"{row['clip_id']}.mp4"
            copyfile(reuse_clips / relative, packet / relative)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [
                pool.submit(cut, row, sources[row["replay_url"]], packet / row["split"] / f"{row['clip_id']}.mp4")
                for row in fresh
            ]
            for job in jobs:
                job.result()
        packet.rename(output)
    print(f"Prepared {len(rows)} silent clips in {output} ({len(reused)} reused)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--paris-men", type=Path)
    parser.add_argument("--rio", type=Path)
    parser.add_argument("--london-men-77", type=Path)
    parser.add_argument("--london-men-94", type=Path)
    parser.add_argument("--london-women-75", type=Path)
    parser.add_argument("--tokyo-men-109", type=Path)
    women = parser.add_mutually_exclusive_group()
    women.add_argument("--paris-women", type=Path)
    women.add_argument("--fetch-paris-women", action="store_true", help="Seek missing women's clips directly from the indexed replays")
    parser.add_argument("--paris-women-49", type=Path)
    parser.add_argument("--paris-women-81", type=Path)
    reuse = parser.add_mutually_exclusive_group()
    reuse.add_argument("--reuse-v1-clips", type=Path, help="Copy matching clip files from the original pilot")
    reuse.add_argument("--reuse-v2-clips", type=Path, help="Copy matching clip files from the first expansion")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("Workers must be positive")
    sources = {
        MEN: args.paris_men, WOMEN: args.paris_women, WOMEN_49: args.paris_women_49,
        WOMEN_81: args.paris_women_81, RIO_WOMEN: args.rio,
        LONDON_MEN_77: args.london_men_77, LONDON_MEN_94: args.london_men_94, LONDON_WOMEN_75: args.london_women_75,
        TOKYO_MEN_109: args.tokyo_men_109,
    }
    try:
        prepare(
            args.split, args.output, sources, args.workers, args.fetch_paris_women,
            args.reuse_v2_clips or args.reuse_v1_clips, 2 if args.reuse_v2_clips else 1,
        )
    except (ValueError, OSError, KeyError, InvalidOperation, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
