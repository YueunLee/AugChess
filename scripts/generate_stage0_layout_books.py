#!/usr/bin/env python3
"""Generate engine-validated, train/OOD-disjoint Stage 0 opening books."""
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

NON_PAWN_TYPES = tuple("rnbqkchzuyaxmgl")
PAWN_TYPES = ("p",)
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
    """Create 16 types per side: 8 back rank, 6 second rank, 2 third rank."""
    pieces = [piece for piece in NON_PAWN_TYPES if piece != "k"]
    rng.shuffle(pieces)

    back_rank: list[str | None] = [None] * 8
    king_file = rng.randrange(8)
    back_rank[king_file] = "k"
    back_files = [file for file in range(8) if file != king_file]
    rng.shuffle(back_files)
    for file, piece in zip(back_files, pieces[:7]):
        back_rank[file] = piece

    second_rank: list[str | None] = [None] * 8
    pawn_file = rng.randrange(8)
    second_rank[pawn_file] = "p"
    second_files = [file for file in range(8) if file != pawn_file]
    rng.shuffle(second_files)
    for file, piece in zip(second_files[:5], pieces[7:12]):
        second_rank[file] = piece

    third_rank: list[str | None] = [None] * 8
    third_files = rng.sample(range(8), 2)
    for file, piece in zip(third_files, pieces[12:14]):
        third_rank[file] = piece

    black = (
        compress_rank(back_rank),
        compress_rank(second_rank),
        compress_rank(third_rank),
    )
    white = tuple(
        compress_rank([piece.upper() if piece is not None else None for piece in row])
        for row in (third_rank, second_rank, back_rank)
    )
    placement = "/".join((*black, "8", "8", *white))
    validate_layout_piece_contract(placement)
    return placement


def validate_layout_piece_contract(placement: str) -> None:
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError("Stage 0 layout must have eight ranks")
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
                raise ValueError(f"Unexpected Stage 0 symbol: {piece}")
            color = "white" if piece.isupper() else "black"
            counts[color][lower] += 1
            if lower == "p":
                expected_rank = 6 if piece.isupper() else 1
                if rank_index != expected_rank:
                    raise ValueError(f"Pawn is off its home rank: {piece}")
            elif lower == "k":
                expected_rank = 7 if piece.isupper() else 0
                if rank_index != expected_rank:
                    raise ValueError(f"King is off its back rank: {piece}")
    for color, values in counts.items():
        invalid = {piece: count for piece, count in values.items() if count != 1}
        if invalid:
            raise ValueError(f"{color} must have each Stage 0 type once: {invalid}")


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
        self.send("setoption name UCI_Variant value augmentchess-stage0")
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
    parser.add_argument("--train-layouts", type=int, default=128)
    parser.add_argument("--ood-layouts", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--engine", type=Path, action="append", required=True)
    parser.add_argument("--variant-config", default="variants/augmentchess_stage0_nnue.ini")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--max-candidates-per-layout", type=int, default=100)
    args = parser.parse_args()

    if args.train_layouts < 2 or args.ood_layouts < 2:
        parser.error("At least two train and two OOD layouts are required.")
    if args.timeout_seconds <= 0 or args.max_candidates_per_layout <= 0:
        parser.error("timeout and candidate limits must be positive.")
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

    total = args.train_layouts + args.ood_layouts
    maximum_attempts = total * args.max_candidates_per_layout
    rng = random.Random(args.seed)
    accepted: list[str] = []
    seen: set[str] = set()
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
                            f"Generator/runtime Stage 0 disagreement at position {index}: "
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

    train = accepted[:args.train_layouts]
    ood = accepted[args.train_layouts:]
    if set(map(canonical_layout, train)) & set(map(canonical_layout, ood)):
        raise RuntimeError("Train and OOD layout families overlap.")
    output_dir.mkdir(parents=True)
    train_path = output_dir / "train.epd"
    ood_path = output_dir / "ood.epd"
    write_book(train_path, train)
    write_book(ood_path, ood)
    manifest = {
        "variant": "augmentchess-stage0",
        "seed": args.seed,
        "train_layout_families": len(train),
        "ood_layout_families": len(ood),
        "epd_lines_per_layout": 4,
        "piece_contract": "16 unique types per side; King on back rank; Pawn on home pawn rank",
        "legality": "both sides not in check and have at least one legal move",
        "generator_and_runtime_engines": [str(engine) for engine in engines],
        "variant_config": args.variant_config,
        "candidate_attempts": attempted,
        "rejected_layouts": rejected,
        "train_epd_sha256": file_sha256(train_path),
        "ood_epd_sha256": file_sha256(ood_path),
    }
    (output_dir / "layout_books.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[stage0-layouts] train={len(train)} ({len(train) * 4} FENs)")
    print(f"[stage0-layouts] OOD={len(ood)} ({len(ood) * 4} FENs)")
    print(f"[stage0-layouts] attempted={attempted}; rejected={rejected}")
    print(f"[stage0-layouts] train_book={train_path}")
    print(f"[stage0-layouts] ood_book={ood_path}")
    print(f"[stage0-layouts] manifest={output_dir / 'layout_books.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
