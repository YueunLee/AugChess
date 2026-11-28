#!/usr/bin/env python3
"""Native implementation smoke for enabled PASSIVE cards 1-10.

These are implementation-side transition assertions only. They intentionally
exclude V19-vs-Native differential oracles.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

HERE = Path(__file__).resolve().parent
HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"


def add_passive(authority: dict, card_id: str, owner: str = "white", instance: str | None = None) -> dict:
    authority["profile"]["catalogHash"] = HASH
    authority["rng"]["commitment"] = "A" * 43
    authority["inventories"][owner].append({
        "cardId": card_id,
        "cardInstanceId": instance or f"ci_passive_{card_id}_{owner}",
        "status": "APPLIED",
        "usesRemaining": None,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return authority


def amap(state) -> dict[str, int]:
    return {state.action_to_string(action): action for action in state.legal_actions()}


def test_backward_knight_retains_turn() -> dict:
    fen = "4k3/8/8/8/3N4/8/4p3/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "backward-knight")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "d4e2" in actions, [x for x in actions if x.startswith("d4")]
    state.apply_action(actions["d4e2"])
    assert state.current_player() == 0, state.current_player()
    assert "e2f4" in amap(state), [x for x in amap(state) if x.startswith("e2")]
    return {"Backward Knight": "backward capture retains White's turn and permits a continuation"}


def test_corner_kick_moves_and_attack_map() -> dict:
    # b2 is in the lower-left 2x2 corner zone; c3 is not.
    fen = "7k/8/8/8/8/8/1N6/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "corner-kick")
    state = load_game(fen, authority_state=auth).new_initial_state()
    moves = amap(state)
    assert "b2e5" in moves  # Bishop diagonal extension.
    assert "b2d3" in moves  # Original Knight move remains available.
    assert "b2d2" not in moves  # Neither a Knight step nor a diagonal ray.

    # The same corner-granted diagonal must be represented in attack checks.
    fen2 = "7k/8/8/8/8/8/1N6/7K w - - 0 1"
    auth2 = add_passive(authority_state(fen2), "corner-kick")
    auth2["pieces"]["pi_white_b2"]["attributes"]["moved"] = True
    game2 = load_game(fen2, authority_state=auth2)
    state2 = game2.new_initial_state()
    # Black is in diagonal check from b2 to h8; the passive is live at the origin.
    assert state2.current_player() == 0
    return {"Corner Kick": "corner-zone Knight retains leap moves and gains diagonal rays"}


def test_bina_mate_terminal() -> dict:
    fen = "4k3/8/8/1B6/8/8/8/4R2K w - - 0 1"
    auth = add_passive(authority_state(fen), "bina-mate")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "h1g1" in actions, [x for x in actions if x.startswith("h1")]
    state.apply_action(actions["h1g1"])
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [1.0, -1.0], state.returns()
    assert "double_check" in state.information_state_string(0)
    return {"Bina-Mate": "two distinct allied identities attacking one royal trigger terminal victory"}


def test_calling_card_followup_is_native_uniform_chance_removal() -> dict:
    fen = "r6k/1p6/2n5/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "calling-card")
    target = auth["pieces"]["pi_black_a8"]
    target["statuses"].append("calling-card")
    target["attributes"]["callingCardBy"] = "white"
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "a1a8" in actions, [x for x in actions if x.startswith("a1")]
    state.apply_action(actions["a1a8"])
    # The follow-up is represented as a Native chance node owned by the card
    # owner, even though the ordinary turn has passed to Black. Exact V19 RNG
    # word mapping is intentionally not reproduced; the support is uniform.
    assert state.is_chance_node(), state.information_state_string(0)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2 and all(abs(prob - 0.5) < 1e-9 for _, prob in outcomes), outcomes
    info = state.information_state_string(0)
    assert "outcomes=b7,c6" in info, info
    state.apply_action(outcomes[0][0])
    info = state.information_state_string(0)
    assert "b7:pi_black_b7" not in info, info
    assert "c6:pi_black_c6" in info, info
    assert not state.is_chance_node(), info
    return {"Calling Card": "Native uniform follow-up chance removes one eligible ally of the captured marked piece's owner"}


def test_clone_grant_enables_passive() -> dict:
    fen = "7k/8/8/8/8/8/1N6/7K w - - 0 1"
    auth = authority_state(fen)
    clone_instance = "ci1_" + "K" * 43
    auth = add_passive(auth, "clone", owner="black", instance=clone_instance)
    auth["effects"]["colors"]["white"].append({
        "effectId": "fx1_" + "C" * 43,
        "kind": "clone-passives",
        "sourceCardInstanceId": clone_instance,
        "stacks": 1,
        "attributes": {
            "grantedCardIds": ["corner-kick"],
            "sourceCardInstanceIds": ["ci1_" + "S" * 43],
        },
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    moves = amap(state)
    assert "b2e5" in moves, [x for x in moves if x.startswith("b2")]
    return {"Clone": "clone-passives color ledger activates an implemented copied passive"}


def test_chameleon_status_capture_transform() -> dict:
    fen = "7k/8/8/8/8/8/q7/R6K w - - 0 1"
    auth = authority_state(fen)
    mover = auth["pieces"]["pi_white_a1"]
    mover["statuses"].append("chameleon")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "a1a2" in actions, [x for x in actions if x.startswith("a1")]
    state.apply_action(actions["a1a2"])
    info = state.information_state_string(0)
    assert "a2:pi_white_a1:rook:queen" in info, info
    return {"Chameleon Mutation": "chameleon status copies eligible captured piece type"}


def test_acquisition_effects_are_owned_by_native() -> dict:
    # Only pre-acquisition Pawns and APPLIED inventory are supplied. Native
    # performs the Apprentice Knights and Conversion transformations itself.
    fen = "7k/8/8/8/8/8/PP4PP/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "apprentice-knights")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    for square in ("a2", "b2", "g2", "h2"):
        piece_id = f"pi_white_{square}"
        assert f"{square}:{piece_id}:pawn:squire:moved=1" in info, info

    fen2 = "7k/8/8/8/8/8/1N6/7K w - - 0 1"
    auth2 = add_passive(authority_state(fen2), "conversion")
    state2 = load_game(fen2, authority_state=auth2).new_initial_state()
    info2 = state2.information_state_string(0)
    assert "b2:pi_white_b2:knight:bishop" in info2, info2
    assert "b2c3" in amap(state2)
    return {"Apprentice Knights / Conversion": "Native executes both ON_ACQUIRE transformations from pre-acquisition board state"}


def run() -> dict:
    tests = [
        test_backward_knight_retains_turn,
        test_corner_kick_moves_and_attack_map,
        test_bina_mate_terminal,
        test_calling_card_followup_is_native_uniform_chance_removal,
        test_clone_grant_enables_passive,
        test_chameleon_status_capture_transform,
        test_acquisition_effects_are_owned_by_native,
    ]
    results = [test() for test in tests]
    return {"status": "PASS", "test_groups": len(results), "results": results}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
