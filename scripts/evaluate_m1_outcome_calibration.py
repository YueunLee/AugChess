#!/usr/bin/env python3
"""Fit a train-only monotone value calibrator and evaluate it on held-out M1 data."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import torch


def parse_candidate(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("candidate must have NAME=NETWORK_PATH form")
    name, path = value.split("=", 1)
    if not name.strip() or not path.strip():
        raise argparse.ArgumentTypeError("candidate name and network path must be non-empty")
    return name.strip(), Path(path.strip())


def collect_predictions(
    dataset_module,
    feature_set_name: str,
    model,
    filename: Path,
    *,
    count_limit: int,
    batch_size: int,
    workers: int,
    device: str,
) -> tuple[torch.Tensor, torch.Tensor]:
    dataset = dataset_module.SparseBatchDataset(
        feature_set_name,
        str(filename.resolve()),
        batch_size=batch_size,
        cyclic=True,
        num_workers=workers,
        filtered=True,
        random_fen_skipping=0,
        device=device,
    )
    predictions: list[torch.Tensor] = []
    outcomes: list[torch.Tensor] = []
    count = 0
    model.eval()
    with torch.inference_mode():
        for batch in dataset:
            if len(batch) != 10:
                raise RuntimeError(
                    f"Unexpected DataLoader tuple length {len(batch)} for {filename}"
                )
            remaining = count_limit - count
            if remaining <= 0:
                break
            if batch[0].shape[0] > remaining:
                batch = tuple(item[:remaining] for item in batch)
            us, them, white_indices, white_values, black_indices, black_values, outcome, _score, psqt, stack = batch
            raw_output = model(
                us,
                them,
                white_indices,
                white_values,
                black_indices,
                black_values,
                psqt,
                stack,
            )
            prediction = torch.sigmoid(raw_output.flatten().float() * (600.0 / 361.0))
            target = outcome.flatten().float()
            if prediction.numel() == 0:
                continue
            if not torch.isfinite(prediction).all().item() or not torch.isfinite(target).all().item():
                raise RuntimeError(f"Non-finite model output or outcome in {filename}")
            if not bool(((target == 0.0) | (target == 0.5) | (target == 1.0)).all().item()):
                raise RuntimeError(f"Unexpected outcome labels in {filename}")
            predictions.append(prediction.detach().cpu())
            outcomes.append(target.detach().cpu())
            count += int(target.numel())
            if count >= count_limit:
                break
    if count == 0:
        raise RuntimeError(f"No records decoded from {filename}")
    return torch.cat(predictions), torch.cat(outcomes)


def fit_monotone_logit_calibrator(
    prediction: torch.Tensor,
    outcome: torch.Tensor,
    *,
    max_iter: int = 200,
) -> tuple[float, float]:
    """Fit sigmoid(slope * logit(q) + intercept) by Brier/MSE on train only."""
    q = prediction.double().clamp(1e-6, 1.0 - 1e-6)
    y = outcome.double()
    z = torch.logit(q)
    log_slope = torch.nn.Parameter(torch.tensor(0.0, dtype=torch.float64))
    intercept = torch.nn.Parameter(torch.tensor(0.0, dtype=torch.float64))
    optimizer = torch.optim.LBFGS(
        [log_slope, intercept],
        lr=0.5,
        max_iter=max_iter,
        tolerance_grad=1e-10,
        tolerance_change=1e-12,
        line_search_fn="strong_wolfe",
    )

    def closure():
        optimizer.zero_grad(set_to_none=True)
        slope = torch.exp(log_slope.clamp(-10.0, 10.0))
        calibrated = torch.sigmoid(slope * z + intercept)
        loss = (calibrated - y).square().mean()
        loss.backward()
        return loss

    optimizer.step(closure)
    slope_value = float(torch.exp(log_slope.detach().clamp(-10.0, 10.0)).item())
    intercept_value = float(intercept.detach().item())
    if not math.isfinite(slope_value) or not math.isfinite(intercept_value):
        raise RuntimeError("Calibrator optimization produced non-finite parameters")
    return slope_value, intercept_value


def apply_calibrator(prediction: torch.Tensor, slope: float, intercept: float) -> torch.Tensor:
    q = prediction.double().clamp(1e-6, 1.0 - 1e-6)
    return torch.sigmoid(slope * torch.logit(q) + intercept).float()


def metrics(prediction: torch.Tensor, outcome: torch.Tensor) -> dict:
    q = prediction.double()
    y = outcome.double()
    mean_target = y.mean()
    mse = (q - y).square().mean()
    constant_mse = (y - mean_target).square().mean()
    draw_mse = (y - 0.5).square().mean()
    eps = 1e-6
    safe_q = q.clamp(eps, 1.0 - eps)
    logloss = -(
        y * safe_q.log()
        + (1.0 - y) * torch.log1p(-safe_q)
    ).mean()
    bins = []
    for index in range(10):
        lo = index / 10.0
        hi = (index + 1) / 10.0
        mask = (q >= lo) & ((q < hi) if index < 9 else (q <= hi))
        n = int(mask.sum().item())
        if n:
            bins.append({
                "bin": f"[{lo:.1f},{hi:.1f}{')' if index < 9 else ']'}",
                "n": n,
                "predicted_mean": float(q[mask].mean().item()),
                "observed_mean": float(y[mask].mean().item()),
            })
    return {
        "positions": int(y.numel()),
        "target_mean": float(mean_target.item()),
        "prediction_mean": float(q.mean().item()),
        "prediction_std": float(q.std(unbiased=False).item()),
        "result_mse": float(mse.item()),
        "constant_mean_baseline_mse": float(constant_mse.item()),
        "draw_only_baseline_mse": float(draw_mse.item()),
        "relative_to_constant_mean": float((mse / constant_mse).item()),
        "skill_vs_constant_mean_pct": float((100.0 * (1.0 - mse / constant_mse)).item()),
        "soft_log_loss": float(logloss.item()),
        "calibration_bins": bins,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trainer-dir", type=Path, default=Path("build/variant-nnue-pytorch"))
    parser.add_argument("--train-bin", type=Path, required=True)
    parser.add_argument("--validation-bin", type=Path, required=True)
    parser.add_argument("--ood-validation-bin", type=Path, required=True)
    parser.add_argument("--candidate", action="append", type=parse_candidate, required=True)
    parser.add_argument("--train-limit", type=int, default=1_000_000)
    parser.add_argument("--validation-limit", type=int, default=100_000)
    parser.add_argument("--ood-limit", type=int, default=100_000)
    parser.add_argument("--batch-size", type=int, default=2048)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--output", type=Path, default=Path("training_data/m1/outcome_calibration_metrics.json"))
    args = parser.parse_args()

    if min(args.train_limit, args.validation_limit, args.ood_limit, args.batch_size, args.workers) <= 0:
        parser.error("all limits, batch size, and workers must be positive")
    names = [name for name, _ in args.candidate]
    if len(names) != len(set(names)):
        parser.error("candidate names must be unique")

    root = Path.cwd().resolve()
    trainer_dir = args.trainer_dir if args.trainer_dir.is_absolute() else root / args.trainer_dir
    paths = {
        "train": args.train_bin,
        "validation": args.validation_bin,
        "ood_validation": args.ood_validation_bin,
    }
    paths = {key: (value if value.is_absolute() else root / value).resolve() for key, value in paths.items()}
    for name, path in [("trainer directory", trainer_dir), *[(key, value) for key, value in paths.items()]]:
        if not path.exists():
            raise FileNotFoundError(f"Missing {name}: {path}")
    candidate_paths = {}
    for name, network in args.candidate:
        resolved = (network if network.is_absolute() else root / network).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Missing candidate network {name}: {resolved}")
        candidate_paths[name] = resolved

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested, but torch.cuda.is_available() is false")

    trainer_dir = trainer_dir.resolve()
    os.chdir(trainer_dir)
    sys.path.insert(0, str(trainer_dir))
    import features
    import nnue_dataset
    from serialize import NNUEReader
    import variant

    if (
        variant.FILES != 8
        or variant.RANKS != 8
        or variant.PIECE_TYPES != 18
        or variant.PIECES != 36
        or variant.KING_SQUARES != 64
        or variant.POCKETS
    ):
        raise RuntimeError("Trainer schema is not the expected 8x8, 18-type, 36-piece M1 schema")

    feature_set = features.get_feature_set_from_name("HalfKAv2")
    count_limits = {
        "train": args.train_limit,
        "validation": args.validation_limit,
        "ood_validation": args.ood_limit,
    }
    result = {
        "variant": "augmentchess-m1",
        "feature_set": "HalfKAv2",
        "calibrator": "sigmoid(slope * logit(raw_prediction) + intercept)",
        "fit_split": "train only",
        "device": device,
        "candidates": {},
    }

    for name, network_path in candidate_paths.items():
        with network_path.open("rb") as handle:
            model = NNUEReader(handle, feature_set).model
        model.eval().to(device)
        candidate_result = {"network": str(network_path), "splits": {}}
        predictions = {}
        outcomes = {}
        for split, filename in paths.items():
            predictions[split], outcomes[split] = collect_predictions(
                nnue_dataset,
                feature_set.name,
                model,
                filename,
                count_limit=count_limits[split],
                batch_size=args.batch_size,
                workers=args.workers,
                device=device,
            )

        slope, intercept = fit_monotone_logit_calibrator(
            predictions["train"], outcomes["train"]
        )
        candidate_result["fitted_calibrator"] = {
            "slope": slope,
            "intercept": intercept,
            "equivalent_raw_output_scale": slope,
            "equivalent_raw_output_bias": intercept * (361.0 / 600.0),
        }
        for split in ("train", "validation", "ood_validation"):
            raw_q = predictions[split]
            target = outcomes[split]
            calibrated_q = apply_calibrator(raw_q, slope, intercept)
            candidate_result["splits"][split] = {
                "raw": metrics(raw_q, target),
                "train_fitted_calibrator": metrics(calibrated_q, target),
            }
            raw = candidate_result["splits"][split]["raw"]
            calibrated = candidate_result["splits"][split]["train_fitted_calibrator"]
            print(
                f"[{name}] {split}: raw_MSE={raw['result_mse']:.6f}, "
                f"calibrated_MSE={calibrated['result_mse']:.6f}, "
                f"constant_mean={raw['constant_mean_baseline_mse']:.6f}, "
                f"ratio={calibrated['relative_to_constant_mean']:.3f}"
            )
        print(f"[{name}] train-fitted calibrator: slope={slope:.6f}, intercept={intercept:.6f}")
        result["candidates"][name] = candidate_result
        del model
        if device == "cuda":
            torch.cuda.empty_cache()

    output = args.output if args.output.is_absolute() else root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[calibration] wrote {output.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
