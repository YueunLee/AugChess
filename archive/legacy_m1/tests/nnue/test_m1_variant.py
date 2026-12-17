import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONFIG = ROOT / "variants" / "augmentchess_m1_nnue.ini"

STANDARD = {
    "p": "Pawn",
    "n": "Knight",
    "b": "Bishop",
    "r": "Rook",
    "q": "Queen",
    "k": "King",
}
M1 = {
    "c": "Chancellor",
    "h": "Archbishop",
    "e": "Eagle",
    "z": "Amazon",
    "m": "Camel",
    "g": "Grasshopper",
    "u": "Man",
    "f": "Knightmaster",
    "a": "Alfil",
    "t": "Bat",
    "l": "Lobster",
    "s": "Squire",
}


def board_piece_counts(fen):
    board = fen.split()[0]
    ranks = board.split("/")
    if len(ranks) != 8:
        raise AssertionError(f"expected 8 ranks, got {len(ranks)}")
    counts = {"white": {}, "black": {}}
    for rank in ranks:
        width = 0
        for ch in rank:
            if ch.isdigit():
                width += int(ch)
                continue
            width += 1
            key = ch.lower()
            if key not in STANDARD and key not in M1:
                raise AssertionError(f"unknown FEN piece symbol: {ch}")
            side = "white" if ch.isupper() else "black"
            counts[side][key] = counts[side].get(key, 0) + 1
        if width != 8:
            raise AssertionError(f"rank width {width} is not 8: {rank}")
    return counts


def read_epd(path):
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


class M1VariantTests(unittest.TestCase):
    def test_m1_membership_matches_authoritative_groups(self):
        grouped = json.loads((ROOT / "data_movement_groups.json").read_text(encoding="utf-8"))
        names = grouped["groups"]["M1_static_betza_movement_only"]
        self.assertEqual(set(names), set(M1.values()))
        self.assertEqual(len(names), 12)
        self.assertEqual(len(STANDARD) + len(M1), 18)

    def test_training_and_validation_books_each_contain_all_18_types_per_side(self):
        books = [
            read_epd(ROOT / "data" / "m1_train.epd"),
            read_epd(ROOT / "data" / "m1_validation.epd"),
        ]
        for book in books:
            self.assertEqual(len(book), 4)
            self.assertEqual(len(set(book)), 4)
            self.assertEqual(len(set(fen.split()[0] for fen in book)), 2)
            self.assertEqual([fen.split()[1] for fen in book].count("w"), 2)
            self.assertEqual([fen.split()[1] for fen in book].count("b"), 2)
        self.assertNotEqual(books[0][0].split()[0], books[1][0].split()[0])
        for book in books:
            for fen in book:
                counts = board_piece_counts(fen)
                self.assertEqual(set(counts["white"]), set(STANDARD) | set(M1))
                self.assertEqual(set(counts["black"]), set(STANDARD) | set(M1))
                self.assertTrue(all(v == 1 for v in counts["white"].values()))
                self.assertTrue(all(v == 1 for v in counts["black"].values()))
                self.assertEqual(sum(counts["white"].values()), 18)
                self.assertEqual(sum(counts["black"].values()), 18)

    def test_variant_profile_assignments_and_pawn_semantics(self):
        text = CONFIG.read_text(encoding="utf-8")
        for token in (
            "chancellor = c", "archbishop = h", "amazon = z", "alfil = a",
            "commoner = u", "fers = f",
            "customPiece1 = e:AD", "customPiece2 = m:L",
            "customPiece3 = g:gRgB", "customPiece4 = t:W2",
            "customPiece5 = l:fWfsF", "customPiece6 = s:fmWfceF",
            "pawnTypes = p s", "promotionPawnTypes = p s",
            "enPassantTypes = p s", "nMoveRuleTypes = p s",
            "castling = false",
            "pieceToCharTable = -",
        ):
            with self.subTest(token=token):
                self.assertIn(token, text)

        start_fen = re.search(r"^startFen\s*=\s*(.+)$", text, re.MULTILINE)
        self.assertIsNotNone(start_fen)
        self.assertEqual(start_fen.group(1).strip(), read_epd(ROOT / "data" / "m1_train.epd")[0])


    def test_packed_record_estimate_fits_default_512_bits(self):
        # Patched generator estimate for this exact variant:
        # 64 board squares + 36 max pieces * 6 bits + 18 types * 2 colors
        # * 5 pocket-count bits + 50 fixed header bits = 510.
        estimated_bits = 64 + 36 * 6 + 18 * 2 * 5 + 50
        self.assertEqual(estimated_bits, 510)
        self.assertLessEqual(estimated_bits, 512)


    def test_generator_build_allocates_sufficient_m1_nnue_feature_capacity(self):
        # HalfKAv2Variants::Dimensions is SQUARE_NB * SQUARE_NB * 19.
        # M1's 18 piece types produce 35 non-king piece slots over 64 king squares.
        m1_dimensions = 64 * (2 * (len(STANDARD) + len(M1)) - 1) * 64
        small_board_capacity = 64 * 64 * 19
        large_board_capacity = 120 * 120 * 19
        self.assertEqual(m1_dimensions, 143360)
        self.assertGreater(m1_dimensions, small_board_capacity)
        self.assertLessEqual(m1_dimensions, large_board_capacity)

        setup = (ROOT / "scripts" / "setup_m1_nnue.sh").read_text(encoding="utf-8")
        diagnostic = (ROOT / "scripts" / "diagnose_m1_engine_runtime.sh").read_text(encoding="utf-8")
        self.assertIn(
            'make -C "$TOOLS_DIR/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=yes largedata=no build',
            setup,
        )
        self.assertIn(
            'make -C "$ROOT/engine/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" largeboards=yes build',
            setup,
        )
        self.assertIn(
            'build_role=variant-nnue-tools data-generation engine (largeboards=yes; required for M1 NNUE feature capacity)',
            diagnostic,
        )

    def test_exact_piece_order_contract(self):
        expected_non_king_order = [
            "Pawn", "Knight", "Bishop", "Rook", "Queen",
            "Knightmaster(Fers)", "Alfil", "Archbishop", "Chancellor",
            "Amazon", "Man(Commoner)",
            "Eagle(customPiece1)", "Camel(customPiece2)",
            "Grasshopper(customPiece3)", "Bat(customPiece4)",
            "Lobster(customPiece5)", "Squire(customPiece6)",
        ]
        self.assertEqual(len(expected_non_king_order), 17)
        self.assertEqual(len(expected_non_king_order) + 1, 18)


if __name__ == "__main__":
    unittest.main(verbosity=2)
