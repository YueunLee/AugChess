from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from analyze_stage0_training_bin import decode_record, to_fen


def make_stage0_record() -> bytes:
    bits: list[int] = []

    def write(value: int, width: int) -> None:
        bits.extend((value >> index) & 1 for index in range(width))

    # Side to move, white king e1, black king e8.
    write(0, 1)
    write(4, 7)
    write(60, 7)
    # The 8x8 board is encoded rank 8 to rank 1, file a to h.
    pieces = {
        12: (0, 0),  # white pawn e2
        52: (0, 1),  # black pawn e7
    }
    for square in range(63, -1, -1):
        if square in (4, 60):
            continue
        piece = pieces.get(square)
        if piece is None:
            write(0, 1)
        else:
            piece_type, color = piece
            write(1, 1)
            write(piece_type, 4)
            write(color, 1)

    # Stage 0's 16 configured piece types (including the NNUE king),
    # two colors, five-bit pocket counters; all must be zero.
    for _ in range(32):
        write(0, 5)
    write(0, 4)  # castling
    write(0, 1)  # no en-passant square
    write(0, 6)  # rule50 low bits
    write(1, 8)  # fullmove low byte
    write(0, 8)  # fullmove high byte
    write(0, 1)  # rule50 high bit
    bits.extend([0] * (512 - len(bits)))
    packed = bytearray(64)
    for index, value in enumerate(bits):
        if value:
            packed[index // 8] |= 1 << (index % 8)

    # PackedSfenValue tail: score, move, game ply, game result, padding.
    return bytes(packed) + struct.pack("<hHHbB", 123, 0x1234, 3, 1, 0)


class Stage0PackedBinAnalyzerTests(unittest.TestCase):
    def test_decode_board_metadata_and_fen(self):
        position = decode_record(make_stage0_record())

        self.assertEqual(position["piece_count"], 4)
        self.assertEqual(position["score"], 123)
        self.assertEqual(position["best_move"], 0x1234)
        self.assertEqual(position["game_ply"], 3)
        self.assertEqual(position["result"], 1)
        self.assertEqual(position["rule50"], 0)
        self.assertEqual(position["fullmove"], 1)
        self.assertEqual(
            to_fen(position),
            "4k3/4p3/8/8/8/8/4P3/4K3 w - - 0 1",
        )

    def test_rejects_nonzero_stage0_pockets(self):
        record = bytearray(make_stage0_record())
        # The first pocket counter begins immediately after the encoded board.
        # Flip its first bit to ensure the Stage 0 no-pocket invariant is checked.
        reader_end = 15
        for square in range(63, -1, -1):
            if square in (4, 60):
                continue
            if square in (12, 52):
                reader_end += 6
            else:
                reader_end += 1
        record[reader_end // 8] |= 1 << (reader_end % 8)
        with self.assertRaisesRegex(ValueError, "pocket pieces"):
            decode_record(bytes(record))


if __name__ == "__main__":
    unittest.main(verbosity=2)
