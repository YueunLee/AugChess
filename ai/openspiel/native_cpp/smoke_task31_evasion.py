#!/usr/bin/env python3
"""Focused Task 31 Evasion continuation smoke (not a V19 differential test)."""
from __future__ import annotations
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from load_native_large_effects_dev import load_game  # noqa: E402
from test_native_large_effects import authority_state, find_action  # noqa: E402


def main() -> None:
    fen = "7k/8/8/2p5/1B6/8/8/7K b - - 0 1"
    authority = authority_state(fen)
    authority["pieces"]["pi_white_b4"]["attributes"]["evasion"] = True
    state = load_game(fen, authority_state=authority).new_initial_state()

    state.apply_action(find_action(state, "c5b4"))
    assert state.is_chance_node(), "direct capture must open capture-evasion chance"
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 7, outcomes
    assert all(abs(probability - 1.0 / 7.0) < 1e-12 for _, probability in outcomes)

    # OpenSpiel's deterministic smoke selects the first valid destination.
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node()
    assert not state.is_terminal()
    assert state.current_player() == 0
    info = state.information_state_string(0)
    assert "a3:pi_white_b4:bishop" in info, info
    assert "evasion=0" in info, info
    assert str(state).startswith("7k/8/8/8/1p6/B7/8/7K w "), str(state)
    print("Task 31 Evasion chance/relocation/resumed-capture smoke: PASS")
    print("chance outcomes: 7 x 1/7")
    print("Bishop pi_white_b4: b4 -> a3; Evasion consumed; Pawn c5 -> b4")


if __name__ == "__main__":
    main()
