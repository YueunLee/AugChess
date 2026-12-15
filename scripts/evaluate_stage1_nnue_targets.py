#!/usr/bin/env python3
"""Evaluate a Stage 1 NNUE checkpoint and serialized net against the actual packed targets."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import torch


STAGE1_PIECE_NAMES = (
    "Pawn", "Knight", "Bishop", "Rook", "Queen",
    "Alfil", "Archbishop", "Chancellor", "Amazon", "Commoner",
    "Fanatic", "Alibaba", "Camel", "Grasshopper", "Lobster",
    "Berolina Pawn", "Monsignor", "Cannon", "Unicorn", "Herald",
    "Cardinal", "Prime Minister", "Hook", "King",
)


def resolve(root: Path, path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def find_checkpoint(run_dir: Path) -> Path:
    # New training runs record the validation-best epoch checkpoint without
    # copying a multi-gigabyte file. Resolve that relative path first so the
    # checkpoint and serialized NNUE are guaranteed to refer to the same epoch.
    selection_file = run_dir / "best_checkpoint_path.txt"
    if selection_file.is_file():
        relative = Path(selection_file.read_text(encoding="utf-8").strip())
        if not str(relative) or relative.is_absolute():
            raise RuntimeError(f"Invalid checkpoint path in {selection_file}")
        root = run_dir.resolve()
        selected = (root / relative).resolve()
        try:
            selected.relative_to(root)
        except ValueError as exc:
            raise RuntimeError(f"Selected checkpoint escapes run directory: {selected}") from exc
        if not selected.is_file() or selected.stat().st_size == 0:
            raise RuntimeError(f"Selected checkpoint is missing or empty: {selected}")
        return selected

    # For legacy runs, select the epoch checkpoint matching the lowest
    # TensorBoard val_loss. This avoids hard-coding step numbers that can vary.
    selector = Path(__file__).with_name("select_stage1_best_checkpoint.py")
    if selector.is_file():
        import subprocess
        result = subprocess.run(
            [sys.executable, str(selector), str(run_dir)],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            selected = Path(result.stdout.strip()).resolve()
            if selected.is_file() and selected.stat().st_size:
                return selected
        selector_error = result.stderr.strip()
    else:
        selector_error = "select_stage1_best_checkpoint.py is missing"

    # Last-resort fallback for runs without TensorBoard validation history.
    candidates = sorted(run_dir.rglob("last.ckpt"))
    if len(candidates) == 1 and candidates[0].is_file() and candidates[0].stat().st_size:
        return candidates[0]
    raise RuntimeError(
        f"Could not select a checkpoint under {run_dir}. "
        f"Validation-best selector: {selector_error}. "
        f"Legacy last.ckpt candidates: {len(candidates)}. "
        "Pass an existing --checkpoint path explicitly."
    )


def load_models(
    trainer_dir: Path,
    checkpoint: Path | None,
    network: Path | None,
    feature_name: str,
    device,
):
    sys.path.insert(0, str(trainer_dir))
    try:
        import features
        import model as M
        from serialize import NNUEReader
    except Exception as exc:
        raise RuntimeError(f"Could not import the pinned NNUE trainer from {trainer_dir}: {exc}") from exc

    # Training batches use factorized HalfKAv2^. The serialized .nnue
    # stores coalesced real features and must be read/evaluated as HalfKAv2.
    training_feature_set = features.get_feature_set_from_name(feature_name)
    serialized_feature_set = features.get_feature_set_from_name("HalfKAv2")

    checkpoint_model = None
    if checkpoint is not None:
        checkpoint_model = M.NNUE.load_from_checkpoint(
            str(checkpoint), feature_set=training_feature_set
        )
        checkpoint_model.eval()
        checkpoint_model.to(device)

    serialized_model = None
    if network is not None:
        with network.open("rb") as handle:
            serialized_model = NNUEReader(handle, serialized_feature_set).model
        serialized_model.eval()
        serialized_model.to(device)

    return training_feature_set, serialized_feature_set, checkpoint_model, serialized_model


def evaluate_dataset(
    nnue_dataset,
    feature_set,
    filename: Path,
    model,
    device: str,
    batch_size: int,
    workers: int,
    filtered: bool,
    random_fen_skipping: int,
    limit: int,
    pawn_value_eg: float,
    data_label: str,
    model_label: str,
    num_squares: int,
    num_king_squares: int,
    max_pieces: int,
):
    feature_set_name = feature_set.name
    plane_denominator = num_squares * num_king_squares
    if plane_denominator <= 0 or feature_set.num_real_features % plane_denominator:
        raise RuntimeError(
            f"Cannot infer HalfKAv2 plane layout from {feature_set.num_real_features} real features"
        )
    num_planes = feature_set.num_real_features // plane_denominator
    num_piece_types = (num_planes + 1) // 2
    if num_planes != 2 * len(STAGE1_PIECE_NAMES) - 1 or num_piece_types != len(STAGE1_PIECE_NAMES):
        raise RuntimeError(
            f"Unexpected Stage 1 HalfKAv2 layout: num_planes={num_planes}, "
            f"num_piece_types={num_piece_types}, names={len(STAGE1_PIECE_NAMES)}"
        )
    if num_planes % 2 != 1:
        raise RuntimeError(f"Expected an odd HalfKAv2 plane count, got {num_planes}")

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
    prediction_cp_parts = []
    target_prob_parts = []
    prediction_prob_parts = []
    bucket_parts = []
    count = 0
    objective_loss_sum = 0.0
    baseline_loss_sum = 0.0
    type_presence_count = torch.zeros(num_piece_types, dtype=torch.int64, device=device)
    type_instance_count = torch.zeros(num_piece_types, dtype=torch.int64, device=device)
    type_objective_sum = torch.zeros(num_piece_types, dtype=torch.float64, device=device)
    type_absolute_sum = torch.zeros(num_piece_types, dtype=torch.float64, device=device)
    type_result_sum = torch.zeros(num_piece_types, dtype=torch.float64, device=device)
    outcome_count = torch.zeros(3, dtype=torch.int64, device=device)  # loss, draw, win
    outcome_loss_sum = 0.0
    outcome_log_loss_sum = 0.0
    outcome_parts = []

    # Use the exact requested number of records. The final diagnostic batch
    # may be smaller; both model formats consume the same deterministic stream.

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
            output = model(
                us, them, white_indices, white_values,
                black_indices, black_values, psqt, stack,
            )
            prediction_prob = torch.sigmoid(output * (600.0 / 361.0))

            target_prob_flat = target_prob.flatten()
            prediction_prob_flat = prediction_prob.flatten()
            outcome_flat = outcome.flatten().float()
            valid_outcome = (outcome_flat == 0.0) | (outcome_flat == 0.5) | (outcome_flat == 1.0)
            if not bool(valid_outcome.all().item()):
                bad_values = torch.unique(outcome_flat[~valid_outcome]).detach().cpu().tolist()
                raise RuntimeError(f"Unexpected game-result labels in packed data: {bad_values}")

            objective_error = (target_prob_flat - prediction_prob_flat).square()
            objective_loss_sum += float(objective_error.sum().item())
            baseline_loss_sum += float((target_prob_flat - 0.5).square().sum().item())
            outcome_error = (prediction_prob_flat - outcome_flat).square()
            outcome_loss_sum += float(outcome_error.sum().item())
            clipped_prediction = prediction_prob_flat.clamp(1e-6, 1.0 - 1e-6)
            outcome_log_loss_sum += float((-(outcome_flat * clipped_prediction.log() + (1.0 - outcome_flat) * torch.log1p(-clipped_prediction))).sum().item())
            outcome_count += torch.stack([
                (outcome_flat == 0.0).sum(),
                (outcome_flat == 0.5).sum(),
                (outcome_flat == 1.0).sum(),
            ]).to(torch.int64)

            # Invert the exact sigmoid scaling used by train.py. These values
            # are converted from Fairy-Stockfish Value units to UCI centipawns.
            prediction_value = 410.0 * torch.logit(
                prediction_prob.clamp(1e-6, 1.0 - 1e-6)
            )
            target_cp_batch = score.flatten() * (100.0 / pawn_value_eg)
            prediction_cp_batch = prediction_value.flatten() * (100.0 / pawn_value_eg)
            absolute_error_batch = (prediction_cp_batch - target_cp_batch).abs()

            # Decode piece types from the real HalfKAv2 feature block. In
            # HalfKAv2^, virtual factor features live after num_real_features,
            # so they are excluded. Each remaining active feature represents
            # one board piece. The type plane is (feature_index % plane_block)
            # // num_squares, followed by the two-color type pairing.
            real_mask = (white_indices >= 0) & (white_indices < feature_set.num_real_features)
            safe_indices = white_indices.clamp(min=0, max=feature_set.num_real_features - 1)
            plane_block = num_planes * num_squares
            local_indices = torch.remainder(safe_indices, plane_block)
            piece_planes = torch.div(local_indices, num_squares, rounding_mode="floor")
            piece_type_indices = torch.div(piece_planes, 2, rounding_mode="floor")
            valid_piece = real_mask & (piece_type_indices < num_piece_types)

            type_counts = torch.zeros(
                (white_indices.shape[0], num_piece_types),
                dtype=torch.int32,
                device=white_indices.device,
            )
            type_counts.scatter_add_(
                1,
                piece_type_indices.clamp(min=0, max=num_piece_types - 1).to(torch.int64),
                valid_piece.to(torch.int32),
            )

            # Stage 1 has no pockets. The count decoded from real piece features
            # must therefore reproduce the DataLoader's PSQT bucket exactly.
            decoded_piece_count = type_counts.sum(dim=1).long()
            # HalfKAv2 real features omit BOTH kings. The DataLoader's
            # pieceCount() includes them, so restore the two implicit kings
            # before applying its exact clamp((pieceCount - 1) * 8 / max) rule.
            expected_bucket = torch.clamp(
                ((decoded_piece_count + 1) * 8) // max_pieces, min=0, max=7
            )
            actual_bucket = psqt.flatten().long()
            if not torch.equal(expected_bucket, actual_bucket):
                mismatches = int((expected_bucket != actual_bucket).sum().item())
                raise RuntimeError(
                    f"Decoded piece counts disagree with DataLoader PSQT buckets "
                    f"for {mismatches}/{len(actual_bucket)} positions; check feature layout"
                )

            present = type_counts > 0
            type_presence_count += present.sum(dim=0)
            type_instance_count += type_counts.sum(dim=0).long()
            type_objective_sum += (
                present.to(torch.float64) * objective_error.unsqueeze(1).to(torch.float64)
            ).sum(dim=0)
            type_absolute_sum += (
                present.to(torch.float64) * absolute_error_batch.unsqueeze(1).to(torch.float64)
            ).sum(dim=0)
            type_result_sum += (
                present.to(torch.float64) * outcome_error.unsqueeze(1).to(torch.float64)
            ).sum(dim=0)
            target_cp_parts.append(target_cp_batch.detach().cpu())
            prediction_cp_parts.append(prediction_cp_batch.detach().cpu())
            target_prob_parts.append(target_prob_flat.detach().cpu())
            prediction_prob_parts.append(prediction_prob_flat.detach().cpu())
            outcome_parts.append(outcome_flat.detach().cpu())
            bucket_parts.append(actual_bucket.detach().cpu())

            count += int(score.shape[0])
            if count >= limit:
                break

    if count == 0:
        raise RuntimeError(f"No positions were read from {filename}")

    target_cp = torch.cat(target_cp_parts)
    prediction_cp = torch.cat(prediction_cp_parts)
    target_prob_all = torch.cat(target_prob_parts)
    prediction_prob_all = torch.cat(prediction_prob_parts)
    outcome_all = torch.cat(outcome_parts)
    bucket_all = torch.cat(bucket_parts)
    error = prediction_cp - target_cp
    absolute = error.abs()
    objective_mse = objective_loss_sum / count
    baseline_mse = baseline_loss_sum / count
    result_mse = outcome_loss_sum / count
    outcome_mean = float(outcome_all.mean().item())
    result_constant_mean_mse = float((outcome_all - outcome_mean).square().mean().item())
    result_draw_only_mse = float((outcome_all - 0.5).square().mean().item())
    outcome_mae = float((prediction_prob_all - outcome_all).abs().mean().item())
    outcome_soft_log_loss = outcome_log_loss_sum / count
    target_centered = target_cp - target_cp.mean()
    pred_centered = prediction_cp - prediction_cp.mean()
    denom = target_centered.square().sum().sqrt() * pred_centered.square().sum().sqrt()
    correlation = (
        float((target_centered * pred_centered).sum().item() / denom.item())
        if denom.item() > 0 else float("nan")
    )

    metrics = {
        "data": data_label,
        "model": model_label,
        "feature_set": feature_set_name,
        "positions": count,
        "objective_mse": objective_mse,
        "zero_prediction_baseline_mse": baseline_mse,
        "objective_reduction_pct": (
            100.0 * (1.0 - objective_mse / baseline_mse) if baseline_mse > 0 else float("nan")
        ),
        "score_bias_cp": float(error.mean().item()),
        "score_mae_cp": float(absolute.mean().item()),
        "score_rmse_cp": float(error.square().mean().sqrt().item()),
        "score_median_abs_error_cp": float(absolute.median().item()),
        "score_p95_abs_error_cp": float(torch.quantile(absolute, 0.95).item()),
        "target_mean_cp": float(target_cp.mean().item()),
        "target_std_cp": float(target_cp.std(unbiased=False).item()),
        "prediction_mean_cp": float(prediction_cp.mean().item()),
        "prediction_std_cp": float(prediction_cp.std(unbiased=False).item()),
        "score_correlation": correlation,
        "result_mse": result_mse,
        "result_constant_mean_mse": result_constant_mean_mse,
        "result_draw_only_mse": result_draw_only_mse,
        "outcome_mae": outcome_mae,
        "outcome_soft_log_loss": outcome_soft_log_loss,
    }
    target_quantiles = torch.quantile(
        target_cp, torch.tensor([0.05, 0.25, 0.50, 0.75, 0.95])
    ).tolist()
    print(
        f"[{data_label}] {model_label} ({feature_set_name}): positions={count}, "
        f"objective_mse={objective_mse:.6f}, zero_baseline={baseline_mse:.6f}, "
        f"reduction={metrics['objective_reduction_pct']:.1f}%, "
        f"score_MAE={metrics['score_mae_cp']:.1f}cp, "
        f"score_RMSE={metrics['score_rmse_cp']:.1f}cp, "
        f"p95_abs_error={metrics['score_p95_abs_error_cp']:.1f}cp, "
        f"bias={metrics['score_bias_cp']:.1f}cp, corr={correlation:.4f}"
    )
    print(
        f"    target_cp mean={metrics['target_mean_cp']:.1f}, "
        f"std={metrics['target_std_cp']:.1f}, "
        f"q05/q25/q50/q75/q95="
        + "/".join(f"{x:.0f}" for x in target_quantiles)
        + f"; prediction mean={metrics['prediction_mean_cp']:.1f}, "
        f"std={metrics['prediction_std_cp']:.1f}"
    )
    loss_n, draw_n, win_n = [int(x) for x in outcome_count.detach().cpu().tolist()]
    print(
        f"    game_result labels: loss={loss_n} ({100*loss_n/count:.1f}%), "
        f"draw={draw_n} ({100*draw_n/count:.1f}%), "
        f"win={win_n} ({100*win_n/count:.1f}%); expected_score_mean={outcome_mean:.4f}"
    )
    print(
        f"    result_MSE={result_mse:.6f}, "
        f"constant_mean_baseline={result_constant_mean_mse:.6f}, "
        f"draw_only_baseline={result_draw_only_mse:.6f}, "
        f"outcome_MAE={outcome_mae:.4f}, soft_log_loss={outcome_soft_log_loss:.6f}"
    )
    for bin_id in range(10):
        lower = bin_id / 10.0
        upper = (bin_id + 1) / 10.0
        calibration_mask = (prediction_prob_all >= lower) & (
            (prediction_prob_all < upper) if bin_id < 9 else (prediction_prob_all <= 1.0)
        )
        calibration_n = int(calibration_mask.sum().item())
        if calibration_n:
            print(
                f"    outcome_calibration[{lower:.1f},{upper:.1f}{')' if bin_id < 9 else ']'}: "
                f"n={calibration_n}, predicted_mean={prediction_prob_all[calibration_mask].mean().item():.4f}, "
                f"observed_mean={outcome_all[calibration_mask].mean().item():.4f}"
            )

    # Per-type presence metrics are conditional diagnostics, not causal
    # piece-value estimates: different types co-occur in the same positions.
    for type_id, piece_name in enumerate(STAGE1_PIECE_NAMES):
        # Both Kings are represented through the king-square feature bucket,
        # not as sparse HalfKAv2 piece planes.
        if piece_name == "King":
            print("    piece_type=King: represented by the king-square bucket; no sparse type plane")
            continue
        present_count = int(type_presence_count[type_id].item())
        if not present_count:
            print(f"    piece_type={piece_name}: absent from all {count} positions")
            continue
        total_instances = int(type_instance_count[type_id].item())
        type_loss = float((type_objective_sum[type_id] / present_count).item())
        type_mae = float((type_absolute_sum[type_id] / present_count).item())
        print(
            f"    piece_type={piece_name}: present_positions={present_count} "
            f"({100.0 * present_count / count:.1f}%), "
            f"mean_count_when_present={total_instances / present_count:.2f}, "
            f"score_objective_mse={type_loss:.6f}, score_MAE={type_mae:.1f}cp, "
            f"result_MSE={(type_result_sum[type_id] / present_count).item():.6f}"
        )

    # The pinned C++ DataLoader uses clamp((pieceCount - 1) * 8 / max_pieces, 0, 7).
    # With Stage 1's max_pieces=48, buckets cover 1-6, 7-12, ..., 43-48 pieces.
    bucket_piece_ranges = ("1-6", "7-12", "13-18", "19-24", "25-30", "31-36", "37-42", "43-48")
    for bucket in range(8):
        mask = bucket_all == bucket
        bucket_count = int(mask.sum().item())
        if not bucket_count:
            continue
        bucket_loss = float(
            (target_prob_all[mask] - prediction_prob_all[mask]).square().mean().item()
        )
        bucket_mae = float(absolute[mask].mean().item())
        print(
            f"    piece_bucket={bucket} ({bucket_piece_ranges[bucket]} pieces): "
            f"n={bucket_count}, objective_mse={bucket_loss:.6f}, "
            f"score_MAE={bucket_mae:.1f}cp"
        )

    # Group by target search-score range to expose failures at high-advantage
    # positions that can be obscured by a single global average.
    score_bins = [
        ("<-1000", None, -1000.0),
        ("[-1000,-500)", -1000.0, -500.0),
        ("[-500,-200)", -500.0, -200.0),
        ("[-200,200]", -200.0, 200.0),
        ("(200,500]", 200.0, 500.0),
        ("(500,1000]", 500.0, 1000.0),
        (">1000", 1000.0, None),
    ]
    for bin_label, lower, upper in score_bins:
        mask = torch.ones_like(target_cp, dtype=torch.bool)
        if lower is not None:
            mask &= target_cp >= lower
        if upper is not None:
            mask &= target_cp < upper
        bin_count = int(mask.sum().item())
        if not bin_count:
            continue
        bin_loss = float(
            (target_prob_all[mask] - prediction_prob_all[mask]).square().mean().item()
        )
        bin_mae = float(absolute[mask].mean().item())
        print(
            f"    target_score_bin={bin_label}: n={bin_count}, "
            f"objective_mse={bin_loss:.6f}, score_MAE={bin_mae:.1f}cp"
        )
    return metrics

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--run-dir",
        default=None,
        help="Training run directory; required when --model includes checkpoint unless --checkpoint is explicit",
    )
    parser.add_argument("--checkpoint", type=Path, default=None)
    parser.add_argument("--network", type=Path, default=Path("training_data/stage1/augmentchess-stage1.nnue"))
    parser.add_argument("--train-bin", type=Path, default=Path("training_data/stage1/train.bin"))
    parser.add_argument("--validation-bin", type=Path, default=Path("training_data/stage1/validation.bin"))
    parser.add_argument("--trainer-dir", type=Path, default=Path("build/variant-nnue-pytorch-stage1"))
    parser.add_argument("--feature-set", default="HalfKAv2^")
    parser.add_argument(
        "--model",
        choices=("both", "checkpoint", "serialized"),
        default="both",
        help="Which model representation to evaluate (default: both)",
    )
    parser.add_argument("--batch-size", type=int, default=2048)
    parser.add_argument("--train-limit", type=int, default=100000)
    parser.add_argument("--validation-limit", type=int, default=100000)
    parser.add_argument(
        "--only-validation",
        action="store_true",
        help="Evaluate only the held-out validation split; do not read train.bin.",
    )
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--random-fen-skipping", type=int, default=0)
    parser.add_argument("--no-filtered", action="store_true")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--pawn-value-eg", type=float, default=208.0)
    args = parser.parse_args()

    if min(args.batch_size, args.train_limit, args.validation_limit, args.workers, args.pawn_value_eg) <= 0:
        parser.error("batch size, position limits, workers, and pawn value must be positive")
    if args.random_fen_skipping < 0:
        parser.error("--random-fen-skipping must be nonnegative")

    root = args.root.resolve()
    trainer_dir = resolve(root, args.trainer_dir)
    need_checkpoint = args.model in ("both", "checkpoint")
    need_network = args.model in ("both", "serialized")
    if args.run_dir is not None and not str(args.run_dir).strip():
        parser.error("--run-dir cannot be empty")
    run_dir = resolve(root, Path(args.run_dir)) if args.run_dir is not None else None

    if need_checkpoint and args.checkpoint is None and run_dir is None:
        parser.error("--run-dir is required when no explicit --checkpoint is given")
    if need_checkpoint and args.checkpoint is None and not run_dir.is_dir():
        raise FileNotFoundError(f"run directory does not exist: {run_dir}")
    checkpoint = (
        resolve(root, args.checkpoint)
        if need_checkpoint and args.checkpoint is not None
        else find_checkpoint(run_dir)
        if need_checkpoint
        else None
    )
    network = resolve(root, args.network) if need_network else None
    train_bin = resolve(root, args.train_bin)
    validation_bin = resolve(root, args.validation_bin)

    required_paths = [(trainer_dir, "trainer directory"), (validation_bin, "validation.bin")]
    if not args.only_validation:
        required_paths.append((train_bin, "train.bin"))
    if checkpoint is not None:
        required_paths.append((checkpoint, "checkpoint"))
    if network is not None:
        required_paths.append((network, "serialized NNUE"))
    for path, name in required_paths:
        if not path.is_file() and name != "trainer directory":
            raise FileNotFoundError(f"{name} does not exist: {path}")
        if name == "trainer directory" and not path.is_dir():
            raise FileNotFoundError(f"{name} does not exist: {path}")

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but torch.cuda.is_available() is false")

    # nnue_dataset.py locates its compiled shared library relative to CWD.
    # Run from the trainer directory even when this script is launched at repo root.
    os.chdir(trainer_dir)
    sys.path.insert(0, str(trainer_dir))
    try:
        import nnue_dataset
        import variant
    except Exception as exc:
        raise RuntimeError(f"Could not import the pinned trainer modules from {trainer_dir}: {exc}") from exc

    if variant.PIECE_TYPES != len(STAGE1_PIECE_NAMES):
        raise RuntimeError(
            f"Trainer variant has {variant.PIECE_TYPES} piece types; "
            f"expected {len(STAGE1_PIECE_NAMES)} for Stage 1"
        )
    if variant.PIECES != 48:
        raise RuntimeError(
            f"Stage 1 trainer must support 48 pieces, got {variant.PIECES}"
        )
    if variant.POCKETS:
        raise RuntimeError("Per-type board-piece decoding currently assumes the Stage 1 no-pocket variant")

    training_feature_set, serialized_feature_set, checkpoint_model, serialized_model = load_models(
        trainer_dir, checkpoint, network, args.feature_set, device
    )
    filtered = not args.no_filtered

    print(f"[evaluate] device={device}")
    print(f"[evaluate] checkpoint feature_set={training_feature_set.name}")
    print(f"[evaluate] serialized feature_set={serialized_feature_set.name}")
    print(f"[evaluate] checkpoint={checkpoint}")
    print(f"[evaluate] network={network}")

    model_specs = []
    if checkpoint_model is not None:
        model_specs.append(("checkpoint", training_feature_set, checkpoint_model))
    if serialized_model is not None:
        model_specs.append(("serialized_nnue", serialized_feature_set, serialized_model))
    if not model_specs:
        raise RuntimeError(f"No model was loaded for --model={args.model}")
    datasets = [("validation", validation_bin, args.validation_limit)]
    if not args.only_validation:
        datasets.insert(0, ("train", train_bin, args.train_limit))
    for label, filename, limit in datasets:
        for model_label, feature_set, model in model_specs:
            evaluate_dataset(
                nnue_dataset,
                feature_set,
                filename,
                model,
                device,
                args.batch_size,
                args.workers,
                filtered,
                args.random_fen_skipping,
                limit,
                args.pawn_value_eg,
                label,
                model_label,
                variant.SQUARES,
                variant.KING_SQUARES,
                variant.PIECES,
            )

    print("\n=== Interpretation ===")
    print("score objective_mse is the lambda=1 search-score component, reported as a diagnostic regardless of training lambda.")
    print("result_MSE is the scalar expected-score squared error; labels are 0=loss, 0.5=draw, 1=win from side-to-move perspective.")
    print("constant_mean_baseline predicts the observed mean result; draw_only_baseline predicts 0.5 for every position.")
    print("score_MAE/RMSE are inverse-sigmoid score-equivalent errors, converted to UCI centipawns.")
    print("checkpoint vs serialized_nnue isolates the effect of NNUE serialization/quantization.")
    print("Per-type metrics condition on the presence of each type; they are overlapping strata, not causal piece-value estimates.")
    print("Piece buckets use the pinned DataLoader formula and count board pieces, including kings.")
    print("These are direct train.bin/validation.bin target-fit diagnostics, not Elo measurements.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
