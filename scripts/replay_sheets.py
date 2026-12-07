"""Sample local replay windows into contact sheets for attempt matching."""

import argparse
from decimal import Decimal, InvalidOperation
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

COLUMNS = 8
ROWS = 5
THUMB_WIDTH = 240
THUMB_HEIGHT = 135
CAPTION_HEIGHT = 18


def seconds(value):
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("Expected seconds as a number") from exc
    if not number.is_finite() or number < 0:
        raise argparse.ArgumentTypeError("Seconds must be finite and nonnegative")
    return number


def sheet(frames, output, start, step, offset):
    rows = (len(frames) + COLUMNS - 1) // COLUMNS
    image = Image.new("RGB", (COLUMNS * THUMB_WIDTH, rows * (THUMB_HEIGHT + CAPTION_HEIGHT)))
    draw = ImageDraw.Draw(image)
    for index, path in enumerate(frames):
        x = index % COLUMNS * THUMB_WIDTH
        y = index // COLUMNS * (THUMB_HEIGHT + CAPTION_HEIGHT)
        timestamp = start + (offset + index) * step
        draw.text((x + 4, y + 2), f"{timestamp:f} s", fill="white")
        with Image.open(path) as frame:
            frame.thumbnail((THUMB_WIDTH, THUMB_HEIGHT), Image.Resampling.LANCZOS)
            image.paste(frame, (x, y + CAPTION_HEIGHT))
    image.save(output, quality=90)


def render(replay, output, windows, step, crop):
    output.mkdir()
    for window, (start, end) in enumerate(windows, start=1):
        filter_chain = f"fps=1/{step:f}:start_time=0:round=up"
        if crop:
            width, height, x, y = crop
            filter_chain += f",crop={width}:{height}:{x}:{y}:exact=1"
        with TemporaryDirectory() as scratch:
            temp = Path(scratch)
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-loglevel", "error", "-xerror",
                    "-ss", f"{start:f}", "-i", str(replay), "-t", f"{end-start:f}",
                    "-vf", filter_chain, "-an", "-threads", "1", str(temp / "%06d.jpg"),
                ],
                check=True,
            )
            frames = sorted(temp.glob("*.jpg"))
            if not frames:
                raise ValueError(f"No video frames in window {start}–{end} seconds")
            page_size = ROWS * COLUMNS
            for offset in range(0, len(frames), page_size):
                page = offset // page_size + 1
                sheet(
                    frames[offset:offset + page_size],
                    output / f"window-{window:02d}-{page:02d}.jpg",
                    start, step, offset,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path, help="New folder for local contact sheets")
    parser.add_argument("--window", nargs=2, type=seconds, action="append", required=True, metavar=("START", "END"))
    parser.add_argument("--step", type=seconds, default=Decimal(1), help="Seconds between frames")
    parser.add_argument("--crop", nargs=4, type=int, metavar=("WIDTH", "HEIGHT", "X", "Y"))
    args = parser.parse_args()

    if args.step == 0 or any(start >= end for start, end in args.window):
        parser.error("Use a positive sampling step and increasing window endpoints")
    if args.crop and (min(args.crop[:2]) <= 0 or min(args.crop[2:]) < 0):
        parser.error("Crop size must be positive and coordinates must be nonnegative")
    try:
        render(args.replay, args.output, args.window, args.step, args.crop)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
