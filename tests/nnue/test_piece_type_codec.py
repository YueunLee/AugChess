import importlib.util
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "extend_nnue_piece_types.py"
spec = importlib.util.spec_from_file_location("extend_nnue_piece_types", SCRIPT)
codec = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = codec
spec.loader.exec_module(codec)


class PieceTypeCodecTests(unittest.TestCase):
    def test_width_boundaries(self):
        expected = {0: 5, 1: 5, 15: 5, 16: 5, 17: 6, 32: 6, 33: 7, 64: 7}
        for count, bits in expected.items():
            with self.subTest(count=count):
                self.assertEqual(codec.code_bits(count), bits)

    def test_legacy_codes_are_unchanged(self):
        for one_based_type in range(1, 17):
            code, bits = codec.encode(one_based_type - 1, 16)
            self.assertEqual(bits, 5)
            self.assertEqual(code, ((one_based_type - 1) << 1) | 1)

    def test_round_trip_all_indices(self):
        for count in (1, 5, 15, 16, 17, 18, 20, 27, 32, 33, 64):
            with self.subTest(count=count):
                codes = set()
                for index in range(count):
                    code, bits = codec.encode(index, count)
                    self.assertEqual(codec.decode(code, bits, count), index)
                    self.assertNotIn((code, bits), codes)
                    codes.add((code, bits))

    def test_invalid_indices_rejected(self):
        with self.assertRaises(ValueError):
            codec.encode(0, 0)
        with self.assertRaises(ValueError):
            codec.encode(4, 4)
        with self.assertRaises(ValueError):
            codec.decode(0, 5, 10)

    def test_exhaustive_piece_groups(self):
        data = json.loads((ROOT / "data_movement_groups.json").read_text(encoding="utf-8"))
        groups = data["groups"]
        flattened = [name for members in groups.values() for name in members]
        self.assertEqual(len(flattened), 75)
        self.assertEqual(len(set(flattened)), 75)
        self.assertEqual(len(groups["M1_static_betza_movement_only"]), 12)
        self.assertEqual(len(groups["M2_special_destination_or_pawn_semantics"]), 2)
        self.assertEqual(len(groups["M3_custom_path_or_jump_capture"]), 7)
        others = sum(len(groups[k]) for k in groups if k.startswith("other_"))
        self.assertEqual(others, 54)
        self.assertNotIn("Don Quixote", groups["M1_static_betza_movement_only"])
        self.assertNotIn("Campfire", groups["M1_static_betza_movement_only"])
        self.assertIn("Don Quixote", groups["other_state_memory_aura_or_turn_effect"])
        self.assertIn("Campfire", groups["other_state_memory_aura_or_turn_effect"])

    def test_checker_promotion_rule_is_recorded(self):
        data = json.loads((ROOT / "data_movement_groups.json").read_text(encoding="utf-8"))
        self.assertIn("Checker King", data["user_confirmed_rules"]["Checker"])


    def test_patch_targets_accept_expected_source_layout(self):
        packer = """
    struct HuffmanedPiece { int code; int bits; };
    constexpr HuffmanedPiece huffman_table[] = { {0,1}, {1,5} };

    void SfenPacker::write_board_piece_to_stream(const Position& pos, Piece pc)
    {
        PieceType pr = PieceType(pc == NO_PIECE ? NO_PIECE_TYPE : pos.variant()->pieceIndex[type_of(pc)] + 1);
        auto c = huffman_table[pr];
        stream.write_n_bit(c.code, c.bits);
        if (pc == NO_PIECE) return;
        stream.write_one_bit(color_of(pc));
    }

    Piece SfenPacker::read_board_piece_from_stream(const Position& pos)
    {
        PieceType pr = NO_PIECE_TYPE;
        int code = 0, bits = 0;
        while (true) { code |= stream.read_one_bit() << bits; ++bits; }
    }

                if (stream.get_cursor()> 512)
                    return 1;

    int set_from_packed_sfen(
"""
        out = codec.patch_tools_packer(packer)
        self.assertIn("piece_type_code_bits", out)
        self.assertNotIn("huffman_table", out)
        self.assertIn("stream.get_cursor() > DATA_SIZE", out)

        uci = """
    const int dataSize = (v->maxFile + 1) * (v->maxRank + 1) + v->nnueMaxPieces * 5
                        + popcount(v->pieceTypes) * 2 * 5 + 50 > 512 ? 1024 : 512;
"""
        out = codec.patch_tools_uci(uci)
        self.assertIn("pieceTypeCodeBits", out)

        trainer = """
#ifndef HAS_KING
#define HAS_KING (KING_SQUARES > 1)
#endif
        struct HuffmanedPiece { int code; int bits; };
        constexpr HuffmanedPiece huffman_table[] = { {0,1}, {1,5} };
        // Class for compressing/decompressing sfen
        struct SfenPacker
        {
            // Read one board piece from stream
            [[nodiscard]] chess::Piece read_board_piece_from_stream()
            {
                int pr = 0, code = 0, bits = 0;
                while (true) { code |= stream.read_one_bit() << bits; ++bits; }
            }
        };


        [[nodiscard]] inline chess::Position pos_from_packed_sfen
"""
        out = codec.patch_trainer(trainer)
        self.assertIn("PIECE_TYPE_CODE_BITS", out)
        self.assertNotIn("huffman_table", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
