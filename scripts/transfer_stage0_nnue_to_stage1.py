#!/usr/bin/env python3
"""Expand a trained Stage 0 NNUE into the Stage 1 24-type feature schema.

The 15 shared non-king piece types retain their exact feature-transformer rows.
The Stage 0 King plane is moved to the Stage 1 King plane. The eight new Stage 1
piece types are initialized from their closest Stage 0 movement/value analogues:
Berolina<-Pawn, Monsignor<-Bishop, Cannon<-Rook, Unicorn<-Knight,
Herald<-Rook, Cardinal<-Bishop, Prime Minister<-Queen, Hook<-Rook.

The Stage 1 factorizer-only feature rows are zeroed; the real/coalesced rows are
initialized from the Stage 0 serialized network. This preserves the old model
exactly on all shared piece types, while giving new types sensible priors.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import sys
from pathlib import Path

STAGE0_NONKING_SYMBOLS = ("p", "n", "b", "r", "q", "a", "h", "c", "z", "u", "y", "x", "m", "g", "l")
STAGE1_NEW_SYMBOLS = ("d", "e", "f", "i", "j", "o", "s", "v")
STAGE1_NONKING_SYMBOLS = STAGE0_NONKING_SYMBOLS + STAGE1_NEW_SYMBOLS
NEW_PIECE_INITIALIZERS = {
    "d": "p",  # Berolina Pawn <- Pawn
    "e": "b",  # Monsignor <- Bishop
    "f": "r",  # Cannon <- Rook
    "i": "n",  # Unicorn <- Knight
    "j": "r",  # Herald <- Rook
    "o": "b",  # Cardinal <- Bishop
    "s": "q",  # Prime Minister <- Queen (a non-royal piece with two King steps)
    "v": "r",  # Hook <- Rook
}
BOARD_SQUARES = 64
KING_SQUARES = 64
FT_OUTPUTS = 520  # 512 accumulator channels + 8 PSQT channels


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fen_symbols(config_path: Path) -> set[str]:
    start_fen = None
    for line in config_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("startFen"):
            start_fen = stripped.split("=", 1)[1].strip().split()[0]
            break
    if start_fen is None:
        raise ValueError(f"No startFen found in {config_path}")
    return {char.lower() for char in start_fen if char.isalpha()}


def build_plane_mapping() -> dict[int, int]:
    """Return target-plane -> source-plane indices (all 47 Stage 1 planes)."""
    if len(set(STAGE0_NONKING_SYMBOLS)) != 15:
        raise AssertionError("Stage 0 piece-symbol contract must contain 15 unique non-kings")
    if STAGE1_NONKING_SYMBOLS[: len(STAGE0_NONKING_SYMBOLS)] != STAGE0_NONKING_SYMBOLS:
        raise AssertionError("Stage 1 must append new identities after all Stage 0 identities")
    if set(STAGE1_NEW_SYMBOLS) != set(NEW_PIECE_INITIALIZERS):
        raise AssertionError("Every Stage 1 piece needs exactly one transfer initializer")

    source_index = {symbol: index for index, symbol in enumerate(STAGE0_NONKING_SYMBOLS)}
    mapping: dict[int, int] = {}

    # Preserve all existing non-king piece/color planes at their original indices.
    for target_type_index, symbol in enumerate(STAGE1_NONKING_SYMBOLS):
        source_symbol = symbol if symbol in source_index else NEW_PIECE_INITIALIZERS[symbol]
        source_type_index = source_index[source_symbol]
        for color_offset in (0, 1):
            target_plane = 2 * target_type_index + color_offset
            source_plane = 2 * source_type_index + color_offset
            mapping[target_plane] = source_plane

    # King is deliberately the final PieceSet entry. Its one shared plane moves
    # from 2*15=30 to 2*23=46 when eight non-king types are appended.
    mapping[2 * len(STAGE1_NONKING_SYMBOLS)] = 2 * len(STAGE0_NONKING_SYMBOLS)

    if set(mapping) != set(range(2 * len(STAGE1_NONKING_SYMBOLS) + 1)):
        raise AssertionError("The Stage 1 feature-plane mapping is incomplete")
    if any(source >= 2 * len(STAGE0_NONKING_SYMBOLS) + 1 for source in mapping.values()):
        raise AssertionError("The Stage 1 feature-plane mapping references an invalid source plane")
    return mapping


def builtin_piece_symbols(config_path: Path) -> dict[str, str]:
    import re

    result: dict[str, str] = {}
    for line in config_path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*([A-Za-z]+)\s*=\s*([a-z])\s*$", line)
        if match:
            result[match.group(1)] = match.group(2)
    return result


def custom_piece_symbols(config_path: Path) -> dict[int, str]:
    import re

    result: dict[int, str] = {}
    for line in config_path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*customPiece(\d+)\s*=\s*([a-z])\s*:", line)
        if match:
            result[int(match.group(1))] = match.group(2)
    return result


def validate_config_contract(stage0_config: Path, stage1_config: Path) -> None:
    expected_stage0 = set(STAGE0_NONKING_SYMBOLS) | {"k"}
    expected_stage1 = set(STAGE1_NONKING_SYMBOLS) | {"k"}
    actual_stage0 = fen_symbols(stage0_config)
    actual_stage1 = fen_symbols(stage1_config)
    if actual_stage0 != expected_stage0:
        raise ValueError(
            f"Stage 0 startFen symbols do not match the transfer contract: "
            f"missing={sorted(expected_stage0 - actual_stage0)}, "
            f"extra={sorted(actual_stage0 - expected_stage0)}"
        )
    if actual_stage1 != expected_stage1:
        raise ValueError(
            f"Stage 1 startFen symbols do not match the transfer contract: "
            f"missing={sorted(expected_stage1 - actual_stage1)}, "
            f"extra={sorted(actual_stage1 - expected_stage1)}"
        )

    expected_builtin = {
        "pawn": "p",
        "knight": "n",
        "bishop": "b",
        "rook": "r",
        "queen": "q",
        "king": "k",
        "alfil": "a",
        "archbishop": "h",
        "chancellor": "c",
        "amazon": "z",
        "commoner": "u",
    }
    for config_path in (stage0_config, stage1_config):
        actual_builtin = builtin_piece_symbols(config_path)
        for name, symbol in expected_builtin.items():
            if actual_builtin.get(name) != symbol:
                raise ValueError(
                    f"{config_path}: {name} must map to {symbol!r}; "
                    f"got {actual_builtin.get(name)!r}"
                )

    stage0_custom = custom_piece_symbols(stage0_config)
    stage1_custom = custom_piece_symbols(stage1_config)
    expected_stage0_custom = {1: "y", 2: "x", 3: "m", 4: "g", 5: "l"}
    expected_stage1_custom = expected_stage0_custom | {
        6: "d", 7: "e", 8: "f", 9: "i", 10: "j", 11: "o", 12: "s", 13: "v"
    }
    if stage0_custom != expected_stage0_custom:
        raise ValueError(
            f"Stage 0 customPiece numbering changed: {stage0_custom}; "
            f"expected {expected_stage0_custom}"
        )
    if stage1_custom != expected_stage1_custom:
        raise ValueError(
            f"Stage 1 customPiece numbering changed: {stage1_custom}; "
            f"expected {expected_stage1_custom}"
        )


def transfer_network(
    source_network: Path,
    target_network: Path,
    trainer_dir: Path,
    stage0_config: Path,
    stage1_config: Path,
) -> dict:
    import torch

    trainer_dir = trainer_dir.resolve()
    if not (trainer_dir / "variant.py").is_file():
        raise FileNotFoundError(f"Stage 1 trainer variant.py not found under {trainer_dir}")
    if not source_network.is_file() or source_network.stat().st_size == 0:
        raise FileNotFoundError(
            f"Stage 0 NNUE not found: {source_network}. "
            "Train Stage 0 first or set STAGE0_NNUE_SOURCE."
        )

    validate_config_contract(stage0_config, stage1_config)
    source_sha256 = sha256_file(source_network)
    sys.path.insert(0, str(trainer_dir))

    import variant
    import halfka_v2
    import feature_set
    import model as model_module
    import serialize as serialize_module

    # The Stage 1 trainer checkout is generated for 24 identities. Reconfigure
    # only the feature-block constants while reading the Stage 0 file, then
    # restore them before constructing the Stage 1 model.
    stage1_piece_types = int(variant.PIECE_TYPES)
    stage1_pieces = int(variant.PIECES)
    if (stage1_piece_types, stage1_pieces) != (24, 48):
        raise ValueError(
            f"Expected Stage 1 trainer schema (24, 48), got "
            f"({stage1_piece_types}, {stage1_pieces})"
        )

    variant.PIECE_TYPES = 16
    variant.PIECES = 32
    stage0_feature_module = importlib.reload(halfka_v2)
    stage0_feature_set = feature_set.FeatureSet([stage0_feature_module.Features()])
    stage0_planes = stage0_feature_module.NUM_PLANES_REAL
    stage0_rows = stage0_feature_set.num_real_features

    if stage0_planes != 31 or stage0_rows != 31 * BOARD_SQUARES * KING_SQUARES:
        raise ValueError(
            f"Unexpected Stage 0 HalfKAv2 dimensions: planes={stage0_planes}, "
            f"features={stage0_rows}"
        )

    with source_network.open("rb") as handle:
        source_reader = serialize_module.NNUEReader(handle, stage0_feature_set)
        source_model = source_reader.model
        if handle.tell() != source_network.stat().st_size:
            raise ValueError(
                f"Stage 0 NNUE has trailing or unparsed bytes: "
                f"read={handle.tell()}, size={source_network.stat().st_size}"
            )

    # Restore Stage 1 dimensions before constructing the target feature set.
    variant.PIECE_TYPES = stage1_piece_types
    variant.PIECES = stage1_pieces
    stage1_feature_module = importlib.reload(halfka_v2)
    stage1_feature_set = feature_set.FeatureSet(
        [stage1_feature_module.FactorizedFeatures()]
    )
    stage1_nonfactorized_set = feature_set.FeatureSet(
        [stage1_feature_module.Features()]
    )

    stage1_planes = stage1_feature_module.NUM_PLANES_REAL
    expected_stage1_rows = 47 * BOARD_SQUARES * KING_SQUARES
    if stage1_planes != 47 or stage1_feature_set.num_real_features != expected_stage1_rows:
        raise ValueError(
            f"Unexpected Stage 1 HalfKAv2 dimensions: planes={stage1_planes}, "
            f"features={stage1_feature_set.num_real_features}"
        )
    if stage1_nonfactorized_set.num_real_features != expected_stage1_rows:
        raise ValueError("Stage 1 non-factorized and factorized real feature dimensions disagree")
    if stage0_feature_set.hash != stage1_feature_set.hash:
        raise ValueError("Stage 0 and Stage 1 HalfKAv2 feature hashes differ")
    if stage0_feature_set.num_psqt_buckets != stage1_feature_set.num_psqt_buckets:
        raise ValueError("Stage 0 and Stage 1 PSQT bucket counts differ")
    if stage0_feature_set.num_ls_buckets != stage1_feature_set.num_ls_buckets:
        raise ValueError("Stage 0 and Stage 1 layer-stack bucket counts differ")

    target_model = model_module.NNUE(stage1_feature_set, lambda_=0.5)
    source_weight = source_model.input.weight.detach().cpu()
    target_weight = target_model.input.weight.detach().cpu()
    if tuple(source_weight.shape) != (stage0_rows, FT_OUTPUTS):
        raise ValueError(
            f"Unexpected Stage 0 input weight shape: {tuple(source_weight.shape)}; "
            f"expected {(stage0_rows, FT_OUTPUTS)}"
        )
    if tuple(target_weight.shape) != (
        stage1_feature_set.num_features,
        FT_OUTPUTS,
    ):
        raise ValueError(
            f"Unexpected Stage 1 input weight shape: {tuple(target_weight.shape)}"
        )
    if tuple(source_model.input.bias.shape) != (FT_OUTPUTS,):
        raise ValueError("Unexpected Stage 0 input bias shape")
    if tuple(target_model.input.bias.shape) != (FT_OUTPUTS,):
        raise ValueError("Unexpected Stage 1 input bias shape")

    plane_mapping = build_plane_mapping()
    target_weight.zero_()  # This also leaves all factorizer-only rows at zero.
    squares = torch.arange(BOARD_SQUARES, dtype=torch.long)
    for target_plane, source_plane in plane_mapping.items():
        for king_square in range(KING_SQUARES):
            source_indices = (
                king_square * stage0_planes * BOARD_SQUARES
                + source_plane * BOARD_SQUARES
                + squares
            )
            target_indices = (
                king_square * stage1_planes * BOARD_SQUARES
                + target_plane * BOARD_SQUARES
                + squares
            )
            target_weight[target_indices] = source_weight[source_indices]

    with torch.no_grad():
        target_model.input.weight.copy_(target_weight)
        target_model.input.bias.copy_(source_model.input.bias.detach().cpu())
        target_model.lambda_ = 0.5
        for layer_name in ("l1", "l1_fact", "l2", "output"):
            source_layer = getattr(source_model.layer_stacks, layer_name)
            target_layer = getattr(target_model.layer_stacks, layer_name)
            for parameter_name in ("weight", "bias"):
                source_parameter = getattr(source_layer, parameter_name, None)
                target_parameter = getattr(target_layer, parameter_name, None)
                if source_parameter is None and target_parameter is None:
                    continue
                if source_parameter is None or target_parameter is None:
                    raise ValueError(
                        f"Layer parameter mismatch: {layer_name}.{parameter_name}"
                    )
                if source_parameter.shape != target_parameter.shape:
                    raise ValueError(
                        f"Layer shape mismatch for {layer_name}.{parameter_name}: "
                        f"{tuple(source_parameter.shape)} vs {tuple(target_parameter.shape)}"
                    )
                target_parameter.copy_(source_parameter.detach().cpu())

    # Verify that factor coalescing returns exactly the copied/analogical rows.
    coalesced = model_module.coalesce_ft_weights(target_model, target_model.input).detach().cpu()
    if tuple(coalesced.shape) != (expected_stage1_rows, FT_OUTPUTS):
        raise ValueError(f"Unexpected coalesced Stage 1 shape: {tuple(coalesced.shape)}")
    for target_plane, source_plane in plane_mapping.items():
        for king_square in (0, 17, 63):
            source_begin = king_square * stage0_planes * BOARD_SQUARES + source_plane * BOARD_SQUARES
            target_begin = king_square * stage1_planes * BOARD_SQUARES + target_plane * BOARD_SQUARES
            if not torch.equal(
                coalesced[target_begin:target_begin + BOARD_SQUARES],
                source_weight[source_begin:source_begin + BOARD_SQUARES],
            ):
                raise AssertionError(
                    f"Feature transfer mismatch for target plane {target_plane}, "
                    f"source plane {source_plane}, king bucket {king_square}"
                )

    target_model.cpu().eval()
    writer = serialize_module.NNUEWriter(
        target_model,
        description=(
            "AugChess Stage 1 initialization transferred from Stage 0 NNUE. "
            "Shared piece planes are preserved; Stage 1 planes use movement analogues."
        ),
    )
    target_network.parent.mkdir(parents=True, exist_ok=True)
    temporary_network = target_network.with_suffix(target_network.suffix + ".tmp")
    temporary_network.write_bytes(writer.buf)

    # Load the emitted file with the Stage 1 non-factorized schema, then reserialize
    # it. Exact byte equality validates the 24-type feature-transformer layout.
    with temporary_network.open("rb") as handle:
        stage1_reader = serialize_module.NNUEReader(handle, stage1_nonfactorized_set)
        if handle.tell() != temporary_network.stat().st_size:
            temporary_network.unlink(missing_ok=True)
            raise ValueError("Stage 1 transferred NNUE contains unparsed bytes")
        roundtrip = serialize_module.NNUEWriter(
            stage1_reader.model,
            description=(
                "AugChess Stage 1 initialization transferred from Stage 0 NNUE. "
                "Shared piece planes are preserved; Stage 1 planes use movement analogues."
            ),
        )
    if bytes(roundtrip.buf) != temporary_network.read_bytes():
        temporary_network.unlink(missing_ok=True)
        raise AssertionError("Stage 1 transferred NNUE serialization round-trip differs")
    os.replace(temporary_network, target_network)

    mapping = build_plane_mapping()
    manifest = {
        "schema": 1,
        "source_network": str(source_network),
        "source_sha256": source_sha256,
        "target_network": str(target_network),
        "target_sha256": sha256_file(target_network),
        "source_piece_types": 16,
        "target_piece_types": 24,
        "source_real_planes": stage0_planes,
        "target_real_planes": stage1_planes,
        "target_to_source_plane": {str(k): v for k, v in sorted(mapping.items())},
        "new_piece_initializers": {
            "Berolina Pawn": "Pawn",
            "Monsignor": "Bishop",
            "Cannon": "Rook",
            "Unicorn": "Knight",
            "Herald": "Rook",
            "Cardinal": "Bishop",
            "Prime Minister": "Queen",
            "Hook": "Rook",
        },
        "factorizer_only_rows": "zero",
        "lambda": 0.5,
        "roundtrip_identical": True,
    }
    manifest_path = target_network.with_suffix(target_network.suffix + ".transfer.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("training_data/stage0/augmentchess-stage0.nnue"),
        help="Trained Stage 0 NNUE (.nnue)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("training_data/stage1/initialization/augmentchess-stage1-from-stage0.nnue"),
    )
    parser.add_argument(
        "--trainer-dir",
        type=Path,
        default=Path("build/variant-nnue-pytorch-stage1"),
    )
    parser.add_argument(
        "--stage0-config",
        type=Path,
        default=Path("variants/augmentchess_stage0_nnue.ini"),
    )
    parser.add_argument(
        "--stage1-config",
        type=Path,
        default=Path("variants/augmentchess_stage1_nnue.ini"),
    )
    args = parser.parse_args()

    def resolve(path: Path) -> Path:
        return path.resolve() if path.is_absolute() else (root / path).resolve()

    source = resolve(args.source)
    output = resolve(args.output)
    trainer_dir = resolve(args.trainer_dir)
    stage0_config = resolve(args.stage0_config)
    stage1_config = resolve(args.stage1_config)

    manifest = transfer_network(
        source, output, trainer_dir, stage0_config, stage1_config
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
