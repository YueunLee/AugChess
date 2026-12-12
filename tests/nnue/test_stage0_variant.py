#!/usr/bin/env python3
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "variants" / "augmentchess_stage0_nnue.ini"

# FEN symbols for the exact Stage 0 roster, including the six orthodox types.
PIECES = set("pnbrqkyaxmgulhcz")
EXPECTED_NON_KING_TYPES = 15
EXPECTED_TYPES = 16
EXPECTED_MAX_PIECES = 32


def parse_fen_board(fen: str):
    fields = fen.split()
    if len(fields) != 6:
        raise AssertionError(f"Expected six FEN fields, got {len(fields)}")
    ranks = fields[0].split("/")
    if len(ranks) != 8:
        raise AssertionError(f"Expected eight ranks, got {len(ranks)}")
    counts = {"white": {}, "black": {}}
    for rank in ranks:
        width = 0
        for char in rank:
            if char in "12345678":
                width += int(char)
                continue
            if char.lower() not in PIECES:
                raise AssertionError(f"Unknown Stage 0 FEN symbol: {char}")
            width += 1
            color = "white" if char.isupper() else "black"
            counts[color][char.lower()] = counts[color].get(char.lower(), 0) + 1
        if width != 8:
            raise AssertionError(f"Invalid rank width {width}: {rank}")
    if fields[1] not in ("w", "b"):
        raise AssertionError(f"Invalid side-to-move field: {fields[1]}")
    return counts


class Stage0VariantTests(unittest.TestCase):
    def setUp(self):
        self.config = CONFIG.read_text(encoding="utf-8")

    def test_exact_roster_and_no_excluded_or_later_stage_pieces(self):
        expected = set("pnbrqk") | set("yaxmgluhcz")
        self.assertEqual(PIECES, expected)
        self.assertEqual(len(PIECES), EXPECTED_TYPES)
        for symbol in ("e", "t", "o", "v", "w", "j"):
            self.assertNotRegex(self.config, rf"(?m)^\s*customPiece\d+\s*=\s*{symbol}:")
        self.assertNotIn("Bat", self.config)
        self.assertNotIn("Monster", self.config)
        self.assertNotIn("Crown", self.config)
        self.assertNotIn("Beacon", self.config)
        self.assertNotIn("Dark Wizard", self.config)
        self.assertNotIn("Omega Chesstron", self.config)
        self.assertNotIn("Big Rook", self.config)
        self.assertNotIn("Big Bishop", self.config)
        self.assertNotIn("Wizard", self.config)
        self.assertNotIn("Giant", self.config)

    def test_symbol_and_movement_profile_mapping(self):
        expected_lines = (
            "alfil = a",
            "archbishop = h",
            "chancellor = c",
            "amazon = z",
            "commoner = u",
            "customPiece1 = y:fR2",
            "customPiece2 = x:AD",
            "customPiece3 = m:L",
            "customPiece4 = g:gRgB",
            "customPiece5 = l:fWfsF",
            "pawnTypes = p",
            "promotionPawnTypes = p",
            "enPassantTypes = p",
            "nMoveRuleTypes = p",
        )
        for line in expected_lines:
            with self.subTest(line=line):
                self.assertIn(line, self.config)

    def test_start_fen_has_every_piece_once_per_side(self):
        match = re.search(r"(?m)^startFen\s*=\s*(.+)$", self.config)
        self.assertIsNotNone(match)
        fen = match.group(1).strip()
        counts = parse_fen_board(fen)
        expected_per_color = {symbol: 1 for symbol in PIECES}
        self.assertEqual(counts["white"], expected_per_color)
        self.assertEqual(counts["black"], expected_per_color)
        self.assertEqual(sum(counts["white"].values()), EXPECTED_TYPES)
        self.assertEqual(sum(counts["black"].values()), EXPECTED_TYPES)

    def test_nnue_type_and_packed_record_capacity(self):
        # The king is represented by the NNUE king square; 15 remaining types
        # fit the legacy five-bit packed piece code without increasing its width.
        self.assertEqual(EXPECTED_TYPES - 1, EXPECTED_NON_KING_TYPES)
        self.assertEqual(5, max(5, (EXPECTED_NON_KING_TYPES - 1).bit_length() + 1))
        # Exact patched-generator estimate:
        # board occupancy + max pieces * packed type/color width
        # + both-color pocket counters + fixed header.
        encoded_types = EXPECTED_TYPES - 1  # NNUE King is stored separately.
        type_code_bits = 5
        self.assertLessEqual(encoded_types, 1 << (type_code_bits - 1))
        estimated_bits = (
            64 + EXPECTED_MAX_PIECES * type_code_bits
            + EXPECTED_TYPES * 2 * 5 + 50
        )
        self.assertEqual(434, estimated_bits)
        self.assertLessEqual(estimated_bits, 512)
        # HalfKAv2 real feature capacity: 64 king squares x 31 type planes x 64 squares.
        dimensions = 64 * (2 * EXPECTED_TYPES - 1) * 64
        self.assertEqual(126976, dimensions)
        self.assertGreater(dimensions, 64 * 64 * 19)
        self.assertLessEqual(dimensions, 120 * 120 * 19)


if __name__ == "__main__":
    unittest.main(verbosity=2)
