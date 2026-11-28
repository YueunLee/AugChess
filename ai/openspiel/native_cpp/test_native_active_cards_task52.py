#!/usr/bin/env python3
"""Task52 V19 ACTIVE batch 05 regressions for Native state/action semantics."""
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
PINNED_CATALOG = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
BATCH = [
    "jester", "judgment", "lobster", "log", "ordination",
    "pegasus", "standard-bearer", "taunt", "ice-sheet", "reverse-pawns",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup",
    "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task52_is_pinned_to_v19_and_exactly_the_next_ten_eligible_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == 10 and len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED


def test_jester_transforms_only_the_selected_friendly_queen_identity():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "jester")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "jester", card_id, "d1")
    text = info(state)
    assert "d1:pi_white_d1:queen:jester" in text, text


def test_judgment_requires_captures_made_and_returns_after_ninth_opponent_turn_start():
    fen = "7k/8/8/rr6/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    # b5 has only the historical totalCaptures field; pinned V19 uses
    # capturesMade, so it must not become a legal Judgment target.
    auth["pieces"]["pi_black_b5"]["attributes"]["totalCaptures"] = 9
    auth["pieces"]["pi_black_a5"]["attributes"]["capturesMade"] = 3
    auth["pieces"]["pi_black_b5"]["attributes"]["capturesMade"] = 2
    card_id = add_active(auth, "judgment")
    state = load_game(fen, authority_state=auth).new_initial_state()
    legal = actions(state)
    assert f"card_action:judgment:{card_id}:a5" in legal
    assert f"card_action:judgment:{card_id}:b5" not in legal
    state = play_card(state, "judgment", card_id, "a5")
    text = info(state)
    assert "a5:pi_black_a5" not in text, text
    assert "global=judgment-exile" in text, text
    # Eight complete white/black pairs and one further White move bring the
    # ninth Black turn to its start (17 half-turns after the card action).
    white_moves = ("e1e2", "e2e1")
    black_moves = ("h8h7", "h7h8")
    # Occupy the exiled piece's original square before the scheduled return.
    state = apply(state, white_moves[0])
    state = apply(state, "b5a5")
    assert "a5:pi_black_b5:rook" in info(state), info(state)
    for index in range(7):
        state = apply(state, white_moves[(index + 1) % 2])
        state = apply(state, black_moves[index % 2])
    state = apply(state, white_moves[0])
    text = info(state)
    assert "a5:pi_black_a5:rook" in text, text
    assert "pi_black_b5" not in text, text
    assert "global=judgment-exile" not in text, text


def test_lobster_is_summoned_after_two_half_turns_with_pawn_based_identity():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "lobster")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:lobster:{card_id}:c4" in actions(state)
    state = play_card(state, "lobster", card_id, "c4")
    text = info(state)
    assert "global=pending-lobster" in text, text
    assert "c4:" not in text, text
    state = apply(state, "e1e2")
    assert "c4:" not in info(state)
    state = apply(state, "h8h7")
    text = info(state)
    assert "c4:" in text and ":lobster" in text, text
    assert "global=pending-lobster" not in text, text


def test_lobster_pending_square_is_reserved_and_occupied_due_square_cancels_spawn():
    fen = "7k/8/8/8/8/8/2P5/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "lobster")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "lobster", card_id, "c3")
    assert "card_action:lobster:" not in "\n".join(actions(state))
    state = apply(state, "c2c3")
    state = apply(state, "h8h7")
    text = info(state)
    assert "c3:pi_white_c2:pawn" in text, text
    assert "global=pending-lobster" not in text, text
    assert ":pawn:lobster:" not in text, text


def test_log_becomes_a_log_and_first_adjacent_move_records_its_roll_direction():
    fen = "7k/8/8/8/8/8/2P5/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "log")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "log", card_id, "c2")
    assert "c2:pi_white_c2:pawn:log" in info(state)
    log_move = next(action for action in actions(state) if action.startswith("c2c3:log-direction"))
    state = apply(state, log_move)
    text = info(state)
    # Selecting an adjacent square only records direction; the Log stays put.
    assert "c2:pi_white_c2:pawn:log" in text, text
    assert "c3:pi_white_c2:pawn:log" not in text, text
    # It rolls into the recorded direction at its owner's next turn start.
    state = apply(state, "h8h7")
    state = apply(state, "e1e2")
    state = apply(state, "h7h8")
    text = info(state)
    assert "c3:pi_white_c2:pawn:log" in text, text


def test_ordination_sacrifices_the_first_other_bishop_and_promotes_the_selected_one():
    fen = "7k/8/8/8/8/8/8/2B1KB1B w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "ordination")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "ordination", card_id, "h1")
    text = info(state)
    assert "h1:pi_white_h1:bishop:cardinal" in text, text
    # The first other Bishop in V19's row-major v8Pieces iteration is c1.
    assert "c1:pi_white_c1" not in text, text
    assert "f1:pi_white_f1:bishop" in text, text


def test_pegasus_card_uses_pinned_pegasus_identity_for_a_friendly_rook():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "pegasus")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "pegasus", card_id, "a1")
    text = info(state)
    assert "a1:pi_white_a1:rook:pegasus" in text, text
    assert "a1:pi_white_a1:rook:unicorn" not in text, text


def test_standard_bearer_transforms_selected_pawn_identity():
    fen = "7k/8/8/8/8/8/3P4/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "standard-bearer")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "standard-bearer", card_id, "d2")
    assert "d2:pi_white_d2:pawn:standardBearer" in info(state)


def test_taunt_blocks_backward_moves_for_the_opponent_only_until_its_next_turn_ends():
    fen = "7k/r7/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "taunt")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "taunt", card_id)
    state = apply(state, "e1e2")
    black_actions = actions(state)
    assert "a7a8" not in black_actions, sorted(black_actions)
    assert "a7a6" in black_actions, sorted(black_actions)
    state = apply(state, "a7a6")
    state = apply(state, "e2e1")
    # The taunt is gone after Black completes that one affected turn.
    assert "global=taunt" not in info(state)


def test_ice_sheet_targets_magic_girl_even_when_its_current_move_profile_is_not_ranged():
    fen = "7k/8/8/2b5/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_black_c5"]["typeOverride"] = "magic-girl"
    card_id = add_active(auth, "ice-sheet")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "ice-sheet", card_id)
    text = info(state)
    assert "c5:pi_black_c5:bishop:magic-girl" in text, text
    assert f"card=white:ice-sheet:{card_id}:CONSUMED" in text, text


def test_ice_sheet_restricts_enemy_ranged_piece_to_one_square_for_three_turns():
    fen = "r6k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "ice-sheet")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "ice-sheet", card_id)
    state = apply(state, "e1e2")
    black_actions = actions(state)
    assert "a8a7" in black_actions, sorted(black_actions)
    assert "a8a6" not in black_actions, sorted(black_actions)


def test_reverse_pawns_reverses_enemy_pawn_direction_for_three_turns():
    fen = "7k/p7/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "reverse-pawns")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "reverse-pawns", card_id)
    state = apply(state, "e1e2")
    black_actions = actions(state)
    assert "a7a8" in black_actions, sorted(black_actions)
    assert "a7a6" not in black_actions, sorted(black_actions)


def test_reverse_pawns_conflict_checks_both_players_inventories():
    fen = "7k/p7/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "reverse-pawns")
    auth["inventories"]["black"].append({
        "cardId": "macho-chess",
        "cardInstanceId": "ci1_task52_opponent_macho",
        "status": "AVAILABLE",
        "usesRemaining": 1,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:reverse-pawns:{card_id}:" not in actions(state)
