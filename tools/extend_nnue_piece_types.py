#!/usr/bin/env python3
"""Validate the variable-width codec and patch the pinned trainer decoder.

The generator-side packed-SFEN writer/reader and size estimator are integrated
in YueunLee/variant-nnue-tools. Only the trainer-side C++ DataLoader remains
patched here until that separate trainer dependency is forked.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

TOOLS_HEAD = "071ccdc15e046fee93b4baea1aef4525b624d221"
TRAINER_HEAD = "bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"


def code_bits(count: int) -> int:
    if count < 0:
        raise ValueError("negative piece-type count")
    bits = 5
    while count > (1 << (bits - 1)):
        bits += 1
    return bits


def encode(index: int, count: int) -> tuple[int, int]:
    if not 0 <= index < count:
        raise ValueError("piece index out of range")
    return ((index << 1) | 1, code_bits(count))


def decode(code: int, bits: int, count: int) -> int:
    if bits != code_bits(count) or not (code & 1):
        raise ValueError("invalid piece code")
    index = code >> 1
    if index >= count:
        raise ValueError("decoded piece index out of range")
    return index


def one(source: str, pattern: str, replacement: str, label: str) -> str:
    matches = list(re.finditer(pattern, source, re.S))
    if len(matches) != 1:
        raise RuntimeError(f"{label}: expected exactly one source match, got {len(matches)}")
    return re.sub(pattern, replacement, source, count=1, flags=re.S)


def head(repo: pathlib.Path, expected: str, label: str) -> None:
    actual = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected}, got {actual}; checkout the pinned commit")


def patch_trainer(source: str) -> str:
    if "PIECE_TYPE_CODE_BITS" in source:
        return source
    source = one(
        source,
        r"#ifndef HAS_KING\n#define HAS_KING \(KING_SQUARES > 1\)\n#endif\n",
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
""",
        "trainer type width",
    )
    source = one(
        source,
        r"        struct HuffmanedPiece\s*\{.*?constexpr HuffmanedPiece huffman_table\[\]\s*=\s*\{.*?\};",
        "        // Variable-width packed-SFEN type code; see PIECE_TYPE_CODE_BITS.",
        "trainer fixed code table",
    )
    return one(
        source,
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
""",
        "trainer reader",
    )


def self_test() -> None:
    expected = {0: 5, 1: 5, 16: 5, 17: 6, 32: 6, 33: 7, 64: 7}
    for n, bits in expected.items():
        assert code_bits(n) == bits
    for n in (1, 15, 16, 17, 18, 20, 27, 32, 33, 64):
        for i in range(n):
            code, bits = encode(i, n)
            assert decode(code, bits, n) == i
    for i in range(16):
        assert encode(i, 16) == ((i << 1) | 1, 5)
    print("NNUE piece-type codec self-test: PASS (legacy 1..16; variable width to 64)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools-dir", type=pathlib.Path)
    parser.add_argument("--trainer-dir", type=pathlib.Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
    if not (args.tools_dir and args.trainer_dir):
        return 0 if args.self_test else parser.error(
            "both --tools-dir and --trainer-dir are required"
        )

    try:
        tools_dir = args.tools_dir.resolve()
        trainer_dir = args.trainer_dir.resolve()
        head(tools_dir, TOOLS_HEAD, "variant-nnue-tools")
        head(trainer_dir, TRAINER_HEAD, "variant-nnue-pytorch")
        target = trainer_dir / "lib/nnue_training_data_formats.h"
        old = target.read_text(encoding="utf-8-sig")
        new = patch_trainer(old)
        if old == new:
            if "PIECE_TYPE_CODE_BITS" in old:
                print("Trainer packed-SFEN decoder already patched.")
                return 0
            raise RuntimeError("No trainer decoder patch was produced; source mismatch.")
        target.write_text(new, encoding="utf-8", newline="\n")
        print("Patched trainer packed-SFEN decoder; generator-side codec is in the owned tools fork.")
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
