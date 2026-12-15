#!/usr/bin/env python3
"""Generate engine-validated, train/validation-disjoint Stage 1 opening books."""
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

NON_PAWN_TYPES = tuple("rnbqkchzuyaxmglefijosv")
NON_KING_NON_PAWN_TYPES = tuple(piece for piece in NON_PAWN_TYPES if piece != "k")
PAWN_TYPES = ("p", "d")
ALL_TYPES = set(NON_PAWN_TYPES) | set(PAWN_TYPES)
MOVE_LINE = re.compile(r"(?m)^[a-h][1-8][a-h][1-8][^:\s]*:\s*\d+\s*$")
NODES_LINE = re.compile(r"^Nodes searched:\s*(\d+)\s*$")
CHECKERS_LINE = re.compile(r"^Checkers:\s*(.*)$")


def compress_rank(squares: Sequence[str | None]) -> str:
    if len(squares) != 8:
        raise ValueError(f"Expected eight squares, got {len(squares)}")
    output: list[str] = []
    empty = 0
    for piece in squares:
        if piece is None:
            empty += 1
            continue
        if empty:
            output.append(str(empty))
            empty = 0
        output.append(piece)
    if empty:
        output.append(str(empty))
    return "".join(output)


def expand_rank(rank: str) -> list[str | None]:
    output: list[str | None] = []
    for char in rank:
        if char in "12345678":
            output.extend([None] * int(char))
        elif char.isalpha():
            output.append(char)
        else:
            raise ValueError(f"Invalid FEN rank character: {char!r}")
    if len(output) != 8:
        raise ValueError(f"Rank {rank!r} expands to {len(output)} squares")
    return output


def mirror_placement(placement: str) -> str:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("Expected an eight-rank placement")
    return "/".join(compress_rank(list(reversed(expand_rank(rank)))) for rank in ranks)


def canonical_layout(placement: str) -> str:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("Expected an eight-rank placement")
    horizontal = mirror_placement(placement)
    vertical = "/".join(
        "".join(char.swapcase() for char in rank) for rank in reversed(ranks)
    )
    both = mirror_placement(vertical)
    return min(placement, horizontal, vertical, both)


def make_candidate_layout(rng: random.Random) -> str:
    """Create a varied legal-candidate layout with repeated piece types.

    Each side has one king, 2-8 pawn-family pieces, and 18-24 total pieces.
    Non-king, non-pawn types are sampled with replacement. Pieces occupy
    the side's four home ranks rather than a fixed 8/6/2 rank template.
    """
    board: list[list[str | None]] = [[None] * 8 for _ in range(8)]

    for white in (False, True):
        color = "white" if white else "black"
        home_rows = range(4, 8) if white else range(0, 4)
        back_rank = 7 if white else 0
        pawn_rank = 6 if white else 1
        king = "K" if white else "k"
        total_count = rng.randint(18, 24)
        pawn_count = rng.randint(2, min(8, total_count - 5))
        other_count = total_count - 1 - pawn_count

        king_file = rng.randrange(8)
        board[back_rank][king_file] = king

        pawn_files = rng.sample(range(8), pawn_count)
        # Include both ordinary and Berolina pawns in every generated side.
        pawn_kinds = ["p", "d"]
        pawn_kinds.extend(rng.choice(PAWN_TYPES) for _ in range(pawn_count - 2))
        rng.shuffle(pawn_kinds)
        for file, pawn_kind in zip(pawn_files, pawn_kinds):
            board[pawn_rank][file] = pawn_kind.upper() if white else pawn_kind

        available = [
            (rank, file)
            for rank in home_rows
            for file in range(8)
            if board[rank][file] is None
        ]
        if len(available) < other_count:
            raise RuntimeError(f"Not enough home squares for {color} pieces")

        rng.shuffle(available)
        piece_types = [
            rng.choice(NON_KING_NON_PAWN_TYPES)
            for _ in range(other_count)
        ]
        for (rank, file), piece in zip(available, piece_types):
            board[rank][file] = piece.upper() if white else piece

    placement = "/".join(compress_rank(row) for row in board)
    validate_layout_piece_contract(placement)
    return placement


def validate_layout_piece_contract(placement: str) -> None:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("Stage 1 layout must have eight ranks")

    counts = {
        "white": {piece: 0 for piece in ALL_TYPES},
        "black": {piece: 0 for piece in ALL_TYPES},
    }
    total = {"white": 0, "black": 0}

    for rank_index, rank in enumerate(ranks):
        for piece in expand_rank(rank):
            if piece is None:
                continue
            lower = piece.lower()
            if lower not in ALL_TYPES:
                raise ValueError(f"Unexpected Stage 1 symbol: {piece}")
            color = "white" if piece.isupper() else "black"
            counts[color][lower] += 1
            total[color] += 1

            if color == "black" and rank_index > 3:
                raise ValueError("Black pieces must remain in ranks 1-4")
            if color == "white" and rank_index < 4:
                raise ValueError("White pieces must remain in ranks 5-8")
            if lower in PAWN_TYPES:
                expected_rank = 6 if piece.isupper() else 1
                if rank_index != expected_rank:
                    raise ValueError(f"Pawn-family piece is off its home rank: {piece}")
            elif lower == "k":
                expected_rank = 7 if piece.isupper() else 0
                if rank_index != expected_rank:
                    raise ValueError(f"King is off its back rank: {piece}")

    for color, values in counts.items():
        if values["k"] != 1:
            raise ValueError(f"{color} must have exactly one king")
        pawn_total = sum(values[piece] for piece in PAWN_TYPES)
        if not 2 <= pawn_total <= 8:
            raise ValueError(f"{color} must have between 2 and 8 pawn-family pieces")
        if any(values[piece] == 0 for piece in PAWN_TYPES):
            raise ValueError(f"{color} must contain both ordinary and Berolina pawns")
        if not 18 <= total[color] <= 24:
            raise ValueError(
                f"{color} must have 18-24 total pieces, found {total[color]}"
            )
        non_pawn_non_king = total[color] - pawn_total - values["k"]
        if not 4 <= non_pawn_non_king <= 13:
            raise ValueError(
                f"{color} must have 4-13 non-king, non-pawn pieces"
            )

def layout_fens(placement: str) -> list[str]:
    mirror = mirror_placement(placement)
    return [
        f"{placement} w - - 0 1",
        f"{mirror} w - - 0 1",
        f"{placement} b - - 0 1",
        f"{mirror} b - - 0 1",
    ]


class EngineSession:
    def __init__(self, engine: Path, config: str, root: Path, timeout: int):
        self.engine = engine
        self.timeout = timeout
        self.process = subprocess.Popen(
            [str(engine)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=root,
        )
        if self.process.stdin is None or self.process.stdout is None:
            raise RuntimeError(f"Could not create UCI pipes for {engine}")
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.captured: list[str] = []

        def collect():
            try:
                for line in self.process.stdout:
                    self.lines.put(line)
            finally:
                self.lines.put(None)

        self.reader = threading.Thread(target=collect, daemon=True)
        self.reader.start()
        self.send("uci")
        self.read_until(lambda line: line.strip() == "uciok", "uci initialization")
        self.send(f"setoption name VariantPath value {config}")
        self.send("setoption name UCI_Variant value augmentchess-stage1")
        self.send("isready")
        self.read_until(lambda line: line.strip() == "readyok", "variant initialization")

    def send(self, command: str):
        if self.process.poll() is not None:
            raise RuntimeError(f"{self.engine} exited before {command!r}")
        assert self.process.stdin is not None
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def read_until(self, predicate, description: str):
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"{self.engine}: timeout waiting for {description}; "
                    f"output tail: {''.join(self.captured[-50:])}"
                )
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(
                    f"{self.engine}: timeout waiting for {description}; "
                    f"output tail: {''.join(self.captured[-50:])}"
                ) from exc
            if line is None:
                raise RuntimeError(
                    f"{self.engine} exited while waiting for {description}; "
                    f"code={self.process.poll()}"
                )
            self.captured.append(line)
            if predicate(line):
                return

    def validate(self, fen: str) -> tuple[bool, str]:
        start = len(self.captured)
        self.send(f"position fen {fen}")
        self.send("d")
        self.send("go perft 1")
        self.read_until(lambda line: NODES_LINE.match(line.strip()) is not None, "perft(1)")
        section = self.captured[start:]
        checkers = [CHECKERS_LINE.match(line.strip()) for line in section]
        checkers = [match.group(1).strip() for match in checkers if match]
        if not checkers:
            raise RuntimeError(f"{self.engine}: 'd' output omitted Checkers for {fen}")
        nodes = [
            int(match.group(1)) for line in section
            if (match := NODES_LINE.match(line.strip()))
        ]
        if not nodes:
            raise RuntimeError(f"{self.engine}: perft output omitted Nodes searched for {fen}")
        root_moves = sorted(MOVE_LINE.findall("".join(section)))
        # Count all legal root moves; duplicate move text is not expected.
        count = nodes[-1]
        reasons = []
        if any(checkers):
            reasons.append("side to move is in check")
        if count != len(root_moves):
            reasons.append(f"perft move-line mismatch ({count} != {len(root_moves)})")
        if count == 0:
            reasons.append("side to move has no legal move")
        signature = hashlib.sha256("\n".join(root_moves).encode("utf-8")).hexdigest()[:20]
        return (not reasons, "; ".join(reasons) if reasons else f"moves={count}; sha={signature}")

    def close(self):
        if self.process.poll() is None:
            try:
                self.send("quit")
                if self.process.stdin:
                    self.process.stdin.close()
                self.process.wait(timeout=self.timeout)
            except Exception:
                self.process.kill()
                self.process.wait()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def validate_fens(engine: Path, config: str, fens: Sequence[str], root: Path, timeout: int):
    results = []
    with EngineSession(engine, config, root, timeout) as session:
        for fen in fens:
            results.append(session.validate(fen))
    return results


def write_book(path: Path, layouts: Sequence[str]) -> None:
    lines = [fen for layout in layouts for fen in layout_fens(layout)]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("both", "train-only", "validation-only"), default="both")
    parser.add_argument("--train-layouts", type=int, default=256)
    parser.add_argument("--validation-layouts", type=int, default=64)
    parser.add_argument("--exclude-book", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--engine", type=Path, action="append", required=True)
    parser.add_argument("--variant-config", default="variants/augmentchess_stage1_nnue.ini")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--max-candidates-per-layout", type=int, default=300)
    args = parser.parse_args()

    if args.mode in ("both", "train-only") and args.train_layouts < 2:
        parser.error("At least two train layouts are required for the selected mode.")
    if args.mode in ("both", "validation-only") and args.validation_layouts < 2:
        parser.error("At least two validation layouts are required for the selected mode.")
    if args.timeout_seconds <= 0 or args.max_candidates_per_layout <= 0:
        parser.error("timeout and candidate limits must be positive")

    root = Path(__file__).resolve().parents[1]
    output_dir = args.output_dir if args.output_dir.is_absolute() else root / args.output_dir
    engines = [
        path.resolve() if path.is_absolute() else (root / path).resolve()
        for path in args.engine
    ]
    for engine in engines:
        if not engine.is_file():
            raise FileNotFoundError(f"Engine binary does not exist: {engine}")
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing layout directory: {output_dir}")

    excluded: set[str] = set()
    if args.exclude_book is not None:
        exclude_path = (
            args.exclude_book.resolve()
            if args.exclude_book.is_absolute()
            else (root / args.exclude_book).resolve()
        )
        if not exclude_path.is_file():
            raise FileNotFoundError(f"Excluded layout book does not exist: {exclude_path}")
        for line_number, raw_line in enumerate(
            exclude_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith(";"):
                continue
            excluded.add(canonical_layout(line.split()[0]))

    if args.mode == "both":
        train_target, validation_target = args.train_layouts, args.validation_layouts
    elif args.mode == "train-only":
        train_target, validation_target = args.train_layouts, 0
        if args.exclude_book is None:
            parser.error("--exclude-book is required for train-only generation.")
    else:
        train_target, validation_target = 0, args.validation_layouts

    total = train_target + validation_target
    maximum_attempts = total * args.max_candidates_per_layout
    rng = random.Random(args.seed)
    accepted: list[str] = []
    seen: set[str] = set(excluded)
    attempted = 0
    rejected = 0

    while len(accepted) < total and attempted < maximum_attempts:
        needed = total - len(accepted)
        batch_size = min(64, max(16, needed * 2))
        candidates: list[str] = []
        while len(candidates) < batch_size and attempted < maximum_attempts:
            attempted += 1
            candidate = make_candidate_layout(rng)
            canonical = canonical_layout(candidate)
            if canonical in seen:
                continue
            seen.add(canonical)
            candidates.append(candidate)
        if not candidates:
            continue

        all_fens = [fen for candidate in candidates for fen in layout_fens(candidate)]
        reference = None
        for engine in engines:
            results = validate_fens(
                engine, args.variant_config, all_fens, root, args.timeout_seconds
            )
            if reference is None:
                reference = results
            else:
                for index, (expected, actual) in enumerate(zip(reference, results)):
                    if expected != actual:
                        raise RuntimeError(
                            f"Generator/runtime Stage 1 disagreement at position {index}: "
                            f"{expected} != {actual}"
                        )
        assert reference is not None
        for index, candidate in enumerate(candidates):
            family = reference[index * 4:index * 4 + 4]
            if all(valid for valid, _details in family):
                accepted.append(candidate)
                if len(accepted) == total:
                    break
            else:
                rejected += 1

    if len(accepted) != total:
        raise RuntimeError(
            f"Accepted only {len(accepted)}/{total} layouts after {attempted} candidates; "
            f"{rejected} were rejected. Increase --max-candidates-per-layout."
        )

    train = accepted[:train_target]
    validation = accepted[train_target:]
    if set(map(canonical_layout, train)) & set(map(canonical_layout, validation)):
        raise RuntimeError("Train and validation layout families overlap.")

    output_dir.mkdir(parents=True)
    train_path = output_dir / "train.epd"
    validation_path = output_dir / "validation.epd"
    if train:
        write_book(train_path, train)
    if validation:
        write_book(validation_path, validation)

    manifest = {
        "variant": "augmentchess-stage1",
        "seed": args.seed,
        "mode": args.mode,
        "train_layout_families": len(train),
        "validation_layout_families": len(validation),
        "epd_lines_per_layout": 4,
        "piece_contract": (
            "one King per side; 2-8 pawn-family pieces including at least one ordinary "
            "and one Berolina Pawn; 18-24 total pieces per side; Stage 0+1 non-king/"
            "non-pawn types sampled with replacement; 8x8 board"
        ),
        "piece_roster": sorted(ALL_TYPES),
        "pawn_types": list(PAWN_TYPES),
        "legality": "both sides not in check and have at least one legal move",
        "generator_and_runtime_engines": [str(engine) for engine in engines],
        "variant_config": args.variant_config,
        "candidate_attempts": attempted,
        "rejected_layouts": rejected,
        "excluded_layout_families": len(excluded),
        "train_epd_sha256": file_sha256(train_path) if train else None,
        "validation_epd_sha256": file_sha256(validation_path) if validation else None,
    }
    (output_dir / "layout_books.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    if train:
        print(f"[stage1-layouts] train={len(train)} ({len(train) * 4} FENs)")
        print(f"[stage1-layouts] train_book={train_path}")
    if validation:
        print(
            f"[stage1-layouts] validation={len(validation)} "
            f"({len(validation) * 4} FENs)"
        )
        print(f"[stage1-layouts] validation_book={validation_path}")
    print(f"[stage1-layouts] attempted={attempted}; rejected={rejected}")
    print(f"[stage1-layouts] manifest={output_dir / 'layout_books.json'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
