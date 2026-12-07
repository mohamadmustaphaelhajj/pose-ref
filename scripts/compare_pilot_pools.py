"""Compare two nested Paris training pools at a fixed optimizer update budget."""

import argparse
import json
from pathlib import Path
import subprocess

import torch

from score_pilot import read_predictions, score
from train_pilot import (
    LABELS,
    MIN_POSE_COVERAGE,
    PoseCNN,
    VideoBaseline,
    extract,
    fit,
    predict,
    read_split,
    write_predictions,
)


def load_pools(original, expanded):
    first = read_split(original)
    second = read_split(expanded)
    by_id = {row["clip_id"]: row for row in second}
    test = [row for row in first if row["split"] == "test"]
    if not test or test != [row for row in second if row["split"] == "test"]:
        raise ValueError("Expected identical nonempty test rows in both manifests")
    if any(by_id.get(row["clip_id"]) != row for row in first):
        raise ValueError("Each original row must be preserved in the expanded split")
    train = [row for row in second if row["split"] == "train"]
    for key in ("meet", "athlete_id"):
        if {row[key] for row in train} & {row[key] for row in test}:
            raise ValueError(f"Train and test overlap on {key}")
    return train, test, {row["clip_id"] for row in first if row["split"] == "train"}


def compare(args):
    train, test, original_ids = load_pools(args.original, args.expanded)
    args.output.mkdir(parents=True)
    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    model_type = {"pose": PoseCNN, "video": VideoBaseline}[args.model]
    encoder = model_type(args.weights)
    features, coverage = extract(encoder, train, args.clips, "train")
    held_out, visible = extract(encoder, test, args.clips, "test")
    eligible = torch.as_tensor(coverage >= MIN_POSE_COVERAGE)
    original = torch.tensor([row["clip_id"] in original_ids for row in train])
    labels = torch.tensor([LABELS.index(row["official_verdict"]) for row in train])
    pools = {"original": eligible & original, "expanded": eligible}
    report = []
    for seed in args.seeds:
        for pool, included in pools.items():
            if len(torch.unique(labels[included])) != len(LABELS):
                raise ValueError(f"Expected both verdicts in the {pool} pool")
            print(f"Seed {seed}, {pool}: {int(included.sum())} usable clips", flush=True)
            torch.manual_seed(seed)
            model = model_type(args.weights)
            fit(model, features[included], labels[included], seed=seed, updates=args.updates)
            probabilities = predict(model, held_out)
            result = {"seed": seed, "pool": pool, "clips": int(included.sum()), "updates": args.updates}
            for key, allow_review in (("binary", False), ("review", True)):
                path = args.output / f"{pool}-{seed}-{key}.csv"
                write_predictions(path, test, probabilities, visible, allow_review=allow_review)
                result[key] = score(args.original, read_predictions(path))
            report.append(result)
    (args.output / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("expanded", type=Path)
    parser.add_argument("clips", type=Path, help="Prepared clips for the expanded manifest")
    parser.add_argument("output", type=Path, help="New local directory for results")
    parser.add_argument("--model", choices=("pose", "video"), default="pose")
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--updates", type=int, default=240)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    args = parser.parse_args()
    if min(args.threads, args.updates) < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error("Expected positive threads and updates and distinct seeds")
    try:
        compare(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
