"""Generate held-out verdicts with a saved pose CNN."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import torch

from train_pilot import MIN_POSE_COVERAGE, REVIEW_THRESHOLD, PoseCNN, extract, predict, read_split, write_predictions


def load_model(weights, checkpoint):
    model = PoseCNN(weights)
    model.classifier.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True))
    model.classifier.eval()
    return model


def retry_low_coverage(rows, clips, features, coverage, weights):
    low = [index for index, visible in enumerate(coverage) if visible < MIN_POSE_COVERAGE]
    if not low:
        print("Pose retry: no clips below the coverage cutoff", flush=True)
        return
    fallback = PoseCNN(weights, require_in_frame=True)
    retried, visible = extract(fallback, [rows[index] for index in low], clips, "test")
    recovered = 0
    for index, sample, visible_fraction in zip(low, retried, visible, strict=True):
        if visible_fraction >= MIN_POSE_COVERAGE:
            features[index] = sample
            coverage[index] = visible_fraction
            recovered += 1
    print(f"Pose retry: {recovered}/{len(low)} clips reached the coverage cutoff", flush=True)


def run(args):
    rows = [row for row in read_split(args.split) if row["split"] == "test"]
    if not rows:
        raise ValueError("Expected held-out clips in the split")
    if args.output.exists():
        raise FileExistsError(f"Choose a new output directory: {args.output}")

    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    model = load_model(args.weights, args.checkpoint)

    features, coverage = extract(model, rows, args.clips, "test")
    review_rejects = None
    if args.review_checkpoint:
        second = load_model(args.weights, args.review_checkpoint)
        review_rejects = [
            confidence >= REVIEW_THRESHOLD and visible >= MIN_POSE_COVERAGE
            for confidence, visible in zip(predict(second, features), coverage, strict=True)
        ]
    if args.retry_weights:
        retry_low_coverage(rows, args.clips, features, coverage, args.retry_weights)
    probabilities = predict(model, features)
    with TemporaryDirectory(dir=args.output.parent, prefix=".pose-") as directory:
        packet = Path(directory) / "predictions"
        packet.mkdir()
        write_predictions(packet / "predictions.csv", rows, probabilities, coverage, allow_review=False)
        write_predictions(
            packet / "predictions-with-review.csv", rows, probabilities, coverage,
            allow_review=True, review_rejects=review_rejects,
        )
        packet.rename(args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", type=Path)
    parser.add_argument("clips", type=Path)
    parser.add_argument("output", type=Path, help="New directory for the two prediction CSVs")
    parser.add_argument("--weights", type=Path, required=True, help="Local MediaPipe Pose Landmarker task file")
    parser.add_argument("--checkpoint", type=Path, required=True, help="Saved PoseCNN classifier.pt")
    parser.add_argument("--retry-weights", type=Path, help="Optional second MediaPipe task file for low-coverage clips")
    parser.add_argument("--review-checkpoint", type=Path, help="Optional second pose checkpoint for disputed rejections")
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    if not args.weights.is_file() or not args.checkpoint.is_file():
        parser.error("Provide existing local landmark weights and a pose checkpoint")
    if args.retry_weights and not args.retry_weights.is_file():
        parser.error("Provide an existing retry task file")
    if args.review_checkpoint and not args.review_checkpoint.is_file():
        parser.error("Provide an existing review checkpoint")
    try:
        run(args)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
