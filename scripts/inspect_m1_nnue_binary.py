#!/usr/bin/env python3
"""Inspect an M1 .nnue file against the pinned trainer/engine binary contract.

This checks the serialized NNUE header, feature-transformer hash, all eight
fully-connected-stack hashes, and exact file length. It does not execute the
C++ loader or prove that the running engine can evaluate a position.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_TRAINER = ROOT / "build" / "variant-nnue-pytorch"
NETWORK_DEFAULT = ROOT / "training_data" / "m1" / "augmentchess-m1.nnue"
NNUE_VERSION = 0x7AF32F20
FEATURE_HASH = 0x5F234CB8
L1 = 512
L2 = 16
L3 = 32
U32_MASK = 0xFFFFFFFF


def u32(value: int) -> int:
    return value & U32_MASK


def expected_fc_hash() -> int:
    # Matches the pinned C++ InputSlice -> ClippedReLU(Affine) ->
    # ClippedReLU(Affine) -> Affine architecture and serialize.py.
    previous = 0xEC42E90D ^ (L1 * 2)
    for output_dimensions in (L2, L3, 1):
        value = u32(0xCC03DAE4 + output_dimensions)
        value ^= previous >> 1
        value ^= u32(previous << 31)
        if output_dimensions != 1:
            value = u32(value + 0x538D24C7)
        previous = u32(value)
    return previous


def read_u32(stream, label: str) -> int:
    raw = stream.read(4)
    if len(raw) != 4:
        raise ValueError(f"truncated file while reading {label}")
    return struct.unpack("<I", raw)[0]


def pad32(value: int) -> int:
    return ((value + 31) // 32) * 32


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", type=pathlib.Path, default=NETWORK_DEFAULT)
    parser.add_argument("--trainer-dir", type=pathlib.Path, default=DEFAULT_TRAINER)
    args = parser.parse_args()

    network_path = args.network
    if not network_path.is_absolute():
        network_path = ROOT / network_path
    network_path = network_path.resolve()
    trainer_dir = args.trainer_dir.resolve()
    if not network_path.is_file():
        print(f"[nnue-inspect] network missing: {network_path}", file=sys.stderr)
        return 2
    if not (trainer_dir / "features.py").is_file():
        print(f"[nnue-inspect] trainer source missing: {trainer_dir}", file=sys.stderr)
        return 2

    sys.path.insert(0, str(trainer_dir))
    try:
        import features
        import variant
    except Exception as exc:
        print(f"[nnue-inspect] could not import pinned trainer schema: {exc}", file=sys.stderr)
        return 2

    feature_set = features.get_feature_set_from_name("HalfKAv2^")
    real_features = int(feature_set.num_real_features)
    virtual_features = int(feature_set.num_virtual_features)
    stacks = int(feature_set.num_ls_buckets)
    psqt_buckets = int(feature_set.num_psqt_buckets)

    # The trainer schema counts one plane per side/type, merging the two kings.
    trainer_dimensions = real_features
    trainer_planes = int(variant.PIECES) - (int(variant.KING_SQUARES) != 1)
    trainer_expected_dimensions = (
        trainer_planes * int(variant.SQUARES) * int(variant.KING_SQUARES)
        + (trainer_planes - (int(variant.KING_SQUARES) != 1))
        * int(variant.POCKETS)
        * int(variant.KING_SQUARES)
    )

    fc_hash = expected_fc_hash()
    ft_hash = FEATURE_HASH ^ (L1 * 2)
    network_hash = fc_hash ^ FEATURE_HASH ^ (L1 * 2)

    print(f"[nnue-inspect] path={network_path}")
    print(f"[nnue-inspect] bytes={network_path.stat().st_size}")
    print(f"[nnue-inspect] trainer_variant={variant.FILES}x{variant.RANKS}, piece_types={variant.PIECE_TYPES}, pieces={variant.PIECES}, king_squares={variant.KING_SQUARES}, pockets={variant.POCKETS}")
    print(f"[nnue-inspect] feature_set={feature_set.name}, hash=0x{int(feature_set.hash):08x}")
    print(f"[nnue-inspect] real_features={real_features}, virtual_features={virtual_features}, total_features={feature_set.num_features}")
    print(f"[nnue-inspect] trainer_dimension_formula={trainer_expected_dimensions}")
    print(f"[nnue-inspect] expected_runtime_dimension=({variant.FILES}*{variant.RANKS})*((2*{variant.PIECE_TYPES}-1)*({variant.FILES}*{variant.RANKS}))={int(variant.FILES)*int(variant.RANKS)*(2*int(variant.PIECE_TYPES)-1)*int(variant.FILES)*int(variant.RANKS)}")
    print(f"[nnue-inspect] expected_version=0x{NNUE_VERSION:08x}")
    print(f"[nnue-inspect] expected_network_hash=0x{network_hash:08x}")
    print(f"[nnue-inspect] expected_feature_transformer_hash=0x{ft_hash:08x}")
    print(f"[nnue-inspect] expected_fc_hash=0x{fc_hash:08x}, stacks={stacks}")

    failures: list[str] = []
    if real_features != trainer_expected_dimensions:
        failures.append(
            f"trainer feature dimensions disagree: feature_set={real_features}, formula={trainer_expected_dimensions}"
        )

    feature_data_bytes = (
        L1 * 2
        + L1 * real_features * 2
        + psqt_buckets * real_features * 4
    )
    one_stack_bytes = (
        4
        + L2 * 4 + L2 * pad32(2 * L1)
        + L3 * 4 + L3 * pad32(L2)
        + 1 * 4 + 1 * pad32(L3)
    )
    expected_size = 12 + feature_data_bytes + 4 + stacks * one_stack_bytes

    with network_path.open("rb") as stream:
        actual_version = read_u32(stream, "version")
        actual_network_hash = read_u32(stream, "network hash")
        description_size = read_u32(stream, "description size")
        description = stream.read(description_size)
        if len(description) != description_size:
            failures.append("truncated network description")
        actual_ft_hash = read_u32(stream, "feature-transformer hash")
        actual_fc_hashes: list[int] = []
        for _ in range(stacks):
            actual_fc_hashes.append(read_u32(stream, "FC stack hash"))
            # Skip the three quantized affine layers for this stack.
            stream.seek(
                L2 * 4 + L2 * pad32(2 * L1)
                + L3 * 4 + L3 * pad32(L2)
                + 1 * 4 + 1 * pad32(L3),
                1,
            )
        parsed_size = stream.tell()

    print(f"[nnue-inspect] actual_version=0x{actual_version:08x}")
    print(f"[nnue-inspect] actual_network_hash=0x{actual_network_hash:08x}")
    print(f"[nnue-inspect] description_bytes={description_size}, description={description.decode('utf-8', errors='replace')!r}")
    print(f"[nnue-inspect] actual_feature_transformer_hash=0x{actual_ft_hash:08x}")
    print("[nnue-inspect] actual_fc_hashes=" + ",".join(f"0x{x:08x}" for x in actual_fc_hashes))
    print(f"[nnue-inspect] expected_file_bytes={expected_size}, parsed_stack_end={parsed_size}")

    if actual_version != NNUE_VERSION:
        failures.append("NNUE format version mismatch")
    if actual_network_hash != network_hash:
        failures.append("top-level network architecture hash mismatch")
    if actual_ft_hash != ft_hash:
        failures.append("feature-transformer hash mismatch")
    if any(x != fc_hash for x in actual_fc_hashes):
        failures.append("one or more FC stack hashes mismatch")
    if len(set(actual_fc_hashes)) > 1:
        failures.append("FC stack hashes are not identical")
    if network_path.stat().st_size != expected_size:
        failures.append(
            f"file size mismatch: actual={network_path.stat().st_size}, expected={expected_size}"
        )
    if parsed_size != expected_size:
        failures.append(
            f"parsed stack end mismatch: parsed={parsed_size}, expected={expected_size}"
        )

    if failures:
        print("[nnue-inspect] FAIL:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print("[nnue-inspect] PASS: file header, feature hash, FC hashes, and exact serialized length match the M1 contract.")
    print("[nnue-inspect] This is a structural check only; UCI depth-1 evaluation is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
