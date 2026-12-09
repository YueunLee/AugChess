#!/usr/bin/env python3
"""Generate diverse, engine-validated M1 opening books for NNUE training.

Each layout contains every one of the 18 M1 Variant piece types exactly once
per color. Pawn and Squire stay on their home pawn ranks; the other 16 pieces
are randomized over the back rank and the two ranks immediately ahead of it.
A layout is accepted only if both sides are not in check and both sides have
at least one legal move, under every requested engine binary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
from pathlib import Path
from typing import Iterable, Sequence

# Standard chess pieces plus the ten non-pawn M1 identities.
NON_PAWN_TYPES = tuple("rnbqkchaezmugftl")
PAWN_TYPES = ("p", "s")
ALL_TYPES = set(NON_PAWN_TYPES) | set(PAWN_TYPES)
MOVE_LINE = re.compile(r"(?m)^[a-h][1-8][a-h][1-8][^:\s]*:\s*\d+\s*$")


def compress_rank(squares: Sequence[str | None]) -> str:
    if len(squares) != 8:
        raise ValueError(f"Expected 8 squares, got {len(squares)}")
    out: list[str] = []
    empty = 0
    for piece in squares:
        if piece is None:
            empty += 1
            continue
        if empty:
            out.append(str(empty))
            empty = 0
        out.append(piece)
    if empty:
        out.append(str(empty))
    return "".join(out)


def expand_rank(rank: str) -> list[str | None]:
    out: list[str | None] = []
    for ch in rank:
        if ch in "12345678":
            out.extend([None] * int(ch))
        elif ch.isalpha():
            out.append(ch)
        else:
            raise ValueError(f"Invalid FEN rank character: {ch!r}")
    if len(out) != 8:
        raise ValueError(f"FEN rank {rank!r} expands to {len(out)} squares")
    return out


def mirror_placement(placement: str) -> str:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("M1 layout must contain exactly eight FEN ranks")
    return "/".join(compress_rank(list(reversed(expand_rank(rank)))) for rank in ranks)


def canonical_layout(placement: str) -> str:
    """Canonicalize horizontal mirror and vertical/color-swap symmetries."""
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("M1 layout must contain exactly eight FEN ranks")
    horizontal = mirror_placement(placement)
    vertical_color_swap = "/".join(
        "".join(ch.swapcase() for ch in rank) for rank in reversed(ranks)
    )
    both = mirror_placement(vertical_color_swap)
    return min(placement, horizontal, vertical_color_swap, both)


def make_candidate_layout(rng: random.Random) -> str:
    """Return one symmetric 8x8 placement with exactly 18 types per side."""
    pieces = list(NON_PAWN_TYPES)
    rng.shuffle(pieces)

    back_rank = pieces[:8]
    pawn_rank_nonpawns = pieces[8:13]
    third_rank_pieces = pieces[13:16]

    pawn_rank: list[str | None] = [None] * 8
    pawn_files = rng.sample(range(8), 2)
    rng.shuffle(pawn_files)
    pawn_rank[pawn_files[0]] = "p"
    pawn_rank[pawn_files[1]] = "s"

    empty_file = rng.choice([file for file in range(8) if file not in pawn_files])
    open_files = [
        file for file in range(8)
        if file not in pawn_files and file != empty_file
    ]
    rng.shuffle(pawn_rank_nonpawns)
    for file, piece in zip(open_files, pawn_rank_nonpawns, strict=True):
        pawn_rank[file] = piece

    third_rank: list[str | None] = [None] * 8
    third_files = rng.sample(range(8), 3)
    rng.shuffle(third_rank_pieces)
    for file, piece in zip(third_files, third_rank_pieces, strict=True):
        third_rank[file] = piece

    # Rank 8/1, rank 7/2, rank 6/3. Both armies are color-mirrored.
    black_rows = (
        compress_rank(back_rank),
        compress_rank(pawn_rank),
        compress_rank(third_rank),
    )
    white_rows = tuple(
        compress_rank([piece.upper() if piece is not None else None for piece in row])
        for row in (third_rank, pawn_rank, back_rank)
    )
    placement = "/".join((*black_rows, "8", "8", *white_rows))

    validate_layout_piece_contract(placement)
    return placement


def validate_layout_piece_contract(placement: str) -> None:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("M1 layout must have eight ranks")

    counts = {"white": {piece: 0 for piece in ALL_TYPES},
              "black": {piece: 0 for piece in ALL_TYPES}}
    for rank_index, rank in enumerate(ranks):
        squares = expand_rank(rank)
        for piece in squares:
            if piece is None:
                continue
            lower = piece.lower()
            if lower not in ALL_TYPES:
                raise ValueError(f"Unexpected M1 piece symbol: {piece}")
            side = "white" if piece.isupper() else "black"
            counts[side][lower] += 1

        # Pawn and Squire must remain on their initial double-step ranks.
        if rank_index == 1 and any(ch in rank for ch in "PS"):
            raise ValueError("Uppercase pawn/Squire found on black's pawn rank")
        if rank_index == 6 and any(ch in rank for ch in "ps"):
            raise ValueError("Lowercase pawn/Squire found on white's pawn rank")

    for side, values in counts.items():
        bad = {piece: count for piece, count in values.items() if count != 1}
        if bad:
            raise ValueError(f"{side} must contain each of 18 types exactly once: {bad}")

    if any(ch in ranks[0] + ranks[1] + ranks[2] for ch in "PS"):
        raise ValueError("White Pawn/Squire must not be placed in black's half")
    if any(ch in ranks[5] + ranks[6] + ranks[7] for ch in "ps"):
        raise ValueError("Black Pawn/Squire must not be placed in white's half")


def layout_fens(placement: str) -> list[str]:
    mirror = mirror_placement(placement)
    return [
        f"{placement} w - - 0 1",
        f"{mirror} w - - 0 1",
        f"{placement} b - - 0 1",
        f"{mirror} b - - 0 1",
    ]


def parse_engine_validation(output: str, expected_positions: int) -> tuple[bool, str]:
    sections = [
        section for section in re.split(r"(?m)(?=^Fen:)", output)
        if re.search(r"(?m)^Fen:", section)
    ]
    if len(sections) != expected_positions:
        return False, (
            f"engine returned {len(sections)} debug positions; "
            f"expected {expected_positions}"
        )

    for index, section in enumerate(sections):
        checkers = re.search(r"(?m)^Checkers:[ \t]*(.*)$", section)
        if checkers is None:
            return False, f"position {index}: missing Checkers field"
        if checkers.group(1).strip():
            return False, f"position {index}: side to move is in check ({checkers.group(1).strip()})"
        if not MOVE_LINE.search(section):
            return False, f"position {index}: no legal root move in perft(1)"
    return True, "ok"


def validate_with_engine(
    engine: Path,
    variant_config: str,
    fens: Sequence[str],
    repo_root: Path,
    timeout_seconds: int,
) -> tuple[bool, str]:
    if not engine.is_file():
        raise FileNotFoundError(f"M1 validation engine does not exist: {engine}")

    commands = [
        f"load {variant_config}",
        "setoption name UCI_Variant value augmentchess-m1",
    ]
    for fen in fens:
        commands.extend((f"position fen {fen}", "d", "go perft 1"))
    commands.append("quit")

    completed = subprocess.run(
        [str(engine)],
        input="\n".join(commands) + "\n",
        text=True,
        capture_output=True,
        cwd=repo_root,
        timeout=timeout_seconds,
        check=False,
    )
    output = completed.stdout + "\n" + completed.stderr
    if completed.returncode != 0:
        raise RuntimeError(
            f"Engine validation failed for {engine} (exit={completed.returncode}):\n"
            f"{output[-6000:]}"
        )
    return parse_engine_validation(output, len(fens))


def validate_batch_on_all_engines(
    placements: Sequence[str],
    engines: Sequence[Path],
    variant_config: str,
    repo_root: Path,
    timeout_seconds: int,
) -> list[tuple[bool, str]]:
    all_fens = [fen for placement in placements for fen in layout_fens(placement)]
    reference: list[tuple[bool, str]] | None = None

    for engine in engines:
        output = run_engine_validation(
            engine, variant_config, all_fens, repo_root, timeout_seconds
        )
        current = [
            (output[i * 4][0], output[i * 4][1])
            for i in range(len(placements))
        ]
        if reference is None:
            reference = current
        else:
            for index, (left, right) in enumerate(zip(reference, current, strict=True)):
                if left[0] != right[0]:
                    raise RuntimeError(
                        "Generator/runtime legality disagreement for candidate "
                        f"{index}: {engines[0]}={left}, {engine}={right}"
                    )
    assert reference is not None
    return reference


def run_engine_validation(
    engine: Path,
    variant_config: str,
    fens: Sequence[str],
    repo_root: Path,
    timeout_seconds: int,
) -> list[tuple[bool, str]]:
    if not engine.is_file():
        raise FileNotFoundError(f"M1 validation engine does not exist: {engine}")

    commands = [
        f"load {variant_config}",
        "setoption name UCI_Variant value augmentchess-m1",
    ]
    for fen in fens:
        commands.extend((f"position fen {fen}", "d", "go perft 1"))
    commands.append("quit")

    completed = subprocess.run(
        [str(engine)],
        input="\n".join(commands) + "\n",
        text=True,
        capture_output=True,
        cwd=repo_root,
        timeout=timeout_seconds,
        check=False,
    )
    output = completed.stdout + "\n" + completed.stderr
    if completed.returncode != 0:
        raise RuntimeError(
            f"Engine validation failed for {engine} (exit={completed.returncode}):\n"
            f"{output[-6000:]}"
        )

    sections = [
        section for section in re.split(r"(?m)(?=^Fen:)", output)
        if re.search(r"(?m)^Fen:", section)
    ]
    if len(sections) != len(fens):
        raise RuntimeError(
            f"{engine}: expected {len(fens)} debug positions, received {len(sections)}.\n"
            f"Output tail:\n{output[-6000:]}"
        )

    result: list[tuple[bool, str]] = []
    for index in range(len(placements := fens) // 4):
        subset = sections[index * 4:(index + 1) * 4]
        valid = True
        reasons: list[str] = []
        for offset, section in enumerate(subset):
            checkers = re.search(r"(?m)^Checkers:[ \t]*(.*)$", section)
            if checkers is None:
                raise RuntimeError(
                    f"{engine}: missing Checkers field for FEN {fens[index * 4 + offset]}.\n"
                    f"Output:\n{section[-2000:]}"
                )
            if checkers.group(1).strip():
                valid = False
                reasons.append(f"side-to-move check: {checkers.group(1).strip()}")
            if not MOVE_LINE.search(section):
                valid = False
                reasons.append("perft(1) has no legal root move")
        result.append((valid, "; ".join(reasons) if reasons else "ok"))
    return result


def write_book(path: Path, placements: Sequence[str], title: str) -> None:
    lines = [f"# {title}", "# Four FENs per canonical layout: base/mirror x white/black to move."]
    for index, placement in enumerate(placements, start=1):
        lines.append(f"# layout-family {index:04d}")
        lines.extend(layout_fens(placement))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--train-layouts", type=int, default=128)
    parser.add_argument("--ood-layouts", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--engine", type=Path, action="append", required=True,
                        help="M1 engine binary; pass both generator and runtime binaries.")
    parser.add_argument("--variant-config", default="variants/augmentchess_m1_nnue.ini")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--max-candidates-per-layout", type=int, default=100)
    args = parser.parse_args()

    if args.train_layouts < 2 or args.ood_layouts < 2:
        parser.error("At least two layout families are required in both train and OOD books.")
    if args.timeout_seconds <= 0 or args.max_candidates_per_layout <= 0:
        parser.error("timeout and candidate limits must be positive.")

    repo_root = Path(__file__).resolve().parents[1]
    output_dir = args.output_dir if args.output_dir.is_absolute() else repo_root / args.output_dir
    engines = [
        path.resolve() if path.is_absolute() else (repo_root / path).resolve()
        for path in args.engine
    ]
    total_needed = args.train_layouts + args.ood_layouts
    max_candidates = total_needed * args.max_candidates_per_layout
    rng = random.Random(args.seed)

    accepted: list[str] = []
    seen: set[str] = set()
    attempted = 0
    rejected = 0

    while len(accepted) < total_needed and attempted < max_candidates:
        needed = total_needed - len(accepted)
        batch_size = min(256, max(32, needed * 2))
        candidates: list[str] = []
        while len(candidates) < batch_size and attempted < max_candidates:
            attempted += 1
            candidate = make_candidate_layout(rng)
            canonical = canonical_layout(candidate)
            if canonical in seen:
                continue
            seen.add(canonical)
            candidates.append(candidate)

        if not candidates:
            continue

        fens = [fen for placement in candidates for fen in layout_fens(placement)]
        reference_results: list[tuple[bool, str]] | None = None
        for engine_index, engine in enumerate(engines):
            results = run_engine_validation(
                engine, args.variant_config, fens, repo_root, args.timeout_seconds
            )
            if reference_results is None:
                reference_results = results
            else:
                for index, (ref, current) in enumerate(
                    zip(reference_results, results, strict=True)
                ):
                    if ref[0] != current[0]:
                        raise RuntimeError(
                            "Generator/runtime legality disagreement for candidate "
                            f"{index}: {engines[0]}={ref}, {engine}={current}"
                        )

        assert reference_results is not None
        for candidate, (valid, reason) in zip(candidates, reference_results, strict=True):
            if valid:
                accepted.append(candidate)
                if len(accepted) == total_needed:
                    break
            else:
                rejected += 1

    if len(accepted) != total_needed:
        raise RuntimeError(
            f"Could create only {len(accepted)}/{total_needed} legal unique layout families "
            f"after {attempted} attempts ({rejected} rejected). Increase "
            "--max-candidates-per-layout or inspect the engine validation output."
        )

    train = accepted[:args.train_layouts]
    ood = accepted[args.train_layouts:]
    if set(map(canonical_layout, train)) & set(map(canonical_layout, ood)):
        raise RuntimeError("Internal error: train and OOD books share a layout family")

    output_dir.mkdir(parents=True, exist_ok=False)
    train_path = output_dir / "train.epd"
    ood_path = output_dir / "ood.epd"
    write_book(train_path, train, "M1 diverse training/primary-validation layouts")
    write_book(ood_path, ood, "M1 held-out OOD layout families")

    manifest = {
        "seed": args.seed,
        "train_layout_families": len(train),
        "ood_layout_families": len(ood),
        "epd_lines_per_layout": 4,
        "candidate_attempts": attempted,
        "rejected_invalid_layouts": rejected,
        "accepted_layout_families": len(accepted),
        "piece_contract": "18 unique piece types per color; p/s on home pawn ranks",
        "legality": "both sides not in check and each side has legal moves",
        "engine_binaries": [str(path) for path in engines],
        "variant_config": args.variant_config,
        "train_epd_sha256": sha256(train_path),
        "ood_epd_sha256": sha256(ood_path),
    }
    (output_dir / "layout_books.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    print(f"[m1-layouts] train={len(train)} layout families ({len(train) * 4} EPD lines)")
    print(f"[m1-layouts] OOD={len(ood)} layout families ({len(ood) * 4} EPD lines)")
    print(f"[m1-layouts] attempted={attempted}; rejected_invalid={rejected}")
    print(f"[m1-layouts] train_book={train_path}")
    print(f"[m1-layouts] ood_book={ood_path}")
    print(f"[m1-layouts] manifest={output_dir / 'layout_books.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
