#!/usr/bin/env python3
"""Inspect an M1 .nnue file against the pinned trainer/engine contract.

This verifies the serialized version, architecture hashes, FC stack hashes,
and exact file length. It does not execute the C++ loader.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_TRAINER = ROOT / "build" / "variant-nnue-pytorch"
DEFAULT_NETWORK = ROOT / "training_data" / "m1" / "augmentchess-m1.nnue"
NNUE_VERSION = 0x7AF32F20
FEATURE_HASH = 0x5F234CB8
U32_MASK = 0xFFFFFFFF


def u32(value: int) -> int:
    return value & U32_MASK


def pad32(value: int) -> int:
    return ((value + 31) // 32) * 32


def expected_fc_hash(l1: int, l2: int, l3: int) -> int:
    previous = 0xEC42E90D ^ (l1 * 2)
    for output_dimensions in (l2, l3, 1):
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", type=pathlib.Path, default=DEFAULT_NETWORK)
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
        import model
        import variant
    except Exception as exc:
        print(f"[nnue-inspect] could not import pinned trainer schema: {exc}", file=sys.stderr)
        return 2

    feature_set = features.get_feature_set_from_name("HalfKAv2^")
    l1, l2, l3 = int(model.L1), int(model.L2), int(model.L3)
    real_features = int(feature_set.num_real_features)
    virtual_features = int(feature_set.num_virtual_features)
    stacks = int(feature_set.num_ls_buckets)
    psqt_buckets = int(feature_set.num_psqt_buckets)

    files, ranks = int(variant.FILES), int(variant.RANKS)
    squares, king_squares = int(variant.SQUARES), int(variant.KING_SQUARES)
    piece_types, pieces = int(variant.PIECE_TYPES), int(variant.PIECES)
    pockets = int(variant.POCKETS)

    merged_king_plane = king_squares != 1
    trainer_planes = pieces - int(merged_king_plane)
    trainer_expected_dimensions = (
        trainer_planes * squares * king_squares
        + (trainer_planes - int(merged_king_plane)) * pockets * king_squares
    )

    fc_hash = expected_fc_hash(l1, l2, l3)
    ft_hash = FEATURE_HASH ^ (l1 * 2)
    network_hash = fc_hash ^ FEATURE_HASH ^ (l1 * 2)

    file_size = network_path.stat().st_size
    digest = hashlib.sha256()
    with network_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    print(f"[nnue-inspect] path={network_path}")
    print(f"[nnue-inspect] bytes={file_size}")
    print(f"[nnue-inspect] sha256={digest.hexdigest()}")
    print(
        f"[nnue-inspect] trainer_variant={files}x{ranks}, piece_types={piece_types}, "
        f"pieces={pieces}, king_squares={king_squares}, pockets={pockets}"
    )
    print(
        f"[nnue-inspect] model=L1:{l1},L2:{l2},L3:{l3}, "
        f"stacks={stacks}, psqt_buckets={psqt_buckets}"
    )
    print(f"[nnue-inspect] feature_set={feature_set.name}, hash=0x{int(feature_set.hash):08x}")
    print(
        f"[nnue-inspect] real_features={real_features}, virtual_features={virtual_features}, "
        f"total_features={feature_set.num_features}"
    )
    print(f"[nnue-inspect] trainer_dimension_formula={trainer_expected_dimensions}")
    print(f"[nnue-inspect] expected_version=0x{NNUE_VERSION:08x}")
    print(f"[nnue-inspect] expected_network_hash=0x{network_hash:08x}")
    print(f"[nnue-inspect] expected_feature_transformer_hash=0x{ft_hash:08x}")
    print(f"[nnue-inspect] expected_fc_hash=0x{fc_hash:08x}")

    failures: list[str] = []
    expected_schema = (8, 8, 18, 36, 64, 0)
    actual_schema = (files, ranks, piece_types, pieces, king_squares, pockets)
    if actual_schema != expected_schema:
        failures.append(
            f"unexpected trainer variant schema: got={actual_schema}, expected={expected_schema}"
        )
    if (l1, l2, l3, stacks, psqt_buckets) != (512, 16, 32, 8, 8):
        failures.append("trainer architecture is not the pinned M1 512/16/32, 8-stack, 8-PSQT schema")
    if int(feature_set.hash) != FEATURE_HASH:
        failures.append(
            f"feature-set hash mismatch: got=0x{int(feature_set.hash):08x}, expected=0x{FEATURE_HASH:08x}"
        )
    if real_features != trainer_expected_dimensions:
        failures.append(
            f"trainer dimensions disagree: feature_set={real_features}, formula={trainer_expected_dimensions}"
        )
    if (real_features, virtual_features) != (143360, 2304):
        failures.append(
            f"unexpected M1 HalfKAv2^ feature counts: real={real_features}, "
            f"virtual={virtual_features}; expected real=143360, virtual=2304"
        )

    feature_data_bytes = (
        l1 * 2 + l1 * real_features * 2 + psqt_buckets * real_features * 4
    )
    layer_payload_bytes = (
        l2 * 4 + l2 * pad32(2 * l1)
        + l3 * 4 + l3 * pad32(l2)
        + 1 * 4 + 1 * pad32(l3)
    )
    one_stack_bytes = 4 + layer_payload_bytes

    try:
        with network_path.open("rb") as stream:
            actual_version = read_u32(stream, "version")
            actual_network_hash = read_u32(stream, "network hash")
            description_size = read_u32(stream, "description size")
            if description_size > file_size - 12:
                raise ValueError(f"description length {description_size} exceeds remaining file bytes")
            description = stream.read(description_size)
            if len(description) != description_size:
                raise ValueError("truncated network description")
            actual_ft_hash = read_u32(stream, "feature-transformer hash")
            # The feature-transformer data precedes all FC-stack hashes.
            stream.seek(feature_data_bytes, 1)
            if stream.tell() > file_size:
                raise ValueError("truncated feature-transformer payload")
            actual_fc_hashes = []
            for index in range(stacks):
                actual_fc_hashes.append(read_u32(stream, f"FC stack {index} hash"))
                stream.seek(layer_payload_bytes, 1)
                if stream.tell() > file_size:
                    raise ValueError(f"truncated FC stack {index} payload")
            parsed_size = stream.tell()
    except (OSError, ValueError, struct.error) as exc:
        print(f"[nnue-inspect] FAIL: {exc}", file=sys.stderr)
        return 1

    expected_size = (
        12 + description_size + 4 + feature_data_bytes + stacks * one_stack_bytes
    )

    print(f"[nnue-inspect] actual_version=0x{actual_version:08x}")
    print(f"[nnue-inspect] actual_network_hash=0x{actual_network_hash:08x}")
    print(
        f"[nnue-inspect] description_bytes={description_size}, "
        f"description={description.decode('utf-8', errors='replace')!r}"
    )
    print(f"[nnue-inspect] actual_feature_transformer_hash=0x{actual_ft_hash:08x}")
    print("[nnue-inspect] actual_fc_hashes=" + ",".join(f"0x{x:08x}" for x in actual_fc_hashes))
    print(f"[nnue-inspect] expected_file_bytes={expected_size}, parsed_stack_end={parsed_size}")

    if actual_version != NNUE_VERSION:
        failures.append("NNUE format version mismatch")
    if actual_network_hash != network_hash:
        failures.append("top-level architecture hash mismatch")
    if actual_ft_hash != ft_hash:
        failures.append("feature-transformer hash mismatch")
    if len(actual_fc_hashes) != stacks or any(value != fc_hash for value in actual_fc_hashes):
        failures.append("one or more FC stack hashes mismatch")
    if len(set(actual_fc_hashes)) > 1:
        failures.append("FC stack hashes are not identical")
    if file_size != expected_size:
        failures.append(f"file size mismatch: actual={file_size}, expected={expected_size}")
    if parsed_size != expected_size:
        failures.append(f"parsed stack end mismatch: parsed={parsed_size}, expected={expected_size}")

    if failures:
        print("[nnue-inspect] FAIL:")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print("[nnue-inspect] PASS: header, feature hash, FC hashes, and exact serialized length match M1.")
    print("[nnue-inspect] Structural check only; UCI depth-1 evaluation is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
