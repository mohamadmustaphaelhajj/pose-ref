"""Generate held-out verdicts with a saved pose CNN."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import torch

from train_pilot import PoseCNN, extract, predict, read_split, write_predictions


def run(args):
    rows = [row for row in read_split(args.split) if row["split"] == "test"]
    if not rows:
        raise ValueError("Expected held-out clips in the split")
    if args.output.exists():
        raise FileExistsError(f"Choose a new output directory: {args.output}")

    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    model = PoseCNN(args.weights)
    model.classifier.load_state_dict(torch.load(args.checkpoint, map_location="cpu", weights_only=True))
    model.classifier.eval()

    features, coverage = extract(model, rows, args.clips, "test")
    probabilities = predict(model, features)
    with TemporaryDirectory(dir=args.output.parent, prefix=".pose-") as directory:
        packet = Path(directory) / "predictions"
        packet.mkdir()
        write_predictions(packet / "predictions.csv", rows, probabilities, coverage, allow_review=False)
        write_predictions(packet / "predictions-with-review.csv", rows, probabilities, coverage, allow_review=True)
        packet.rename(args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", type=Path)
    parser.add_argument("clips", type=Path)
    parser.add_argument("output", type=Path, help="New directory for the two prediction CSVs")
    parser.add_argument("--weights", type=Path, required=True, help="Local MediaPipe Pose Landmarker task file")
    parser.add_argument("--checkpoint", type=Path, required=True, help="Saved PoseCNN classifier.pt")
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    if not args.weights.is_file() or not args.checkpoint.is_file():
        parser.error("Provide existing local landmark weights and a pose checkpoint")
    try:
        run(args)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
