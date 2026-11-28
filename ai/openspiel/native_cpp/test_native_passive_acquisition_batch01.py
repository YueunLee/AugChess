#!/usr/bin/env python3
"""Native-owned ON_ACQUIRE tests for the first ten enabled PASSIVE cards.

These tests deliberately supply APPLIED inventory with the *pre-acquisition*
board. They do not import a V19 post-acquisition board snapshot and do not run
V19-vs-Native differential comparisons.
"""
from __future__ import annotations

import hashlib

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"


def add_passive(auth: dict, card_id: str, owner: str = "white") -> dict:
    auth["profile"]["catalogHash"] = CATALOG_HASH
    instance_id = "ci1_" + hashlib.sha256(
        f"task38-native-acquisition:{card_id}:{owner}".encode()
    ).hexdigest()[:43]
    auth["inventories"][owner].append({
        "cardId": card_id,
        "cardInstanceId": instance_id,
        "status": "APPLIED",
        "usesRemaining": None,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return auth


def test_apprentice_knights_native_acquisition_transforms_outer_file_pawns():
    fen = "7k/8/8/8/8/8/PP4PP/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "apprentice-knights")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    for square in ("a2", "b2", "g2", "h2"):
        piece_id = f"pi_white_{square}"
        assert f"{square}:{piece_id}:pawn:squire:moved=1" in info, info


def _two_rook_pre_acquisition(card_id: str):
    fen = "7k/8/8/8/8/8/1R6/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), card_id)
    return fen, load_game(fen, authority_state=auth).new_initial_state()


def test_barrier_native_acquisition_uses_chance_and_normalizes_protection():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "barrier")
    auth["pieces"]["pi_white_a1"]["statuses"] = ["permanent-protection"]
    auth["pieces"]["pi_white_a1"]["attributes"]["protected"] = True
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_chance_node(), state.information_state_string(0)
    info = state.information_state_string(0)
    assert "a1:pi_white_a1:rook:barrier:moved=0" in info, info
    assert ":protected=0" in info, info


def test_berserker_native_acquisition_is_a_uniform_rook_chance():
    fen, state = _two_rook_pre_acquisition("berserker")
    assert state.is_chance_node(), state.information_state_string(0)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    probabilities = [probability for _, probability in outcomes]
    assert all(abs(value - 0.5) < 1e-9 for value in probabilities), probabilities
    state.apply_action(outcomes[0][0])
    info = state.information_state_string(0)
    assert info.count(":rook:berserker:") == 1, info


def test_brutus_native_acquisition_is_a_uniform_rook_chance_and_marks_moved():
    fen, state = _two_rook_pre_acquisition("brutus")
    assert state.is_chance_node(), state.information_state_string(0)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(probability - 0.5) < 1e-9 for _, probability in outcomes)
    state.apply_action(outcomes[0][0])
    info = state.information_state_string(0)
    assert info.count(":rook:brutus:moved=1") == 1, info



def test_berserker_acquisition_runs_v19_barrier_state_normalization():
    fen = "7k/8/8/8/8/8/1R6/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "berserker")
    auth["pieces"]["pi_white_a1"]["typeOverride"] = "barrier"
    auth["pieces"]["pi_white_a1"]["statuses"] = ["permanent-protection"]
    auth["pieces"]["pi_white_a1"]["attributes"]["protected"] = True
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert not state.is_chance_node(), info  # the only eligible rook is b2
    assert "a1:pi_white_a1:rook:barrier:" in info, info
    assert "a1:pi_white_a1:rook:barrier:moved=0" in info and "protected=0" in info, info


def test_big_rook_native_acquisition_builds_the_initial_body_and_companions():
    fen = "k7/8/8/8/8/1R6/8/1K6 w - - 0 1"
    auth = add_passive(authority_state(fen), "big-rook")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "g2:" in info and ":big-rook:moved=0" in info, info
    assert "largeAnchor=g2" in info and "footprint=g2,h2,g1,h1," in info, info
    assert "f3:" in info and ":knight::moved=1" in info, info
    assert "g3:" in info and ":pawn::moved=1" in info, info
    assert "h3:" in info and ":pawn::moved=1" in info, info


def test_big_bishop_native_acquisition_builds_the_initial_body_and_companions():
    fen = "k7/8/8/8/1R6/8/8/1K6 w - - 0 1"
    auth = add_passive(authority_state(fen), "big-bishop")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "f2:" in info and ":big-bishop:moved=0" in info, info
    assert "largeAnchor=f2" in info and "footprint=f2,g2,f1,g1," in info, info
    assert "f3:" in info and ":pawn::moved=1" in info, info
    assert "g3:" in info and ":pawn::moved=1" in info, info
    assert "h3:" in info and ":knight::moved=1" in info, info


def test_big_rook_native_acquisition_applies_environmental_king_removal():
    # h1 belongs to the Big Rook footprint and therefore is removed by the
    # source acquisition transition. The owner's King loss is terminal.
    fen = "k7/8/8/8/8/8/8/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "big-rook")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [-1.0, 1.0], state.returns()
    assert "termination=environmental_defeat" in state.information_state_string(0)



def test_antichess_native_acquisition_initializes_progress_without_snapshot_effect():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "antichess")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "colorEffect=white:antichess:" in info, info
    assert '"count":0' in info and '"lastEnemyPly":-1' in info, info


def test_big_rook_native_acquisition_uses_horde_pawn_companion():
    # Nine allied Pawns activate V19's Horde formation branch: f3 is a Pawn.
    fen = "7k/8/8/8/8/PPP5/PPPPPP2/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "big-rook")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "f3:" in info and ":pawn::moved=1" in info, info


def test_big_rook_native_acquisition_preserves_monochrome_camel_metadata():
    fen = "k7/8/8/8/8/1R6/8/1K6 w - - 0 1"
    auth = add_passive(authority_state(fen), "big-rook")
    auth["effects"]["global"].append({
        "effectId": "fx1_" + hashlib.sha256(b"task38-monochrome-effect").hexdigest()[:43],
        "kind": "monochrome-chess",
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": {"active": True, "by": "white"},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "f3:" in info and ":knight:camel:moved=1" in info, info
    assert "g3:" in info and ":pawn::moved=1" in info, info


def test_passive_acquisition_is_native_only_and_does_not_add_draft_actions():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "assembly")
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "colorEffect=white:assembly:" in info, info
    assert "pendingChance=passive-acquisition" not in info, info
    assert all("assembly" not in action for action in (state.action_to_string(a) for a in state.legal_actions()))


def run():
    tests = [
        test_apprentice_knights_native_acquisition_transforms_outer_file_pawns,
        test_barrier_native_acquisition_uses_chance_and_normalizes_protection,
        test_berserker_native_acquisition_is_a_uniform_rook_chance,
        test_brutus_native_acquisition_is_a_uniform_rook_chance_and_marks_moved,
        test_berserker_acquisition_runs_v19_barrier_state_normalization,
        test_big_rook_native_acquisition_builds_the_initial_body_and_companions,
        test_big_bishop_native_acquisition_builds_the_initial_body_and_companions,
        test_big_rook_native_acquisition_applies_environmental_king_removal,
        test_antichess_native_acquisition_initializes_progress_without_snapshot_effect,
        test_big_rook_native_acquisition_uses_horde_pawn_companion,
        test_big_rook_native_acquisition_preserves_monochrome_camel_metadata,
        test_passive_acquisition_is_native_only_and_does_not_add_draft_actions,
    ]
    for test in tests:
        test()
    return {"passed": len(tests)}


if __name__ == "__main__":
    print(run())
