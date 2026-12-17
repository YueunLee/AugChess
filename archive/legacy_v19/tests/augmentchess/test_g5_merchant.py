#!/usr/bin/env python3
"""Focused integration regressions for V19 Merchant purchase actions."""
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
        raise RuntimeError(f"engine exit={proc.returncode}\n{output[-5000:]}")
    if "readyok" not in output:
        raise RuntimeError(f"engine did not become ready\n{output[-5000:]}")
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, default=DEFAULT_ENGINE)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    engine, config = args.engine.resolve(), args.config.resolve()
    if not engine.is_file() or not config.is_file():
        raise FileNotFoundError(f"engine or config missing: {engine}, {config}")

    # A Merchant has no orthodox movement. It generates one separately tagged
    # purchase action for each eligible enemy piece when the account can pay.
    knight_fen = "7k/8/8/8/{Merchant}3n3/8/8/4K3 w - - 0 1 v19state=mg@a4=10"
    initial = run_engine(engine, config, [f"position fen {knight_fen}", "go perft 1", "d"])
    moves, _ = perft_moves(initial)
    assert "a4e4m" in moves, sorted(moves)
    assert "a4e4" not in moves, sorted(moves)
    assert not any(move.startswith("a4") and not move.endswith("m") for move in moves), sorted(moves)
    print("PASS Merchant generates a distinct purchase action and no normal move")

    # V19's encyclopedia price for Knight is 3. The target changes side in
    # place, keeps its physical piece ID, and the Merchant remains stationary.
    after_buy = run_engine(engine, config, [f"position fen {knight_fen} moves a4e4m", "d"])
    fen_after_buy = dump_value(after_buy, "Fen:")
    key_after_buy = dump_value(after_buy, "Key:")
    assert "{Merchant}3N3" in fen_after_buy, fen_after_buy
    assert "3n3" not in fen_after_buy.split()[0], fen_after_buy
    assert "id@e4:3" in fen_after_buy, fen_after_buy
    assert "mg@a4=7" in fen_after_buy, fen_after_buy
    assert fen_after_buy.split()[1] == "b", fen_after_buy
    print("PASS Knight is converted in place, target identity is retained, and cost is 3 gold")

    # The custom FEN carries the account and position hash exactly.
    reload_buy = run_engine(engine, config, [f"position fen {fen_after_buy}", "d"])
    assert dump_value(reload_buy, "Key:") == key_after_buy
    assert dump_value(reload_buy, "Fen:") == fen_after_buy
    print("PASS Merchant account and conversion state survive FEN/hash round-trip")

    # Less than the V19 cost must not expose a purchase action.
    poor_fen = "7k/8/8/8/{Merchant}3n3/8/8/4K3 w - - 0 1 v19state=mg@a4=2"
    poor = run_engine(engine, config, [f"position fen {poor_fen}", "go perft 1"])
    poor_moves, _ = perft_moves(poor)
    assert "a4e4m" not in poor_moves, sorted(poor_moves)
    print("PASS insufficient gold suppresses a purchase action")

    # V19 applies a minimum cost of two, except for Coffin (one) and the
    # Missionary rule (three). A pawn's base combat value is one, so it costs 2.
    pawn_fen = "7k/8/8/8/{Merchant}3p3/8/8/4K3 w - - 0 1 v19state=mg@a4=2"
    pawn_buy = run_engine(engine, config, [f"position fen {pawn_fen} moves a4e4m", "d"])
    pawn_buy_fen = dump_value(pawn_buy, "Fen:")
    assert "{Merchant}3P3" in pawn_buy_fen and "mg@a4=" not in pawn_buy_fen, pawn_buy_fen
    print("PASS V19 minimum purchase cost is two gold for a pawn")

    # The V19 encyclopedia assigns zero combat value to Crown and Core; the
    # merchant's global minimum therefore makes each a two-gold purchase.
    for name in ("Crown", "Core"):
        target = name.lower()
        fen = f"7k/8/8/8/{{Merchant}}3{{{target}}}3/8/8/4K3 w - - 0 1 v19state=mg@a4=2"
        bought = run_engine(engine, config, [f"position fen {fen} moves a4e4m", "d"])
        assert f"{{{name}}}" in dump_value(bought, "Fen:"), dump_value(bought, "Fen:")
        assert "mg@a4=" not in dump_value(bought, "Fen:"), dump_value(bought, "Fen:")
    print("PASS V19 zero-value Crown/Core targets use the two-gold minimum")

    missionary_fen = "7k/8/8/8/{Merchant}3{missionary}3/8/8/4K3 w - - 0 1 v19state=mg@a4=3"
    missionary_moves = run_engine(engine, config, [f"position fen {missionary_fen}", "go perft 1"])
    missionary_legal, _ = perft_moves(missionary_moves)
    assert "a4e4m" in missionary_legal, sorted(missionary_legal)
    missionary_buy = run_engine(engine, config, [f"position fen {missionary_fen} moves a4e4m", "d"])
    missionary_after = dump_value(missionary_buy, "Fen:")
    assert "{Merchant}3{Missionary}3" in missionary_after and "mg@a4=" not in missionary_after, missionary_after
    print("PASS Missionary exception costs three gold")

    # Capture protection is respected even when the account can afford the target.
    protected_fen = "7k/8/8/8/{Merchant}3n3/8/8/4K3 w - - 0 1 v19state=mg@a4=20,pr@e4"
    protected = run_engine(engine, config, [f"position fen {protected_fen}", "go perft 1"])
    protected_moves, _ = perft_moves(protected)
    assert "a4e4m" not in protected_moves, sorted(protected_moves)
    print("PASS capture-protected target cannot be purchased")

    # A purchase can resolve check when the checking enemy piece is converted
    # in place; the stationary action must be generated in EVASIONS.
    check_evasion_fen = "7k/8/8/8/{Merchant}3r3/8/8/4K3 w - - 0 1 v19state=mg@a4=5"
    check_evasion = run_engine(engine, config, [f"position fen {check_evasion_fen}", "go perft 1"])
    check_evasion_moves, _ = perft_moves(check_evasion)
    assert "a4e4m" in check_evasion_moves, sorted(check_evasion_moves)
    check_evasion_after = run_engine(engine, config, [f"position fen {check_evasion_fen} moves a4e4m", "d"])
    assert "{Merchant}3R3" in dump_value(check_evasion_after, "Fen:"), dump_value(check_evasion_after, "Fen:")
    print("PASS Merchant purchase is generated as a legal check evasion")

    # Royal purchases cost 20 and end the game. The target is removed and the
    # winner is recorded in the FEN terminal marker.
    royal_fen = "8/8/8/8/{Merchant}3k3/8/8/4K3 w - - 0 1 v19state=mg@a4=20"
    royal_actions = run_engine(engine, config, [f"position fen {royal_fen}", "go perft 1"])
    royal_moves, _ = perft_moves(royal_actions)
    assert "a4e4m" in royal_moves, sorted(royal_moves)
    royal_buy = run_engine(engine, config, [f"position fen {royal_fen} moves a4e4m", "d", "go depth 2"])
    royal_after = dump_value(royal_buy, "Fen:")
    assert "k" not in royal_after.split()[0], royal_after
    assert "mw=w" in royal_after, royal_after
    assert royal_after.split()[1] == "b", royal_after
    assert "bestmove " in royal_buy, royal_buy[-3000:]
    print("PASS Royal purchase removes the target and records the Merchant side as winner")

    # Turn-start income is granted to each Merchant belonging to the side
    # whose turn begins. The first turn is not retroactively credited.
    income_fen = "7k/8/8/8/{Merchant}7/8/8/4K3 b - - 0 1"
    income = run_engine(engine, config, [f"position fen {income_fen} moves h8g8", "d"])
    income_after = dump_value(income, "Fen:")
    assert "mg@a4=1" in income_after, income_after
    assert income_after.split()[1] == "w", income_after
    print("PASS one gold is granted when the Merchant owner's turn begins")

    # A Merchant action is a completed owner turn for active Log countdowns.
    # The Log moves/captures after the purchase, not before it.
    log_cross_fen = "7k/8/8/8/{Merchant}2{Log}n1p1/8/8/4K3 w - - 0 1 v19state=mg@a4=2,ld@d4=3:1"
    log_cross = run_engine(engine, config, [f"position fen {log_cross_fen} moves a4g4m", "d"])
    log_cross_after = dump_value(log_cross, "Fen:")
    assert "{Merchant}3{Log}1P1" in log_cross_after and "ld@e4=3:2" in log_cross_after, log_cross_after
    print("PASS Merchant purchase closes the turn and resolves the owner's ready Log roll")
    cross_before = run_engine(engine, config, [f"position fen {log_cross_fen}", "d"])
    cross_fen_before = dump_value(cross_before, "Fen:")
    cross_key_before = dump_value(cross_before, "Key:")
    cross_perft = run_engine(engine, config, [f"position fen {log_cross_fen}", "go perft 1", "d"])
    _, cross_nodes = perft_moves(cross_perft)
    assert cross_nodes > 0
    assert dump_value(cross_perft, "Fen:") == cross_fen_before
    assert dump_value(cross_perft, "Key:") == cross_key_before
    print("PASS Merchant-triggered Log auto-roll is reversed with the Merchant purchase")

    # Perft exercises do/undo for both conversion and royal removal. The dump
    # after perft must be identical to the pre-search root FEN and hash.
    before = run_engine(engine, config, [f"position fen {knight_fen}", "d"])
    before_fen = dump_value(before, "Fen:")
    before_key = dump_value(before, "Key:")
    after_perft = run_engine(engine, config, [f"position fen {knight_fen}", "go perft 2", "d"], timeout=60)
    _, nodes = perft_moves(after_perft)
    assert nodes > 0
    assert dump_value(after_perft, "Fen:") == before_fen
    assert dump_value(after_perft, "Key:") == before_key
    royal_perft = run_engine(engine, config, [f"position fen {royal_fen}", "go perft 2", "d"], timeout=60)
    _, royal_nodes = perft_moves(royal_perft)
    assert royal_nodes > 0
    assert dump_value(royal_perft, "Fen:") == dump_value(run_engine(engine, config, [f"position fen {royal_fen}", "d"]), "Fen:")
    print("PASS perft make/undo restores purchased pieces, Merchant gold, terminal journal, and position hash")

    # Alpha-beta must accept the non-movement action and preserve the parent
    # state on return to the protocol loop.
    search = run_engine(engine, config, [f"position fen {knight_fen}", "go depth 2", "d"], timeout=60)
    assert "bestmove " in search, search[-3000:]
    assert dump_value(search, "Fen:") == before_fen
    assert dump_value(search, "Key:") == before_key
    print("PASS alpha-beta search handles Merchant purchase and returns to unchanged root state")

    print("All 15 G5c Merchant integration checks passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
