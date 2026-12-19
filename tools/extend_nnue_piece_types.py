#!/usr/bin/env python3
"""Validate AugChess's packed-SFEN piece-type codec and vendored trainer integration."""
from __future__ import annotations

import argparse
from pathlib import Path


def code_bits(count: int) -> int:
    if count < 0:
        raise ValueError("negative piece-type count")
    bits = 5
    while count > (1 << (bits - 1)):
        bits += 1
    return bits


def encode(index: int, count: int) -> tuple[int, int]:
    if not 0 <= index < count:
        raise ValueError("piece index out of range")
    return ((index << 1) | 1, code_bits(count))


def decode(code: int, bits: int, count: int) -> int:
    if bits != code_bits(count) or not (code & 1):
        raise ValueError("invalid piece code")
    index = code >> 1
    if index >= count:
        raise ValueError("decoded piece index out of range")
    return index


def self_test(trainer_dir: Path | None = None) -> None:
    expected = {0: 5, 1: 5, 16: 5, 17: 6, 32: 6, 33: 7, 64: 7}
    for count, bits in expected.items():
        assert code_bits(count) == bits
    for count in (1, 15, 16, 17, 18, 20, 23, 27, 32, 33, 64):
        for index in range(count):
            code, bits = encode(index, count)
            assert decode(code, bits, count) == index
    for index in range(16):
        assert encode(index, 16) == ((index << 1) | 1, 5)

    if trainer_dir is not None:
        header = (trainer_dir / "lib/nnue_training_data_formats.h").read_text(encoding="utf-8")
        train = (trainer_dir / "train.py").read_text(encoding="utf-8")
        for marker in ("ENCODED_PIECE_TYPES", "PIECE_TYPE_CODE_BITS"):
            if marker not in header:
                raise RuntimeError(f"vendored trainer decoder is missing {marker}")
        for marker in (
            "NNUE_VALIDATE_EVERY_N_EPOCHS",
            'trainer.save_checkpoint(os.path.join(logdir, "final_epoch.ckpt"))',
            "NNUE_FLOAT32_MATMUL_PRECISION",
            "torch.set_float32_matmul_precision(matmul_precision)",
        ):
            if marker not in train:
                raise RuntimeError(f"vendored trainer runtime integration is missing {marker}")
    print("NNUE piece-type codec self-test: PASS (legacy 1..16; variable width to 64)")
    if trainer_dir is not None:
        print("Vendored trainer decoder/runtime controls: PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--trainer-dir", type=Path)
    args = parser.parse_args()
    if not args.self_test:
        parser.error("--self-test is required")
    self_test(args.trainer_dir.resolve() if args.trainer_dir else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
