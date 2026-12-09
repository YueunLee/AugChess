#!/usr/bin/env python3
"""Verify generator/runtime PieceType numeric ordering is identical."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path


def piece_type_contract(path: Path) -> tuple[int, str]:
    source = path.read_text(encoding="utf-8")

    bits_match = re.search(
        r"\\bconstexpr\\s+int\\s+PIECE_TYPE_BITS\\s*=\\s*(\\d+)\\s*;",
        source,
    )
    enum_match = re.search(
        r"\\benum\\s+PieceType\\s*\\{(?P<body>.*?)\\n\\s*\\};",
        source,
        flags=re.DOTALL,
    )
    if bits_match is None or enum_match is None:
        raise ValueError(f"{path}: could not find PIECE_TYPE_BITS or enum PieceType")

    body = enum_match.group("body")
    body = re.sub(r"/\\*.*?\\*/", "", body, flags=re.DOTALL)
    body = re.sub(r"//[^\\n]*", "", body)
    normalized = re.sub(r"\\s+", " ", body).strip()
    return int(bits_match.group(1)), normalized


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("generator_types", type=Path)
    parser.add_argument("runtime_types", type=Path)
    args = parser.parse_args()

    try:
        generator = piece_type_contract(args.generator_types)
        runtime = piece_type_contract(args.runtime_types)
    except (OSError, ValueError) as exc:
        print(f"PieceType enum check failed: {exc}", file=sys.stderr)
        return 2

    if generator != runtime:
        print("Generator/runtime PieceType ordering mismatch.", file=sys.stderr)
        print(f"generator PIECE_TYPE_BITS={generator[0]}", file=sys.stderr)
        print(f"runtime   PIECE_TYPE_BITS={runtime[0]}", file=sys.stderr)
        print(f"generator enum={generator[1]}", file=sys.stderr)
        print(f"runtime   enum={runtime[1]}", file=sys.stderr)
        return 1

    digest = hashlib.sha256(generator[1].encode("utf-8")).hexdigest()
    print(
        "Generator/runtime PieceType ordering: PASS "
        f"(PIECE_TYPE_BITS={generator[0]}, enum_sha256={digest})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
