#!/usr/bin/env python3
"""Task48 focused runtime regressions for the next ten ACTIVE cards.

These tests exercise the Native OpenSpiel state/action path.  The pinned V19
engine and catalog remain immutable reference inputs; this is not an exhaustive
V19-vs-Native differential certification.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ENGINE = ROOT / "src/engine-v19-source.js"
CATALOG = ROOT / "src/data/card-catalog-v19.json"
PINNED_CATALOG = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"


def add_active(auth: dict, card_id: str, owner: str = "white") -> str:
    auth["profile"]["catalogHash"] = PINNED_CATALOG
    card_instance_id = "ci1_" + hashlib.sha256(f"task48:{card_id}:{owner}".encode()).hexdigest()[:43]
    auth["inventories"][owner].append({
        "cardId": card_id,
        "cardInstanceId": card_instance_id,
        "status": "AVAILABLE",
        "usesRemaining": 1,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return card_instance_id


def actions(state) -> dict[str, int]:
    return {state.action_to_string(a): a for a in state.legal_actions()}


def apply(state, action: str):
    choices = actions(state)
    assert action in choices, {"missing": action, "available": sorted(choices)}
    return state.child(choices[action])


def info(state, player: int = 0) -> str:
    return state.information_state_string(player)


def test_task48_is_pinned_to_v19_engine_and_catalog():
    import hashlib
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    catalog = json.loads(CATALOG.read_text())
    by_id = {card["id"]: card for card in catalog}
    expected = ["disarm", "last-resistance", "outpost", "inertia", "stake",
                "homecoming", "chain", "nullification", "extinction", "greek-gift"]
    for card_id in expected:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True


def test_disarm_marks_target_and_blocks_capture_for_one_opponent_turn():
    fen = "7k/8/8/8/8/8/r7/B2K4 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "disarm")
    root = load_game(fen, authority_state=auth).new_initial_state()
    root = apply(root, f"card_action:disarm:{card_id}:a2")
    assert "a2:pi_black_a2" in info(root)
    # Pass the turn. The black Rook must not be able to capture the White Bishop.
    root = apply(root, "d1c1")
    black_actions = actions(root)
    assert "a2a1" not in black_actions
    assert "a2b2" in black_actions or "a2a3" in black_actions



def test_last_resistance_applies_protection_status_to_king_role():
    fen = "7k/8/8/8/1b6/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "last-resistance")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:last-resistance:{card_id}:")
    # Protection must affect legal capture generation, not merely metadata.
    state = apply(state, "a1a2")
    assert "b4e1" not in actions(state)
    # Pinned October-27 profile: protection spans two completed opposing
    # turns, then expires at the next owner-turn boundary.
    state = apply(state, "b4a5")
    state = apply(state, "a2a3")
    state = apply(state, "a5b4")
    state = apply(state, "a3a4")
    assert "b4e1" in actions(state), sorted(actions(state))



def test_outpost_protection_is_cleared_after_piece_moves():
    fen = "7k/8/8/R7/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "outpost")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:outpost:{card_id}:a5")
    assert "outpostProtected=1" in info(state), info(state)
    state = apply(state, "a5a4")
    moved = info(state)
    assert "a4:pi_white_a5:rook" in moved, moved
    assert "outpostProtected=1" not in moved, moved


def test_inertia_rejects_one_step_move_but_allows_longer_move():
    fen = "7k/8/8/8/8/8/r7/3K4 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "inertia")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:inertia:{card_id}:a2")
    state = apply(state, "d1c1")
    black = actions(state)
    assert "a2a3" not in black and "a2b2" not in black, sorted(black)
    assert "a2a4" in black, sorted(black)


def test_stake_blocks_movement_then_expires_after_four_owner_turns_with_evasion():
    fen = "7k/8/8/8/8/8/8/1N2K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "stake")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:stake:{card_id}:b1")
    text = info(state)
    assert "stakedRemaining=4" in text, text
    assert not any(action.startswith("b1") for action in actions(state)), sorted(actions(state))
    # Four White turn starts tick the four-turn restriction. At expiry the
    # identity is released and receives the source-defined Evasion status.
    for white_move, black_move in [
        ("e1d1", "h8h7"),
        ("d1e1", "h7h6"),
        ("e1d1", "h6h5"),
        ("d1e1", "h5h4"),
    ]:
        state = apply(state, white_move)
        state = apply(state, black_move)
    expired = info(state)
    assert "stakedRemaining=0" in expired, expired
    assert "evasion=1" in expired, expired
    assert any(action.startswith("b1") for action in actions(state)), sorted(actions(state))



def test_homecoming_returns_identity_to_recorded_origin():
    fen = "1n5k/8/8/8/8/8/1R6/4K3 w - - 0 1"
    auth = authority_state(fen)
    piece_id = "pi_white_b2"
    auth["pieces"][piece_id]["attributes"]["origin"] = "b1"
    card_id = add_active(auth, "homecoming")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:homecoming:{card_id}:b2")
    text = info(state)
    assert "b1:pi_white_b2:rook" in text, text
    assert "b2:pi_white_b2" not in text, text
    assert "b1b8" in actions(state), sorted(actions(state))



def test_homecoming_relocates_omega_footprint_and_updates_anchor_metadata():
    fen = "7k/8/8/1R6/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    piece_id = "pi_white_b5"
    # Omega Chesstron occupies b5:d3 with the storage code at b5.
    # The Homecoming origin b7:d5 partially overlaps the old footprint.
    auth["pieces"][piece_id]["typeOverride"] = "omega-chesstron"
    auth["pieces"][piece_id]["attributes"].update({
        "omegaChesstron": True,
        "origin": "b7",
        "largeAnchor": "b5",
        "anchorRow": 3,
        "anchorCol": 1,
        "largeStorageCell": 0,
        "largeFootprint": ["b5", "c5", "d5", "b4", "c4", "d4", "b3", "c3", "d3"],
    })
    card_id = add_active(auth, "homecoming")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:homecoming:{card_id}:b5")
    text = info(state)
    assert "b7:pi_white_b5:rook:omega-chesstron" in text, text
    assert "largeAnchor=b7" in text, text
    assert "footprint=b7,c7,d7,b6,c6,d6,b5,c5,d5" in text, text
    assert "b5:pi_white_b5" not in text, text


def test_chain_candidate_support_is_not_truncated_to_24_actions():
    fen = "k7/pppppppp/pppppppp/pppppppp/8/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "chain")
    state = load_game(fen, authority_state=auth).new_initial_state()
    chain_actions = [name for name in actions(state) if name.startswith(f"card_action:chain:{card_id}:")]
    assert len(chain_actions) > 24, len(chain_actions)


def test_chain_accepts_royal_and_nullified_targets_and_rejects_duplicate_pair():
    fen = "4k1r1/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    black_king = "pi_black_e8"
    black_rook = "pi_black_g8"
    auth["pieces"][black_king]["attributes"]["nullification"] = True
    card_id = add_active(auth, "chain")
    state = load_game(fen, authority_state=auth).new_initial_state()
    move = f"card_action:chain:{card_id}:e8,g8"
    state = apply(state, move)
    text = info(state)
    assert 'global=chain-bond:' in text, text
    assert black_king in text and black_rook in text, text
    # Same unordered pair is not offered for a second bond.
    assert move not in actions(state)
    # The bond is enforced by subsequent move legality, not only stored as metadata.
    state = apply(state, "e1d1")
    black_moves = actions(state)
    assert "g8h8" not in black_moves, sorted(black_moves)
    assert "g8g7" in black_moves, sorted(black_moves)



def test_nullification_blocks_only_matching_attacker_identity_type():
    fen = "3q3k/8/8/8/8/1b6/8/3QK3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "nullification")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:nullification:{card_id}:d1")
    assert "nullification=1" in info(state), info(state)
    state = apply(state, "e1f1")
    black = actions(state)
    assert "d8d1" not in black, sorted(black)  # Queen cannot capture the Queen.
    assert "b3d1" in black, sorted(black)      # Bishop identity type differs.



def test_extinction_removes_all_matching_types_and_dispatches_automatic_events():
    fen = "r6k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    # V19 removal reactions are observable through the shared removal pipeline.
    auth["inventories"]["black"].append({
        "cardId": "vigilance", "cardInstanceId": "ci1_" + "V" * 43,
        "status": "APPLIED", "usesRemaining": None, "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    card_id = add_active(auth, "extinction")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:extinction:{card_id}:a1")
    text = info(state)
    assert "a1:pi_white_a1" not in text and "a8:pi_black_a8" not in text, text
    assert "pi_white_a1" not in text and "pi_black_a8" not in text, text
    assert "vigilanceProtectionRemaining=2" in text, text



def test_greek_gift_sacrifices_bishop_immediately_then_resolves_at_turn_end():
    fen = "4k3/3p4/8/8/2B5/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    auth["inventories"]["white"].append({
        "cardId": "vigilance", "cardInstanceId": "ci1_" + "W" * 43,
        "status": "APPLIED", "usesRemaining": None, "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    card_id = add_active(auth, "greek-gift")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, f"card_action:greek-gift:{card_id}:c4")
    after_sacrifice = info(state)
    assert "pi_white_c4" not in after_sacrifice, after_sacrifice
    assert "global=greek-gift-pending" in after_sacrifice, after_sacrifice
    assert "vigilanceProtectionRemaining=1" in after_sacrifice, after_sacrifice
    state = apply(state, "h1g1")
    text = info(state)
    assert "pi_black_d7" not in text, text
    assert "global=greek-gift-pending" not in text, text

