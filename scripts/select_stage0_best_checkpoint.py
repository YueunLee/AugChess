#!/usr/bin/env python3
"""Select the checkpoint from the final completed training epoch."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory does not exist: {run_dir}")

    final_epoch = run_dir / "final_epoch.ckpt"
    if final_epoch.is_file() and final_epoch.stat().st_size:
        print("[select] using explicit final_epoch.ckpt", file=sys.stderr)
        print(final_epoch)
        return 0

    checkpoints = []
    for path in run_dir.rglob("epoch=*-step=*.ckpt"):
        match = re.search(r"epoch=(\d+).*step=(\d+)", path.name)
        if match and path.is_file() and path.stat().st_size:
            checkpoints.append((int(match.group(1)), int(match.group(2)), path))

    if not checkpoints:
        last = run_dir / "last.ckpt"
        if last.is_file() and last.stat().st_size:
            print("[select] using Lightning last.ckpt", file=sys.stderr)
            print(last)
            return 0
        raise RuntimeError(f"No non-empty epoch checkpoint found under {run_dir}")

    epoch, step, checkpoint_path = max(checkpoints, key=lambda item: (item[0], item[1]))
    print(
        f"[select] final checkpoint epoch={epoch} step={step}; "
        f"path={checkpoint_path}",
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
