#!/usr/bin/env python3
"""Validate orthodox 512-bit Fairy-Stockfish bin data with its compiled C++ reader."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import torch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trainer-dir", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("train", type=Path)
    parser.add_argument("validation", type=Path)
    args = parser.parse_args()

    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")
    for path in (args.trainer_dir, args.train, args.validation):
        if not path.exists():
            raise FileNotFoundError(path)

    trainer_dir = args.trainer_dir.resolve()
    os.chdir(trainer_dir)
    sys.path.insert(0, str(trainer_dir))
    import nnue_dataset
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

    for label, path in (("train", args.train), ("validation", args.validation)):
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing or empty {label} dataset: {path}")

        dataset = nnue_dataset.SparseBatchDataset(
            "HalfKAv2^",
            str(path.resolve()),
            batch_size=args.batch_size,
            cyclic=False,
            num_workers=1,
            filtered=False,
            random_fen_skipping=0,
            device="cpu",
        )
        iterator = iter(dataset)
        try:
            batch = next(iterator)
        except StopIteration as exc:
            raise RuntimeError(f"C++ DataLoader returned no records from {path}") from exc

        if len(batch) != 10:
            raise RuntimeError(
                f"Unexpected C++ DataLoader tuple length {len(batch)} in {path}"
            )
        us, them, white_indices, white_values, black_indices, black_values, outcome, score, psqt, stack = batch
        count = int(us.shape[0])
        if count <= 0 or int(them.shape[0]) != count:
            raise RuntimeError(f"Empty or mismatched side-to-move batch in {path}")
        if white_indices.shape[0] != count or black_indices.shape[0] != count:
            raise RuntimeError(f"Sparse feature batch size mismatch in {path}")
        if white_values.shape != white_indices.shape or black_values.shape != black_indices.shape:
            raise RuntimeError(f"Sparse feature/value shape mismatch in {path}")

        for name, tensor in (
            ("us", us), ("them", them), ("white_values", white_values),
            ("black_values", black_values), ("outcome", outcome), ("score", score),
            ("psqt", psqt), ("layer_stack", stack),
        ):
            if not torch.isfinite(tensor).all().item():
                raise RuntimeError(f"Non-finite {name} values while decoding {path}")

        if not torch.allclose(us + them, torch.ones_like(us)):
            raise RuntimeError(f"Invalid side-to-move encoding in {path}")

        unique_outcomes = torch.unique(outcome)
        if not bool(
            ((unique_outcomes == 0.0) | (unique_outcomes == 0.5) | (unique_outcomes == 1.0)).all().item()
        ):
            raise RuntimeError(f"Unexpected game-result label in {path}: {unique_outcomes}")

        print(
            f"PASS {label}: decoded {count} records with six-type schema; "
            f"white_features={tuple(white_indices.shape)}, "
            f"black_features={tuple(black_indices.shape)}, "
            f"psqt={tuple(psqt.shape)}, layer_stack={tuple(stack.shape)}"
        )
        del iterator, dataset, batch

    print("Orthodox Fairy-Stockfish packed-data preflight: PASS")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
