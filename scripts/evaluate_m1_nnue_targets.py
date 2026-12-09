#!/usr/bin/env python3
"""Evaluate an M1 NNUE checkpoint and serialized net against the actual packed targets."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from statistics import mean

import torch


def resolve(root: Path, path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def find_checkpoint(run_dir: Path) -> Path:
    candidates = sorted(run_dir.rglob("last.ckpt"))
    if len(candidates) != 1:
        raise RuntimeError(
            f"Expected exactly one last.ckpt under {run_dir}, found {len(candidates)}. "
            "Pass --checkpoint explicitly."
        )
    return candidates[0]


def load_models(trainer_dir: Path, checkpoint: Path, network: Path, feature_name: str, device):
    sys.path.insert(0, str(trainer_dir))
    try:
        import features
        import model as M
        from serialize import NNUEReader
    except Exception as exc:
        raise RuntimeError(f"Could not import the pinned NNUE trainer from {trainer_dir}: {exc}") from exc

    feature_set = features.get_feature_set_from_name(feature_name)
    checkpoint_model = M.NNUE.load_from_checkpoint(str(checkpoint), feature_set=feature_set)
    checkpoint_model.eval()
    checkpoint_model.to(device)

    with network.open("rb") as handle:
        serialized_model = NNUEReader(handle, feature_set).model
    serialized_model.eval()
    serialized_model.to(device)

    return feature_set, checkpoint_model, serialized_model


def evaluate_dataset(
    nnue_dataset,
    feature_set_name: str,
    filename: Path,
    checkpoint_model,
    serialized_model,
    device: str,
    batch_size: int,
    workers: int,
    filtered: bool,
    random_fen_skipping: int,
    limit: int,
    pawn_value_eg: float,
    label: str,
):
    dataset = nnue_dataset.SparseBatchDataset(
        feature_set_name,
        str(filename),
        batch_size=batch_size,
        cyclic=True,
        num_workers=workers,
        filtered=filtered,
        random_fen_skipping=random_fen_skipping,
        device=device,
    )

    target_cp_parts = []
    checkpoint_cp_parts = []
    serialized_cp_parts = []
    checkpoint_prob_parts = []
    serialized_prob_parts = []
    target_prob_parts = []
    count = 0
    checkpoint_loss_sum = 0.0
    serialized_loss_sum = 0.0
    baseline_loss_sum = 0.0

    with torch.inference_mode():
        for batch in dataset:
            if len(batch) != 10:
                raise RuntimeError(f"Unexpected batch tuple length {len(batch)} in {filename}")

            remaining = limit - count
            if remaining <= 0:
                break
            if batch[0].shape[0] > remaining:
                batch = tuple(t[:remaining] for t in batch)

            us, them, white_indices, white_values, black_indices, black_values, outcome, score, psqt, stack = batch
            if score.numel() == 0:
                continue

            target_prob = torch.sigmoid(score / 410.0)
            checkpoint_output = checkpoint_model(
                us, them, white_indices, white_values,
                black_indices, black_values, psqt, stack,
            )
            serialized_output = serialized_model(
                us, them, white_indices, white_values,
                black_indices, black_values, psqt, stack,
            )

            checkpoint_prob = torch.sigmoid(checkpoint_output * (600.0 / 361.0))
            serialized_prob = torch.sigmoid(serialized_output * (600.0 / 361.0))

            checkpoint_loss_sum += float((target_prob - checkpoint_prob).square().sum().item())
            serialized_loss_sum += float((target_prob - serialized_prob).square().sum().item())
            baseline_loss_sum += float((target_prob - 0.5).square().sum().item())

            # Invert the exact sigmoid scaling used by train.py. These values
            # are converted from Fairy-Stockfish Value units to UCI centipawns.
            checkpoint_value = 410.0 * torch.logit(checkpoint_prob.clamp(1e-6, 1.0 - 1e-6))
            serialized_value = 410.0 * torch.logit(serialized_prob.clamp(1e-6, 1.0 - 1e-6))
            target_cp_parts.append((score.flatten() * (100.0 / pawn_value_eg)).detach().cpu())
            checkpoint_cp_parts.append((checkpoint_value.flatten() * (100.0 / pawn_value_eg)).detach().cpu())
            serialized_cp_parts.append((serialized_value.flatten() * (100.0 / pawn_value_eg)).detach().cpu())
            target_prob_parts.append(target_prob.flatten().detach().cpu())
            checkpoint_prob_parts.append(checkpoint_prob.flatten().detach().cpu())
            serialized_prob_parts.append(serialized_prob.flatten().detach().cpu())

            count += int(score.shape[0])
            if count >= limit:
                break

    if count == 0:
        raise RuntimeError(f"No positions were read from {filename}")

    target_cp = torch.cat(target_cp_parts)
    checkpoint_cp = torch.cat(checkpoint_cp_parts)
    serialized_cp = torch.cat(serialized_cp_parts)
    target_prob = torch.cat(target_prob_parts)
    checkpoint_prob = torch.cat(checkpoint_prob_parts)
    serialized_prob = torch.cat(serialized_prob_parts)

    def summarize(name: str, prediction: torch.Tensor, loss_sum: float):
        error = prediction - target_cp
        absolute = error.abs()
        mse = loss_sum / count
        baseline_mse = baseline_loss_sum / count
        target_std = float(target_cp.std(unbiased=False).item())
        pred_std = float(prediction.std(unbiased=False).item())
        target_centered = target_cp - target_cp.mean()
        pred_centered = prediction - prediction.mean()
        denom = target_centered.square().sum().sqrt() * pred_centered.square().sum().sqrt()
        correlation = (
            float((target_centered * pred_centered).sum().item() / denom.item())
            if denom.item() > 0 else float("nan")
        )
        result = {
            "model": name,
            "positions": count,
            "objective_mse": mse,
            "zero_prediction_baseline_mse": baseline_mse,
            "objective_reduction_pct": 100.0 * (1.0 - mse / baseline_mse) if baseline_mse > 0 else float("nan"),
            "score_bias_cp": float(error.mean().item()),
            "score_mae_cp": float(absolute.mean().item()),
            "score_rmse_cp": float(error.square().mean().sqrt().item()),
            "score_median_abs_error_cp": float(absolute.median().item()),
            "score_p95_abs_error_cp": float(torch.quantile(absolute, 0.95).item()),
            "target_mean_cp": float(target_cp.mean().item()),
            "target_std_cp": target_std,
            "prediction_mean_cp": float(prediction.mean().item()),
            "prediction_std_cp": pred_std,
            "score_correlation": correlation,
        }
        print(
            f"[{label}] {name}: objective_mse={mse:.6f}, "
            f"zero_baseline={baseline_mse:.6f}, reduction={result['objective_reduction_pct']:.1f}%, "
            f"score_MAE={result['score_mae_cp']:.1f}cp, "
            f"score_bias={result['score_bias_cp']:.1f}cp, "
            f"corr={correlation:.4f}"
        )
        return result

    print(f"\n=== {label}: {filename} ===")
    print(f"positions={count}, batch_size={batch_size}, filtered={filtered}, random_fen_skipping={random_fen_skipping}")
    checkpoint_metrics = summarize("checkpoint", checkpoint_cp, checkpoint_loss_sum)
    serialized_metrics = summarize("serialized_nnue", serialized_cp, serialized_loss_sum)
    return checkpoint_metrics, serialized_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--run-dir", type=Path, required=True, help="Training run directory containing last.ckpt")
    parser.add_argument("--checkpoint", type=Path, default=None)
    parser.add_argument("--network", type=Path, default=Path("training_data/m1/augmentchess-m1.nnue"))
    parser.add_argument("--train-bin", type=Path, default=Path("training_data/m1/train.bin"))
    parser.add_argument("--validation-bin", type=Path, default=Path("training_data/m1/validation.bin"))
    parser.add_argument("--trainer-dir", type=Path, default=Path("build/variant-nnue-pytorch"))
    parser.add_argument("--feature-set", default="HalfKAv2^")
    parser.add_argument("--batch-size", type=int, default=2048)
    parser.add_argument("--train-limit", type=int, default=100000)
    parser.add_argument("--validation-limit", type=int, default=100000)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--random-fen-skipping", type=int, default=3)
    parser.add_argument("--no-filtered", action="store_true")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--pawn-value-eg", type=float, default=208.0)
    args = parser.parse_args()

    if min(args.batch_size, args.train_limit, args.validation_limit, args.workers, args.pawn_value_eg) <= 0:
        parser.error("batch size, position limits, workers, and pawn value must be positive")
    if args.random_fen_skipping < 0:
        parser.error("--random-fen-skipping must be nonnegative")

    root = args.root.resolve()
    run_dir = resolve(root, args.run_dir)
    trainer_dir = resolve(root, args.trainer_dir)
    checkpoint = resolve(root, args.checkpoint) if args.checkpoint else find_checkpoint(run_dir)
    network = resolve(root, args.network)
    train_bin = resolve(root, args.train_bin)
    validation_bin = resolve(root, args.validation_bin)

    for path, name in (
        (trainer_dir, "trainer directory"),
        (checkpoint, "checkpoint"),
        (network, "serialized NNUE"),
        (train_bin, "train.bin"),
        (validation_bin, "validation.bin"),
    ):
        if not path.exists():
            raise FileNotFoundError(f"{name} does not exist: {path}")

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but torch.cuda.is_available() is false")

    # Import the trainer's C++ DataLoader from its pinned virtual environment.
    sys.path.insert(0, str(trainer_dir))
    try:
        import nnue_dataset
    except Exception as exc:
        raise RuntimeError(f"Could not import nnue_dataset from {trainer_dir}: {exc}") from exc

    feature_set, checkpoint_model, serialized_model = load_models(
        trainer_dir, checkpoint, network, args.feature_set, device
    )
    filtered = not args.no_filtered

    print(f"[evaluate] device={device}, feature_set={feature_set.name}")
    print(f"[evaluate] checkpoint={checkpoint}")
    print(f"[evaluate] network={network}")

    all_metrics = []
    for label, filename, limit in (
        ("train", train_bin, args.train_limit),
        ("validation", validation_bin, args.validation_limit),
    ):
        metrics = evaluate_dataset(
            nnue_dataset,
            feature_set.name,
            filename,
            checkpoint_model,
            serialized_model,
            device,
            args.batch_size,
            args.workers,
            filtered,
            args.random_fen_skipping,
            limit,
            args.pawn_value_eg,
            label,
        )
        all_metrics.extend(metrics)

    print("\n=== Interpretation ===")
    print("objective_mse exactly uses the trainer's lambda=1 evaluation loss in sigmoid space.")
    print("zero_prediction_baseline_mse is the same loss for a constant zero-score prediction (q=0.5).")
    print("score_MAE/RMSE are inverse-sigmoid score-equivalent errors, converted to UCI centipawns.")
    print("checkpoint vs serialized_nnue isolates the effect of NNUE serialization/quantization.")
    print("These are direct train.bin/validation.bin target-fit diagnostics, not Elo measurements.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
