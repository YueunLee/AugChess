#!/usr/bin/env python3
from __future__ import annotations
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VARIANT = "augmentchess-v19-static-geometry"
DEFAULT_CONFIG = ROOT / "variants" / "augmentchess_variants.ini"
CASES = {
    "Alfil": ("A", "b2 b6 f2 f6"),
    "Chancellor": ("C", "a4 b3 b4 b5 c2 c4 c6 d1 d2 d3 d5 d6 d7 d8 e2 e4 e6 f3 f4 f5 g4 h4"),
    "Archbishop": ("H", "a1 a7 b2 b3 b5 b6 c2 c3 c5 c6 e2 e3 e5 e6 f2 f3 f5 f6 g1 g7 h8"),
    "Fers": ("F", "c3 c5 e3 e5"),
    "Wazir": ("U", "c4 d3 d5 e4"),
    "Amazon": ("Z", "a1 a4 a7 b2 b3 b4 b5 b6 c2 c3 c4 c5 c6 d1 d2 d3 d5 d6 d7 d8 e2 e3 e4 e5 e6 f2 f3 f4 f5 f6 g1 g4 g7 h4 h8"),
    "Berolina": ("D", "c5 e5"),
    "Reaper/VIP KA": ("E", "b2 b6 c3 c4 c5 d3 d5 e3 e4 e5 f2 f6"),
    "Grasshopper": ("G", ""),
    "Missionary": ("I", "c3 c5 e3 e5"),
    "Slime": ("L", "a4 d1 d7 g4"),
    "Standard Bearer": ("M", "c4 d5 e4"),
    "Beacon": ("O", "c3 c4 c5 d3 d5 e3 e4 e5"),
    "Paladin": ("S", "b3 b5 c2 c6 e2 e6 f3 f5"),
    "Camel": ("T", "a3 a5 c1 c7 e7 g3 g5"),
    "Killer": ("V", "b2 b6 c3 c5 e3 e5 f2 f6"),
    "Herald": ("W", "a4 b4 c4 d1 d2 d3 d5 d6 d7 e4 f4 g4"),
    "Fanatic": ("Y", "d5 d6"),
    "Eagle": ("X", "b2 b4 b6 d2 d6 f2 f4 f6"),
    "Bat": ("J", "b4 c4 d2 d3 d5 d6 e4 f4"),
}
MOVE = re.compile(r"^([a-h][1-8])([a-h][1-8])(?:[qrbn])?: 1$")

def perft(engine: Path, config: Path, fen: str, origin: str = "d4") -> set[str]:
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
    p = subprocess.run([str(engine)], input="\n".join(commands), text=True,
                       capture_output=True, cwd=ROOT, timeout=30)
    output = p.stdout + p.stderr
    if p.returncode or "Nodes searched:" not in output:
        raise RuntimeError(output[-3000:])
    return {m.group(2) for line in p.stdout.splitlines()
            if (m := MOVE.match(line.strip())) and m.group(1) == origin}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", type=Path, default=ROOT / "engine" / "src" / "stockfish")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    a = ap.parse_args()
    engine, config = a.engine.resolve(), a.config.resolve()
    check = subprocess.run([str(engine), "check", str(config)], text=True,
                           capture_output=True, cwd=ROOT, timeout=30)
    if check.returncode or VARIANT not in check.stdout + check.stderr:
        raise RuntimeError(check.stdout + check.stderr)
    print("PASS Fairy-Stockfish variant parser")
    for name, (letter, expected) in CASES.items():
        fen = f"4k3/8/8/8/3{letter}4/8/8/4K3 w - - 0 1"
        actual = perft(engine, config, fen)
        wanted = set(expected.split())
        assert actual == wanted, f"{name}: wanted={sorted(wanted)}, actual={sorted(actual)}"
        print(f"PASS {name}: {len(actual)} destinations")
    assert perft(engine, config, "4k3/8/8/8/3GP3/8/8/4K3 w - - 0 1") == {"f4"}
    print("PASS Grasshopper hurdle")
    assert perft(engine, config, "4k3/8/8/8/8/8/3D4/4K3 w - - 0 1", "d2") == {"c3", "e3", "b4", "f4"}
    print("PASS Berolina initial double diagonal")
    assert perft(engine, config, "4k3/8/8/3p4/3D4/8/8/4K3 w - - 0 1") == {"c5", "d5", "e5"}
    print("PASS Berolina capture/quiet directions")
    assert "e4" not in perft(engine, config, "4k3/8/8/8/3Op3/8/8/4K3 w - - 0 1")
    print("PASS Beacon quiet-only")
    assert "e5" not in perft(engine, config, "4k3/8/8/4p3/3I4/8/8/4K3 w - - 0 1")
    print("PASS Missionary quiet-only")
    print("All 26 integration checks passed.")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
