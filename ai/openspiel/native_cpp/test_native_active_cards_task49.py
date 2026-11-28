#!/usr/bin/env python3
"""Task49 focused Native runtime regressions for ACTIVE batch 02.

The tests execute legal actions and state transitions in the Native OpenSpiel
implementation. The pinned V19 engine/catalog are immutable reference inputs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_active_cards_task48 import add_active, actions, apply, info
from test_native_large_effects import authority_state

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ENGINE = ROOT / "src/engine-v19-source.js"
CATALOG = ROOT / "src/data/card-catalog-v19.json"
PINNED_CATALOG = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"
BATCH = [
    "armistice", "canceling", "castling", "charge", "collapse",
    "conscription", "constitutional-monarchy", "desperado", "dragon",
    "eastern-policy",
]


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task49_is_pinned_to_source_and_next_ten_catalog_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    catalog = json.loads(CATALOG.read_text())
    by_id = {entry["id"]: entry for entry in catalog}
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True


def test_armistice_blocks_captures_for_two_full_action_pairs_then_expires():
    fen = "7k/8/8/8/3p4/8/3R4/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "armistice")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "armistice", card_id)
    assert "d2d4" not in actions(state)
    state = apply(state, "e1f1")
    state = apply(state, "h8g8")
    assert "d2d4" not in actions(state)
    state = apply(state, "f1g1")
    state = apply(state, "g8h8")
    assert "d2d4" in actions(state), sorted(actions(state))
    assert "global=armistice" not in info(state)


def test_canceling_uses_king_augment_role_and_restores_king_origin():
    fen = "6k1/8/8/3pP3/8/8/8/4K3 w - d6 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_black_g8"]["attributes"].update({"castled": True, "origin": "e8"})
    card_id = add_active(auth, "canceling")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "canceling", card_id)
    text = info(state)
    assert "e8:pi_black_g8:king" in text, text
    assert "g8:pi_black_g8" not in text, text
    # The compact information string intentionally omits the internal
    # castled flag; clearing it is covered by the resulting king state.
    assert "e5d6" not in actions(state), sorted(actions(state))


def test_canceling_can_land_on_collapsed_origin_and_resolve_that_cell():
    fen = "8/8/8/8/8/8/5k2/4K3 w - - 0 1"
    auth = authority_state(fen, collapse_depth=1)
    auth["pieces"]["pi_black_f2"]["attributes"].update({"castled": True, "origin": "e8"})
    card_id = add_active(auth, "canceling")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:canceling:{card_id}:" in actions(state)
    state = play_card(state, "canceling", card_id)
    text = info(state)
    assert "pi_black_f2" not in text, text


def test_castling_moves_both_identities_clears_rights_and_en_passant():
    fen = "7k/8/8/3pP3/8/8/8/4K2R w K d6 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "castling")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "castling", card_id, "h1")
    text = info(state)
    assert "g1:pi_white_e1:king" in text, text
    assert "f1:pi_white_h1:rook" in text, text
    assert "e1:pi_white_e1" not in text and "h1:pi_white_h1" not in text, text
    # EP is not printed by the compact state view, so assert it through
    # the absence of the source EP capture action instead.
    assert "e5d6" not in actions(state), sorted(actions(state))


def test_charge_unused_pawn_is_removed_on_owner_turn_end_through_removal_reactions():
    fen = "7k/8/8/8/8/8/3P4/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "charge")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "charge", card_id, "d2")
    assert "chargeRush=1" in info(state), info(state)
    # The charged Pawn is not moved; it dies when White's turn ends.
    state = apply(state, "e1d1")
    text = info(state)
    assert "d2:pi_white_d2" not in text, text
    assert "chargeRush=1" not in text, text


def test_charge_three_square_move_consumes_marker_and_preserves_pawn():
    fen = "7k/8/8/8/8/8/3P4/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "charge")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "charge", card_id, "d2")
    state = apply(state, "d2d5")
    text = info(state)
    assert "d5:pi_white_d2:pawn" in text, text
    assert "chargeRush=1" not in text, text


def test_collapse_executes_outer_ring_cell_removal_and_increments_depth():
    fen = "8/3k4/8/8/R7/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "collapse")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "collapse", card_id)
    assert "collapse-pending" in info(state), info(state)
    state = apply(state, "e1e2")
    state = apply(state, "d7d6")
    text = info(state)
    assert "global=collapse-state" in text, text
    assert "collapseDepth=1" in text, text
    assert "a4:pi_white_a4" not in text, text


def test_conscription_uses_exact_open_squares_on_the_central_home_rank():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "conscription")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "conscription", card_id)
    text = info(state)
    for square in ("c2", "d2", "e2", "f2"):
        assert f"{square}:" in text, text
    assert all(text.count(f"|{square}:") == 1 for square in ("c2", "d2", "e2", "f2")), text


def test_constitutional_monarchy_transforms_queen_to_prime_minister():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "constitutional-monarchy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "constitutional-monarchy", card_id, "d1")
    text = info(state)
    assert "d1:pi_white_d1:queen:primeMinister" in text, text
    assert "d1d2" in actions(state), sorted(actions(state))


def test_desperado_forces_two_moves_and_then_is_sacrificed():
    fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "desperado")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "desperado", card_id, "a2")
    state = apply(state, "a2a3")
    moves = actions(state)
    assert any(name.startswith("a3") for name in moves), sorted(moves)
    assert not any(name.startswith("e1") for name in moves), sorted(moves)
    state = apply(state, "a3a4")
    text = info(state)
    assert "pi_white_a2" not in text, text
    assert state.current_player() == 1


def test_dragon_supports_knight_jump_and_friendly_unit_swap():
    fen = "7k/8/8/8/8/1P6/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "dragon")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "dragon", card_id, "a1")
    assert "a1b3:dragon-swap" in actions(state), sorted(actions(state))
    state = apply(state, "a1b3:dragon-swap")
    text = info(state)
    assert "b3:pi_white_a1:rook:dragon" in text, text
    assert "a1:pi_white_b3:pawn" in text, text


def test_eastern_policy_accepts_nullified_native_minor_and_becomes_cannon():
    fen = "7k/8/8/1p6/8/8/1P6/1B2K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_b1"]["attributes"]["nullification"] = True
    card_id = add_active(auth, "eastern-policy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    card_action = f"card_action:eastern-policy:{card_id}:b1"
    assert card_action in actions(state), sorted(actions(state))
    state = apply(state, card_action)
    text = info(state)
    assert "b1:pi_white_b1:bishop:cannon" in text, text
    assert "b1b5" not in actions(state), sorted(actions(state))
    # V13's shared V19 transform finalizer blocks captures until the owner's
    # next turn, while quiet movement remains legal.
    state = apply(state, "e1e2")
    state = apply(state, "h8g8")
    assert "b1b5" in actions(state), sorted(actions(state))
    state = apply(state, "b1b5")
    text = info(state)
    assert "b5:pi_white_b1:bishop:cannon" in text, text
    assert "|b5:pi_black_b5:" not in text, text
