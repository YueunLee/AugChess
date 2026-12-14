#!/usr/bin/env python3
"""Read a small non-cyclic batch from each Stage 1 .bin with the trainer C++ loader."""
import argparse
import pathlib
import sys

# This script is invoked by absolute path from the trainer directory. In that
# mode Python puts this script's directory (scripts/) at sys.path[0], not the
# current working directory. The trainer's nnue_dataset.py lives in the
# current working directory, so add that directory explicitly before import.
sys.path.insert(0, str(pathlib.Path.cwd()))

import torch
import nnue_dataset
import variant

if variant.PIECE_TYPES != 24 or variant.PIECES != 48:
    raise RuntimeError(
        f"Expected Stage 1 trainer schema 24 types / 48 pieces, got "
        f"{variant.PIECE_TYPES} / {variant.PIECES}"
    )


def validate(path: pathlib.Path, batch_size: int) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"missing or empty training file: {path}")
    if path.stat().st_size % 136:
        raise RuntimeError(
            f"Stage 1 dataset has {path.stat().st_size} bytes, not a multiple of 136-byte records: {path}"
        )

    dataset = nnue_dataset.SparseBatchDataset(
        "HalfKAv2^",
        str(path.resolve()),
        batch_size=batch_size,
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
        raise RuntimeError(f"unexpected batch tuple length {len(batch)} for {path}")

    us, them, white_indices, white_values, black_indices, black_values, outcome, score, psqt, stack = batch
    n = int(us.shape[0])
    if n <= 0:
        raise RuntimeError(f"empty decoded batch from {path}")
    if int(them.shape[0]) != n:
        raise RuntimeError(f"side-to-move tensor shape mismatch in {path}")
    if white_indices.shape[0] != n or black_indices.shape[0] != n:
        raise RuntimeError(f"sparse feature batch size mismatch in {path}")
    if white_values.shape != white_indices.shape or black_values.shape != black_indices.shape:
        raise RuntimeError(f"sparse feature/value shape mismatch in {path}")

    for name, tensor in (
        ("us", us), ("them", them), ("white_values", white_values),
        ("black_values", black_values), ("outcome", outcome), ("score", score),
    ):
        if not torch.isfinite(tensor).all().item():
            raise RuntimeError(f"non-finite {name} values while decoding {path}")

    if not torch.allclose(us + them, torch.ones_like(us)):
        raise RuntimeError(f"invalid side-to-move encoding in {path}")

    print(
        f"PASS {path}: decoded {n} records; "
        f"white_features={tuple(white_indices.shape)}, "
        f"black_features={tuple(black_indices.shape)}, "
        f"psqt={tuple(psqt.shape)}, layer_stack={tuple(stack.shape)}"
    )
    del iterator, dataset, batch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=pathlib.Path)
    parser.add_argument("validation", type=pathlib.Path)
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")

    validate(args.train, args.batch_size)
    validate(args.validation, args.batch_size)
    print("Stage 1 packed-SFEN reader preflight: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
