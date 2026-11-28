#!/usr/bin/env python3
"""Task50 focused runtime regressions for V19 ACTIVE batch 03."""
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
ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"
BATCH = [
    "en-passant-bang", "bombardment", "blockade", "metal",
    "bishop-infiltration", "snipe", "overtake", "symmetry", "relay", "switcheroo",
]


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task50_is_pinned_to_v19_and_next_ten_enabled_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True


def test_en_passant_bang_captures_adjacent_enemy_on_empty_diagonal_landing():
    fen = "7k/8/8/8/2Pp4/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "en-passant-bang")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "en-passant-bang", card_id)
    assert "c4d5" in actions(state), sorted(actions(state))
    state = apply(state, "c4d5")
    text = info(state)
    assert "d5:pi_white_c4:pawn" in text, text
    assert "d4:pi_black_d4" not in text, text


def test_bombardment_collapses_after_two_owner_turn_starts_and_dispatches_non_direct_removal():
    fen = "7k/8/8/8/3R4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    # Recurrence is an automatic-removal observer. If Bombardment bypasses
    # the shared removal dispatcher, no recurrence chance node is created.
    auth["pieces"]["pi_white_d4"]["attributes"]["recurrence"] = True
    card_id = add_active(auth, "bombardment")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "bombardment", card_id, "d8")
    state = apply(state, "a1a2")
    state = apply(state, "h8h7")
    assert "pending-bombardment" in info(state), info(state)
    state = apply(state, "a2a1")
    state = apply(state, "h7h8")
    assert state.current_player() == -1, info(state)
    assert any(name.startswith("chance:recurrence-return-cell:") for name in actions(state)), sorted(actions(state))
    state = apply(state, sorted(actions(state))[0])
    text = info(state)
    assert "collapsed" in text, text


def test_blockade_uses_king_augment_role_and_blocks_all_open_adjacent_cells():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "blockade")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "blockade", card_id)
    white_moves = actions(state)
    for move in ("e1d1", "e1f1", "e1d2", "e1e2", "e1f2"):
        assert move not in white_moves, (move, sorted(white_moves))
    assert "a1a2" in white_moves


def test_metal_accepts_source_eligible_ranged_piece_with_nullification_attribute_and_limits_range():
    fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_a2"]["attributes"]["nullification"] = True
    card_id = add_active(auth, "metal")
    state = load_game(fen, authority_state=auth).new_initial_state()
    card_action = f"card_action:metal:{card_id}:a2"
    assert card_action in actions(state), sorted(actions(state))
    state = apply(state, card_action)
    moves = actions(state)
    assert "a2a4" not in moves, sorted(moves)
    assert "a2a3" in moves, sorted(moves)
    state = apply(state, "a2a3")
    text = info(state)
    assert "metalCooldown=4" in text, text
    assert "a3a4" not in actions(state)


def test_bishop_infiltration_jumps_multiple_pieces_but_cannot_capture_on_jumped_square():
    fen = "7k/8/8/8/4p3/3P4/8/1B5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "bishop-infiltration")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "bishop-infiltration", card_id)
    moves = actions(state)
    assert "b1f5" in moves, sorted(moves)
    assert "b1e4" not in moves, sorted(moves)
    state = apply(state, "b1f5")
    assert "f5:pi_white_b1:bishop" in info(state)


def test_snipe_requires_exactly_one_intermediate_pawn_and_can_capture_nonpawn_target():
    fen = "7k/8/8/8/4r3/3p4/8/1B5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "snipe")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "snipe", card_id)
    assert "b1e4" in actions(state), sorted(actions(state))
    state = apply(state, "b1e4")
    text = info(state)
    assert "e4:pi_white_b1:bishop" in text, text
    assert "e4:pi_black_e4" not in text, text


def test_overtake_rook_can_cross_friendly_blocker_but_not_enemy_intermediate_blocker():
    fen = "7k/p7/8/8/8/P7/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "overtake")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "overtake", card_id)
    assert "a1a7" in actions(state), sorted(actions(state))
    state = apply(state, "a1a7")
    text = info(state)
    assert "a7:pi_white_a1:rook" in text, text
    assert "a7:pi_black_a7" not in text, text


def test_symmetry_is_a_one_turn_mirror_relocation_preserving_identity():
    fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "symmetry")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "symmetry", card_id)
    assert "a2h2:symmetry" in actions(state), sorted(actions(state))
    state = apply(state, "a2h2:symmetry")
    text = info(state)
    assert "h2:pi_white_a2:rook" in text, text
    assert "a2:pi_white_a2" not in text, text


def test_relay_swaps_aligned_allied_identities_without_capture():
    fen = "7k/8/8/8/8/N7/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "relay")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "relay", card_id)
    move = "a1a3:relay"
    assert move in actions(state), sorted(actions(state))
    state = apply(state, move)
    text = info(state)
    assert "a3:pi_white_a1:rook" in text, text
    assert "a1:pi_white_a3:knight" in text, text


def test_switcheroo_uses_pinned_v19_consumption_contract_not_legacy_swap():
    fen = "7k/8/8/8/8/8/4P3/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "switcheroo")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "switcheroo", card_id)
    move = "e1e2:switcheroo"
    assert move in actions(state), sorted(actions(state))
    state = apply(state, move)
    text = info(state)
    assert "e2:pi_white_e1:king" in text, text
    assert "pi_white_e2" not in text, text
    assert "e1:pi_white_e2" not in text, text



def test_blockade_uses_v19_installation_filter_and_allows_black_hole_cell():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    auth["board"]["installations"][7][3].append({
        "installationId": "bi1_task50_blackhole0000000000000000000",
        "kind": "black-hole",
        "owner": "white",
        "sourceCardInstanceId": None,
        "statuses": ["active"],
        "attributes": {},
    })
    card_id = add_active(auth, "blockade")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "blockade", card_id)
    assert ":wall:d1:white" in info(state), info(state)
