#!/usr/bin/env python3
"""Inspect an M1 NNUE Lightning run: checkpoints, scalar history, and saved metadata."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

import torch


def inspect_checkpoints(run_dir: Path) -> None:
    checkpoints = sorted(run_dir.rglob("*.ckpt"))
    print(f"[checkpoints] count={len(checkpoints)}")
    for path in checkpoints:
        size_mib = path.stat().st_size / (1024.0 * 1024.0)
        print(f"  {path.relative_to(run_dir)} size={size_mib:.1f} MiB")

    last_candidates = [p for p in checkpoints if p.name == "last.ckpt"]
    if len(last_candidates) != 1:
        print(
            f"[checkpoint_metadata] expected one last.ckpt, found {len(last_candidates)}; "
            "skipping metadata load"
        )
        return

    checkpoint_path = last_candidates[0]
    try:
        checkpoint = torch.load(
            checkpoint_path, map_location="cpu", weights_only=False
        )
    except Exception as exc:
        print(f"[checkpoint_metadata] could not load {checkpoint_path}: {exc}")
        return

    print(
        "[checkpoint_metadata] "
        f"epoch={checkpoint.get('epoch')} "
        f"global_step={checkpoint.get('global_step')} "
        f"pytorch_lightning_version={checkpoint.get('pytorch-lightning_version')}"
    )
    hyper_parameters = checkpoint.get("hyper_parameters")
    print(f"[checkpoint_hyper_parameters] {hyper_parameters}")

    for index, optimizer in enumerate(checkpoint.get("optimizer_states", [])):
        learning_rates = [
            group.get("lr") for group in optimizer.get("param_groups", [])
        ]
        print(f"[optimizer_{index}] learning_rates={learning_rates}")

    for index, scheduler in enumerate(checkpoint.get("lr_schedulers", [])):
        print(f"[lr_scheduler_{index}] {scheduler}")


def inspect_tensorboard(run_dir: Path) -> None:
    event_dirs = sorted({
        path.parent for path in run_dir.rglob("events.out.tfevents.*")
    })
    print(f"[tensorboard] event_directories={len(event_dirs)}")
    if not event_dirs:
        return

    try:
        from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    except Exception as exc:
        print(f"[tensorboard] EventAccumulator unavailable: {exc}")
        return

    for event_dir in event_dirs:
        print(f"[tensorboard] directory={event_dir.relative_to(run_dir)}")
        try:
            accumulator = EventAccumulator(
                str(event_dir), size_guidance={"scalars": 0}
            )
            accumulator.Reload()
        except Exception as exc:
            print(f"  [warning] cannot read events: {exc}")
            continue

        tags = accumulator.Tags().get("scalars", [])
        if not tags:
            print("  no scalar tags")
            continue

        for tag in tags:
            values = accumulator.Scalars(tag)
            finite = [
                event for event in values
                if math.isfinite(float(event.value))
            ]
            if not values:
                continue
            last = values[-1]
            if finite:
                minimum = min(finite, key=lambda event: event.value)
                maximum = max(finite, key=lambda event: event.value)
                min_text = f"min={minimum.value:.8g}@step{minimum.step}"
                max_text = f"max={maximum.value:.8g}@step{maximum.step}"
            else:
                min_text = "min=none"
                max_text = "max=none"
            print(
                f"  {tag}: points={len(values)} finite={len(finite)} "
                f"last={last.value:.8g}@step{last.step} {min_text} {max_text}"
            )


def inspect_hparams(run_dir: Path) -> None:
    hparams = sorted(run_dir.rglob("hparams.yaml"))
    print(f"[hparams_files] count={len(hparams)}")
    for path in hparams:
        print(f"--- {path.relative_to(run_dir)} ---")
        try:
            print(path.read_text(encoding="utf-8").strip())
        except OSError as exc:
            print(f"[warning] cannot read: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        parser.error(f"Run directory does not exist: {run_dir}")

    print(f"[run] {run_dir}")
    inspect_checkpoints(run_dir)
    inspect_tensorboard(run_dir)
    inspect_hparams(run_dir)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
