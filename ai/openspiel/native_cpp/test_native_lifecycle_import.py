#!/usr/bin/env python3
"""Checks V19 effect/timer/trigger/window schema import and fail-closed playability."""
from __future__ import annotations

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from load_native_large_effects_dev import load_game  # noqa: E402
from test_native_large_effects import authority_state  # noqa: E402

FEN = "7k/8/8/8/8/1P6/8/7K w - - 0 1"
FX = "fx1_" + "A" * 43
TR = "tr1_" + "B" * 43
AW = "aw1_" + "C" * 43


def make_authority(orphan_timer: bool = False):
    state = authority_state(FEN)
    state["effects"]["global"].append({
        "effectId": FX,
        "kind": "native-lifecycle-fixture",
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": {"fixture": "lifecycle"},
    })
    state["effects"]["timed"].append({
        "effectId": ("fx1_" + "Z" * 43) if orphan_timer else FX,
        "unit": "HALF_TURN",
        "remaining": 2,
        "tickColor": "white",
    })
    state["pending"]["triggers"].append({
        "triggerId": TR,
        "kind": "trolley",
        "actor": "white",
        "sourceCardInstanceId": None,
        "payload": {"duePly": 1, "fixture": True},
    })
    state["pending"]["actionWindows"].append({
        "windowId": AW,
        "kind": "trolley",
        "version": 1,
        "status": "OPEN",
        "eligibleActors": ["white"],
        "sourceCardInstanceId": None,
        "payload": {"choices": ["remove_left", "remove_right"]},
    })
    return state


def main():
    game = load_game(FEN, authority_state=make_authority())
    state = game.new_initial_state()
    clone = state.clone()
    assert clone.current_player() == state.current_player() == 0
    assert not clone.is_terminal()
    blocked = False
    try:
        clone.legal_actions()
    except RuntimeError as exc:
        blocked = "UNSUPPORTED_NATIVE_STATE_CONTEXT" in str(exc)
    assert blocked, "unported pending/effect state must remain fail-closed"

    rejected = False
    try:
        load_game(FEN, authority_state=make_authority(orphan_timer=True)).new_initial_state()
    except ValueError as exc:
        rejected = "invalid timed effect binding" in str(exc)
    assert rejected, "orphan timer binding must be rejected at import"

    print({
        "schema_import": "PASS",
        "clone": "PASS",
        "pending_effect_response_context": "retained then fail-closed",
        "orphan_timer_binding": "rejected",
        "result": "PASS",
    })


if __name__ == "__main__":
    main()
