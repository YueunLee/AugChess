#!/usr/bin/env python3
"""Generate diverse, engine-validated M1 opening books for NNUE training.

Each layout has all 18 piece types exactly once per color. Pawn and Squire
remain on their home pawn ranks; the other 16 pieces are randomized over
the back rank and the two ranks immediately ahead of it. A candidate is
accepted only if both sides are not in check and both sides have a legal move
under every requested engine binary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import queue
import random
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Sequence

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
    """Return one color-symmetric 8x8 layout with all 18 types per side."""
    pieces = [piece for piece in NON_PAWN_TYPES if piece != "k"]
    rng.shuffle(pieces)

    # King always remains on the back rank. Its file is randomized; the
    # remaining seven back-rank pieces are independently permuted.
    back_rank: list[str | None] = [None] * 8
    king_file = rng.randrange(8)
    back_rank[king_file] = "k"
    other_back_files = [file for file in range(8) if file != king_file]
    rng.shuffle(other_back_files)
    for file, piece in zip(other_back_files, pieces[:7]):
        back_rank[file] = piece

    pawn_rank_nonpawns = pieces[7:12]
    third_rank_pieces = pieces[12:15]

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
    for file, piece in zip(open_files, pawn_rank_nonpawns):
        pawn_rank[file] = piece

    third_rank: list[str | None] = [None] * 8
    third_files = rng.sample(range(8), 3)
    rng.shuffle(third_rank_pieces)
    for file, piece in zip(third_files, third_rank_pieces):
        third_rank[file] = piece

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

    counts = {
        "white": {piece: 0 for piece in ALL_TYPES},
        "black": {piece: 0 for piece in ALL_TYPES},
    }
    for rank_index, rank in enumerate(ranks):
        for piece in expand_rank(rank):
            if piece is None:
                continue
            lower = piece.lower()
            if lower not in ALL_TYPES:
                raise ValueError(f"Unexpected M1 piece symbol: {piece}")
            side = "white" if piece.isupper() else "black"
            counts[side][lower] += 1

            if lower in PAWN_TYPES:
                expected_rank = 6 if piece.isupper() else 1
                if rank_index != expected_rank:
                    raise ValueError(
                        f"{piece} must stay on its home pawn rank, found on FEN rank {8-rank_index}"
                    )
            elif lower == "k":
                expected_rank = 7 if piece.isupper() else 0
                if rank_index != expected_rank:
                    raise ValueError(
                        f"{piece} King must stay on its back rank, found on FEN rank {8-rank_index}"
                    )

    for side, values in counts.items():
        bad = {piece: count for piece, count in values.items() if count != 1}
        if bad:
            raise ValueError(f"{side} must contain each of 18 types exactly once: {bad}")


def layout_fens(placement: str) -> list[str]:
    mirror = mirror_placement(placement)
    return [
        f"{placement} w - - 0 1",
        f"{mirror} w - - 0 1",
        f"{placement} b - - 0 1",
        f"{mirror} b - - 0 1",
    ]


def parse_engine_validation(
    output: str,
    expected_fens: Sequence[str],
) -> list[tuple[bool, str]]:
    """Parse d/perft(1) output, including perft counts and complete root-move output."""
    sections = [
        section for section in re.split(r"(?m)(?=^Fen:)", output)
        if re.search(r"(?m)^Fen:", section)
    ]
    if len(sections) != len(expected_fens):
        raise RuntimeError(
            f"Engine returned {len(sections)} debug positions; expected {len(expected_fens)}."
        )
    if len(expected_fens) % 4:
        raise ValueError("Expected four FEN entries per canonical layout family.")

    fen_results: list[tuple[bool, str]] = []
    for index, section in enumerate(sections):
        checkers = re.search(r"(?m)^Checkers:[ \t]*(.*)$", section)
        if checkers is None:
            raise RuntimeError(
                f"Missing Checkers field for FEN {expected_fens[index]}."
            )
        nodes_match = re.search(r"(?m)^Nodes searched:\s*(\d+)\s*$", section)
        if nodes_match is None:
            raise RuntimeError(
                f"Missing perft(1) summary for FEN {expected_fens[index]}."
            )

        node_count = int(nodes_match.group(1))
        root_moves = tuple(sorted(MOVE_LINE.findall(section)))
        reasons: list[str] = []
        if checkers.group(1).strip():
            reasons.append(f"side to move is in check ({checkers.group(1).strip()})")
        if node_count != len(root_moves):
            reasons.append(
                f"perft output mismatch: summary={node_count}, root_move_lines={len(root_moves)}"
            )
        if node_count == 0:
            reasons.append("perft(1) has no legal root move")

        if reasons:
            fen_results.append((False, "; ".join(reasons)))
        else:
            signature = hashlib.sha256("\n".join(root_moves).encode("utf-8")).hexdigest()[:16]
            fen_results.append(
                (True, f"ok; legal_moves={node_count}; signature={signature}")
            )

    layout_results: list[tuple[bool, str]] = []
    for start in range(0, len(fen_results), 4):
        group = fen_results[start:start + 4]
        reasons = [reason for valid, reason in group if not valid]
        if reasons:
            layout_results.append((False, "; ".join(reasons)))
        else:
            # Retain all four root-move signatures so generator/runtime checks
            # compare the actual legal start moves, not only move counts.
            details = " | ".join(reason for _valid, reason in group)
            layout_results.append((True, details))
    return layout_results

def run_engine_validation(
    engine: Path,
    variant_config: str,
    fens: Sequence[str],
    repo_root: Path,
    timeout_seconds: int,
) -> list[tuple[bool, str]]:
    """Run perft synchronously through UCI before sending the next FEN."""
    if not engine.is_file():
        raise FileNotFoundError(f"M1 validation engine does not exist: {engine}")
    if len(fens) % 4:
        raise ValueError("Expected four FEN entries per canonical layout family.")

    process = subprocess.Popen(
        [str(engine)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        cwd=repo_root,
    )
    assert process.stdin is not None
    assert process.stdout is not None

    lines: queue.Queue[str | None] = queue.Queue()

    def collect_output() -> None:
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    reader = threading.Thread(target=collect_output, daemon=True)
    reader.start()
    captured: list[str] = []

    def send(command: str) -> None:
        if process.poll() is not None:
            raise RuntimeError(
                f"{engine} exited before command {command!r} (code={process.returncode})."
            )
        process.stdin.write(command + "\n")
        process.stdin.flush()

    def read_until(predicate, *, description: str) -> None:
        deadline = time.monotonic() + timeout_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"{engine}: timeout waiting for {description}; "
                    f"output tail:\n{''.join(captured[-80:])}"
                )
            try:
                line = lines.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(
                    f"{engine}: timeout waiting for {description}; "
                    f"output tail:\n{''.join(captured[-80:])}"
                ) from exc
            if line is None:
                raise RuntimeError(
                    f"{engine} exited while waiting for {description} "
                    f"(code={process.poll()}). Output tail:\n{''.join(captured[-80:])}"
                )
            captured.append(line)
            if predicate(line):
                return

    try:
        send(f"load {variant_config}")
        send("setoption name UCI_Variant value augmentchess-m1")
        send("isready")
        read_until(
            lambda line: line.strip() == "readyok",
            description="variant initialization readyok",
        )

        for index, fen in enumerate(fens):
            send(f"position fen {fen}")
            send("d")
            send("go perft 1")
            read_until(
                lambda line: re.search(r"Nodes searched\s*:\s*\d+", line) is not None,
                description=f"perft(1) completion for FEN {index + 1}/{len(fens)}",
            )

        send("quit")
        process.stdin.close()
        process.wait(timeout=timeout_seconds)
        if process.returncode != 0:
            raise RuntimeError(
                f"{engine} exited with code {process.returncode}. "
                f"Output tail:\n{''.join(captured[-80:])}"
            )
    except Exception:
        if process.poll() is None:
            process.kill()
        process.wait()
        raise

    output = "".join(captured)
    try:
        return parse_engine_validation(output, fens)
    except RuntimeError as exc:
        raise RuntimeError(f"{engine}: {exc}\nOutput tail:\n{output[-6000:]}") from exc

def write_book(path: Path, placements: Sequence[str]) -> None:
    # The pinned EpdOpeningBook treats every non-empty line as a FEN.
    # Do not put comments or layout labels in these files.
    lines = [fen for placement in placements for fen in layout_fens(placement)]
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
    parser.add_argument("--train-layouts", type=int, default=256)
    parser.add_argument("--ood-layouts", type=int, default=64)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument(
        "--engine", type=Path, action="append", required=True,
        help="M1 engine binary; pass both generator and runtime binaries.",
    )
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
    if not engines:
        parser.error("At least one M1 engine binary is required.")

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

        all_fens = [fen for placement in candidates for fen in layout_fens(placement)]
        reference_results: list[tuple[bool, str]] | None = None
        for engine in engines:
            results = run_engine_validation(
                engine, args.variant_config, all_fens, repo_root, args.timeout_seconds
            )
            if reference_results is None:
                reference_results = results
            else:
                for index, (reference, current) in enumerate(
                    zip(reference_results, results)
                ):
                    if reference[0] != current[0] or (
                        reference[0] and reference[1] != current[1]
                    ):
                        raise RuntimeError(
                            "Generator/runtime legal-move disagreement for candidate "
                            f"{index}: {reference} versus {current}"
                        )

        assert reference_results is not None
        for candidate, (valid, _reason) in zip(candidates, reference_results):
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
            "--max-candidates-per-layout or inspect the engine validation."
        )

    train = accepted[:args.train_layouts]
    ood = accepted[args.train_layouts:]
    if set(map(canonical_layout, train)) & set(map(canonical_layout, ood)):
        raise RuntimeError("Internal error: train and OOD books share a layout family")
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite layout-book directory: {output_dir}")
    output_dir.mkdir(parents=True)

    train_path = output_dir / "train.epd"
    ood_path = output_dir / "ood.epd"
    write_book(train_path, train)
    write_book(ood_path, ood)

    manifest = {
        "seed": args.seed,
        "train_layout_families": len(train),
        "ood_layout_families": len(ood),
        "epd_lines_per_layout": 4,
        "epd_format": "FEN-only lines; no comments because pinned EPD reader parses every non-empty line as FEN",
        "candidate_attempts": attempted,
        "rejected_invalid_layouts": rejected,
        "accepted_layout_families": len(accepted),
        "piece_contract": "18 unique piece types per color; king on back rank; p/s on home pawn ranks",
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
