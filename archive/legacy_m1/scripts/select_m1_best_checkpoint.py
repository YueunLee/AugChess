#!/usr/bin/env python3
"""Select the saved epoch checkpoint with the lowest TensorBoard validation loss."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory does not exist: {run_dir}")

    checkpoints = []
    for path in run_dir.rglob("epoch=*-step=*.ckpt"):
        match = re.search(r"step=(\d+)", path.name)
        if match and path.is_file() and path.stat().st_size:
            checkpoints.append((int(match.group(1)), path))
    if not checkpoints:
        raise RuntimeError(f"No non-empty per-epoch checkpoints found under {run_dir}")

    val_events = []
    event_dirs = sorted({p.parent for p in run_dir.rglob("events.out.tfevents.*")})
    for event_dir in event_dirs:
        accumulator = EventAccumulator(str(event_dir), size_guidance={"scalars": 0})
        accumulator.Reload()
        tags = accumulator.Tags().get("scalars", [])
        if "val_loss" not in tags:
            continue
        for event in accumulator.Scalars("val_loss"):
            if event.value == event.value and abs(event.value) != float("inf"):
                val_events.append((float(event.value), int(event.step), event_dir))

    if not val_events:
        raise RuntimeError(f"No finite TensorBoard val_loss values found under {run_dir}")

    best_loss, best_event_step, best_event_dir = min(val_events, key=lambda item: item[0])
    checkpoint_step, checkpoint_path = min(
        checkpoints,
        key=lambda item: (abs(item[0] - best_event_step), item[0]),
    )
    distance = abs(checkpoint_step - best_event_step)
    if distance > 2:
        raise RuntimeError(
            f"Best val_loss event is at step {best_event_step}, but nearest checkpoint "
            f"is {checkpoint_step} (distance {distance}); refusing ambiguous selection."
        )

    print(
        f"[select] best val_loss={best_loss:.8f} at event_step={best_event_step}; "
        f"checkpoint_step={checkpoint_step}; event_dir={best_event_dir}",
        file=sys.stderr,
    )
    print(checkpoint_path)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
