#!/usr/bin/env python3
"""Matched-colour, fixed-node M1 NNUE engine match with layout-cluster CI."""
from __future__ import annotations

import argparse
import csv
import json
import math
import queue
import random
import re
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

MOVE_RE = re.compile(r"^([a-h][1-8])([a-h][1-8])([a-zA-Z]?)$")
SCORE_RE = re.compile(r"\bscore\s+(cp|mate)\s+(-?\d+)")


def _board_from_fen(fen: str) -> list[list[str]]:
    fields = fen.split()
    if len(fields) < 4:
        raise ValueError(f"Expected a FEN with at least four fields: {fen!r}")
    rows: list[list[str]] = []
    for rank in fields[0].split("/"):
        row: list[str] = []
        for char in rank:
            if char.isdigit():
                row.extend([""] * int(char))
            elif char.isalpha():
                row.append(char)
            else:
                raise ValueError(f"Unsupported FEN board symbol {char!r} in {fen!r}")
        if len(row) != 8:
            raise ValueError(f"FEN rank does not expand to eight files: {rank!r}")
        rows.append(row)
    if len(rows) != 8:
        raise ValueError(f"FEN must contain eight ranks: {fen!r}")
    return rows


def normalize_fen(fen: str) -> str:
    fields = fen.split()
    if len(fields) == 4:
        fields += ["0", "1"]
    if len(fields) != 6:
        raise ValueError(f"Expected a 4- or 6-field FEN, got {len(fields)} fields")
    if fields[1] not in ("w", "b"):
        raise ValueError(f"Invalid FEN active color: {fields[1]!r}")
    _board_from_fen(" ".join(fields))
    int(fields[4]); int(fields[5])
    return " ".join(fields)


def _square_to_rc(square: str) -> tuple[int, int]:
    if not re.fullmatch(r"[a-h][1-8]", square):
        raise ValueError(f"Invalid UCI square: {square!r}")
    return 8 - int(square[1]), ord(square[0]) - ord("a")


def _board_to_fen(board: list[list[str]]) -> str:
    ranks: list[str] = []
    for row in board:
        out = ""
        empty = 0
        for piece in row:
            if not piece:
                empty += 1
            else:
                if empty:
                    out += str(empty)
                    empty = 0
                out += piece
        if empty:
            out += str(empty)
        ranks.append(out)
    return "/".join(ranks)


def position_key(fen: str) -> str:
    """FEN repetition key, omitting an EP target with no adjacent capturer.

    This uses the standard pseudo-legal adjacent-pawn test. A pinned pawn may
    still make the EP capture illegal; that rare case can undercount a draw but
    cannot create a false repetition when no adjacent pawn exists.
    """
    fields = normalize_fen(fen).split()
    ep = fields[3]
    if ep != "-":
        board = _board_from_fen(" ".join(fields))
        side = fields[1]
        source_rank = 5 if side == "w" else 4
        pawn = "P" if side == "w" else "p"
        ep_file = ord(ep[0]) - ord("a")
        row = 8 - source_rank
        capturer_exists = any(
            0 <= file_index < 8 and board[row][file_index] == pawn
            for file_index in (ep_file - 1, ep_file + 1)
        )
        if not capturer_exists:
            ep = "-"
    return " ".join(fields[:3] + [ep])


def apply_uci_move(fen: str, move: str) -> str:
    """Apply a coordinate UCI move to FEN for repetition/50-move tracking.

    The engine remains the legality authority. This small state updater only
    tracks board placement and standard FEN counters; it does not generate moves.
    M1 has no pockets, and all current M1 moves use coordinate notation.
    """
    fen = normalize_fen(fen)
    match = MOVE_RE.fullmatch(move)
    if not match:
        raise ValueError(f"Unsupported/non-coordinate UCI move: {move!r}")
    source, target, promotion = match.groups()
    fields = fen.split()
    board = _board_from_fen(fen)
    fr, fc = _square_to_rc(source)
    tr, tc = _square_to_rc(target)
    piece = board[fr][fc]
    if not piece:
        raise ValueError(f"UCI move {move!r} starts from an empty square in {fen!r}")
    side = fields[1]
    is_white = side == "w"
    if (piece.isupper()) != is_white:
        raise ValueError(f"UCI move {move!r} has wrong-side source piece {piece!r}")

    target_piece = board[tr][tc]
    ep_square = fields[3]
    is_pawn = piece.lower() == "p"
    is_capture = bool(target_piece)

    # En-passant capture.
    if is_pawn and target == ep_square and not target_piece and fc != tc:
        captured_rank = int(target[1]) - (1 if is_white else -1)
        cr, cc = _square_to_rc(f"{target[0]}{captured_rank}")
        if board[cr][cc]:
            is_capture = True
            board[cr][cc] = ""

    board[fr][fc] = ""
    moved_piece = piece
    if promotion:
        moved_piece = promotion.upper() if is_white else promotion.lower()
    board[tr][tc] = moved_piece

    # Orthodox castling notation e1g1/e1c1/e8g8/e8c8.
    if piece.lower() == "k" and fr == tr and abs(tc - fc) == 2:
        if tc > fc:
            rook_from, rook_to = (fr, 7), (fr, 5)
        else:
            rook_from, rook_to = (fr, 0), (fr, 3)
        rook = board[rook_from[0]][rook_from[1]]
        if rook:
            board[rook_from[0]][rook_from[1]] = ""
            board[rook_to[0]][rook_to[1]] = rook

    # Update castling rights for king/rook moves and rook captures.
    rights = fields[2] if fields[2] != "-" else ""
    remove: set[str] = set()
    if piece == "K":
        remove.update("KQ")
    elif piece == "k":
        remove.update("kq")
    if piece == "R":
        if source == "h1": remove.add("K")
        if source == "a1": remove.add("Q")
    elif piece == "r":
        if source == "h8": remove.add("k")
        if source == "a8": remove.add("q")
    captured = target_piece
    if captured == "R":
        if target == "h1": remove.add("K")
        if target == "a1": remove.add("Q")
    elif captured == "r":
        if target == "h8": remove.add("k")
        if target == "a8": remove.add("q")
    rights = "".join(ch for ch in "KQkq" if ch in rights and ch not in remove) or "-"

    next_ep = "-"
    if is_pawn and abs(tr - fr) == 2:
        middle_rank = (int(source[1]) + int(target[1])) // 2
        next_ep = f"{source[0]}{middle_rank}"

    halfmove = 0 if is_pawn or is_capture else int(fields[4]) + 1
    fullmove = int(fields[5]) + (0 if is_white else 1)
    next_side = "b" if is_white else "w"
    return f"{_board_to_fen(board)} {next_side} {rights} {next_ep} {halfmove} {fullmove}"


def _score_from_info(lines: Iterable[str]) -> tuple[str | None, int | None]:
    score_type: str | None = None
    score_value: int | None = None
    for line in lines:
        match = SCORE_RE.search(line)
        if match:
            score_type, raw = match.groups()
            score_value = int(raw)
    return score_type, score_value


class UciEngine:
    def __init__(
        self,
        binary: Path,
        network: Path,
        *,
        root: Path,
        variant_config: str,
        threads: int,
        hash_mb: int,
        timeout: float,
    ) -> None:
        self.timeout = timeout
        self.lines: queue.Queue[str | None] = queue.Queue()
        self.proc = subprocess.Popen(
            [str(binary)], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            bufsize=1,
        )
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()
        self.nnue_confirmed = False
        self._send(f"load {variant_config}")
        self._send("uci")
        self._wait_for(lambda line: line.strip() == "uciok", "uciok")
        self._send("setoption name UCI_Variant value augmentchess-m1")
        self._send(f"setoption name Threads value {threads}")
        self._send(f"setoption name Hash value {hash_mb}")
        network_option = network.relative_to(root).as_posix()
        self._send(f"setoption name EvalFile value {network_option}")
        self._send("setoption name Use NNUE value true")
        self._send("setoption name PruneAtShallowDepth value false")
        self._send("isready")
        self._wait_for(lambda line: line.strip() == "readyok", "readyok")

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                self.lines.put(line.rstrip("\r\n"))
        finally:
            self.lines.put(None)

    def _send(self, command: str) -> None:
        if self.proc.poll() is not None:
            raise RuntimeError(f"UCI engine exited before command: {command}")
        assert self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def _wait_for(self, predicate, label: str, timeout: float | None = None) -> list[str]:
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        collected: list[str] = []
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for {label}; recent output: {collected[-20:]}")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(f"Timed out waiting for {label}; recent output: {collected[-20:]}") from exc
            if line is None:
                raise RuntimeError(f"UCI engine closed stdout while waiting for {label}; output: {collected[-20:]}")
            collected.append(line)
            if "NNUE evaluation using" in line:
                self.nnue_confirmed = True
            if predicate(line):
                return collected

    def new_game(self) -> None:
        self._send("ucinewgame")
        self._send("isready")
        self._wait_for(lambda line: line.strip() == "readyok", "readyok after ucinewgame")

    def search(self, start_fen: str, moves: list[str], nodes: int) -> tuple[str, tuple[str | None, int | None], list[str]]:
        position = f"position fen {start_fen}"
        if moves:
            position += " moves " + " ".join(moves)
        self._send(position)
        self._send(f"go nodes {nodes}")
        lines = self._wait_for(lambda line: line.startswith("bestmove "), "bestmove", timeout=self.timeout)
        parts = lines[-1].split()
        move = parts[1] if len(parts) > 1 else "(none)"
        score = _score_from_info(lines)
        return move, score, lines

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self._send("quit")
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()
                self.proc.wait(timeout=5)

    def __enter__(self) -> "UciEngine":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def _terminal_no_move(side_to_move: str, score: tuple[str | None, int | None]) -> tuple[str, str]:
    kind, value = score
    is_mate = kind == "mate" or (kind == "cp" and value is not None and abs(value) >= 29000)
    if is_mate:
        return ("0-1" if side_to_move == "w" else "1-0"), "checkmate"
    return "1/2-1/2", "stalemate_or_no_legal_moves"


def play_game(
    start_fen: str,
    white: UciEngine,
    black: UciEngine,
    *,
    nodes: int,
    max_plies: int,
) -> tuple[str, str, int, str]:
    start_fen = normalize_fen(start_fen)
    current_fen = start_fen
    moves: list[str] = []
    repetition = Counter({position_key(current_fen): 1})
    for ply in range(max_plies):
        side = current_fen.split()[1]
        active = white if side == "w" else black
        move, score, _lines = active.search(start_fen, moves, nodes)
        if move in ("(none)", "0000", "null", "resign"):
            if move == "resign":
                result = "0-1" if side == "w" else "1-0"
                return result, "resignation", ply, current_fen
            result, reason = _terminal_no_move(side, score)
            return result, reason, ply, current_fen
        current_fen = apply_uci_move(current_fen, move)
        moves.append(move)
        key = position_key(current_fen)
        repetition[key] += 1
        if repetition[key] >= 3:
            return "1/2-1/2", "threefold_repetition", ply + 1, current_fen
        halfmove = int(current_fen.split()[4])
        if halfmove >= 100:
            return "1/2-1/2", "fifty_move_rule", ply + 1, current_fen
    return "1/2-1/2", "max_plies", max_plies, current_fen


def read_fen_families(book: Path) -> list[list[str]]:
    lines = [line.strip() for line in book.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"Opening book is empty: {book}")
    if len(lines) % 4:
        raise ValueError(f"Expected four FEN lines per layout family; got {len(lines)} lines")
    families: list[list[str]] = []
    for index in range(0, len(lines), 4):
        families.append([normalize_fen(line) for line in lines[index:index + 4]])
    return families


def _bootstrap_ci(
    values: list[float], *, seed: int, confidence_level: float = 0.95, samples: int = 50000
) -> tuple[float, float]:
    if len(values) < 2:
        raise ValueError("At least two independent layout families are required for a CI")
    if not 0.0 < confidence_level < 1.0:
        raise ValueError("confidence_level must be strictly between 0 and 1")
    rng = random.Random(seed)
    n = len(values)
    means: list[float] = []
    for _ in range(samples):
        means.append(sum(values[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    tail = (1.0 - confidence_level) / 2.0
    lower = means[int(tail * (samples - 1))]
    upper = means[int((1.0 - tail) * (samples - 1))]
    return lower, upper


def _elo(score: float) -> float:
    clipped = min(1.0 - 1e-9, max(1e-9, score))
    return 400.0 * math.log10(clipped / (1.0 - clipped))


def run_match(args: argparse.Namespace) -> dict:
    root = args.root.resolve()
    engine_bin = (args.engine if args.engine.is_absolute() else root / args.engine).resolve()
    network_a = (root / args.candidate_a).resolve()
    network_b = (root / args.candidate_b).resolve()
    book = (root / args.book).resolve()
    out_dir = (root / args.out_dir).resolve()
    for name, path in (("engine", engine_bin), ("candidate A", network_a), ("candidate B", network_b), ("book", book)):
        if not path.exists() or (name != "book" and not path.is_file()):
            raise FileNotFoundError(f"{name} not found: {path}")
    if not os_access_executable(engine_bin):
        raise PermissionError(f"Engine is not executable: {engine_bin}")
    if network_a == network_b:
        raise ValueError("Candidate A and B must be different network files")
    try:
        rel_a = network_a.relative_to(root)
        rel_b = network_b.relative_to(root)
    except ValueError as exc:
        raise ValueError("Both NNUE files must be inside the repository root") from exc
    if any(any(ch.isspace() for ch in str(p)) for p in (rel_a, rel_b)):
        raise ValueError("Repo-relative NNUE paths must not contain whitespace")
    if args.nodes <= 0 or args.max_plies <= 0 or args.threads <= 0 or args.hash_mb <= 0:
        raise ValueError("nodes, max_plies, threads and hash_mb must be positive")
    if args.max_families < 2:
        raise ValueError("max_families must be at least 2")
    families = read_fen_families(book)
    rng = random.Random(args.seed)
    if args.max_families < len(families):
        selected_indices = sorted(rng.sample(range(len(families)), args.max_families))
    else:
        selected_indices = list(range(len(families)))
    out_dir.mkdir(parents=True, exist_ok=False)
    results_path = out_dir / "games.csv"
    family_scores: dict[int, list[float]] = defaultdict(list)
    terminations: Counter[str] = Counter()
    all_records: list[dict] = []

    with UciEngine(engine_bin, network_a, root=root, variant_config=args.variant_config,
                   threads=args.threads, hash_mb=args.hash_mb, timeout=args.timeout) as engine_a, \
         UciEngine(engine_bin, network_b, root=root, variant_config=args.variant_config,
                   threads=args.threads, hash_mb=args.hash_mb, timeout=args.timeout) as engine_b, \
         results_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "layout_family", "fen_index", "color_swap", "white_model", "black_model",
            "result", "candidate_a_points", "termination", "plies", "final_fen",
        ])
        writer.writeheader()
        game_number = 0
        for family_id in selected_indices:
            for fen_index, start_fen in enumerate(families[family_id]):
                for color_swap in (0, 1):
                    engine_a.new_game()
                    engine_b.new_game()
                    if color_swap == 0:
                        white, black = engine_a, engine_b
                        white_name, black_name = args.name_a, args.name_b
                    else:
                        white, black = engine_b, engine_a
                        white_name, black_name = args.name_b, args.name_a
                    result, termination, plies, final_fen = play_game(
                        start_fen, white, black, nodes=args.nodes, max_plies=args.max_plies
                    )
                    if result == "1-0":
                        a_points = 1.0 if white is engine_a else 0.0
                    elif result == "0-1":
                        a_points = 1.0 if black is engine_a else 0.0
                    else:
                        a_points = 0.5
                    family_scores[family_id].append(a_points)
                    terminations[termination] += 1
                    row = {
                        "layout_family": family_id,
                        "fen_index": fen_index,
                        "color_swap": color_swap,
                        "white_model": white_name,
                        "black_model": black_name,
                        "result": result,
                        "candidate_a_points": a_points,
                        "termination": termination,
                        "plies": plies,
                        "final_fen": final_fen,
                    }
                    writer.writerow(row)
                    handle.flush()
                    all_records.append(row)
                    game_number += 1
                    if args.progress_every and game_number % args.progress_every == 0:
                        print(f"[match] games={game_number} families={len(family_scores)}", flush=True)

    if not engine_a.nnue_confirmed or not engine_b.nnue_confirmed:
        raise RuntimeError(
            "Both runtime processes must explicitly confirm 'NNUE evaluation using'; "
            f"candidate A confirmed={engine_a.nnue_confirmed}, B confirmed={engine_b.nnue_confirmed}"
        )

    cluster_scores = [sum(family_scores[index]) / len(family_scores[index]) for index in selected_indices]
    score_a = sum(cluster_scores) / len(cluster_scores)
    ci_lower, ci_upper = _bootstrap_ci(
        cluster_scores, seed=args.seed + 991, confidence_level=args.confidence_level
    )
    # Keep the conventional 95% descriptive interval distinct from the
    # Bonferroni-adjusted interval used by the promotion gate.
    ci95_lower, ci95_upper = _bootstrap_ci(
        cluster_scores, seed=args.seed + 992, confidence_level=0.95
    )
    summary = {
        "candidate_a": args.name_a,
        "candidate_b": args.name_b,
        "network_a": str(network_a.relative_to(root)),
        "network_b": str(network_b.relative_to(root)),
        "book": str(book.relative_to(root)),
        "nodes_per_move": args.nodes,
        "threads_per_engine": args.threads,
        "max_plies": args.max_plies,
        "confidence_level": args.confidence_level,
        "layout_families": len(selected_indices),
        "games": len(all_records),
        "games_per_family": {str(k): len(v) for k, v in family_scores.items()},
        "candidate_a_score": score_a,
        "candidate_a_score_ci": [ci_lower, ci_upper],
        "candidate_a_score_ci_confidence_level": args.confidence_level,
        "candidate_a_elo_estimate": _elo(score_a),
        "candidate_a_elo_ci95": [_elo(ci95_lower), _elo(ci95_upper)],
        "candidate_a_elo_ci_adjusted": [_elo(ci_lower), _elo(ci_upper)],
        "candidate_a_elo_ci_adjusted_confidence_level": args.confidence_level,
        "promote_a_over_b": ci_lower > 0.5,
        "promote_b_over_a": ci_upper < 0.5,
        "termination_counts": dict(terminations),
        "cluster_scores": cluster_scores,
        "seed": args.seed,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return summary


def os_access_executable(path: Path) -> bool:
    import os
    return path.is_file() and os.access(path, os.X_OK)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--engine", type=Path, default=Path("engine/src/stockfish"))
    parser.add_argument("--candidate-a", required=True, help="Repo-relative candidate-A NNUE path")
    parser.add_argument("--candidate-b", required=True, help="Repo-relative candidate-B NNUE path")
    parser.add_argument("--name-a", default="candidate-A")
    parser.add_argument("--name-b", default="candidate-B")
    parser.add_argument("--book", required=True, help="FEN-only EPD book with four lines per layout family")
    parser.add_argument("--out-dir", required=True, help="New repo-relative output directory")
    parser.add_argument("--variant-config", default="variants/augmentchess_m1_nnue.ini")
    parser.add_argument("--nodes", type=int, default=5000, help="Fixed nodes per move")
    parser.add_argument("--max-plies", type=int, default=400)
    parser.add_argument("--max-families", type=int, default=64)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--hash-mb", type=int, default=64)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--confidence-level", type=float, default=0.95)
    parser.add_argument("--progress-every", type=int, default=20)
    args = parser.parse_args()
    if not 0.0 < args.confidence_level < 1.0:
        parser.error("--confidence-level must be strictly between 0 and 1")
    try:
        run_match(args)
        return 0
    except (OSError, RuntimeError, TimeoutError, ValueError, PermissionError) as exc:
        print(f"[match] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
