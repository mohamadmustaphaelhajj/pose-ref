"""Train a lift-verdict baseline on Paris and predict the frozen Rio holdout."""

import argparse
from collections import Counter
import csv
from math import ceil
from pathlib import Path
import subprocess

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from prepare_pilot_clips import read_split

LABELS = ("no_lift", "good_lift")
SEED = 42
REVIEW_THRESHOLD = 0.60
MIN_POSE_COVERAGE = 0.50
JOINTS = (0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28, 31, 32)


def decode(path, duration, count, width, height):
    raw = subprocess.check_output(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
            "-filter_threads", "1", "-i", str(path), "-map", "0:v:0",
            "-vf", f"fps={count}/{duration:.6f},scale={width}:{height}",
            "-frames:v", str(count), "-an", "-pix_fmt", "rgb24", "-c:v",
            "rawvideo", "-threads", "1", "-f", "rawvideo", "pipe:1",
        ],
        timeout=60,
    )
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, height, width, 3)
    if not len(frames):
        raise ValueError(f"No frames decoded from {path}")
    return np.pad(frames, ((0, count - len(frames)), (0, 0), (0, 0), (0, 0)), mode="edge")


class VideoBaseline:
    epochs = 8
    learning_rate = 0.0003
    batch_size = 4

    def __init__(self, weights):
        from torchvision.models.video import r3d_18

        network = r3d_18()
        network.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
        self.encoder = nn.Sequential(network.stem, network.layer1, network.layer2, network.layer3)
        self.encoder.eval().requires_grad_(False)
        self.classifier = nn.Sequential(
            network.layer4, network.avgpool, nn.Flatten(), nn.Linear(network.fc.in_features, len(LABELS)),
        )
        self.mean = torch.tensor([0.43216, 0.394666, 0.37645]).view(3, 1, 1, 1)
        self.std = torch.tensor([0.22803, 0.22145, 0.216989]).view(3, 1, 1, 1)

    def features(self, path, duration):
        frames = decode(path, duration, count=16, width=192, height=112)
        video = torch.from_numpy(frames).permute(3, 0, 1, 2).float() / 255
        with torch.no_grad():
            encoded = self.encoder(((video - self.mean) / self.std).unsqueeze(0))
        return encoded.squeeze(0), 1.0


class PoseCNN:
    epochs = 40
    learning_rate = 0.001
    batch_size = 8

    def __init__(self, weights, *, require_in_frame=False, extra_channels=0):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self.mp = mp
        self.require_in_frame = require_in_frame
        self.landmarker = vision.PoseLandmarker
        self.options = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(weights)),
            running_mode=vision.RunningMode.VIDEO,
        )
        self.classifier = nn.Sequential(
            nn.Conv1d(3 * len(JOINTS) + extra_channels, 32, kernel_size=5, padding=2),
            nn.GroupNorm(4, 32),
            nn.ReLU(),
            nn.MaxPool1d(2),
            nn.Conv1d(32, 48, kernel_size=5, padding=2),
            nn.GroupNorm(4, 48),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(4),
            nn.Flatten(),
            nn.Dropout(0.25),
            nn.Linear(48 * 4, len(LABELS)),
        )

    def features(self, path, duration):
        frames = decode(path, duration, count=48, width=320, height=180)
        points = self.track(frames, duration)
        features, valid = self.normalize(points, frames.shape[1:3])
        return torch.from_numpy(features.reshape(len(frames), -1).T.copy()), float(valid.mean())

    def track(self, frames, duration):
        points = np.zeros((len(frames), len(JOINTS), 3), dtype=np.float32)
        with self.landmarker.create_from_options(self.options) as tracker:
            for index, frame in enumerate(frames):
                image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=frame)
                result = tracker.detect_for_video(image, round(index * duration * 1000 / len(frames)))
                if result.pose_landmarks:
                    landmarks = result.pose_landmarks[0]
                    points[index] = [
                        (landmarks[j].x * frame.shape[1], landmarks[j].y * frame.shape[0],
                         landmarks[j].visibility)
                        for j in JOINTS
                    ]
        return points

    def normalize(self, points, frame_shape):
        points = points.copy()
        # Normalize by hip center and torso length. Visibility marks missing joints.
        hips = points[:, [7, 8], :2].mean(axis=1)
        shoulders = points[:, [1, 2], :2].mean(axis=1)
        torso = np.linalg.norm(shoulders - hips, axis=1)
        valid = (points[:, [1, 2, 7, 8], 2] >= 0.5).all(axis=1) & (torso >= 5)
        if self.require_in_frame:
            anchors = points[:, [1, 2, 7, 8], :2]
            valid &= ((anchors >= 0) & (anchors < frame_shape[::-1])).all(axis=(1, 2))
        if valid.any():
            points[:, :, :2] = (points[:, :, :2] - hips[:, None, :]) / np.median(torso[valid])
            points[points[:, :, 2] < 0.5, :2] = 0
        points[~valid] = 0
        return points, valid


def extract(model, rows, clips, split):
    features, coverage = [], []
    for index, row in enumerate(rows, start=1):
        path = clips / split / f"{row['clip_id']}.mp4"
        duration = float(row["end_s"]) - float(row["start_s"])
        sample, visible = model.features(path, duration)
        features.append(sample)
        coverage.append(visible)
        if index % 10 == 0 or index == len(rows):
            print(f"{split}: extracted {index}/{len(rows)} clips", flush=True)
    return torch.stack(features), np.array(coverage)


def fit(model, features, labels, *, seed=SEED, updates=None):
    classifier = model.classifier
    optimizer = torch.optim.AdamW(classifier.parameters(), lr=model.learning_rate)
    batches = DataLoader(
        TensorDataset(features, labels), batch_size=model.batch_size, shuffle=True,
        generator=torch.Generator().manual_seed(seed), drop_last=updates is not None,
    )
    if not len(batches):
        raise ValueError("Expected at least one training batch")
    budget = updates if updates is not None else model.epochs * len(batches)
    epochs = ceil(budget / len(batches))
    steps = 0
    for epoch in range(epochs):
        classifier.train()
        # Keep the pretrained batch-normalization statistics fixed on the small pilot.
        for layer in classifier.modules():
            if isinstance(layer, nn.BatchNorm3d):
                layer.eval()
        loss_sum = 0
        examples = 0
        for inputs, targets in batches:
            optimizer.zero_grad()
            loss = nn.functional.cross_entropy(classifier(inputs), targets)
            loss.backward()
            optimizer.step()
            loss_sum += loss.item() * len(targets)
            examples += len(targets)
            steps += 1
            if steps == budget:
                break
        if epoch == 0 or steps == budget or (epoch + 1) % (5 if isinstance(model, PoseCNN) else 2) == 0:
            print(f"Epoch {epoch + 1}/{epochs}: train loss {loss_sum / examples:.4f} after {steps} updates", flush=True)
    classifier.eval()


def predict(model, features):
    with torch.inference_mode():
        return torch.cat([
            model.classifier(batch).softmax(dim=1)[:, 1]
            for batch in features.split(model.batch_size)
        ]).tolist()


def write_predictions(path, rows, probabilities, coverage, *, allow_review, review_rejects=None):
    if review_rejects is None:
        review_rejects = [False] * len(rows)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("clip_id", "predicted_verdict", "good_lift_score", "pose_coverage"))
        for row, probability, visible, disputed in zip(rows, probabilities, coverage, review_rejects, strict=True):
            label = LABELS[probability >= 0.5]
            if allow_review and (max(probability, 1 - probability) < REVIEW_THRESHOLD
                                 or visible < MIN_POSE_COVERAGE
                                 or (label == "no_lift" and disputed)):
                label = "needs_review"
            writer.writerow((row["clip_id"], label, f"{probability:.8f}", f"{visible:.4f}"))


def run(args):
    rows = read_split(args.split)
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    if not train or not test or {row["official_verdict"] for row in train} != set(LABELS):
        raise ValueError("Expected both verdicts in training and a nonempty test split")
    for key in ("meet", "athlete_id"):
        if {row[key] for row in train} & {row[key] for row in test}:
            raise ValueError(f"Train and test overlap on {key}")

    args.output.mkdir(parents=True)
    if args.model == "majority":
        majority = Counter(row["official_verdict"] for row in train).most_common(1)[0][0]
        write_predictions(args.output / "predictions.csv", test, [float(majority == "good_lift")] * len(test),
                          [1.0] * len(test), allow_review=False)
        return

    torch.set_num_threads(args.threads)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    model = VideoBaseline(args.weights) if args.model == "video" else PoseCNN(args.weights)
    features, coverage = extract(model, train, args.clips, "train")
    usable = coverage >= MIN_POSE_COVERAGE
    labels = torch.tensor([LABELS.index(row["official_verdict"]) for row in train])
    if len(torch.unique(labels[usable])) != len(LABELS):
        raise ValueError("Expected usable training clips for both verdicts")
    print(f"Fitting on {usable.sum()}/{len(train)} Paris clips", flush=True)
    fit(model, features[usable], labels[usable])
    torch.save(model.classifier.state_dict(), args.output / "classifier.pt")

    held_out, visible = extract(model, test, args.clips, "test")
    probabilities = predict(model, held_out)
    write_predictions(args.output / "predictions.csv", test, probabilities, visible, allow_review=False)
    write_predictions(args.output / "predictions-with-review.csv", test, probabilities, visible, allow_review=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("video", "pose", "majority"))
    parser.add_argument("split", type=Path)
    parser.add_argument("clips", type=Path)
    parser.add_argument("output", type=Path, help="New local directory for predictions and model weights")
    parser.add_argument("--weights", type=Path, help="TorchVision checkpoint or MediaPipe task file")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    if args.model != "majority" and (args.weights is None or not args.weights.is_file()):
        parser.error("Provide the local model asset via --weights")
    try:
        run(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
