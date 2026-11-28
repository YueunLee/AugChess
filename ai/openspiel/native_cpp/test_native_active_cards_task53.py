#!/usr/bin/env python3
"""Task53 V19 ACTIVE batch 06 regressions for Native state/action semantics."""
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
    "acceleration", "barricade", "black-box", "camouflage-color", "chess-344200",
    "chess-960", "chimera", "cleanup-sacrifice", "conveyor", "crown",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task53_is_pinned_to_v19_and_exactly_the_next_ten_eligible_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == 10 and len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED


def test_acceleration_gives_exactly_two_moves_to_each_side_after_two_black_turns():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "acceleration")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "acceleration", card_id)
    assert "global=acceleration" in info(state)
    # The pinned V19 profile stores the activation threshold at half-ply 5.
    assert '"activeAfterPly":5' in info(state), info(state)
    for move in ("e1e2", "h8h7", "e2e1", "h7h8", "e1e2"):
        state = apply(state, move)
    state = apply(state, "h8h7")
    # Black receives the second consecutive move; it does not pass to White.
    black = actions(state)
    assert "h7h6" in black, sorted(black)
    assert "e2e3" not in black, sorted(black)
    state = apply(state, "h7h6")
    assert "e2e3" in actions(state), sorted(actions(state))


def test_camouflage_color_is_viewer_dependent_and_barricade_crushes_hidden_enemy():
    fen = "7k/8/8/3R4/3r4/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    camouflage_id = add_active(auth, "camouflage-color")
    barricade_id = add_active(auth, "barricade")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "camouflage-color", camouflage_id)
    white_view = info(state, 0).split("|")[1]
    black_view = info(state, 1).split("|")[1]
    assert "3R4" in white_view and "3r4" not in white_view, white_view
    assert "3r4" in black_view and "3R4" not in black_view, black_view
    barricade_action = f"card_action:barricade:{barricade_id}:c4:choice=horizontal"
    assert barricade_action in actions(state), sorted(actions(state))
    state = apply(state, barricade_action)
    text = info(state)
    assert "pi_black_d4" not in text, text
    assert "b4" in text and "c4" in text and "d4" in text, text


def test_barricade_v19_blocking_rules_do_not_treat_black_hole_or_collapse_as_blocking_installations():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen, installations=[{"kind": "black-hole", "square": "c4"}])
    card_id = add_active(auth, "barricade")
    state = load_game(fen, authority_state=auth).new_initial_state()
    action = f"card_action:barricade:{card_id}:c4:choice=horizontal"
    assert action in actions(state), sorted(actions(state))
    state = apply(state, action)
    text = info(state)
    assert "c4" in text and "b4" in text and "d4" in text, text


def test_black_box_uses_two_ordered_chance_stages_and_applies_the_chosen_card_action():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "black-box")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "black-box", card_id)
    first_stage = actions(state)
    assert "chance:black-box-card:barricade" in first_stage
    assert len([x for x in first_stage if x.startswith("chance:black-box-card:")]) > 1
    state = apply(state, "chance:black-box-card:barricade")
    second_stage = sorted(x for x in actions(state) if x.startswith("chance:black-box-action:"))
    assert len(second_stage) > 1, second_stage
    state = apply(state, second_stage[0])
    text = info(state)
    assert '"revealedCardId":"barricade"' in text, text
    assert "black-box-action" not in text, text


def test_black_box_static_pool_matches_v19_catalog_exclusions_and_ai_exclusions():
    catalog = json.loads(CATALOG.read_text())
    v12_excluded = {
        "big-bishop", "black-box", "white-box", "shotgun-king", "horde",
        "london-system", "big-rook", "initiative", "joker", "rule-ticket", "premove", "sacrifice",
    }
    expected = {
        row["id"] for row in catalog
        if row.get("enabled") is True and row.get("activation") == "ACTIVE"
        and row.get("draftCategory") != "RULE"
        and row["id"] not in v12_excluded and row["id"] not in AI_EXCLUDED
    }
    source = NATIVE.read_text()
    block = source.split("const std::vector<std::string>& Task21BlackBoxCatalogCandidates()", 1)[1].split(
        "bool Task21BlackBoxCardsConflict", 1
    )[0]
    actual = set(re.findall(r'"([a-z0-9-]+)"', block))
    assert actual == expected, {"missing": sorted(expected - actual), "extra": sorted(actual - expected)}


def test_chess960_exposes_all_960_chance_outcomes_and_v19_index_518_layout():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "chess-960")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "chess-960", card_id)
    chance_actions = [x for x in actions(state) if x.startswith("chance:chess960:")]
    assert len(chance_actions) == 960
    state = apply(state, "chance:chess960:518")
    assert "pendingChance=" not in info(state)
    assert info(state).split("|")[1].startswith("rnqbbknr/pppppppp/8/8/8/8/PPPPPPPP/RNQBBKNR"), info(state)


def test_chess344200_preserves_large_piece_footprints_through_both_sides_shuffle():
    fen = "r3k3/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen, large=[
        {"storage_square": "a2", "anchor": "a2", "type": "big-rook", "storage": 0},
        {"storage_square": "a8", "anchor": "a8", "type": "big-rook", "storage": 0},
    ])
    card_id = add_active(auth, "chess-344200")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "chess-344200", card_id)
    transitions = 0
    while True:
        chance = [x for x in actions(state) if x.startswith("chance:chess344200-shuffle:")]
        if not chance:
            break
        state = apply(state, "chance:chess344200-shuffle:0")
        transitions += 1
        assert transitions < 64
    text = info(state)
    assert "pendingShuffle=" not in text, text
    assert text.count("big-rook") >= 2, text
    assert "largeAnchor=" in text and "footprint=" in text, text
    assert text.count("pi_white_a2") == 1 and text.count("pi_black_a8") == 1, text


def test_chimera_uses_v19_major_target_types_and_excludes_colossus():
    fen = "7k/8/8/8/8/8/8/B3K3 w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_a1"]["typeOverride"] = "killer"
    card_id = add_active(auth, "chimera")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:chimera:{card_id}:a1" in actions(state), sorted(actions(state))
    state = play_card(state, "chimera", card_id, "a1")
    assert "chimera=1" in info(state), info(state)
    state = apply(state, "a1b2")
    text = info(state)
    assert "pendingChance=chimera-transform" in text, text
    assert "colossus" not in text, text
    assert "killer" in text, text
    chance_actions = actions(state)
    assert any(x == "chance:chimera-transform:queen" for x in chance_actions)
    state = apply(state, "chance:chimera-transform:queen")
    assert "b2:pi_white_a1:bishop:queen" in info(state), info(state)


def test_cleanup_sacrifice_uses_exact_v8_royal_filter_and_keeps_ordinary_rooks_eligible():
    fen = "7k/r7/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "cleanup-sacrifice")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:cleanup-sacrifice:{card_id}:a2"
    assert selection in actions(state), sorted(actions(state))
    assert f"card_action:cleanup-sacrifice:{card_id}:e1" not in actions(state)
    state = apply(state, selection)
    assert "global=cleanup-sacrifice-pending" in info(state)
    state = apply(state, "e1e2")
    assert "chance:cleanup-sacrifice:a7" in actions(state), sorted(actions(state))
    state = apply(state, "chance:cleanup-sacrifice:a7")
    text = info(state)
    assert "pi_white_a2" not in text and "pi_black_a7" not in text, text


def test_conveyor_arrival_at_black_hole_uses_common_piece_removal_path():
    fen = "7k/8/8/8/8/8/2R5/4K3 w - - 0 1"
    auth = authority_state(fen, installations=[{"kind": "black-hole", "square": "b1"}])
    card_id = add_active(auth, "conveyor")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "conveyor", card_id)
    assert "global=conveyor-rule" in info(state)
    state = apply(state, "c2c1")
    text = info(state)
    assert "pi_white_c2" not in text, text
    assert "global=conveyor-rule" in text, text


def test_crown_uses_four_center_fallback_when_every_center_square_is_occupied():
    fen = "7k/8/8/3bB3/3rR3/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "crown")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "crown", card_id)
    chance_actions = {x for x in actions(state) if x.startswith("chance:crown:")}
    assert chance_actions == {
        "chance:crown:d4", "chance:crown:e4", "chance:crown:d5", "chance:crown:e5",
    }, sorted(chance_actions)
    state = apply(state, "chance:crown:e4")
    text = info(state)
    assert "e4:pi_white_e4:rook:crown" in text, text
    assert "global=crown-rule" in text, text
