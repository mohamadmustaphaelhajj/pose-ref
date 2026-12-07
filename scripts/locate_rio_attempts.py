"""Suggest review timestamps from the 2016 Rio women's 48 kg replay graphics."""

import argparse
import csv
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

CROP_X, CROP_Y, WIDTH, HEIGHT = 60, 324, 185, 20
SAMPLE_FPS = 2
LIGHT_CENTERS = (195, 211, 227)


def looks_like_decision_graphic(rgb):
    for center in LIGHT_CENTERS:
        x = center - CROP_X
        red, green, blue = rgb[7:13, x - 2:x + 3].mean(axis=(0, 1))
        white = min(red, green, blue) > 160
        red_light = red > 95 and red > 1.65 * green and red > 1.3 * blue
        if not (white or red_light):
            return False

    # The teal banner between the attempt weight and the lights distinguishes
    # the graphic from some similarly colored objects in the broadcast.
    red, green, blue = rgb[6:13, 175 - CROP_X:181 - CROP_X].mean(axis=(0, 1))
    return green > red + 8 and blue > red + 8 and green < 115


def scan(replay, output):
    dimensions = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=p=0", str(replay),
        ],
        text=True,
    ).strip()
    if dimensions != "640,360":
        raise ValueError("Expected the audited 640 × 360 Rio replay")
    output.mkdir()
    frame_filter = f"fps={SAMPLE_FPS}:start_time=0,crop={WIDTH}:{HEIGHT}:{CROP_X}:{CROP_Y}:exact=1"
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "3",
        "-i", str(replay), "-map", "0:v:0", "-vf", frame_filter,
        "-pix_fmt", "rgb24", "-f", "rawvideo", "-threads", "1", "pipe:1",
    ]
    runs = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process, process.stdout as stream:
        frame_bytes = WIDTH * HEIGHT * 3
        for index, frame in enumerate(iter(lambda: stream.read(frame_bytes), b"")):
            rgb = np.frombuffer(frame, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3)
            if not looks_like_decision_graphic(rgb):
                continue
            timestamp = index / SAMPLE_FPS
            if runs and timestamp - runs[-1][1] <= 2:
                runs[-1][1] = timestamp
            else:
                name = f"lights-{timestamp:.1f}.png"
                Image.fromarray(rgb).resize((WIDTH * 4, HEIGHT * 4)).save(output / name)
                runs.append([timestamp, timestamp, name])
        if process.wait() != 0:
            raise subprocess.CalledProcessError(process.returncode, command)
    with (output / "candidate-windows.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["first_light_s", "last_light_s", "graphic_image"])
        writer.writerows(runs)
    print(f"Found {len(runs)} graphic candidates. Verify each against the footage and official results.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path, help="New folder for local review images and timestamps")
    args = parser.parse_args()
    try:
        scan(args.replay, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
