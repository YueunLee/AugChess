#!/usr/bin/env python3
from __future__ import annotations

import random
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_stage0_layout_books import (  # noqa: E402
    ALL_TYPES,
    NON_PAWN_TYPES,
    canonical_layout,
    compress_rank,
    layout_fens,
    make_candidate_layout,
    mirror_placement,
    validate_layout_piece_contract,
)


def piece_counts(placement: str):
    counts = {"white": Counter(), "black": Counter()}
    for rank in placement.split("/"):
        for char in rank:
            if char.isdigit():
                continue
            counts["white" if char.isupper() else "black"][char.lower()] += 1
    return counts


class Stage0LayoutBookTests(unittest.TestCase):
    def test_piece_contract_and_population_diversity(self):
        self.assertEqual(len(ALL_TYPES), 16)
        self.assertEqual(len(NON_PAWN_TYPES), 15)
        self.assertEqual(len(set(NON_PAWN_TYPES)), 15)

        layouts = set()
        pawn_counts = set()
        total_counts = set()
        saw_duplicate_non_pawn = False
        for seed in range(1000):
            placement = make_candidate_layout(random.Random(seed))
            validate_layout_piece_contract(placement)
            layouts.add(canonical_layout(placement))
            counts = piece_counts(placement)
            for color in ("white", "black"):
                self.assertEqual(counts[color]["k"], 1)
                self.assertGreaterEqual(counts[color]["p"], 2)
                self.assertLessEqual(counts[color]["p"], 8)
                total = sum(counts[color].values())
                self.assertGreaterEqual(total, 12)
                self.assertLessEqual(total, 16)
                pawn_counts.add(counts[color]["p"])
                total_counts.add(total)
                non_pawn_types = [
                    number for piece, number in counts[color].items()
                    if piece not in ("k", "p")
                ]
                saw_duplicate_non_pawn |= any(number > 1 for number in non_pawn_types)

            fens = layout_fens(placement)
            self.assertEqual(len(fens), 4)
            self.assertEqual({fen.split()[1] for fen in fens}, {"w", "b"})

        self.assertEqual(len(layouts), 1000)
        self.assertTrue(saw_duplicate_non_pawn)
        self.assertGreaterEqual(len(pawn_counts), 4)
        self.assertGreaterEqual(len(total_counts), 4)

    def test_horizontal_mirror_and_canonicalization(self):
        placement = make_candidate_layout(random.Random(20261212))
        self.assertEqual(mirror_placement(mirror_placement(placement)), placement)
        self.assertEqual(
            canonical_layout(placement),
            canonical_layout(mirror_placement(placement)),
        )

    def test_contract_rejects_missing_king(self):
        placement = make_candidate_layout(random.Random(17))
        ranks = placement.split("/")
        king_rank = next(i for i, rank in enumerate(ranks) if "k" in rank)
        expanded = []
        for symbol in ranks[king_rank]:
            if symbol.isdigit():
                expanded.extend([None] * int(symbol))
            else:
                expanded.append(symbol)
        expanded[expanded.index("k")] = None
        ranks[king_rank] = compress_rank(expanded)
        with self.assertRaises(ValueError):
            validate_layout_piece_contract("/".join(ranks))


if __name__ == "__main__":
    unittest.main(verbosity=2)
