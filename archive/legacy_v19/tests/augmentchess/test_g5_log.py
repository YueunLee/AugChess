#!/usr/bin/env python3
"""Focused integration regressions for V19 Log direction and auto-rolling."""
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
INITIAL_FEN = "7k/8/8/8/3{Log}4/8/8/4K3 w - - 0 1"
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


def dump_value(output: str, prefix: str) -> str:
    for line in output.splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    raise AssertionError(f"missing {prefix!r} in output:\n{output[-3000:]}")


def moves_and_dump(engine: Path, config: Path, fen: str, moves: str = "") -> tuple[set[str], str, str]:
    command = f"position fen {fen}" + (f" moves {moves}" if moves else "")
    output = run_engine(engine, config, [command, "go perft 1", "d"])
    legal, _ = perft_moves(output)
    return legal, dump_value(output, "Fen:"), dump_value(output, "Key:")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    engine, config = args.engine.resolve(), args.config.resolve()
    if not engine.is_file() or not config.is_file():
        raise FileNotFoundError(f"engine or config missing: {engine}, {config}")

    # The Log can select any of the eight adjacent directions. The selected
    # square may be occupied; the Log itself remains on its original square.
    moves, _, _ = moves_and_dump(engine, config, INITIAL_FEN)
    expected = {"d4c3l", "d4d3l", "d4e3l", "d4c4l", "d4e4l", "d4c5l", "d4d5l", "d4e5l"}
    assert expected <= moves, sorted(moves)
    assert not any(move.startswith("d4") and not move.endswith("l") for move in moves), sorted(moves)
    direction_codes = {
        "d4d5l": 1, "d4e5l": 2, "d4e4l": 3, "d4e3l": 4,
        "d4d3l": 5, "d4c3l": 6, "d4c4l": 7, "d4c5l": 8,
    }
    for action, code in direction_codes.items():
        encoded = run_engine(engine, config, [f"position fen {INITIAL_FEN} moves {action}", "d"])
        encoded_fen = dump_value(encoded, "Fen:")
        assert f"ld@d4={code}:2" in encoded_fen, (action, code, encoded_fen)
        assert "3{Log}4" in encoded_fen, (action, encoded_fen)
    print("PASS all eight adjacent Log actions are generated and encode the correct stationary direction")

    # Direction selection spends the turn, but it does not relocate the Log.
    out = run_engine(engine, config, [f"position fen {INITIAL_FEN} moves d4e4l", "d"])
    after_direction = dump_value(out, "Fen:")
    key_after_direction = dump_value(out, "Key:")
    assert "3{Log}4" in after_direction, after_direction
    assert "ld@d4=3:2" in after_direction, after_direction
    assert after_direction.split()[1] == "b", after_direction
    print("PASS direction selection is stationary and persists east/countdown=2")

    # Reloading an active Log state must preserve its hash.
    reloaded = run_engine(engine, config, [f"position fen {after_direction}", "d"])
    assert dump_value(reloaded, "Key:") == key_after_direction
    print("PASS active Log direction FEN round-trip is hash-stable")

    # The opponent's reply only reduces the countdown. The Log rolls after its
    # owner's following move has completed.
    after_reply = run_engine(engine, config, [
        f"position fen {INITIAL_FEN} moves d4e4l h8g8", "d",
    ])
    fen_after_reply = dump_value(after_reply, "Fen:")
    assert "3{Log}4" in fen_after_reply and "ld@d4=3:1" in fen_after_reply, fen_after_reply
    print("PASS opponent reply does not prematurely roll the Log")

    after_owner_move = run_engine(engine, config, [
        f"position fen {INITIAL_FEN} moves d4e4l h8g8 e1d1", "d",
    ])
    fen_after_roll = dump_value(after_owner_move, "Fen:")
    key_after_roll = dump_value(after_owner_move, "Key:")
    assert "4{Log}3" in fen_after_roll and "ld@e4=3:2" in fen_after_roll, fen_after_roll
    reloaded_roll = run_engine(engine, config, [f"position fen {fen_after_roll}", "d"])
    assert dump_value(reloaded_roll, "Key:") == key_after_roll
    print("PASS Log advances one square after its owner's next completed move; state/hash persist")

    # It continues rolling on later owner turns.
    second_roll = run_engine(engine, config, [
        f"position fen {INITIAL_FEN} moves d4e4l h8g8 e1d1 g8h7 d1c1", "d",
    ])
    fen_second_roll = dump_value(second_roll, "Fen:")
    assert "5{Log}2" in fen_second_roll and "ld@f4=3:2" in fen_second_roll, fen_second_roll
    print("PASS active Log continues its one-square-per-owner-turn roll")

    # An enemy piece on the next square is captured by the automatic roll.
    enemy_target = "7k/8/8/8/3{Log}n3/8/8/4K3 w - - 0 1"
    enemy_capture = run_engine(engine, config, [
        f"position fen {enemy_target} moves d4e4l h8g8 e1d1", "d",
    ])
    captured_fen = dump_value(enemy_capture, "Fen:")
    assert "4{Log}3" in captured_fen and "n" not in captured_fen.split()[0], captured_fen
    assert "ld@e4=3:2" in captured_fen, captured_fen
    print("PASS automatic Log roll captures an unprotected enemy piece")

    # Friendly and protected targets stop the Log in place and clear its
    # rolling direction, rather than being captured or pushed through.
    friendly_target = "7k/8/8/8/3{Log}P3/8/8/4K3 w - - 0 1"
    friendly_stop = run_engine(engine, config, [
        f"position fen {friendly_target} moves d4e4l h8g8 e1d1", "d",
    ])
    friendly_fen = dump_value(friendly_stop, "Fen:")
    assert "3{Log}P3" in friendly_fen and "ld@" not in friendly_fen, friendly_fen
    print("PASS friendly piece stops Log and clears its direction")

    protected_target = "7k/8/8/8/3{Log}n3/8/8/4K3 w - - 0 1 v19state=pr@e4"
    protected_stop = run_engine(engine, config, [
        f"position fen {protected_target} moves d4e4l h8g8 e1d1", "d",
    ])
    protected_fen = dump_value(protected_stop, "Fen:")
    assert "3{Log}n3" in protected_fen and "ld@" not in protected_fen, protected_fen
    print("PASS capture-protected enemy stops Log without capture")

    # The stationary action cannot be used to evade check.
    in_check = "4r2k/8/8/8/3{Log}4/8/8/4K3 w - - 0 1"
    check_moves, _, _ = moves_and_dump(engine, config, in_check)
    assert not any(move.startswith("d4") and move.endswith("l") for move in check_moves), sorted(check_moves)
    print("PASS Log direction selection is not exposed as a check evasion")

    # Start from the owner's ready-to-roll state. Perft depth one applies
    # each candidate, resolves the deterministic Log roll, then make/undo
    # restores the parent state. Search must also accept the tagged action.
    active_fen = fen_after_reply
    perft_output = run_engine(engine, config, [f"position fen {active_fen}", "go perft 1"], timeout=15)
    _, nodes = perft_moves(perft_output)
    assert nodes > 0, nodes
    search_output = run_engine(engine, config, [f"position fen {INITIAL_FEN}", "go depth 2"], timeout=15)
    assert "bestmove " in search_output, search_output[-3000:]
    print("PASS Log auto-roll make/undo perft and alpha-beta search")

    print("All 10 G5 Log integration checks passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
