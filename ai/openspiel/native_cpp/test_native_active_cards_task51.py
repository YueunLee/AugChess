#!/usr/bin/env python3
"""Task51 V19 ACTIVE batch 04 regressions (native state/action semantics)."""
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
    "alekhine-machine-gun", "baby-bear", "black-hole", "cool-guy",
    "prophecy", "exile", "feudal-contract", "frenzy", "grasshopper", "highway",
]


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task51_is_pinned_to_v19_and_the_ten_selected_enabled_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True


def test_alekhine_machine_gun_uses_one_hit_shields_in_the_pinned_catalog():
    fen = "r6k/8/8/8/R7/8/R7/Q6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "alekhine-machine-gun")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "alekhine-machine-gun", card_id)
    assert "h1h2" in actions(state)
    state = apply(state, "h1h2")
    assert "a8a5" in actions(state), sorted(actions(state))
    state = apply(state, "a8a4")
    text = info(state)
    # First attack consumes the shield but leaves both pieces on their squares.
    assert "a8:pi_black_a8:rook" in text, text
    assert "a4:pi_white_a4:rook" in text, text
    state = apply(state, "h2h1")
    assert "a8a4" in actions(state)
    state = apply(state, "a8a4")
    text = info(state)
    assert "a4:pi_black_a8:rook" in text, text
    assert "a8:pi_black_a8" not in text, text


def test_baby_bear_replaces_queen_identity_without_capture_and_grants_vigilance():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "baby-bear")
    # A Queen with a Recurrence marker is still voluntarily replaced, not
    # captured; Baby Bear must not invoke capture/removal observers.
    auth["pieces"]["pi_white_d1"]["attributes"]["recurrence"] = True
    auth["inventories"]["white"].append({
        "cardId": "vigilance",
        "cardInstanceId": "ci1_task51_vigilance",
        "status": "APPLIED",
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "baby-bear", card_id, "d1")
    text = info(state)
    assert "d1:" in text and ":baby-bear" in text, text
    # The info projection intentionally omits the internal countdown; the
    # later growth boundary is checked by playing seven owner turns below.
    assert "vigilanceProtectionRemaining=1" in text, text
    assert "pi_white_d1:queen" not in text, text
    assert "global=pending-recurrence:" not in text, text
    white_moves = ("e1e2", "e2e1")
    black_moves = ("h8h7", "h7h8")
    for index in range(7):
        state = apply(state, white_moves[index % 2])
        state = apply(state, black_moves[index % 2])
    grown = info(state)
    assert ":bear:" in grown and "bearRetaliationsRemaining=2" in grown, grown


def test_black_hole_uses_shared_removal_events_and_cancels_prophecy():
    fen = "7k/8/8/3p4/3R4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_d4"]["attributes"]["recurrence"] = True
    prophecy_id = add_active(auth, "prophecy")
    black_hole_id = add_active(auth, "black-hole")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "prophecy", prophecy_id)
    assert "prophecy" in info(state)
    state = play_card(state, "black-hole", black_hole_id)
    text = info(state)
    assert "d4:pi_white_d4" not in text and "d5:pi_black_d5" not in text, text
    assert "black-hole" in text, text
    assert "global=prophecy:" not in text, text
    # Recurrence is queued through the shared automatic-removal dispatcher;
    # its explicit chance action is prepared at the source-defined boundary.
    assert "global=pending-recurrence:" in text, text


def test_cool_guy_blocks_consecutive_capture_until_a_quiet_move():
    fen = "7k/8/8/pp6/1p6/8/1R6/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "cool-guy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "cool-guy", card_id)
    state = apply(state, "b2b4")
    state = apply(state, "h8h7")
    assert "b4b5" not in actions(state), sorted(actions(state))
    assert "b4a4" in actions(state)
    state = apply(state, "b4a4")
    state = apply(state, "h7h8")
    assert "a4a5" in actions(state), sorted(actions(state))
    state = apply(state, "a4a5")
    assert "a5:pi_white_b2:rook" in info(state)


def test_prophecy_is_cancelled_by_a_direct_capture():
    fen = "7k/8/8/8/3p4/2R5/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "prophecy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "prophecy", card_id)
    state = apply(state, "a1a2")
    assert "d4c3" in actions(state)
    state = apply(state, "d4c3")
    assert "global=prophecy:" not in info(state)


def test_exile_returns_target_to_its_original_square_at_caster_turn_end():
    fen = "7k/8/8/p7/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_black_a5"]["attributes"]["origin"] = "a7"
    card_id = add_active(auth, "exile")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "exile", card_id, "a5")
    assert "pending-exile" in info(state)
    state = apply(state, "e1d1")
    text = info(state)
    assert "a7:pi_black_a5:pawn" in text, text
    assert "a5:pi_black_a5" not in text, text
    assert "pending-exile" not in text, text


def test_feudal_contract_reassignment_replaces_existing_contract_sharing_pawn():
    fen = "7k/8/8/8/8/8/PP6/RN2K3 w - - 0 1"
    auth = authority_state(fen)
    first_id = add_active(auth, "feudal-contract")
    second = dict(auth["inventories"]["white"][-1])
    second_id = "ci1_" + hashlib.sha256(b"task51:second-feudal-instance").hexdigest()[:43]
    second["cardInstanceId"] = second_id
    auth["inventories"]["white"].append(second)
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "feudal-contract", first_id, "a2,a1")
    assert "b1" in info(state)
    state = play_card(state, "feudal-contract", second_id, "a2,b1")
    text = info(state)
    assert text.count("global=feudal-contract") == 1, text
    assert "a2:pi_white_a2:pawn" in text, text
    assert second_id in text, text


def test_frenzy_continues_after_capture_and_renews_on_a_second_capture():
    fen = "7k/8/8/8/5p2/4p3/3P4/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "frenzy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "frenzy", card_id, "d2")
    state = apply(state, "d2e3")
    assert state.current_player() == 0
    assert "e3f4" in actions(state), sorted(actions(state))
    state = apply(state, "e3f4")
    assert state.current_player() == 0
    assert "f4f5" in actions(state), sorted(actions(state))
    state = apply(state, "f4f5")
    assert state.current_player() == 1


def test_grasshopper_selector_accepts_nullification_attribute_when_type_is_minor():
    fen = "7k/8/8/8/8/8/8/1B2K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_b1"]["attributes"]["nullification"] = True
    card_id = add_active(auth, "grasshopper")
    state = load_game(fen, authority_state=auth).new_initial_state()
    action = f"card_action:grasshopper:{card_id}:b1"
    assert action in actions(state), sorted(actions(state))
    state = apply(state, action)
    assert ":grasshopper:" in info(state), info(state)


def test_highway_grants_longitudinal_rook_rays_on_files_b_and_g():
    fen = "7k/8/8/8/8/8/1N4N1/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "highway")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "highway", card_id)
    assert "b2b6" in actions(state), sorted(actions(state))
    assert "g2g6" in actions(state), sorted(actions(state))
    state = apply(state, "b2b6")
    assert "b6:pi_white_b2:knight" in info(state), info(state)
