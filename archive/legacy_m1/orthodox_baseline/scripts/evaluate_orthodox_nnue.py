#!/usr/bin/env python3
"""Evaluate orthodox Fairy-Stockfish NNUE checkpoints on packed search-score targets."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import torch


def evaluate_model(
    dataset_module,
    feature_set,
    model,
    filename: Path,
    *,
    device: str,
    batch_size: int,
    limit: int,
    workers: int,
    pawn_value_eg: float,
) -> dict[str, float | int]:
    dataset = dataset_module.SparseBatchDataset(
        feature_set.name,
        str(filename),
        batch_size=batch_size,
        cyclic=True,
        num_workers=workers,
        filtered=True,
        random_fen_skipping=0,
        device=device,
    )

    count = 0
    objective_sum = 0.0
    zero_baseline_sum = 0.0
    abs_error_sum = 0.0
    squared_error_sum = 0.0
    error_sum = 0.0
    target_sum = 0.0
    prediction_sum = 0.0
    target_square_sum = 0.0
    prediction_square_sum = 0.0
    cross_sum = 0.0

    model.eval()
    with torch.inference_mode():
        for batch in dataset:
            remaining = limit - count
            if remaining <= 0:
                break
            if batch[0].shape[0] > remaining:
                batch = tuple(t[:remaining] for t in batch)

            if len(batch) != 10:
                raise RuntimeError(
                    f"Unexpected packed-data batch tuple length {len(batch)} in {filename}"
                )

            us, them, white_indices, white_values, black_indices, black_values, _outcome, score, psqt, stack = batch
            if score.numel() == 0:
                continue

            output = model(
                us, them, white_indices, white_values,
                black_indices, black_values, psqt, stack,
            )
            target_score = score.flatten().float()
            predicted_output = output.flatten().float()

            # Exact transforms used by the pinned trainer.
            target_probability = torch.sigmoid(target_score / 410.0)
            predicted_probability = torch.sigmoid(predicted_output * (600.0 / 361.0))
            objective_error = target_probability - predicted_probability
            zero_error = target_probability - 0.5

            target_cp = target_score * (100.0 / pawn_value_eg)
            predicted_value = 410.0 * torch.logit(
                predicted_probability.clamp(1e-6, 1.0 - 1e-6)
            )
            predicted_cp = predicted_value * (100.0 / pawn_value_eg)
            error_cp = predicted_cp - target_cp

            objective_sum += float(objective_error.square().sum().item())
            zero_baseline_sum += float(zero_error.square().sum().item())
            abs_error_sum += float(error_cp.abs().sum().item())
            squared_error_sum += float(error_cp.square().sum().item())
            error_sum += float(error_cp.sum().item())
            target_sum += float(target_cp.sum().item())
            prediction_sum += float(predicted_cp.sum().item())
            target_square_sum += float(target_cp.square().sum().item())
            prediction_square_sum += float(predicted_cp.square().sum().item())
            cross_sum += float((target_cp * predicted_cp).sum().item())
            count += int(target_score.numel())

            if count >= limit:
                break

    if count == 0:
        raise RuntimeError(f"No positions were read from {filename}")

    mean_target = target_sum / count
    mean_prediction = prediction_sum / count
    covariance = cross_sum / count - mean_target * mean_prediction
    target_variance = max(0.0, target_square_sum / count - mean_target**2)
    prediction_variance = max(0.0, prediction_square_sum / count - mean_prediction**2)
    correlation_denominator = (target_variance * prediction_variance) ** 0.5
    correlation = (
        covariance / correlation_denominator
        if correlation_denominator > 0 else float("nan")
    )

    objective_mse = objective_sum / count
    zero_baseline_mse = zero_baseline_sum / count
    return {
        "positions": count,
        "objective_mse": objective_mse,
        "zero_output_baseline_mse": zero_baseline_mse,
        "objective_reduction_pct": (
            100.0 * (1.0 - objective_mse / zero_baseline_mse)
            if zero_baseline_mse > 0 else float("nan")
        ),
        "score_mae_cp": abs_error_sum / count,
        "score_rmse_cp": (squared_error_sum / count) ** 0.5,
        "score_bias_cp": error_sum / count,
        "score_correlation": correlation,
        "target_mean_cp": mean_target,
        "prediction_mean_cp": mean_prediction,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trainer-dir", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--train-bin", type=Path, required=True)
    parser.add_argument("--validation-bin", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=1_000_000)
    parser.add_argument("--batch-size", type=int, default=8192)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--pawn-value-eg", type=float, default=208.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if min(args.limit, args.batch_size, args.workers, args.pawn_value_eg) <= 0:
        parser.error("limit, batch size, workers, and pawn value must be positive")

    for path in (args.trainer_dir, args.checkpoint, args.network, args.train_bin, args.validation_bin):
        if not path.exists():
            raise FileNotFoundError(path)

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but torch.cuda.is_available() is false")

    trainer_dir = args.trainer_dir.resolve()
    os.chdir(trainer_dir)
    sys.path.insert(0, str(trainer_dir))
    import features
    import model as M
    import nnue_dataset
    from serialize import NNUEReader
    import variant

    if (
        variant.FILES != 8
        or variant.RANKS != 8
        or variant.PIECE_TYPES != 6
        or variant.PIECES != 12
        or variant.KING_SQUARES != 64
        or variant.USE_POCKETS
    ):
        raise RuntimeError(
            "Trainer schema is not orthodox chess: expected 8x8, 6 types, "
            "12 colored types, 64 king squares, and no pockets."
        )

    training_features = features.get_feature_set_from_name("HalfKAv2^")
    serialized_features = features.get_feature_set_from_name("HalfKAv2")
    checkpoint_model = M.NNUE.load_from_checkpoint(
        str(args.checkpoint.resolve()), feature_set=training_features
    )
    checkpoint_model.eval().to(device)

    with args.network.open("rb") as handle:
        serialized_model = NNUEReader(handle, serialized_features).model
    serialized_model.eval().to(device)

    print(f"[evaluate] variant=chess; piece_types={variant.PIECE_TYPES}; device={device}")
    print(f"[evaluate] checkpoint={args.checkpoint.resolve()}")
    print(f"[evaluate] serialized_network={args.network.resolve()}")

    results: dict[str, dict] = {"variant": "chess", "feature_set": "HalfKAv2^"}
    for split, filename in (
        ("train", args.train_bin.resolve()),
        ("validation", args.validation_bin.resolve()),
    ):
        results[split] = {}
        for label, model, feature_set in (
            ("checkpoint", checkpoint_model, training_features),
            ("serialized_nnue", serialized_model, serialized_features),
        ):
            metrics = evaluate_model(
                nnue_dataset,
                feature_set,
                model,
                filename,
                device=device,
                batch_size=args.batch_size,
                limit=args.limit,
                workers=args.workers,
                pawn_value_eg=args.pawn_value_eg,
            )
            results[split][label] = metrics
            print(
                f"[{split}] {label}: positions={metrics['positions']}, "
                f"objective_MSE={metrics['objective_mse']:.6f}, "
                f"zero_baseline={metrics['zero_output_baseline_mse']:.6f}, "
                f"reduction={metrics['objective_reduction_pct']:.1f}%, "
                f"score_MAE={metrics['score_mae_cp']:.1f}cp, "
                f"score_RMSE={metrics['score_rmse_cp']:.1f}cp, "
                f"bias={metrics['score_bias_cp']:.1f}cp, "
                f"corr={metrics['score_correlation']:.4f}"
            )

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(results, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"[evaluate] wrote {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
