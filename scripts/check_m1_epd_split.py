#!/usr/bin/env python3
"""Reject train/validation opening books that share an M1 starting-layout family."""
from __future__ import annotations

import argparse
from pathlib import Path


def canonical_layout(placement: str, *, source: str = "<input>", line_number: int = 1) -> str:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError(f"{source}:{line_number}: expected 8 FEN ranks, got {len(ranks)}")

    for rank_index, rank in enumerate(ranks, start=1):
        width = 0
        for symbol in rank:
            if symbol in "12345678":
                width += int(symbol)
            elif symbol.isalpha():
                width += 1
            else:
                raise ValueError(
                    f"{source}:{line_number}: invalid FEN symbol {symbol!r} in rank {rank_index}"
                )
        if width != 8:
            raise ValueError(
                f"{source}:{line_number}: rank {rank_index} describes {width} squares, not 8"
            )

    horizontal = "/".join(rank[::-1] for rank in ranks)
    vertical_color_swap = "/".join(
        "".join(symbol.swapcase() for symbol in rank) for rank in reversed(ranks)
    )
    both = "/".join(
        "".join(symbol.swapcase() for symbol in rank[::-1]) for rank in reversed(ranks)
    )
    return min(placement, horizontal, vertical_color_swap, both)


def load_layout_families(path: Path) -> set[str]:
    if not path.is_file():
        raise FileNotFoundError(f"M1 opening book not found: {path}")

    layouts: set[str] = set()
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        fields = line.split()
        layouts.add(canonical_layout(fields[0], source=str(path), line_number=line_number))

    if not layouts:
        raise ValueError(f"M1 opening book contains no FEN records: {path}")
    return layouts


def check_disjoint(train_book: Path, validation_book: Path) -> tuple[set[str], set[str]]:
    train_layouts = load_layout_families(train_book)
    validation_layouts = load_layout_families(validation_book)
    overlap = train_layouts & validation_layouts
    if overlap:
        examples = "\n".join(f"  {item}" for item in sorted(overlap)[:5])
        raise ValueError(
            "Train and validation opening books share starting-layout families. "
            "Use disjoint layout families; different random seeds alone do not make "
            "the validation split layout-independent. Overlap:\n" + examples
        )
    return train_layouts, validation_layouts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_book", type=Path)
    parser.add_argument("validation_book", type=Path)
    args = parser.parse_args()

    train_layouts, validation_layouts = check_disjoint(args.train_book, args.validation_book)
    print(
        "[m1-split] PASS: "
        f"{len(train_layouts)} train layout family(ies), "
        f"{len(validation_layouts)} validation layout family(ies), no overlap."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
