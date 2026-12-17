#!/usr/bin/env python3
"""Compare M1 Classical and NNUE evaluations on book and deterministic walkout positions."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import queue
import random
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median
from typing import Optional


MOVE_LINE = re.compile(r"^([a-h][1-8][a-h][1-8][A-Za-z+.-]*):\s+\d+\s*$")
STATIC_EVAL_LINE = re.compile(
    r"^\s*(Classical evaluation|NNUE evaluation|Final evaluation)\s+([+-]?\d+(?:\.\d+)?)\s+\(white side\)"
)


class UciError(RuntimeError):
    pass


class UciEngine:
    def __init__(self, executable: Path, root: Path, config: Path, network: Path,
                 use_nnue: bool, threads: int, hash_mb: int, timeout: float):
        self.timeout = timeout
        self.lines: queue.Queue[Optional[str]] = queue.Queue()
        self.proc = subprocess.Popen(
            [str(executable)], cwd=str(root), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", bufsize=1,
        )
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()
        try:
            self._send(f"load {config}")
            self._send("uci")
            self._wait_for(lambda line: line.strip() == "uciok", self.timeout)
            self._send("setoption name UCI_Variant value augmentchess-m1")
            self._send(f"setoption name EvalFile value {network}")
            self._send(f"setoption name Use NNUE value {'true' if use_nnue else 'false'}")
            self._send(f"setoption name Threads value {threads}")
            self._send(f"setoption name Hash value {hash_mb}")
            self._ready()

            # Fairy-Stockfish emits the evaluation-mode confirmation from
            # Eval::NNUE::verify(), which is called when a search starts,
            # not when setoption/isready is processed. Probe one depth and
            # validate the actual active evaluator/network rather than
            # expecting this message during option setup.
            self._send("position startpos")
            self._send("go depth 1")
            probe_lines = self._wait_for(
                lambda line: line.startswith("bestmove "),
                self.timeout,
            )
            expected = "NNUE evaluation using" if use_nnue else "classical evaluation enabled"
            if not any(expected in line for line in probe_lines):
                raise UciError(
                    f"Engine did not confirm {'NNUE' if use_nnue else 'Classical'} evaluation "
                    f"during the startup probe. Expected log fragment: {expected!r}. "
                    f"Probe output: {probe_lines[-25:]}"
                )
            # Do not let the bootstrap search influence any measured search.
            self._send("ucinewgame")
        except Exception:
            self.close()
            raise

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        for raw in self.proc.stdout:
            self.lines.put(raw.rstrip("\r\n"))
        self.lines.put(None)

    def _send(self, command: str) -> None:
        if self.proc.poll() is not None:
            raise UciError(f"Engine exited with status {self.proc.returncode}")
        assert self.proc.stdin is not None
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def _wait_for(self, predicate, timeout: float) -> list[str]:
        deadline = time.monotonic() + timeout
        received: list[str] = []
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for engine output. Last lines: {received[-15:]}")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError(f"Timed out waiting for engine output. Last lines: {received[-15:]}")
            if line is None:
                raise UciError(f"Engine closed stdout. Last lines: {received[-15:]}")
            received.append(line)
            if predicate(line):
                return received

    def _ready(self) -> list[str]:
        self._send("isready")
        return self._wait_for(lambda line: line.strip() == "readyok", self.timeout)

    def legal_moves(self, position_command: str) -> list[str]:
        self._send(position_command)
        self._send("go perft 1")
        lines = self._wait_for(lambda line: "Nodes searched:" in line, self.timeout)
        moves = []
        for line in lines:
            match = MOVE_LINE.match(line.strip())
            if match:
                moves.append(match.group(1))
        return sorted(set(moves))

    def static_evaluations(self, position_command: str) -> dict:
        """Read eval-trace values. Fairy-Stockfish prints these in pawn units, not cp."""
        self._send(position_command)
        self._send("eval")
        lines = self._wait_for(lambda line: "Final evaluation" in line, self.timeout)
        values = {}
        for line in lines:
            match = STATIC_EVAL_LINE.match(line)
            if match:
                key = {
                    "Classical evaluation": "classical_static_white_pawns",
                    "NNUE evaluation": "nnue_raw_static_white_pawns",
                    # Final evaluation is the actual scaled/adjusted evaluator
                    # result used by search, displayed from White's perspective.
                    "Final evaluation": "nnue_applied_static_white_pawns",
                }[match.group(1)]
                values[key] = float(match.group(2))
        return {
            "classical_static_white_pawns": values.get("classical_static_white_pawns", ""),
            "nnue_raw_static_white_pawns": values.get("nnue_raw_static_white_pawns", ""),
            "nnue_applied_static_white_pawns": values.get("nnue_applied_static_white_pawns", ""),
        }

    def search(self, position_command: str, depth: int) -> dict:
        self._send("ucinewgame")  # Clear the transposition table between positions.
        self._send(position_command)
        self._send(f"go depth {depth}")
        lines = self._wait_for(lambda line: line.startswith("bestmove "), self.timeout)
        bestmove_line = next(line for line in reversed(lines) if line.startswith("bestmove "))
        best_tokens = bestmove_line.split()
        bestmove = best_tokens[1] if len(best_tokens) > 1 else "(missing)"

        best_info = None
        for line in lines:
            tokens = line.split()
            if not tokens or tokens[0] != "info":
                continue
            try:
                d = int(tokens[tokens.index("depth") + 1])
                multipv_idx = tokens.index("multipv") if "multipv" in tokens else None
                if multipv_idx is not None and int(tokens[multipv_idx + 1]) != 1:
                    continue
                score_idx = tokens.index("score")
                score_kind = tokens[score_idx + 1]
                score_value = int(tokens[score_idx + 2])
                nodes = int(tokens[tokens.index("nodes") + 1])
                nps = int(tokens[tokens.index("nps") + 1]) if "nps" in tokens else 0
                time_ms = int(tokens[tokens.index("time") + 1]) if "time" in tokens else 0
                pv = " ".join(tokens[tokens.index("pv") + 1:]) if "pv" in tokens else ""
            except (ValueError, IndexError):
                continue
            if best_info is None or d >= best_info["depth"]:
                best_info = {
                    "depth": d, "score_kind": score_kind, "score": score_value,
                    "nodes": nodes, "nps": nps, "time_ms": time_ms, "pv": pv,
                }

        if best_info is None or best_info["depth"] < depth:
            raise UciError(
                f"Search did not finish requested depth {depth}; "
                f"best info={best_info}; output tail={lines[-20:]}"
            )
        best_info["bestmove"] = bestmove
        return best_info

    def close(self) -> None:
        if getattr(self, "proc", None) is None:
            return
        if self.proc.poll() is None:
            try:
                self._send("quit")
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self.proc = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


@dataclass
class Position:
    label: str
    source: str
    command: str
    base_fen: str
    moves: tuple[str, ...] = ()


def read_book(path: Path, label: str) -> list[Position]:
    if not path.is_file():
        raise FileNotFoundError(path)
    positions = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        fen = raw.strip()
        if not fen or fen.startswith("#"):
            continue
        positions.append(Position(
            label=f"{label}_{line_no}", source=label,
            command=f"position fen {fen}", base_fen=fen,
        ))
    return positions


def add_random_walkouts(engine: UciEngine, roots: list[Position], walkouts: int,
                        milestones: list[int], seed: int) -> list[Position]:
    generated: list[Position] = []
    max_ply = max(milestones, default=0)
    for root_index, root in enumerate(roots):
        for walkout in range(walkouts):
            rng = random.Random(seed + root_index * 100_003 + walkout * 10_007)
            moves: list[str] = []
            targets = set(milestones)
            legal = engine.legal_moves(root.command)
            for ply in range(1, max_ply + 1):
                if not legal:
                    break
                moves.append(rng.choice(legal))
                command = root.command + " moves " + " ".join(moves)
                # Filter terminal positions before adding a comparison sample.
                legal = engine.legal_moves(command)
                if ply in targets and legal:
                    generated.append(Position(
                        label=f"{root.label}_walk{walkout + 1}_ply{ply}",
                        source=f"random_{root.source}",
                        command=command,
                        base_fen=root.base_fen,
                        moves=tuple(moves),
                    ))
    return generated


def safe_delta(classical: dict, nnue: dict):
    if classical["score_kind"] == "cp" and nnue["score_kind"] == "cp":
        delta = nnue["score"] - classical["score"]
        return delta, abs(delta)
    return "", ""


def side_to_move_after_walkout(position: Position) -> str:
    """Return side to move after replaying position.moves from its base FEN."""
    fields = position.base_fen.split()
    if len(fields) < 2 or fields[1] not in ("w", "b"):
        raise ValueError(f"Invalid base FEN side-to-move field: {position.base_fen}")
    side = fields[1]
    if len(position.moves) % 2:
        side = "b" if side == "w" else "w"
    return side


def finite_number(value) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--engine", type=Path, default=Path("engine/src/stockfish"))
    parser.add_argument("--network", type=Path, default=Path("training_data/m1/augmentchess-m1.nnue"))
    parser.add_argument("--config", type=Path, default=Path("variants/augmentchess_m1_nnue.ini"))
    parser.add_argument("--train-book", type=Path, default=Path("data/m1_train.epd"))
    parser.add_argument("--validation-book", type=Path, default=Path("data/m1_validation.epd"))
    parser.add_argument("--depth", type=int, default=6)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--hash-mb", type=int, default=32)
    parser.add_argument("--timeout", type=float, default=120.0, help="Maximum seconds per search/perft request")
    parser.add_argument("--walkouts", type=int, default=1, help="Uniform-random legal walks from each book FEN; 0 disables")
    parser.add_argument("--walkout-plies", default="12,24", help="Comma-separated plies sampled from each walkout")
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if args.depth < 1 or args.threads < 1 or args.hash_mb < 1 or args.timeout <= 0 or args.walkouts < 0:
        parser.error("depth/threads/hash must be positive, timeout must be positive, and walkouts nonnegative")
    try:
        milestones = sorted({int(part) for part in args.walkout_plies.split(",") if part.strip()})
    except ValueError:
        parser.error("--walkout-plies must be a comma-separated list of positive integers")
    if any(p < 1 for p in milestones):
        parser.error("--walkout-plies must contain only positive integers")
    if args.walkouts and not milestones:
        parser.error("--walkout-plies must not be empty when --walkouts is nonzero")

    root = args.root.resolve()

    def resolve_from_root(path: Path) -> Path:
        return path.resolve() if path.is_absolute() else (root / path).resolve()

    engine_path = resolve_from_root(args.engine)
    network_path = resolve_from_root(args.network)
    config_path = resolve_from_root(args.config)
    train_book_path = resolve_from_root(args.train_book)
    validation_book_path = resolve_from_root(args.validation_book)
    for path, description in ((engine_path, "engine"), (network_path, "network"),
                              (config_path, "variant config"), (train_book_path, "train book"),
                              (validation_book_path, "validation book")):
        if not path.exists():
            raise FileNotFoundError(f"{description} not found: {path}")
    if not engine_path.is_file():
        raise FileNotFoundError(f"engine is not a file: {engine_path}")

    roots = read_book(train_book_path, "train_book") + read_book(validation_book_path, "validation_book")
    if not roots:
        raise RuntimeError("No FENs found in the train/validation books")

    print(f"[compare] roots={len(roots)} depth={args.depth} threads={args.threads} hash={args.hash_mb} MB")
    print(f"[compare] engine={engine_path}")
    print(f"[compare] network={network_path}")

    # Random legal walkouts are deterministic coverage probes, not samples from .bin.
    with UciEngine(engine_path, root, config_path, network_path, False,
                   args.threads, args.hash_mb, args.timeout) as move_engine:
        walkout_positions = add_random_walkouts(
            move_engine, roots, args.walkouts, milestones, args.seed
        ) if args.walkouts else []

    positions = roots + walkout_positions
    print(f"[compare] total positions={len(positions)} (book={len(roots)}, walkouts={len(walkout_positions)})")

    records = []
    with UciEngine(engine_path, root, config_path, network_path, False,
                   args.threads, args.hash_mb, args.timeout) as classical_engine, \
         UciEngine(engine_path, root, config_path, network_path, True,
                   args.threads, args.hash_mb, args.timeout) as nnue_engine:
        for index, position in enumerate(positions, 1):
            # Eval trace under Use NNUE=true reports both static evaluators on the same FEN.
            static = nnue_engine.static_evaluations(position.command)
            classical = classical_engine.search(position.command, args.depth)
            nnue = nnue_engine.search(position.command, args.depth)
            delta, abs_delta = safe_delta(classical, nnue)

            # Eval::trace prints v / PawnValueEg (pawn units). UCI scores
            # use 100 * v / PawnValueEg (centipawns), so multiply trace values by 100.
            static_cp = {
                f"{key.removesuffix('_pawns')}_cp": value * 100.0 if finite_number(value) else ""
                for key, value in static.items()
            }
            raw_static_gap_pawns = (
                static["nnue_raw_static_white_pawns"] - static["classical_static_white_pawns"]
                if finite_number(static["nnue_raw_static_white_pawns"])
                and finite_number(static["classical_static_white_pawns"])
                else ""
            )
            raw_static_gap_cp = raw_static_gap_pawns * 100.0 if finite_number(raw_static_gap_pawns) else ""

            # Training labels are fixed-depth Classical search scores, expressed
            # from the side-to-move perspective. Convert to White perspective
            # before comparing against Eval::trace's White-perspective static score.
            side_to_move = side_to_move_after_walkout(position)
            classical_search_white_cp = (
                classical["score"] if side_to_move == "w" else -classical["score"]
            ) if classical["score_kind"] == "cp" else ""
            nnue_search_white_cp = (
                nnue["score"] if side_to_move == "w" else -nnue["score"]
            ) if nnue["score_kind"] == "cp" else ""
            teacher_target_residual_cp = (
                static_cp["nnue_applied_static_white_cp"] - classical_search_white_cp
                if finite_number(static_cp["nnue_applied_static_white_cp"])
                and finite_number(classical_search_white_cp)
                else ""
            )

            record = {
                "label": position.label,
                "source": position.source,
                "base_fen": position.base_fen,
                "moves": " ".join(position.moves),
                "side_to_move": side_to_move,
                "depth": args.depth,
                "classical_score_kind": classical["score_kind"],
                "classical_score_stm_cp": classical["score"],
                "classical_search_white_cp": classical_search_white_cp,
                "classical_bestmove": classical["bestmove"],
                "classical_nodes": classical["nodes"],
                "classical_nps": classical["nps"],
                "classical_pv": classical["pv"],
                "nnue_score_kind": nnue["score_kind"],
                "nnue_score_stm_cp": nnue["score"],
                "nnue_search_white_cp": nnue_search_white_cp,
                "nnue_bestmove": nnue["bestmove"],
                "nnue_nodes": nnue["nodes"],
                "nnue_nps": nnue["nps"],
                "nnue_pv": nnue["pv"],
                **static,
                **static_cp,
                "nnue_raw_minus_classical_static_cp": raw_static_gap_cp,
                "nnue_minus_classical_search_stm_cp": delta,
                "absolute_search_gap_cp": abs_delta,
                "nnue_applied_static_minus_classical_depth_search_cp": teacher_target_residual_cp,
                "absolute_teacher_target_residual_cp": abs(teacher_target_residual_cp) if finite_number(teacher_target_residual_cp) else "",
                "bestmove_match": classical["bestmove"] == nnue["bestmove"],
            }
            records.append(record)
            print(
                f"[{index:>3}/{len(positions)}] {position.label:<34} "
                f"classical={classical['score_kind']} {classical['score']:>5} "
                f"NNUE={nnue['score_kind']} {nnue['score']:>5} "
                f"raw_static_gap={raw_static_gap_cp if finite_number(raw_static_gap_cp) else 'n/a'}cp "
                f"teacher_resid={teacher_target_residual_cp if finite_number(teacher_target_residual_cp) else 'n/a'}cp "
                f"search_gap={delta if finite_number(delta) else 'n/a'}cp "
                f"bestmove={'=' if record['bestmove_match'] else '!='}"
            )

    output = args.output
    if output is None:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        output = Path("training_data/m1") / f"evaluator_comparison_{stamp}.csv"
    output = resolve_from_root(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    search_gaps = [r["absolute_search_gap_cp"] for r in records
                   if finite_number(r["absolute_search_gap_cp"])]
    raw_static_gaps = [abs(r["nnue_raw_minus_classical_static_cp"]) for r in records
                       if finite_number(r["nnue_raw_minus_classical_static_cp"])]
    teacher_residuals = [r["absolute_teacher_target_residual_cp"] for r in records
                         if finite_number(r["absolute_teacher_target_residual_cp"])]
    matches = sum(bool(r["bestmove_match"]) for r in records)
    print("\n=== Summary ===")
    print(f"Positions: {len(records)}")
    print(f"Best-move agreement: {matches}/{len(records)} ({100.0 * matches / len(records):.1f}%)")
    if raw_static_gaps:
        print(
            "Absolute raw-NNUE vs Classical STATIC-eval gap (cp; reference only): "
            f"mean={mean(raw_static_gaps):.1f}, median={median(raw_static_gaps):.1f}, "
            f"max={max(raw_static_gaps):.1f}"
        )
    if teacher_residuals:
        print(
            "Absolute applied-NNUE STATIC-eval vs Classical depth-search target gap (cp): "
            f"mean={mean(teacher_residuals):.1f}, median={median(teacher_residuals):.1f}, "
            f"max={max(teacher_residuals):.1f} (mate targets omitted)"
        )
    if search_gaps:
        print(
            f"Absolute depth-{args.depth} Classical-vs-NNUE SEARCH gap (cp): "
            f"mean={mean(search_gaps):.1f}, median={median(search_gaps):.1f}, max={max(search_gaps)}"
        )
    print(f"CSV: {output}")
    print("Fixed-depth comparisons are not a playing-strength/Elo test.")
    print("Random-walk positions are legal-move coverage probes, not samples from train.bin/validation.bin.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (UciError, TimeoutError, subprocess.SubprocessError, OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
