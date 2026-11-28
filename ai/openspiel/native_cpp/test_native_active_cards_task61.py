#!/usr/bin/env python3
"""Task61 ACTIVE implementation closeout tests against pinned V19 source."""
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
NATIVE = HERE / "augment_chess_v19_native_pieces.cc"
ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"
BATCH = [
    "saturation", "seal", "severance", "slime", "solidarity", "taboo",
    "transmission-tower",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task61_is_pinned_to_v19_and_exact_active_batch():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    catalog = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 7
    for card_id in BATCH:
        assert catalog[card_id]["activation"] == "ACTIVE"
        assert catalog[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    native = NATIVE.read_text()
    assert "Task61SpawnSlimeAt" in native
    assert "Task61PlacementSquareOpen" in native
    assert "Task61TowerUserAllowed" in native
    assert "HasGlobalCardEffect(p,\"saturation\")" in native


def test_saturation_blocks_capture_after_three_captures_for_both_sides():
    # White's capped Rook cannot capture the Pawn directly above it.
    white_fen = "7k/8/8/8/8/8/p7/R6K w - - 0 1"
    white_auth = authority_state(white_fen)
    white_auth["pieces"]["pi_white_a1"]["attributes"]["capturesMade"] = 3
    white_card = add_active(white_auth, "saturation")
    white_state = load_game(white_fen, authority_state=white_auth).new_initial_state()
    white_state = play_card(white_state, "saturation", white_card)
    assert "a1a2" not in actions(white_state), sorted(actions(white_state))

    # The global rule also restricts Black, not only its caster.
    black_fen = "r6k/P7/8/8/8/8/8/7K w - - 0 1"
    black_auth = authority_state(black_fen)
    black_auth["pieces"]["pi_black_a8"]["attributes"]["capturesMade"] = 3
    black_card = add_active(black_auth, "saturation")
    black_state = load_game(black_fen, authority_state=black_auth).new_initial_state()
    black_state = play_card(black_state, "saturation", black_card)
    black_state = apply(black_state, "h1g1")
    assert "a8a7" not in actions(black_state), sorted(actions(black_state))


def test_seal_binds_enemy_nonking_at_caster_next_turn_start_and_releases_after_ally_move():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "seal")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:seal:{card_id}:a8" in actions(state)
    state = play_card(state, "seal", card_id, "a8")
    state = apply(state, "a1a2")
    state = apply(state, "h8g8")
    # Seal's internal bound flag is intentionally not part of the public
    # information-state projection; verify it through legal-action behavior.
    state = apply(state, "a2a3")
    black_actions = actions(state)
    assert "a8a7" not in black_actions, sorted(black_actions)
    assert "g8h8" in black_actions, sorted(black_actions)
    state = apply(state, "g8h8")
    state = apply(state, "a3a4")
    assert "a8a7" in actions(state), sorted(actions(state))


def test_severance_restricts_ranged_target_for_exactly_two_owner_turns():
    fen = "r6k/8/8/8/8/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "severance")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:severance:{card_id}:a8" in actions(state)
    state = play_card(state, "severance", card_id, "a8")
    state = apply(state, "h1g1")
    black = actions(state)
    assert "a8a7" in black, sorted(black)
    assert "a8a6" not in black, sorted(black)
    state = apply(state, "a8a7")
    state = apply(state, "g1g2")
    black = actions(state)
    assert "a7a6" in black, sorted(black)
    assert "a7a5" not in black, sorted(black)
    state = apply(state, "a7a6")
    state = apply(state, "g2g3")
    assert "a6a4" in actions(state), sorted(actions(state))


def test_slime_leaves_a_fresh_slime_identity_on_its_departure_square():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "slime")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "slime", card_id, "a1")
    state = apply(state, "a1a4")
    text = info(state)
    assert "a4:pi_white_a1:rook:slime" in text, text
    assert "a1:pi1_" in text and ":rook:slime:" in text, text
    assert "origin=a1" in text, text


def test_solidarity_swaps_same_side_minor_pieces_with_distinct_movement_types():
    fen = "7k/8/8/8/8/8/8/BN5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "solidarity")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "solidarity", card_id)
    swaps = [a for a in actions(state) if "solidarity" in a]
    assert swaps, sorted(actions(state))
    state = apply(state, swaps[0])
    text = info(state)
    assert "a1:pi_white_b1" in text, text
    assert "b1:pi_white_a1" in text, text


def test_taboo_sacrifices_queen_and_spawns_at_queen_origin_and_selected_square():
    fen = "7k/8/8/8/8/8/Q7/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "taboo")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:taboo:{card_id}:a2,b3" in actions(state)
    state = play_card(state, "taboo", card_id, "a2,b3")
    state = apply(state, "h1g1")
    text = info(state)
    assert "a2:pi_white_a2" not in text, text
    assert ":monster" in text, text
    assert "a2" in text and "b3" in text, text


def test_transmission_tower_only_transforms_own_rook_and_transports_other_piece():
    fen = "7k/8/8/8/8/8/8/RNR4K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "transmission-tower")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:transmission-tower:{card_id}:a1" in actions(state)
    assert f"card_action:transmission-tower:{card_id}:b1" not in actions(state)
    state = play_card(state, "transmission-tower", card_id, "a1")
    text = info(state)
    assert "a1:pi_white_a1:rook:transmission-tower" in text, text
    tower_actions = [a for a in actions(state) if a.endswith(":transmission-tower")]
    assert tower_actions, sorted(actions(state))
    assert any(action.startswith("c1") for action in tower_actions), tower_actions
    state = apply(state, tower_actions[0])
    assert "transmission-tower" in info(state)


def test_taboo_neutral_monsters_move_as_identity_preserving_chance_events():
    """Both Taboo monsters receive the V19 three-half-move chance request."""
    fen = "7k/8/8/8/8/8/Q7/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "taboo")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "taboo", card_id, "a2,b3")
    state = apply(state, "h1g1")  # Taboo sacrifices the Queen and spawns two monsters.
    state = apply(state, "h8g8")
    state = apply(state, "g1f1")  # Third completed half-move: both monsters are due.

    assert state.current_player() == -1  # OpenSpiel chance player.
    first_options = actions(state)
    first_ids = {a.split(":")[2] for a in first_options if a.startswith("chance:neutral-monster-move:")}
    assert len(first_ids) == 1, sorted(first_options)
    first_id = next(iter(first_ids))
    first_choice = next(a for a in sorted(first_options) if a.startswith(f"chance:neutral-monster-move:{first_id}:"))
    state = apply(state, first_choice)

    # The common chance transition boundary must enqueue the other Taboo
    # monster in the same due cycle instead of silently skipping it.
    assert state.current_player() == -1
    second_options = actions(state)
    second_ids = {a.split(":")[2] for a in second_options if a.startswith("chance:neutral-monster-move:")}
    assert len(second_ids) == 1 and first_id not in second_ids, sorted(second_options)
    second_id = next(iter(second_ids))
    second_choice = next(a for a in sorted(second_options) if a.startswith(f"chance:neutral-monster-move:{second_id}:"))
    state = apply(state, second_choice)

    assert state.current_player() != -1
    final_info = info(state)
    assert first_id in final_info and second_id in final_info, final_info
    assert "a2:" not in final_info and "b3:" not in final_info, final_info
