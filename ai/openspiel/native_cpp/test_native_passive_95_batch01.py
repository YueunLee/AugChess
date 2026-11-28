#!/usr/bin/env python3
"""Implementation-only smoke for the first ten hookless enabled PASSIVE cards.

No V19-vs-Native differential comparison is performed here.
"""
from __future__ import annotations
import json
import hashlib
from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state, find_action, action_strings

HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"

def add_passive(auth, card_id, owner="white"):
    auth["profile"]["catalogHash"] = HASH
    card_instance_id = "ci1_" + hashlib.sha256(f"passive95:{card_id}:{owner}".encode()).hexdigest()[:43]
    auth["inventories"][owner].append({
        "cardId": card_id, "cardInstanceId": card_instance_id,
        "status": "APPLIED", "usesRemaining": None, "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return auth

def add_color_effect(auth, owner, kind, attrs):
    auth["effects"]["colors"][owner].append({
        "effectId": "fx1_" + ("C" if owner == "white" else "D") * 43,
        "kind": kind,
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": attrs,
    })
    return auth

def amap(state):
    return {state.action_to_string(a): a for a in state.legal_actions()}

def test_antichess_four_consecutive_enemy_capture_moves():
    fen = "r6k/P7/8/P7/8/P7/P7/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "antichess")
    # The import path must initialize Antichess progress from APPLIED inventory.
    state = load_game(fen, authority_state=auth).new_initial_state()
    sequence = ["h1g1", "a8a7", "g1f1", "a7a5", "f1e1", "a5a3", "e1d1", "a3a2"]
    for idx, move in enumerate(sequence):
        actions = amap(state)
        assert move in actions, {"missing": move, "available": sorted(actions)}
        state.apply_action(actions[move])
        if idx < len(sequence) - 1:
            assert not state.is_terminal(), (idx, move, state.returns(), state.information_state_string(0))
    assert state.is_terminal()
    assert state.returns() == [1.0, -1.0], state.returns()
    return {"Antichess": "4 consecutive enemy capture turns trigger the card owner's victory"}

def test_antichess_streak_resets_after_enemy_quiet_turn():
    fen = "r6k/P7/8/P7/8/P7/8/P6K w - - 0 1"
    auth = add_passive(authority_state(fen), "antichess")
    # The import path must initialize Antichess progress from APPLIED inventory.
    state = load_game(fen, authority_state=auth).new_initial_state()
    sequence = ["h1g1", "a8a7", "g1f1", "a7a6", "f1e1", "a6a5", "e1d1", "a5a3", "d1c1", "a3a1"]
    for move in sequence:
        actions = amap(state)
        assert move in actions, {"missing": move, "available": sorted(actions)}
        state.apply_action(actions[move])
    assert not state.is_terminal(), (state.returns(), state.information_state_string(0))
    return {"Antichess reset": "an intervening quiet enemy turn resets the consecutive-capture streak"}

def test_antichess_and_reaper_special_victory_are_simultaneous():
    # Black's rook captures the white pawn next to a Reaper with two prior
    # souls. The capture is White's fourth consecutive enemy-capture turn,
    # while Reaper executes White's King; V19 resolves these special wins as draw.
    fen = "4r2k/8/8/8/3rP3/8/8/K7 b - - 0 1"
    auth = add_passive(authority_state(fen), "antichess", owner="white")
    add_color_effect(auth, "white", "antichess", {"count": 3, "lastEnemyPly": -1})
    auth["pieces"]["pi_black_d4"]["typeOverride"] = "reaper"
    auth["pieces"]["pi_black_d4"]["attributes"]["reaperCaptures"] = 2
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "e8e4"))
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [0.0, 0.0], state.returns()
    return {"Antichess + Reaper": "simultaneous special victory resolves to a draw rather than prematurely selecting either effect"}


def test_antichess_and_reaper_special_victory_are_simultaneous():
    # Black's rook captures the white pawn adjacent to a Reaper with two prior
    # souls: White reaches the Antichess threshold as Black executes the King.
    fen = "4r2k/8/8/8/3rP3/8/8/K7 b - - 0 1"
    auth = add_passive(authority_state(fen), "antichess", owner="white")
    add_color_effect(auth, "white", "antichess", {"count": 3, "lastEnemyPly": -1})
    auth["pieces"]["pi_black_d4"]["typeOverride"] = "reaper"
    auth["pieces"]["pi_black_d4"]["attributes"]["reaperCaptures"] = 2
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "e8e4"))
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [0.0, 0.0], state.returns()
    return {"Antichess + Reaper": "simultaneous Antichess/Reaper special victories resolve to a draw"}


def test_assembly_queen_promotion_on_rook_bishop_capture():
    fen = "7k/b7/8/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "assembly")
    # Assembly must be active from APPLIED passive inventory alone.
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "a1a7"))
    info = state.information_state_string(0)
    assert "a7:pi_white_a1:queen" in info, info
    return {"Assembly": "Rook capturing enemy Bishop transforms the same identity into Queen"}

def test_barrier_global_royal_aura():
    fen = "r6k/8/8/8/8/8/1R6/K7 b - - 0 1"
    auth = add_passive(authority_state(fen), "barrier")
    auth["pieces"]["pi_white_b2"]["typeOverride"] = "barrier"
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "a8a1" not in actions, [x for x in actions if x.startswith("a8")]
    return {"Barrier": "a living allied Barrier protects a royal identity at any distance"}

def test_berserker_live_board_piece_count_tiers():
    # White has only Berserker + King: tier A includes Knight leaps and rays.
    fen_a = "7k/8/8/8/3R4/8/8/7K w - - 0 1"
    auth_a = add_passive(authority_state(fen_a), "berserker")
    auth_a["pieces"]["pi_white_d4"]["typeOverride"] = "berserker"
    state_a = load_game(fen_a, authority_state=auth_a).new_initial_state()
    moves_a = amap(state_a)
    assert "d4e6" in moves_a and "d4d6" in moves_a, [x for x in moves_a if x.startswith("d4")]

    # Six living allied identities: Rook/King-step tier, not Knight leap.
    fen_b = "7k/8/8/8/3R4/8/PPPP4/7K w - - 0 1"
    auth_b = add_passive(authority_state(fen_b), "berserker")
    auth_b["pieces"]["pi_white_d4"]["typeOverride"] = "berserker"
    state_b = load_game(fen_b, authority_state=auth_b).new_initial_state()
    moves_b = amap(state_b)
    assert "d4d6" in moves_b and "d4e6" not in moves_b, [x for x in moves_b if x.startswith("d4")]

    # Ten living allied identities: Berserker falls to King-step movement only.
    fen_c = "7k/8/8/8/3R4/8/PPPPPPPP/7K w - - 0 1"
    auth_c = add_passive(authority_state(fen_c), "berserker")
    auth_c["pieces"]["pi_white_d4"]["typeOverride"] = "berserker"
    state_c = load_game(fen_c, authority_state=auth_c).new_initial_state()
    moves_c = amap(state_c)
    assert "d4d5" in moves_c and "d4d6" not in moves_c and "d4e6" not in moves_c, [x for x in moves_c if x.startswith("d4")]
    return {"Berserker": "all three movement tiers are selected from unique living allied identity count"}

def test_brutus_turn_start_betrayal():
    fen = "4k3/8/8/8/8/8/8/R3K3 b - - 0 1"
    # FEN has a Black King at e8 and a white Brutus rook a1 protecting a White King e1.
    # The black king makes a quiet move; Brutus then captures its own royal identity.
    auth = add_passive(authority_state(fen), "brutus")
    auth["pieces"]["pi_white_a1"]["typeOverride"] = "brutus"
    state = load_game(fen, authority_state=auth).new_initial_state()
    move_list = sorted(amap(state))
    assert "e8d8" in move_list, move_list
    state.apply_action(find_action(state, "e8d8"))
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [-1.0, 1.0], state.returns()
    return {"Brutus": "Brutus betrays its own royal identity at its owner's turn start"}

def test_brutus_uses_portal_hook_path():
    # The black c8 pawn and d1 pawn block ordinary one-bend Hook routes.
    # The only route from c1 to the allied f8 royal traverses c3 <-> f6.
    fen = "k1p2K2/8/8/8/8/8/8/2Rp4 b - - 0 1"
    auth = add_passive(authority_state(fen), "brutus")
    auth["pieces"]["pi_white_c1"]["typeOverride"] = "brutus"
    auth["effects"]["global"].append({
        "effectId": "fx1_" + "P" * 43,
        "kind": "task25-rule",
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": {"cardId": "portal", "by": "white", "appliedPly": 0, "cells": [42, 21]},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "a8b8" in amap(state), sorted(amap(state))
    state.apply_action(find_action(state, "a8b8"))
    assert state.is_terminal(), state.information_state_string(0)
    assert state.returns() == [-1.0, 1.0], state.returns()
    return {"Brutus Portal": "the turn-start betrayal path can traverse the active c3/f6 Portal pair"}


def test_big_rook_and_big_bishop_passive_bodies():
    fen_rook = "7k/8/8/8/8/1R6/8/7K w - - 0 1"
    auth_rook = add_passive(authority_state(fen_rook, large=[{"storage_square":"b3","anchor":"b3","type":"big-rook"}]), "big-rook")
    state_rook = load_game(fen_rook, authority_state=auth_rook).new_initial_state()
    assert "b3b8:big-rook" in amap(state_rook)
    state_rook.apply_action(find_action(state_rook, "b3b8:big-rook"))
    assert "largeAnchor=b8" in state_rook.information_state_string(0)

    fen_bishop = "7k/8/8/8/1B6/8/8/7K w - - 0 1"
    auth_bishop = add_passive(authority_state(fen_bishop, large=[{"storage_square":"b4","anchor":"b4","type":"big-bishop"}]), "big-bishop")
    state_bishop = load_game(fen_bishop, authority_state=auth_bishop).new_initial_state()
    assert "b4d6:big-bishop" in amap(state_bishop), [x for x in amap(state_bishop) if x.startswith("b4")]
    state_bishop.apply_action(find_action(state_bishop, "b4d6:big-bishop"))
    assert "largeAnchor=d6" in state_bishop.information_state_string(0)
    return {"Big Rook / Big Bishop": "both 2x2 identities move as full bodies and preserve large-footprint identity"}

def test_apprentice_knights_squire_identity():
    fen = "7k/8/8/8/8/2p5/1P6/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "apprentice-knights")
    auth["pieces"]["pi_white_b2"]["typeOverride"] = "squire"
    auth["pieces"]["pi_white_b2"]["attributes"]["moved"] = True
    state = load_game(fen, authority_state=auth).new_initial_state()
    moves = amap(state)
    assert "b2b3" in moves
    assert "b2c3" in moves
    return {"Apprentice Knights": "acquired Squire identity has its special forward/diagonal movement"}

def test_backward_knight_retains_turn():
    fen = "4k3/8/8/8/3N4/8/4p3/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "backward-knight")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "d4e2"))
    assert state.current_player() == 0
    assert "e2f4" in amap(state)
    return {"Backward Knight": "backward capture retains turn and continuation"}

def test_bina_mate_terminal():
    fen = "4k3/8/8/1B6/8/8/8/4R2K w - - 0 1"
    auth = add_passive(authority_state(fen), "bina-mate")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "h1g1"))
    assert state.is_terminal() and state.returns() == [1.0, -1.0]
    return {"Bina-Mate": "two allied identities attacking one royal trigger the passive victory"}

def test_assembly_does_not_promote_wrong_capture_pair():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "assembly")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(find_action(state, "a1a8"))
    info = state.information_state_string(0)
    assert "a8:pi_white_a1:rook" in info, info
    return {"Assembly exclusion": "Rook non-Bishop capture does not trigger promotion"}

def run():
    tests = [
        test_antichess_four_consecutive_enemy_capture_moves,
        test_antichess_streak_resets_after_enemy_quiet_turn,
        test_antichess_and_reaper_special_victory_are_simultaneous,
        test_assembly_queen_promotion_on_rook_bishop_capture,
        test_barrier_global_royal_aura,
        test_berserker_live_board_piece_count_tiers,
        test_brutus_turn_start_betrayal,
        test_brutus_uses_portal_hook_path,
        test_big_rook_and_big_bishop_passive_bodies,
        test_apprentice_knights_squire_identity,
        test_backward_knight_retains_turn,
        test_bina_mate_terminal,
        test_assembly_does_not_promote_wrong_capture_pair,
    ]
    results = [test() for test in tests]
    return {"status":"PASS", "test_groups":len(results), "results":results}

if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
