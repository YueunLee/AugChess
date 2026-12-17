#!/usr/bin/env python3
"""Focused integration tests for the G5 Grappler pull action."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENGINE = ROOT / "engine" / "src" / "stockfish"
DEFAULT_CONFIG = ROOT / "variants" / "augmentchess_v19.ini"
VARIANT = "augmentchess-v19"
INITIAL_FEN = "7k/8/8/8/{Grappler}3n3/8/8/4K3 w - - 0 1"
MOVE_LINE = re.compile(r"^([a-h][1-8][a-h][1-8][a-z]?): 1$")


def run_engine(engine: Path, config: Path, commands: list[str], timeout: int = 30) -> str:
    setup = [
        "uci",
        f"setoption name VariantPath value {config}",
        f"setoption name UCI_Variant value {VARIANT}",
        "isready",
    ]
    proc = subprocess.run(
        [str(engine)], input="\n".join(setup + commands + ["quit", ""]),
        text=True, capture_output=True, cwd=ROOT, timeout=timeout,
    )
    output = proc.stdout + proc.stderr
    if proc.returncode:
        raise RuntimeError(f"engine exit={proc.returncode}\n{output[-4000:]}")
    if "readyok" not in output:
        raise RuntimeError(f"engine did not become ready\n{output[-4000:]}")
    return output


def perft_moves(output: str) -> tuple[set[str], int]:
    moves: set[str] = set()
    nodes = None
    for line in output.splitlines():
        match = MOVE_LINE.match(line.strip())
        if match:
            moves.add(match.group(1))
        if line.startswith("Nodes searched:"):
            nodes = int(line.split(":", 1)[1].strip())
    if nodes is None:
        raise RuntimeError(f"perft output missing Nodes searched:\n{output[-4000:]}")
    return moves, nodes


def extract_dump_value(output: str, prefix: str) -> str:
    for line in output.splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    raise AssertionError(f"missing {prefix!r} in output:\n{output[-3000:]}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    engine, config = args.engine.resolve(), args.config.resolve()
    if not engine.is_file() or not config.is_file():
        raise FileNotFoundError(f"engine or config missing: {engine}, {config}")

    # Initial generation must expose a distinct pull action, not an ordinary
    # capture of the target or a move of the Grappler.
    out = run_engine(engine, config, [f"position fen {INITIAL_FEN}", "go perft 1"])
    moves, nodes = perft_moves(out)
    assert "a4e4g" in moves, sorted(moves)
    assert "a4e4" not in moves, sorted(moves)
    print("PASS distant Grappler target is represented only by the pull action")

    # Pull changes the prey square, leaves the Grappler stationary, marks both
    # pieces as bound, and passes the turn. FEN serialization must retain it.
    out = run_engine(engine, config, [
        f"position fen {INITIAL_FEN} moves a4e4g", "d",
    ])
    fen_after_pull = extract_dump_value(out, "Fen:")
    assert "{Grappler}n6" in fen_after_pull, fen_after_pull
    assert "gb@a4" in fen_after_pull and "gb@b4" in fen_after_pull, fen_after_pull
    assert fen_after_pull.split()[1] == "b", fen_after_pull
    print("PASS pull relocates only the target and persists both bound flags")

    # The captured candidate is not a legal capture: the move is a board
    # relocation with no piece count change. Depth-two perft exercises do/undo.
    out = run_engine(engine, config, [f"position fen {INITIAL_FEN}", "go perft 2"], timeout=60)
    _, nodes2 = perft_moves(out)
    assert nodes2 > nodes, (nodes, nodes2)
    print("PASS depth-two perft exercises Grappler action make/undo")

    # A bound prey cannot move. A different black piece may move and releases
    # only black's bound pieces; the white Grappler remains bound until White
    # moves a different piece.
    black_with_king_move = fen_after_pull
    out = run_engine(engine, config, [
        f"position fen {black_with_king_move}", "go perft 1",
    ])
    black_moves, _ = perft_moves(out)
    assert not any(m.startswith("b4") for m in black_moves), sorted(black_moves)
    print("PASS bound prey is excluded from its owner's legal move list")

    out = run_engine(engine, config, [
        f"position fen {black_with_king_move} moves h8h7", "d",
    ])
    fen_after_black = extract_dump_value(out, "Fen:")
    assert "gb@b4" not in fen_after_black and "gb@a4" in fen_after_black, fen_after_black
    print("PASS a different black move releases only black's bound target")

    # White cannot move the bound Grappler. After White's king moves, its bound
    # state is released and the enemy knight can move on its next turn.
    out = run_engine(engine, config, [
        f"position fen {fen_after_black}", "go perft 1",
    ])
    white_moves, _ = perft_moves(out)
    assert not any(m.startswith("a4") for m in white_moves), sorted(white_moves)

    out = run_engine(engine, config, [
        f"position fen {fen_after_black} moves e1d1", "d",
    ])
    fen_after_white = extract_dump_value(out, "Fen:")
    assert "gb@a4" not in fen_after_white, fen_after_white
    out = run_engine(engine, config, [
        f"position fen {fen_after_white}", "go perft 1",
    ])
    released_moves, _ = perft_moves(out)
    assert any(m.startswith("b4") for m in released_moves), sorted(released_moves)
    print("PASS each side releases its own Grappler-bound piece after another move")

    # Round-trip the post-pull FEN and compare the canonical key. This covers
    # per-piece state and the new state hash contribution.
    key_after_action = extract_dump_value(run_engine(engine, config, [
        f"position fen {INITIAL_FEN} moves a4e4g", "d",
    ]), "Key:")
    key_after_reload = extract_dump_value(run_engine(engine, config, [
        f"position fen {fen_after_pull}", "d",
    ]), "Key:")
    assert key_after_action == key_after_reload, (key_after_action, key_after_reload)
    print("PASS bound-state FEN reload is hash-stable")

    out = run_engine(engine, config, [f"position fen {INITIAL_FEN}", "go depth 2"], timeout=60)
    assert "bestmove " in out, out[-3000:]
    print("PASS alpha-beta search accepts the custom quiet action")

    # A pull may itself evade check when the checking piece is relocated off
    # the attack line. It must therefore be generated in EVASIONS as well.
    check_evasion_fen = "4r2k/8/6{Grappler}1/8/8/8/8/4K3 w - - 0 1"
    evasion_output = run_engine(engine, config, [
        f"position fen {check_evasion_fen}", "go perft 1",
    ])
    evasion_moves, _ = perft_moves(evasion_output)
    assert "g6e8g" in evasion_moves, sorted(evasion_moves)
    print("PASS Grappler pull is generated as a legal check evasion")

    # Capture-protected prey must not be moved by the pull action.
    protected_fen = "4k3/8/8/8/3{Grappler}3r/8/8/4K3 w - - 0 1 v19state=pr@h4"
    protected_output = run_engine(engine, config, [
        f"position fen {protected_fen}", "go perft 1",
    ])
    protected_moves, _ = perft_moves(protected_output)
    assert "d4h4g" not in protected_moves, sorted(protected_moves)
    print("PASS capture-protected enemy cannot be pulled")

    print("All 10 G5 Grappler integration checks passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
