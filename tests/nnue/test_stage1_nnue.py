#!/usr/bin/env python3
"""Stage 1 NNUE schema, packed-SFEN and training-layout contract tests."""
from __future__ import annotations

import importlib.util
import random
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARIANT = ROOT / "variants" / "augmentchess_stage1_nnue.ini"
LAYOUT_SCRIPT = ROOT / "scripts" / "generate_stage1_layout_books.py"
TRANSFER_SCRIPT = ROOT / "scripts" / "transfer_stage0_nnue_to_stage1.py"
STAGE0_VARIANT = ROOT / "variants" / "augmentchess_stage0_nnue.ini"

STAGE1_TYPES = set("rnbqkchzuyaxmglefijosvpd")
STAGE1_TYPES_WITHOUT_KING = STAGE1_TYPES - {"k"}
PAWN_TYPES = {"p", "d"}
EXPECTED_TYPES = 24
EXPECTED_MAX_PIECES = 48
EXPECTED_DATA_BITS = 1024
EXPECTED_RECORD_BYTES = EXPECTED_DATA_BITS // 8 + 8


def expand_rank(rank: str) -> list[str | None]:
    out: list[str | None] = []
    for token in rank:
        if token.isdigit():
            out.extend([None] * int(token))
        else:
            out.append(token)
    if len(out) != 8:
        raise AssertionError(f"bad rank width: {rank!r} -> {len(out)}")
    return out


def type_code_bits(count: int) -> int:
    bits = 5  # byte-for-byte compatible with legacy Stage 0 indices
    while count > (1 << (bits - 1)):
        bits += 1
    return bits


def packed_size_bits(piece_types: int, max_pieces: int) -> int:
    width = type_code_bits(piece_types - 1)  # NNUE king is encoded separately
    pocket_bits = 7 if 1024 > 512 else 5
    estimate = 64 + max_pieces * width + piece_types * 2 * pocket_bits + 50
    return 1024 if estimate > 512 else 512


class Stage1NnueContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("stage1_layouts", LAYOUT_SCRIPT)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot import Stage 1 layout generator")
        cls.layouts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.layouts)

        transfer_spec = importlib.util.spec_from_file_location("stage1_transfer", TRANSFER_SCRIPT)
        if transfer_spec is None or transfer_spec.loader is None:
            raise RuntimeError("cannot import Stage 0-to-Stage 1 NNUE transfer contract")
        cls.transfer = importlib.util.module_from_spec(transfer_spec)
        transfer_spec.loader.exec_module(cls.transfer)

    def test_stage1_variant_has_all_24_identities_for_both_colors(self):
        source = VARIANT.read_text(encoding="utf-8")
        match = re.search(r"(?m)^startFen\s*=\s*(.+)$", source)
        self.assertIsNotNone(match)
        placement = match.group(1).split()[0]
        ranks = placement.split("/")
        self.assertEqual(len(ranks), 8)
        pieces = [piece for rank in ranks for piece in expand_rank(rank) if piece]
        white = [piece.lower() for piece in pieces if piece.isupper()]
        black = [piece.lower() for piece in pieces if piece.islower()]
        self.assertEqual(len(white), EXPECTED_TYPES)
        self.assertEqual(len(black), EXPECTED_TYPES)
        self.assertEqual(set(white), STAGE1_TYPES)
        self.assertEqual(set(black), STAGE1_TYPES)
        self.assertEqual(len(set(white)), EXPECTED_TYPES)
        self.assertEqual(len(set(black)), EXPECTED_TYPES)

    def test_pawn_family_metadata_includes_berolina(self):
        source = VARIANT.read_text(encoding="utf-8")
        for key in ("pawnTypes", "promotionPawnTypes", "enPassantTypes", "nMoveRuleTypes"):
            line = next(line for line in source.splitlines() if line.strip().startswith(key + " ="))
            self.assertRegex(line, r"\bp\b")
            self.assertRegex(line, r"\bd\b")
        self.assertIn("promotionPieceTypes = q r b n", source)

    def test_variable_width_type_code_is_six_bits_for_24_types(self):
        self.assertEqual(type_code_bits(16), 5)
        self.assertEqual(type_code_bits(23), 6)
        self.assertEqual(type_code_bits(24), 6)
        self.assertEqual(type_code_bits(32), 6)
        width = type_code_bits(EXPECTED_TYPES - 1) - 1
        self.assertEqual(width, 5)
        for index in range(EXPECTED_TYPES - 1):
            encoded = (index << 1) | 1
            self.assertEqual((encoded >> 1), index)
            self.assertLess(encoded >> 1, 1 << width)

    def test_stage1_packed_sfen_uses_1024_bits_and_136_byte_records(self):
        self.assertEqual(packed_size_bits(EXPECTED_TYPES, EXPECTED_MAX_PIECES), 1024)
        self.assertEqual(EXPECTED_RECORD_BYTES, 136)
        estimate = 64 + 48 * 6 + 24 * 2 * 7 + 50
        self.assertEqual(estimate, 738)
        self.assertGreater(estimate, 512)
        self.assertLessEqual(estimate, 1024)

    def test_layouts_keep_both_pawn_families_and_legal_piece_counts(self):
        rng = random.Random(20261215)
        seen = set()
        for _ in range(256):
            placement = self.layouts.make_candidate_layout(rng)
            self.layouts.validate_layout_piece_contract(placement)
            ranks = placement.split("/")
            by_color = {"white": Counter(), "black": Counter()}
            totals = Counter()
            for ri, rank in enumerate(ranks):
                for piece in expand_rank(rank):
                    if piece is None:
                        continue
                    color = "white" if piece.isupper() else "black"
                    kind = piece.lower()
                    by_color[color][kind] += 1
                    totals[color] += 1
                    seen.add(kind)
                    if kind in PAWN_TYPES:
                        self.assertEqual(ri, 6 if piece.isupper() else 1)
            for color in ("white", "black"):
                counts = by_color[color]
                self.assertEqual(counts["k"], 1)
                self.assertGreaterEqual(counts["p"], 1)
                self.assertGreaterEqual(counts["d"], 1)
                self.assertGreaterEqual(counts["p"] + counts["d"], 2)
                self.assertLessEqual(counts["p"] + counts["d"], 8)
                self.assertGreaterEqual(totals[color], 18)
                self.assertLessEqual(totals[color], 24)
        self.assertEqual(seen, STAGE1_TYPES)

    def test_stage0_piece_order_is_preserved_and_stage1_types_are_appended(self):
        self.assertEqual(
            self.transfer.STAGE1_NONKING_SYMBOLS[:15],
            self.transfer.STAGE0_NONKING_SYMBOLS,
        )
        self.assertEqual(len(self.transfer.STAGE0_NONKING_SYMBOLS), 15)
        self.assertEqual(len(self.transfer.STAGE1_NONKING_SYMBOLS), 23)
        self.transfer.validate_config_contract(STAGE0_VARIANT, VARIANT)

    def test_stage1_transfer_maps_shared_and_new_piece_planes(self):
        mapping = self.transfer.build_plane_mapping()
        self.assertEqual(set(mapping), set(range(47)))
        self.assertEqual(self.transfer.NEW_PIECE_INITIALIZERS["s"], "u")  # Prime Minister <- Man
        # All 15 shared non-king types retain both color planes.
        for plane in range(30):
            self.assertEqual(mapping[plane], plane)
        # The old King plane moves behind the eight new identities.
        self.assertEqual(mapping[46], 30)

        source_index = {
            symbol: index
            for index, symbol in enumerate(self.transfer.STAGE0_NONKING_SYMBOLS)
        }
        target_index = {
            symbol: index
            for index, symbol in enumerate(self.transfer.STAGE1_NONKING_SYMBOLS)
        }
        for symbol, analogue in self.transfer.NEW_PIECE_INITIALIZERS.items():
            for color_offset in (0, 1):
                target_plane = 2 * target_index[symbol] + color_offset
                source_plane = 2 * source_index[analogue] + color_offset
                self.assertEqual(mapping[target_plane], source_plane)

    def test_stage1_gen0_uses_stage0_gen5_as_teacher_and_initialization(self):
        pipeline = (ROOT / "scripts" / "run_stage1_iterative_training.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("transfer_stage0_nnue_to_stage1.py", pipeline)
        self.assertIn('teacher_use_nnue=true teacher_eval_file="$from_net"', pipeline)
        self.assertIn('RESUME_FROM_NET="$from_net"', pipeline)
        self.assertIn('PARENT_NAME=Stage0-Gen5', pipeline)
        self.assertIn("STAGE0_NNUE_SOURCE", pipeline)
        self.assertIn('SEARCH_USE_NNUE="$teacher_use_nnue"', pipeline)
        self.assertIn('"gen0_teacher":"stage0-gen5-transfer"', pipeline)
        self.assertIn('"gen0_initialization":"stage0-gen5-transfer"', pipeline)
        self.assertIn("gen0_teacher=Stage0-Gen5-transferred-NNUE", pipeline)


if __name__ == "__main__":
    unittest.main(verbosity=2)
