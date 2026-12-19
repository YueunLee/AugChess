#!/usr/bin/env python3
"""Apply Stage 0 training-runtime controls to the pinned NNUE trainer."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

TRAINER_COMMIT = "bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one source anchor, found {count}")
    return source.replace(old, new, 1)


def head(path: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def patch_trainer(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    validation_marker = "NNUE_VALIDATE_EVERY_N_EPOCHS"
    if validation_marker not in source:
        source = replace_once(
            source,
            "  trainer = pl.Trainer.from_argparse_args(args, callbacks=[checkpoint_callback], logger=tb_logger)",
            """  validation_interval = int(os.environ.get("NNUE_VALIDATE_EVERY_N_EPOCHS", "1"))
  if validation_interval < 0:
    raise ValueError("NNUE_VALIDATE_EVERY_N_EPOCHS must be nonnegative")
  trainer_options = {}
  if validation_interval == 0:
    # Stage 0 uses the final epoch checkpoint and runs one held-out validation
    # pass after training; skip Lightning's per-epoch validation loop entirely.
    trainer_options["limit_val_batches"] = 0
  else:
    trainer_options["check_val_every_n_epoch"] = validation_interval
  trainer = pl.Trainer.from_argparse_args(
    args,
    callbacks=[checkpoint_callback],
    logger=tb_logger,
    **trainer_options
  )""",
            "trainer validation interval",
        )
        source = replace_once(
            source,
            "  trainer.fit(nnue, train, val)",
            """  trainer.fit(nnue, train, val)
  # Always persist the actual final-epoch weights, even when validation is disabled.
  trainer.save_checkpoint(os.path.join(logdir, "final_epoch.ckpt"))""",
            "final-epoch checkpoint save",
        )
        print("[stage0-trainer] patched validation cadence and final checkpoint")
    else:
        print("[stage0-trainer] validation controls already present")

    precision_marker = "NNUE_FLOAT32_MATMUL_PRECISION"
    if precision_marker not in source:
        source = replace_once(
            source,
            "  args = parser.parse_args()\n",
            """  args = parser.parse_args()

  matmul_precision = os.environ.get("NNUE_FLOAT32_MATMUL_PRECISION", "high")
  if matmul_precision not in ("highest", "high", "medium"):
    raise ValueError(
      "NNUE_FLOAT32_MATMUL_PRECISION must be one of: highest, high, medium"
    )
  torch.set_float32_matmul_precision(matmul_precision)
  print("Float32 matmul precision: {}".format(matmul_precision), flush=True)
""",
            "FP32 matmul precision",
        )
        print("[stage0-trainer] patched FP32 matmul precision")
    else:
        print("[stage0-trainer] FP32 matmul precision control already present")

    path.write_text(source, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trainer-dir", type=Path, required=True)
    parser.add_argument("--allow-unpinned", action="store_true")
    args = parser.parse_args()

    trainer_dir = args.trainer_dir.resolve()
    if not args.allow_unpinned and head(trainer_dir) != TRAINER_COMMIT:
        raise RuntimeError(
            f"Unexpected NNUE trainer commit: {head(trainer_dir)}"
        )
    patch_trainer(trainer_dir / "train.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
