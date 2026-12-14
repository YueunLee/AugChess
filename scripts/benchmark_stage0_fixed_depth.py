#!/usr/bin/env python3
"""Compare Fairy-Stockfish depth-6 and depth-8 scores on identical Stage 0 FENs."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import select
import statistics
import subprocess
import time
from pathlib import Path

SCORE_RE = re.compile(r"\bscore\s+(cp|mate)\s+(-?\d+)")
DEPTH_RE = re.compile(r"\bdepth\s+(\d+)")
NODES_RE = re.compile(r"\bnodes\s+(\d+)")
TIME_RE = re.compile(r"\btime\s+(\d+)")
MULTIPV_RE = re.compile(r"\bmultipv\s+(\d+)")


class UciEngine:
    def __init__(
        self,
        executable: Path,
        cwd: Path,
        variant_config: str,
        variant_name: str,
        use_nnue: bool,
        eval_file: str | None,
        threads: int,
        hash_mb: int,
        timeout: float,
        multipv: int,
    ):
        self.timeout = timeout
        self.multipv = multipv
        self.process = subprocess.Popen(
            [str(executable)],
            cwd=str(cwd),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
        )
        if self.process.stdin is None or self.process.stdout is None:
            raise RuntimeError("Could not open engine stdin/stdout")
        self.fd = self.process.stdout.fileno()
        self.pending = bytearray()
        self.startup_lines: list[str] = []

        self.send(f"load {variant_config}")
        self.send("uci")
        self._read_until("uciok", self.startup_lines)
        self.send(f"setoption name UCI_Variant value {variant_name}")
        self.send(f"setoption name Threads value {threads}")
        self.send(f"setoption name Hash value {hash_mb}")
        # Match the generator's set_recommended_uci_options configuration.
        self.send("setoption name Skill Level value 20")
        self.send("setoption name UCI_Chess960 value false")
        self.send("setoption name UCI_AnalyseMode value false")
        self.send("setoption name UCI_LimitStrength value false")
        self.send("setoption name PruneAtShallowDepth value false")
        self.send("setoption name EnableTranspositionTable value true")
        self.send(f"setoption name MultiPV value {multipv}")
        if use_nnue:
            if not eval_file:
                raise ValueError("NNUE evaluation requested without an EvalFile")
            self.send(f"setoption name EvalFile value {eval_file}")
        self.send(f"setoption name Use NNUE value {'true' if use_nnue else 'false'}")
        self.send("setoption name MultiPV value 1")
        self.send("isready")
        self._read_until("readyok", self.startup_lines)
        if use_nnue and not any("NNUE evaluation using" in line for line in self.startup_lines):
            # Some builds print the activation line only after the first position/eval.
            self.send("position startpos")
            self.send("eval")
            extra: list[str] = []
            self._read_available(extra, timeout=min(timeout, 5.0))
            self.startup_lines.extend(extra)
            if not any("NNUE evaluation using" in line for line in self.startup_lines):
                self.close()
                raise RuntimeError("NNUE was requested but engine did not confirm NNUE activation")

    def send(self, command: str) -> None:
        assert self.process.stdin is not None
        if self.process.poll() is not None:
            raise RuntimeError(f"Engine exited before command: {command}")
        self.process.stdin.write((command + "\n").encode("utf-8"))
        self.process.stdin.flush()

    def _read_line(self, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        while True:
            newline = self.pending.find(b"\n")
            if newline >= 0:
                raw = bytes(self.pending[:newline])
                del self.pending[:newline + 1]
                return raw.decode("utf-8", errors="replace").strip()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Timed out waiting for engine output")
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                raise TimeoutError("Timed out waiting for engine output")
            chunk = os.read(self.fd, 8192)
            if not chunk:
                raise RuntimeError("Engine closed stdout unexpectedly")
            self.pending.extend(chunk)

    def _read_until(self, token: str, sink: list[str]) -> None:
        while True:
            line = self._read_line(self.timeout)
            sink.append(line)
            if line == token:
                return
            if self.process.poll() is not None:
                raise RuntimeError(f"Engine exited while waiting for {token}: {sink[-10:]}")

    def _read_available(self, sink: list[str], timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            newline = self.pending.find(b"\\n")
            if newline >= 0:
                raw = bytes(self.pending[:newline])
                del self.pending[:newline + 1]
                sink.append(raw.decode("utf-8", errors="replace").strip())
                continue
            ready, _, _ = select.select([self.fd], [], [], 0)
            if not ready:
                return
            try:
                sink.append(self._read_line(max(0.01, deadline - time.monotonic())))
            except TimeoutError:
                return

    def search(self, fen: str, depth: int) -> dict:
        self.send("ucinewgame")
        self.send(f"position fen {fen}")
        start = time.perf_counter()
        self.send(f"go depth {depth}")
        last_info = None
        bestmove = None
        while bestmove is None:
            line = self._read_line(self.timeout)
            if line.startswith("info "):
                depth_match = DEPTH_RE.search(line)
                score_match = SCORE_RE.search(line)
                multipv_match = MULTIPV_RE.search(line)
                multipv_rank = int(multipv_match.group(1)) if multipv_match else 1
                if multipv_rank != 1:
                    continue
                if depth_match and score_match and int(depth_match.group(1)) <= depth:
                    info_depth = int(depth_match.group(1))
                    score_kind, raw_score = score_match.groups()
                    if score_kind == "mate":
                        mate_distance = max(0, min(1000, abs(int(raw_score))))
                        score = (1 if int(raw_score) >= 0 else -1) * (30000 - mate_distance)
                    else:
                        score = int(raw_score)
                    nodes_match = NODES_RE.search(line)
                    time_match = TIME_RE.search(line)
                    candidate = {
                        "depth": info_depth,
                        "score_kind": score_kind,
                        "score_raw": int(raw_score),
                        "score_cp_equivalent": score,
                        "nodes": int(nodes_match.group(1)) if nodes_match else None,
                        "engine_time_ms": int(time_match.group(1)) if time_match else None,
                    }
                    if last_info is None or info_depth >= last_info["depth"]:
                        last_info = candidate
            elif line.startswith("bestmove "):
                parts = line.split()
                bestmove = parts[1] if len(parts) > 1 else "(none)"
        elapsed = time.perf_counter() - start
        if last_info is None or last_info["depth"] < depth:
            raise RuntimeError(
                f"Engine did not report a depth-{depth} score for FEN: {fen}; "
                f"last info={last_info}, bestmove={bestmove}"
            )
        return {
            **last_info,
            "bestmove": bestmove,
            "wall_seconds": elapsed,
        }

    def close(self) -> None:
        if self.process.poll() is None:
            try:
                self.send("quit")
                self.process.wait(timeout=5)
            except Exception:
                self.process.kill()
                self.process.wait(timeout=5)


def correlation(left: list[float], right: list[float]) -> float | None:
    if len(left) < 2:
        return None
    mean_left = statistics.fmean(left)
    mean_right = statistics.fmean(right)
    centered_left = [x - mean_left for x in left]
    centered_right = [y - mean_right for y in right]
    numerator = sum(x * y for x, y in zip(centered_left, centered_right))
    denominator = math.sqrt(
        sum(x * x for x in centered_left) * sum(y * y for y in centered_right)
    )
    return numerator / denominator if denominator else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--variant-config", default="variants/augmentchess_stage0_nnue.ini")
    parser.add_argument("--variant", default="augmentchess-stage0")
    parser.add_argument("--positions", type=Path, required=True)
    parser.add_argument("--nnue-file", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=64)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--hash-mb", type=int, default=1024)
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args()

    if min(args.limit, args.threads, args.hash_mb) <= 0 or args.timeout <= 0:
        parser.error("limit, threads, Hash and timeout must be positive")
    root = args.root.resolve()
    engine_path = args.engine.resolve() if args.engine.is_absolute() else (root / args.engine).resolve()
    positions_path = args.positions.resolve() if args.positions.is_absolute() else (root / args.positions).resolve()
    nnue_path = args.nnue_file.resolve() if args.nnue_file.is_absolute() else (root / args.nnue_file).resolve()
    output_dir = args.output_dir.resolve() if args.output_dir.is_absolute() else (root / args.output_dir).resolve()
    if not engine_path.is_file() or not os.access(engine_path, os.X_OK):
        raise FileNotFoundError(f"Generator engine is missing or not executable: {engine_path}")
    if not positions_path.is_file():
        raise FileNotFoundError(f"Fixed-position FEN file not found: {positions_path}")
    if not nnue_path.is_file() or nnue_path.stat().st_size == 0:
        raise FileNotFoundError(f"Gen0 NNUE file not found or empty: {nnue_path}")

    fens = [
        line.strip()
        for line in positions_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ][:args.limit]
    if not fens:
        raise ValueError("No fixed FEN positions were supplied")
    output_dir.mkdir(parents=True, exist_ok=True)

    evaluations = {}
    rows = []
    for evaluator in ("classical", "nnue"):
        use_nnue = evaluator == "nnue"
        for multipv in (1, 4):
            engine = UciEngine(
                executable=engine_path,
                cwd=root,
                variant_config=args.variant_config,
                variant_name=args.variant,
                use_nnue=use_nnue,
                eval_file=str(nnue_path) if use_nnue else None,
                threads=args.threads,
                hash_mb=args.hash_mb,
                timeout=args.timeout,
                multipv=multipv,
            )
            (output_dir / f"{evaluator}_multipv{multipv}_engine_startup.log").write_text(
                "\\n".join(engine.startup_lines) + "\\n", encoding="utf-8"
            )
            try:
                pairs = []
                for index, fen in enumerate(fens):
                    # Alternate depth order per position to reduce systematic order effects.
                    order = (8, 6) if index % 2 == 0 else (6, 8)
                    results = {}
                    for depth in order:
                        results[depth] = engine.search(fen, depth)
                    score8 = results[8]["score_cp_equivalent"]
                    score6 = results[6]["score_cp_equivalent"]
                    abs_delta = abs(score8 - score6)
                    agree = results[8]["bestmove"] == results[6]["bestmove"]
                    pair = {
                        "index": index,
                        "fen": fen,
                        "depth6": results[6],
                        "depth8": results[8],
                        "abs_score_delta_cp": abs_delta,
                        "bestmove_agreement": agree,
                    }
                    pairs.append(pair)
                    rows.append({
                        "evaluator": evaluator,
                        "multipv_count": multipv,
                        "position_index": index,
                        "depth6_score_cp_equivalent": score6,
                        "depth8_score_cp_equivalent": score8,
                        "abs_score_delta_cp": abs_delta,
                        "depth6_bestmove": results[6]["bestmove"],
                        "depth8_bestmove": results[8]["bestmove"],
                        "bestmove_agreement": int(agree),
                        "depth6_nodes": results[6]["nodes"],
                        "depth8_nodes": results[8]["nodes"],
                        "depth6_wall_seconds": results[6]["wall_seconds"],
                        "depth8_wall_seconds": results[8]["wall_seconds"],
                    })
                deltas = [item["abs_score_delta_cp"] for item in pairs]
                score6s = [item["depth6"]["score_cp_equivalent"] for item in pairs]
                score8s = [item["depth8"]["score_cp_equivalent"] for item in pairs]
                nodes6 = [item["depth6"]["nodes"] for item in pairs if item["depth6"]["nodes"] is not None]
                nodes8 = [item["depth8"]["nodes"] for item in pairs if item["depth8"]["nodes"] is not None]
                evaluations[f"{evaluator}_multipv{multipv}"] = {
                    "evaluator": evaluator,
                    "multipv_count": multipv,
                    "positions": len(pairs),
                    "score_mae_depth8_vs_depth6_cp": statistics.fmean(deltas),
                    "score_rmse_depth8_vs_depth6_cp": math.sqrt(statistics.fmean(x * x for x in deltas)),
                    "score_p95_abs_delta_cp": sorted(deltas)[int(0.95 * (len(deltas) - 1))],
                    "score_correlation_depth6_vs_depth8": correlation(score6s, score8s),
                    "bestmove_agreement_pct": 100.0 * sum(item["bestmove_agreement"] for item in pairs) / len(pairs),
                    "median_nodes_depth6": statistics.median(nodes6) if nodes6 else None,
                    "median_nodes_depth8": statistics.median(nodes8) if nodes8 else None,
                    "total_search_wall_seconds_depth6": sum(item["depth6"]["wall_seconds"] for item in pairs),
                    "total_search_wall_seconds_depth8": sum(item["depth8"]["wall_seconds"] for item in pairs),
                }
            finally:
                engine.close()

    csv_path = output_dir / "fixed_depth_scores.tsv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "positions_file": str(positions_path),
        "network_file": str(nnue_path),
        "network_sha256": __import__("hashlib").sha256(nnue_path.read_bytes()).hexdigest(),
        "threads": args.threads,
        "hash_mb": args.hash_mb,
        "results": evaluations,
        "csv": str(csv_path),
    }
    json_path = output_dir / "fixed_depth_summary.json"
    json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"[fixed-depth] scores={csv_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, TimeoutError) as error:
        print(f"ERROR: {error}", file=__import__("sys").stderr)
        raise SystemExit(1)
