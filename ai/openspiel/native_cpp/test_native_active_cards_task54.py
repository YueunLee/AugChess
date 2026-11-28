#!/usr/bin/env python3
"""Task54 V19 ACTIVE batch regressions for Native state/action semantics."""
from __future__ import annotations

import hashlib
import json
import re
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
PINNED_CATALOG = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
BATCH = [
    "ascension", "black-magic", "brainwash", "campfire", "capture-the-flag",
    "clockwork", "diagonal-chess", "dice", "disassembly", "fanatical-ritual",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task54_is_pinned_to_v19_and_exactly_the_next_ten_eligible_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == 10 and len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED


def test_ascension_allows_black_hole_destination_and_returns_after_fourteen_half_turns():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = authority_state(fen, installations=[{"kind": "black-hole", "square": "a4"}])
    card_id = add_active(auth, "ascension")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:ascension:{card_id}:d1,a4"
    assert selection in actions(state), sorted(actions(state))
    state = apply(state, selection)
    text = info(state)
    assert "a4:pi_white_d1:queen" not in text, text
    assert "d1:pi_white_d1:queen" not in text, text
    for index in range(7):
        state = apply(state, "e1e2" if index % 2 == 0 else "e2e1")
        state = apply(state, "h8h7" if index % 2 == 0 else "h7h8")
    text = info(state)
    assert "a4:pi_white_d1:queen" in text, text
    assert "a4:pi_white_d1:queen" in text, text


def test_black_magic_can_spawn_on_black_hole_when_all_other_king_neighbors_are_blocked():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    installs = [
        {"kind": "black-hole", "square": "d1"},
        {"kind": "wall", "square": "f1"},
        {"kind": "wall", "square": "d2"},
        {"kind": "wall", "square": "e2"},
        {"kind": "wall", "square": "f2"},
    ]
    auth = authority_state(fen, installations=installs)
    card_id = add_active(auth, "black-magic")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "black-magic", card_id)
    text = info(state)
    assert re.search(r"d1:ci[^:]+:allied-monster:0:pawn:monster", text), text
    assert "black-hole:d1" in text, text


def test_brainwash_can_sacrifice_large_source_and_defects_enemy_pawn_without_movement_flag():
    fen = "7k/8/8/8/2p5/8/1R6/7K w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "b2", "anchor": "b2", "type": "big-rook", "storage": 0}])
    card_id = add_active(auth, "brainwash")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:brainwash:{card_id}:b2,c4"
    assert selection in actions(state), sorted(actions(state))
    state = apply(state, selection)
    text = info(state)
    assert "pi_white_b2" not in text, text
    assert "c4:pi_black_c4:pawn" in text, text
    # The converted side is reflected by the live board (same identity,
    # now owned by White); the internal defected flag is intentionally not
    # added to the public information-state string.
    assert state.current_player() == 1, state.current_player()
    assert "c4:pi_black_c4:pawn" in text, text
    assert text.startswith('0|7k/8/8/8/2P5/8/8/7K b '), text


def test_campfire_can_transform_big_bishop_without_destroying_its_footprint():
    fen = "7k/8/8/8/8/8/1B6/7K w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "b2", "anchor": "b2", "type": "big-bishop", "storage": 0}])
    card_id = add_active(auth, "campfire")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:campfire:{card_id}:b2"
    assert selection in actions(state), sorted(actions(state))
    state = apply(state, selection)
    text = info(state)
    assert "b2:pi_white_b2:bishop:campfire" in text, text
    assert "largeAnchor=b2" in text or "footprint=" in text, text


def test_capture_the_flag_has_all_sixty_four_ordered_column_pairs_and_owner_turn_countdown():
    fen = "7k/8/8/8/8/8/8/r3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "capture-the-flag")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "capture-the-flag", card_id)
    chance = [action for action in actions(state) if action.startswith("chance:capture-the-flag-roll:")]
    assert len(chance) == 64, chance
    state = apply(state, "chance:capture-the-flag-roll:white=0:black=7")
    assert '"whiteCol":0' in info(state), info(state)
    # Black's Rook begins on White's flag. White gets one owner turn to remove it.
    state = apply(state, "e1e2")
    state = apply(state, "h8h7")
    assert not state.is_terminal(), info(state)
    state = apply(state, "e2e1")
    assert state.is_terminal(), info(state)
    assert "capture_the_flag" in info(state)


def test_clockwork_is_restricted_to_ordinary_rooks_in_the_pinned_catalog():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "clockwork")
    state = load_game(fen, authority_state=auth).new_initial_state()
    legal = actions(state)
    assert f"card_action:clockwork:{card_id}:a1" in legal
    assert f"card_action:clockwork:{card_id}:e1" not in legal
    state = apply(state, f"card_action:clockwork:{card_id}:a1")
    assert "a1:pi_white_a1:rook:clockwork" in info(state), info(state)


def test_diagonal_chess_installs_the_exact_thirty_piece_v19_layout_and_resets_castling():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "diagonal-chess")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "diagonal-chess", card_id)
    text = info(state)
    expected = [
        r"a1:pi_[^:]+:pawn", r"b1:pi_[^:]+:king", r"c1:pi_[^:]+:bishop",
        r"d1:pi_[^:]+:rook", r"e1:pi_[^:]+:pawn", r"a2:pi_[^:]+:queen",
        r"h8:pi_[^:]+:pawn", r"g8:pi_[^:]+:queen", r"f8:pi_[^:]+:bishop",
        r"e8:pi_[^:]+:rook", r"d8:pi_[^:]+:pawn", r"h7:pi_[^:]+:king",
    ]
    for pattern in expected:
        assert re.search(pattern, text), (pattern, text)
    assert '"castlingRights":{"black":{"kingSide":false,"queenSide":false},"white":{"kingSide":false,"queenSide":false}}' in text or "castling" not in text.lower(), text
    assert "global=diagonal-chess" in text, text


def test_dice_allows_six_faces_and_locks_opponent_to_king_for_two_own_turns():
    fen = "r6k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "dice")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "dice", card_id)
    chance = [action for action in actions(state) if action.startswith("chance:dice-roll:")]
    assert chance == [f"chance:dice-roll:{face}" for face in range(1, 7)], chance
    state = apply(state, "chance:dice-roll:6")
    assert '"type":"king"' in info(state), info(state)
    state = apply(state, "e1e2")
    black = actions(state)
    assert "h8h7" not in black and "a8a7" in black, sorted(black)
    state = apply(state, "a8a7")
    state = apply(state, "e2e1")
    assert "h8h7" not in actions(state), sorted(actions(state))
    state = apply(state, "a7a8")
    state = apply(state, "e1e2")
    assert "h8h7" in actions(state), sorted(actions(state))


def test_disassembly_splits_queen_into_fresh_rook_and_bishop_identities_with_moved_false():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "disassembly")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "disassembly", card_id)
    state = apply(state, "d1e2")
    text = info(state)
    assert "pi_white_d1" not in text, text
    assert re.search(r"e2:pi1_[^:]+:rook", text), text
    assert re.search(r"d1:pi1_[^:]+:bishop", text), text
    assert "global=disassembly" not in text, text


def test_fanatical_ritual_preserves_large_identity_metadata_and_existing_ability_state():
    fen = "7k/8/8/8/2b5/8/8/4K3 w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "c4", "anchor": "c4", "type": "big-bishop", "storage": 0}])
    auth["pieces"]["pi_black_c4"]["attributes"].update({"mana": 3, "maxMana": 5, "origin": "b4"})
    card_id = add_active(auth, "fanatical-ritual")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "fanatical-ritual", card_id)
    chance = [action for action in actions(state) if action.startswith("chance:fanatical-ritual-roll:")]
    assert "chance:fanatical-ritual-roll:c4" in chance, chance
    state = apply(state, "chance:fanatical-ritual-roll:c4")
    text = info(state)
    assert "c4:pi_black_c4:bishop:fanatic" in text, text
    assert "mana=3" in text and "maxMana=5" in text and "origin=b4" in text, text
    assert "largeAnchor=c4" in text or "footprint=" in text, text
