#!/usr/bin/env python3
"""Task60 ACTIVE batch 13 regressions for the pinned V19 Native engine."""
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
    "e4", "file-conveyor", "ice-king", "medium", "miracle",
    "replay", "reversal", "revolving-door", "roller", "royal-command",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task60_is_pinned_to_v19_and_exact_active_batch():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    catalog = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 10
    for card_id in BATCH:
        assert catalog[card_id]["activation"] == "ACTIVE"
        assert catalog[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    native = NATIVE.read_text()
    assert "Task30RecordRollerMove" in native
    assert "Large identities occupy multiple cells" not in native
    assert "MIRACLE_NO_ELIGIBLE_TARGETS" in native
    assert "CardIsMinor(EffectiveType(p,sq))" in native


def test_e4_grants_the_color_specific_destination_for_this_turn_only():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "e4")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "e4", card_id)
    assert "a1e4:e4" in actions(state), sorted(actions(state))
    state = apply(state, "a1e4:e4")
    assert "e4:pi_white_a1:rook" in info(state)
    assert state.current_player() == 1


def test_file_conveyor_moves_unblocked_pieces_around_a_large_body_barrier():
    # Black's Rook is on a7 and can advance to a8; White's Rook on a2
    # cannot enter the a3 cell occupied by the large body's footprint.
    fen = "7k/r7/8/8/R7/8/R7/7K w - - 0 1"
    auth = authority_state(
        fen,
        large=[{"storage_square": "a4", "anchor": "a4", "type": "big-rook"}],
    )
    card_id = add_active(auth, "file-conveyor")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "file-conveyor", card_id, "a8")
    # Complete the turn with the King. Black's Rook advances toward a8,
    # while the White Rook remains behind the large-body barrier.
    state = apply(state, "h1g1")
    text = info(state)
    assert "a4:pi_white_a4:rook:big-rook" in text, text
    assert "a8:pi_black_a7:rook" in text or "a8:pi_black_a7" in text, text
    assert "a2:pi_white_a2:rook" in text, text


def test_ice_king_freezes_both_king_roles_and_counts_down_on_each_owners_turn():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "ice-king")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "ice-king", card_id)
    assert "h1g1" not in actions(state), sorted(actions(state))
    assert "a1a2" in actions(state)
    state = apply(state, "a1a2")
    black = actions(state)
    assert "h8g8" not in black, sorted(black)
    assert "a8a7" in black
    state = apply(state, "a8a7")
    # The first own turn decrements the White King freeze to two; two more
    # White turns are required before it expires.
    assert "h1g1" not in actions(state)
    state = apply(state, "a2a3")
    state = apply(state, "a7a6")
    state = apply(state, "a3a4")
    state = apply(state, "a6a5")
    assert "h1g1" in actions(state), sorted(actions(state))


def test_medium_uses_the_global_last_capture_movement_memory():
    fen = "b6k/8/8/8/8/8/8/RB5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "medium")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "medium", card_id, "b1")
    assert "b1:pi_white_b1:bishop:medium" in info(state), info(state)
    state = apply(state, "a1a8")
    state = apply(state, "h8g8")
    # The captured Bishop's movement is now the shared Medium movement; this
    # diagonal move would not be available under the default Knight memory.
    assert "b1c2" in actions(state), sorted(actions(state))


def test_miracle_converts_enemy_king_role_and_sacrifices_the_selected_bishop():
    fen = "8/8/8/8/8/8/2k5/1B5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "miracle")
    state = load_game(fen, authority_state=auth).new_initial_state()
    before = actions(state)
    assert f"card_action:miracle:{card_id}:b1" in before, sorted(before)
    state = play_card(state, "miracle", card_id, "b1")
    text = info(state)
    assert state.is_terminal(), text
    assert "winner=white" in text or "winner=0" in text, text
    assert "b1:pi_white_b1" not in text, text
    assert "2Q5" in text, text
    assert "c2:pi_black_c2:king:king" in text, text


def test_replay_reverts_only_the_recorded_board_delta_and_remains_one_shot():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "replay")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = apply(state, "e2e4")
    state = apply(state, "e7e5")
    assert f"card_action:replay:{card_id}:" in actions(state), sorted(actions(state))
    state = play_card(state, "replay", card_id)
    text = info(state)
    assert "e2:pi_white_e2:pawn" in text, text
    assert "e5:pi_black_e7:pawn" in text, text
    assert not any(action.startswith(f"card_action:replay:{card_id}:") for action in actions(state))


def test_reversal_accepts_v19_minor_types_and_reverses_snipe_for_one_turn():
    fen = "2r4k/8/8/2p5/8/8/8/RNB4K w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_b1"]["typeOverride"] = "camel"
    snipe_id = add_active(auth, "snipe")
    reversal_id = add_active(auth, "reversal")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "snipe", snipe_id)
    assert "card_action:reversal:" + reversal_id + ":b1" in actions(state)
    state = play_card(state, "reversal", reversal_id, "b1")
    text = info(state)
    assert "b1:pi_white_b1" not in text, text
    assert '"cardId":"reversal"' in text, text
    # The surviving Bishop's Snipe ray becomes orthogonal, with one pawn
    # blocker, while Reversal is active for this own turn.
    snipe_actions = actions(state)
    capture = next((a for a in snipe_actions if a.startswith("c1c8")), None)
    assert capture is not None, sorted(snipe_actions)
    state = apply(state, capture)
    assert "c8:pi_white_c1" in info(state)
    assert '"cardId":"reversal"' not in info(state)


def test_revolving_door_rotates_unblocked_ring_pieces_without_corrupting_large_identity():
    fen = "7k/8/8/5P2/2R1R3/8/8/7K w - - 0 1"
    auth = authority_state(
        fen,
        large=[{"storage_square": "c4", "anchor": "c4", "type": "big-rook"}],
    )
    card_id = add_active(auth, "revolving-door")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "revolving-door", card_id, "e4")
    # The selected center Rook at e4 is converted; the large Rook anchored
    # at c4 occupies d4/d3 and must retain one canonical identity.
    assert "e4:pi_white_e4:rook:revolving-door" in info(state), info(state)
    state = apply(state, "h1g1")
    text = info(state)
    assert "f4:pi_white_f5:pawn" in text, text
    assert "c4:pi_white_c4:rook:big-rook" in text, text


def test_roller_records_castling_rook_path_in_the_highway_trail():
    fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "roller")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "roller", card_id)
    assert "e1g1" in actions(state), sorted(actions(state))
    state = apply(state, "e1g1")
    text = info(state)
    assert "highway-trail" in text, text
    assert "f1" in text and "g1" in text and "h1" in text, text


def test_royal_command_activates_after_one_own_turn_then_expires_after_two():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "royal-command")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "royal-command", card_id)
    state = apply(state, "a1a2")
    state = apply(state, "h8g8")
    assert "a2b3" in actions(state), sorted(actions(state))
    state = apply(state, "a2b3")
    state = apply(state, "g8h8")
    assert "b3c4" in actions(state), sorted(actions(state))
    state = apply(state, "b3c4")
    state = apply(state, "h8g8")
    assert "task25-rule:royal-command" not in info(state), info(state)
