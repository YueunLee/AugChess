#!/usr/bin/env python3
"""Targeted integration tests for the Native State action-transition pipeline."""
from __future__ import annotations

import json
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state, find_action

HERE = Path(__file__).resolve().parent


def test_basic_action_is_transactional_and_turn_advances():
    game = load_game()
    root = game.new_initial_state()
    before = root.to_string()
    first = root.legal_actions()[0]
    child = root.child(first)

    assert root.to_string() == before
    assert root.current_player() == 0
    assert child.current_player() == 1
    assert child.to_string() != before
    assert len(child.legal_actions()) > 0
    return {
        "basic_move": "parent state unchanged; child transition committed; side-to-move advanced",
        "root_legal_actions": len(root.legal_actions()),
        "child_legal_actions": len(child.legal_actions()),
        "result": "PASS",
    }


def test_board_effect_update_occurs_after_geometry_and_is_clone_safe():
    fen = "7k/8/8/8/8/1P6/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}],
        installations=[{"square": "b2", "kind": "scarecrow", "owner": None, "id": "bi_transition_scarecrow"}],
    )
    root = load_game(fen, authority_state=authority).new_initial_state()
    assert "bi_transition_scarecrow" in root.information_state_string(0)
    action = find_action(root, "b3b2:big-rook")
    child = root.child(action)

    # The board-effect phase removes the captured installation in the child,
    # while the source state remains immutable.
    assert "bi_transition_scarecrow" in root.information_state_string(0)
    assert "bi_transition_scarecrow" not in child.information_state_string(0)
    return {"installation_capture": "post-geometry effect update committed atomically", "result": "PASS"}


def test_due_trigger_fails_closed_without_partial_state_commit():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    authority = authority_state(fen)
    authority["pending"]["triggers"] = [{
        "triggerId": "tr1_" + "T" * 43,
        "kind": "trolley",
        "actor": "black",
        "sourceCardInstanceId": None,
        "payload": {"duePly": 1},
    }]
    root = load_game(fen, authority_state=authority).new_initial_state()
    legal_before = list(root.legal_actions())
    before = root.to_string()
    failure = None
    try:
        root.child(legal_before[0])
    except Exception as exc:  # pyspiel surfaces the Native handler error
        failure = str(exc)
    assert failure is not None and "UNSUPPORTED_NATIVE_TRIGGER: trolley" in failure, failure
    # Transition staging must preserve the parent, and it remains at its
    # pre-trigger ply so that the same failure is reproducible.
    assert root.to_string() == before
    assert list(root.legal_actions()) == legal_before
    return {"due_trigger": "dispatcher detected due trolley; unported handler rejected; parent State unchanged", "error": failure, "result": "PASS"}


def test_pending_response_window_fails_closed():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    authority = authority_state(fen)
    authority["pending"]["actionWindows"] = [{
        "windowId": "aw1_" + "W" * 43,
        "kind": "trolley",
        "version": 1,
        "status": "OPEN",
        "eligibleActors": ["black"],
        "sourceCardInstanceId": None,
        "payload": {"choices": ["save", "sacrifice"]},
    }]
    state = load_game(fen, authority_state=authority).new_initial_state()
    try:
        state.legal_actions()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_STATE_CONTEXT" in str(exc)
    else:
        raise AssertionError("an unported response window must not become a piece-move node")
    return {"pending_response": "unported response window cannot be exposed as a piece-move decision", "result": "PASS"}


def main():
    result = {
        "basic_action": test_basic_action_is_transactional_and_turn_advances(),
        "board_effect_update": test_board_effect_update_occurs_after_geometry_and_is_clone_safe(),
        "due_trigger": test_due_trigger_fails_closed_without_partial_state_commit(),
        "pending_response": test_pending_response_window_fails_closed(),
    }
    out = HERE / "native_action_transition_v1_results.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"WROTE {out}")


if __name__ == "__main__":
    main()
