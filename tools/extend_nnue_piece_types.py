#!/usr/bin/env python3
"""Patch pinned Fairy-Stockfish NNUE tools/trainer for >15 piece types."""
import argparse
import pathlib
import re
import subprocess
import sys

TOOLS_HEAD = "f638781c68c532180a791aa61f384721e9f00d19"
TRAINER_HEAD = "bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"


def code_bits(count: int) -> int:
    if count < 0:
        raise ValueError("negative piece-type count")
    bits = 5  # preserve the legacy 5-bit encoding for up to 16 indices
    while count > (1 << (bits - 1)):
        bits += 1
    return bits


def encode(index: int, count: int) -> tuple[int, int]:
    if not 0 <= index < count:
        raise ValueError("piece index out of range")
    bits = code_bits(count)
    return ((index << 1) | 1, bits)


def decode(code: int, bits: int, count: int) -> int:
    if bits != code_bits(count) or not (code & 1):
        raise ValueError("invalid piece code")
    index = code >> 1
    if index >= count:
        raise ValueError("decoded piece index out of range")
    return index


def one(text: str, pattern: str, replacement: str, label: str, flags=0) -> str:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one source match, got {len(matches)}")
    return re.sub(pattern, replacement, text, count=1, flags=flags)


def head(repo: pathlib.Path, expected: str, label: str) -> None:
    actual = subprocess.check_output([ "git", "-C", str(repo), "rev-parse", "HEAD" ], text=True).strip()
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected}, got {actual}; checkout the pinned commit")


def patch_tools_packer(s: str) -> str:
    s = one(s, r"    struct HuffmanedPiece\s*\{.*?constexpr HuffmanedPiece huffman_table\[\]\s*=\s*\{.*?\};",
        """    // Empty square: marker 0. Piece: marker 1, zero-based pieceIndex, then color.
    // For <=16 encoded types this is byte-for-byte the old 5-bit code.
    int encoded_piece_type_count(const Position& pos)
    {
        return popcount(pos.variant()->pieceTypes) - (pos.nnue_king() != NO_PIECE_TYPE ? 1 : 0);
    }

    int piece_type_code_bits(const Position& pos)
    {
        int bits = 5;
        const int count = encoded_piece_type_count(pos);
        while (count > (1 << (bits - 1))) ++bits;
        return bits;
    }""", "tools fixed code table", re.S)
    s = one(s, r"    void SfenPacker::write_board_piece_to_stream\(const Position& pos, Piece pc\)\s*\{.*?\n    \}",
        """    void SfenPacker::write_board_piece_to_stream(const Position& pos, Piece pc)
    {
        if (pc == NO_PIECE) { stream.write_one_bit(0); return; }
        const int index = pos.variant()->pieceIndex[type_of(pc)];
        assert(index >= 0 && index < encoded_piece_type_count(pos));
        stream.write_one_bit(1);
        stream.write_n_bit(index, piece_type_code_bits(pos) - 1);
        stream.write_one_bit(color_of(pc));
    }""", "tools writer", re.S)
    s = one(s, r"    Piece SfenPacker::read_board_piece_from_stream\(const Position& pos\)\s*\{.*?\n    \}",
        """    Piece SfenPacker::read_board_piece_from_stream(const Position& pos)
    {
        if (!stream.read_one_bit()) return NO_PIECE;
        const int index = stream.read_n_bit(piece_type_code_bits(pos) - 1);
        if (index < 0 || index >= encoded_piece_type_count(pos))
        { assert(false && "invalid packed SFEN piece index"); return NO_PIECE; }
        const Color c = Color(stream.read_one_bit());
        for (PieceSet ps = pos.piece_types(); ps;)
        {
            const PieceType pt = pop_lsb(ps);
            if (pos.variant()->pieceIndex[pt] == index) return make_piece(c, pt);
        }
        assert(false && "packed SFEN type absent from variant");
        return NO_PIECE;
    }""", "tools reader", re.S)
    return one(s, r"if \(stream\.get_cursor\(\)> 512\)\s*return 1;",
        "if (stream.get_cursor() > DATA_SIZE)\n                    return 1;", "tools DATA_SIZE guard")


def patch_tools_uci(s: str) -> str:
    return one(s,
        r"    const int dataSize = \(v->maxFile \+ 1\).*?\? 1024 : 512;",
        """    const int encodedPieceTypes = popcount(v->pieceTypes) - (v->nnueKing != NO_PIECE_TYPE ? 1 : 0);
    int pieceTypeCodeBits = 5;
    while (encodedPieceTypes > (1 << (pieceTypeCodeBits - 1))) ++pieceTypeCodeBits;
    const int pocketCountBits = DATA_SIZE > 512 ? 7 : 5;
    const int dataSize = (v->maxFile + 1) * (v->maxRank + 1)
                       + v->nnueMaxPieces * pieceTypeCodeBits
                       + popcount(v->pieceTypes) * 2 * pocketCountBits + 50;""",
        "tools data-size estimate", re.S)


def patch_trainer(s: str) -> str:
    s = one(s, r"#ifndef HAS_KING\n#define HAS_KING \(KING_SQUARES > 1\)\n#endif\n",
        """#ifndef HAS_KING
#define HAS_KING (KING_SQUARES > 1)
#endif
constexpr int ENCODED_PIECE_TYPES = PIECE_TYPES - (HAS_KING ? 1 : 0);
constexpr int packed_piece_type_code_bits()
{
    int bits = 5;
    while (ENCODED_PIECE_TYPES > (1 << (bits - 1))) ++bits;
    return bits;
}
constexpr int PIECE_TYPE_CODE_BITS = packed_piece_type_code_bits();
""", "trainer type width")
    s = one(s, r"        struct HuffmanedPiece\s*\{.*?constexpr HuffmanedPiece huffman_table\[\]\s*=\s*\{.*?\};",
        "        // Variable-width packed-SFEN type code; see PIECE_TYPE_CODE_BITS.",
        "trainer fixed code table", re.S)
    return one(s,
        r"            // Read one board piece from stream.*?(?=\n        \};\n\n\n        \[\[nodiscard\]\] inline chess::Position pos_from_packed_sfen)",
        """            // Read one board piece from stream
            [[nodiscard]] chess::Piece read_board_piece_from_stream()
            {
                if (!stream.read_one_bit()) return chess::Piece::None;
                const int index = stream.read_n_bit(PIECE_TYPE_CODE_BITS - 1);
                if (index < 0 || index >= ENCODED_PIECE_TYPES)
                { assert(false && "invalid packed SFEN piece index"); return chess::Piece::None; }
                const chess::Color c = (chess::Color)stream.read_one_bit();
                return make_piece(static_cast<chess::PieceType>(index), c);
            }
""", "trainer reader", re.S)


def self_test() -> None:
    expected = {0: 5, 1: 5, 16: 5, 17: 6, 32: 6, 33: 7, 64: 7}
    for n, b in expected.items():
        assert code_bits(n) == b
    for n in (1, 15, 16, 17, 18, 20, 27, 32, 33, 64):
        for i in range(n):
            c, b = encode(i, n)
            assert decode(c, b, n) == i
    for i in range(16):
        assert encode(i, 16) == ((i << 1) | 1, 5)
    print("NNUE piece-type codec self-test: PASS (legacy 1..16; variable width to 64)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tools-dir", type=pathlib.Path)
    ap.add_argument("--trainer-dir", type=pathlib.Path)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
    if not (a.tools_dir and a.trainer_dir):
        return 0 if a.self_test else ap.error("both --tools-dir and --trainer-dir are required")
    try:
        t, p = a.tools_dir.resolve(), a.trainer_dir.resolve()
        head(t, TOOLS_HEAD, "variant-nnue-tools")
        head(p, TRAINER_HEAD, "variant-nnue-pytorch")
        targets = [
            (t / "src/tools/sfen_packer.cpp", patch_tools_packer),
            (t / "src/uci.cpp", patch_tools_uci),
            (p / "lib/nnue_training_data_formats.h", patch_trainer),
        ]
        staged = [(f, f.read_text(encoding="utf-8-sig"), fn) for f, fn in targets]
        changed = [(f, old, fn(old)) for f, old, fn in staged]
        for f, old, new in changed:
            if old == new:
                raise RuntimeError(f"no patch produced for {f}; already patched or source mismatch")
        for f, _, new in changed:
            f.write_text(new, encoding="utf-8", newline="\n")
            print(f"patched {f}")
        print("Both codec endpoints and the packed-SFEN size estimator are patched. Build and test both repositories before training.")
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
