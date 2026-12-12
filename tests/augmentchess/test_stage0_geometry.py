#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARIANT = "augmentchess-stage0"
DEFAULT_CONFIG = ROOT / "variants" / "augmentchess_stage0_nnue.ini"
MOVE_LINE = re.compile(r"^([a-h][1-8])([a-h][1-8])(?:[qrbn])?:\s*1$")


def destinations(engine: Path, config: Path, fen: str, origin: str = "d4") -> set[str]:
    commands = [
        "uci",
        f"setoption name VariantPath value {config}",
        f"setoption name UCI_Variant value {VARIANT}",
        "isready",
        f"position fen {fen}",
        "go perft 1",
        "quit",
        "",
    ]
    process = subprocess.run(
        [str(engine)], input="\n".join(commands), text=True,
        capture_output=True, cwd=ROOT, timeout=60,
    )
    output = process.stdout + process.stderr
    if process.returncode or "Nodes searched:" not in output:
        raise RuntimeError(f"{engine}: perft failed\n{output[-4000:]}")
    return {
        match.group(2)
        for line in process.stdout.splitlines()
        if (match := MOVE_LINE.match(line.strip())) and match.group(1) == origin
    }


def check(
    engines: list[Path],
    config: Path,
    label: str,
    fen: str,
    expected: set[str],
):
    outputs = [destinations(engine, config, fen) for engine in engines]
    for engine, actual in zip(engines, outputs):
        if actual != expected:
            raise AssertionError(
                f"{label} ({engine.name}): expected={sorted(expected)}, actual={sorted(actual)}"
            )
    if any(actual != outputs[0] for actual in outputs[1:]):
        raise AssertionError(f"Generator/runtime move mismatch in {label}: {outputs}")
    print(f"PASS {label}: {sorted(expected)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--compare-engine", type=Path, action="append", default=[])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    engines = [args.engine, *args.compare_engine]
    engines = [path.resolve() for path in engines]
    config = args.config.resolve()

    for engine in engines:
        if not engine.is_file():
            raise FileNotFoundError(engine)
        result = subprocess.run(
            [str(engine), "check", str(config)],
            text=True, capture_output=True, cwd=ROOT, timeout=60,
        )
        if result.returncode or VARIANT not in result.stdout + result.stderr:
            raise RuntimeError(
                f"{engine}: variant parser failed\n{result.stdout}\n{result.stderr}"
            )

    standard = lambda piece: f"4k3/8/8/8/3{piece}4/8/8/4K3 w - - 0 1"
    cases = [
        ("Fanatic", standard("Y"), {"d5", "d6"}),
        ("Alfil", standard("A"), {"b2", "b6", "f2", "f6"}),
        ("Alibaba", standard("X"), {"b2", "b4", "b6", "d2", "d6", "f2", "f4", "f6"}),
        ("Camel", "7k/8/8/8/3M4/8/8/K7 w - - 0 1", {"a3", "a5", "c1", "c7", "e1", "e7", "g3", "g5"}),
        ("Man", standard("U"), {"c3", "c4", "c5", "d3", "d5", "e3", "e4", "e5"}),
        (
            "Archbishop", standard("H"),
            {"a1", "a7", "b2", "b3", "b5", "b6", "c2", "c3", "c5", "c6",
             "e2", "e3", "e5", "e6", "f2", "f3", "f5", "f6", "g1", "g7", "h8"},
        ),
        (
            "Chancellor", standard("C"),
            {"a4", "b3", "b4", "b5", "c2", "c4", "c6", "d1", "d2", "d3",
             "d5", "d6", "d7", "d8", "e2", "e4", "e6", "f3", "f4", "f5", "g4", "h4"},
        ),
        (
            "Amazon", standard("Z"),
            {"a1", "a4", "a7", "b2", "b3", "b4", "b5", "b6", "c2", "c3",
             "c4", "c5", "c6", "d1", "d2", "d3", "d5", "d6", "d7", "d8",
             "e2", "e3", "e4", "e5", "e6", "f2", "f3", "f4", "f5", "f6",
             "g1", "g4", "g7", "h4", "h8"},
        ),
        ("Lobster", standard("L"), {"c5", "d5", "e5"}),
        ("Grasshopper without hurdle", standard("G"), set()),
    ]
    for label, fen, expected in cases:
        check(engines, config, label, fen, expected)

    check(
        engines, config, "Fanatic captures directly forward",
        "4k3/8/8/3p4/3Y4/8/8/4K3 w - - 0 1", {"d5"},
    )
    check(
        engines, config, "Fanatic cannot move through a blocker",
        "4k3/8/8/3P4/3Y4/8/8/4K3 w - - 0 1", set(),
    )
    check(
        engines, config, "Grasshopper jumps one hurdle and lands next square",
        "4k3/8/8/8/3Gp3/8/8/4K3 w - - 0 1", {"f4"},
    )
    print(f"All {len(cases) + 3} Stage 0 geometry cases passed on {len(engines)} engine(s).")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
