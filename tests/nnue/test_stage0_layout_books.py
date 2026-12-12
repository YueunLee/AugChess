#!/usr/bin/env python3
from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_stage0_layout_books import (  # noqa: E402
    ALL_TYPES,
    NON_PAWN_TYPES,
    canonical_layout,
    layout_fens,
    make_candidate_layout,
    mirror_placement,
    validate_layout_piece_contract,
)


class Stage0LayoutBookTests(unittest.TestCase):
    def test_piece_contract(self):
        self.assertEqual(len(ALL_TYPES), 16)
        self.assertEqual(len(NON_PAWN_TYPES), 15)
        self.assertEqual(len(set(NON_PAWN_TYPES)), 15)
        for seed in range(100):
            placement = make_candidate_layout(random.Random(seed))
            validate_layout_piece_contract(placement)
            fens = layout_fens(placement)
            self.assertEqual(len(fens), 4)
            self.assertEqual({fen.split()[1] for fen in fens}, {"w", "b"})

    def test_horizontal_mirror_and_canonicalization(self):
        placement = make_candidate_layout(random.Random(20261212))
        self.assertEqual(mirror_placement(mirror_placement(placement)), placement)
        self.assertEqual(
            canonical_layout(placement),
            canonical_layout(mirror_placement(placement)),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
