#!/usr/bin/env python3
"""Task55 V19 ACTIVE batch 08 runtime regressions for Native Game/State."""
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
PINNED_CATALOG = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
BATCH = [
    "football", "freeze", "hallucination", "horse-riding", "icbm",
    "idol", "insight", "joker", "macho-chess", "missionary",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}
RULE_CATEGORY_ACTIVE_IDS = {
    "acceleration", "black-hole", "camouflage-color", "chess-344200", "chess-960",
    "conveyor", "cool-guy", "crown", "diagonal-chess", "football", "high-ground",
    "highway", "macho-chess", "mistake", "monochrome-chess", "monster",
    "periodic-collapse", "portal", "recycling", "revelation", "rule-bombs",
    "saturation", "transcendence", "winter-kingdom", "platform", "capture-the-flag",
    "chess-n-pow-30",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def has(text: str, key: str) -> bool:
    return key in text


def test_task55_is_pinned_to_v19_and_exactly_the_next_ten_eligible_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == 10 and len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    catalog_rule_active = {
        row["id"] for row in by_id.values()
        if row["draftCategory"] == "RULE" and row["activation"] == "ACTIVE"
    }
    native_source = NATIVE.read_text()
    assert catalog_rule_active == RULE_CATEGORY_ACTIVE_IDS
    assert "bool IsV19RuleCatalogCard(const std::string& card_id)" in native_source
    for card_id in sorted(RULE_CATEGORY_ACTIVE_IDS):
        assert f'"{card_id}"' in native_source


def test_football_uses_only_open_center_cells_and_places_at_resolved_chance_square():
    # V19's central 2x2 set is d4/d5/e4/e5. Ordinary occupants block d4/d5,
    # leaving exactly e4/e5. (Black-hole is deliberately not a blocking
    # installation for this neutral installation path.)
    fen = "7k/8/8/3p4/3R4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "football")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "football", card_id)
    chance = [a for a in actions(state) if a.startswith("chance:football-roll:")]
    assert chance == ["chance:football-roll:e4", "chance:football-roll:e5"], chance
    state = apply(state, "chance:football-roll:e5")
    text = info(state)
    assert "installation=" in text and ":football:e5:" in text, text
    assert not state.is_terminal(), text


def test_freeze_selects_three_distinct_nonroyal_enemy_anchors_and_counts_enemy_turns():
    fen = "7k/pppp4/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "freeze")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "freeze", card_id)
    chance = [a for a in actions(state) if a.startswith("chance:freeze-roll:")]
    assert chance == ["chance:freeze-roll:a7", "chance:freeze-roll:b7",
                      "chance:freeze-roll:c7", "chance:freeze-roll:d7"], chance
    for square in ("b7", "c7", "d7"):
        state = apply(state, f"chance:freeze-roll:{square}")
    text = info(state)
    for square in ("b7", "c7", "d7"):
        assert f"{square}:pi_black_{square}:pawn" in text, text
    assert "b7b6" not in actions(state), sorted(actions(state))
    # The selected side's completed turns tick the freeze, not White's turns.
    state = apply(state, "e1e2")
    state = apply(state, "a7a6")
    state = apply(state, "e2e1")
    state = apply(state, "a6a5")
    state = apply(state, "e1e2")
    state = apply(state, "a5a4")
    state = apply(state, "e2e1")
    assert "b7b6" in actions(state), sorted(actions(state))


def test_hallucination_is_private_to_the_affected_viewer_and_expires_after_five_owner_turns():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "hallucination")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "hallucination", card_id)
    black_view = info(state, 1)
    white_view = info(state, 0)
    assert "hallucination" in black_view, black_view
    # The affected viewer sees the source player's pieces as Queens, while
    # the source player sees their real type and the enemy's real type.
    assert black_view.split("|")[1].split("/")[0] == "7k", black_view
    assert white_view.split("|")[1].split("/")[0] == "7k", white_view
    assert black_view.split("|")[1].split(" ")[0].split("/")[-1] == "4Q3", black_view
    # Five completed Black turns consume the five-turn presentation effect.
    pairs = [("e1e2", "h8g8"), ("e2e1", "g8h8"),
             ("e1e2", "h8g8"), ("e2e1", "g8h8"), ("e1e2", "h8g8")]
    for white_move, black_move in pairs:
        state = apply(state, white_move)
        state = apply(state, black_move)
    assert "|colorEffect=black:hallucination:" not in info(state, 1), info(state, 1)


def test_horse_riding_grants_king_knight_moves_for_the_current_turn_only():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "horse-riding")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "horse-riding", card_id)
    legal = actions(state)
    assert "e1f3" in legal and "e1d3" in legal, sorted(legal)
    assert "king-knight" in info(state), info(state)
    state = apply(state, "e1f3")
    state = apply(state, "h8g8")
    text = info(state)
    assert "king-knight" not in text, text
    assert "f3h4" not in actions(state), sorted(actions(state))


def test_icbm_resolves_on_owners_next_turn_and_dispatches_explosion_removal_events():
    # The target Queen's 3x3 footprint contains two additional enemy Rooks and
    # an allied Bishop. All blast identities are removed through Task31 events.
    fen = "7k/8/8/2rqr3/3B4/8/8/Q6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "icbm")
    state = load_game(fen, authority_state=auth).new_initial_state()
    legal = actions(state)
    assert f"card_action:icbm:{card_id}:a1" in legal, sorted(legal)
    state = play_card(state, "icbm", card_id, "a1")
    text = info(state)
    assert "icbm-pending" in text, text
    # Advance a complete white/black move pair. This used to invalidate the
    # global_effects iterator while removal hooks appended/removed effects.
    state = apply(state, "h1g1")
    state = apply(state, "h8g8")
    text = info(state)
    assert "icbm-pending" not in text, text
    for old_id in ("pi_white_a1", "pi_black_d5", "pi_black_c5", "pi_black_e5", "pi_white_d4"):
        assert old_id not in text, (old_id, text)
    assert not state.is_terminal(), text


def test_idol_transforms_queen_forbids_capture_and_grants_only_one_adjacent_ally_encore():
    fen = "7k/8/8/8/3p4/8/1Q6/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "idol")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:idol:{card_id}:b2" in actions(state)
    state = play_card(state, "idol", card_id, "b2")
    text = info(state)
    assert "b2:pi_white_b2:queen:idol" in text, text
    assert "b2d4" not in actions(state), sorted(actions(state))
    state = apply(state, "a1a2")
    assert state.current_player() == 0, info(state)
    assert "idol-encore-used" in info(state), info(state)
    # A second move by the same player is legal, but no further Idol encore is granted.
    state = apply(state, "a2a3")
    assert state.current_player() == 1, info(state)


def test_insight_clears_beneficial_enemy_and_harmful_ally_piece_and_color_effects():
    fen = "7k/p7/8/8/8/8/P7/4K3 w - - 0 1"
    auth = authority_state(fen)
    enemy = auth["pieces"]["pi_black_a7"]
    enemy["statuses"] = ["shielded"]
    enemy["attributes"].update({"evasion": True})
    ally = auth["pieces"]["pi_white_a2"]
    ally["statuses"] = ["disarmed"]
    ally["attributes"].update({"disarmed": True, "grudgeLoss": 2})
    auth["effects"]["colors"]["white"].append({
        "effectId": "fx1_" + "A" * 43, "kind": "hallucination", "sourceCardInstanceId": None,
        "stacks": 1, "attributes": {"by": "black", "remaining": 3},
    })
    card_id = add_active(auth, "insight")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:insight:{card_id}:" in actions(state)
    state = play_card(state, "insight", card_id)
    text = info(state)
    for removed in ("evasion=1", "shielded", "disarmed=1", "grudgeLoss=2", "hallucination"):
        assert removed not in text, (removed, text)
    assert "a7:pi_black_a7:pawn" in text and "a2:pi_white_a2:pawn" in text, text


def test_joker_recovers_spent_nonrule_active_card_but_never_rule_category_card():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    valid_id = add_active(auth, "disarm")
    auth["inventories"]["white"][-1]["status"] = "CONSUMED"
    auth["inventories"]["white"][-1]["usesRemaining"] = 0
    rule_id = add_active(auth, "macho-chess")
    auth["inventories"]["white"][-1]["status"] = "CONSUMED"
    auth["inventories"]["white"][-1]["usesRemaining"] = 0
    # Deliberately corrupt the acquisition phase: RULE category remains authoritative.
    auth["inventories"]["white"][-1]["acquiredPhase"] = "MIDDLE"
    joker_id = add_active(auth, "joker")
    state = load_game(fen, authority_state=auth).new_initial_state()
    legal = actions(state)
    valid = f"card_action:joker:{joker_id}::choice=card_disarm"
    invalid = f"card_action:joker:{joker_id}::choice=card_macho_chess"
    assert valid in legal, sorted(legal)
    assert invalid not in legal, sorted(legal)
    state = apply(state, valid)
    text = info(state)
    assert "card=white:disarm:" in text and ":AVAILABLE:uses=1" in text, text
    # The target returns to AVAILABLE; the RULE card remains spent.
    assert valid_id in text and rule_id in text, text


def test_macho_chess_forbids_backward_and_noncapturing_sideways_moves_but_allows_side_capture():
    fen = "7k/8/8/8/3Rp3/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "macho-chess")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "macho-chess", card_id)
    legal = actions(state)
    assert "d4d5" in legal, sorted(legal)
    assert "d4d3" not in legal, sorted(legal)
    assert "d4c4" not in legal, sorted(legal)
    assert "d4e4" in legal, sorted(legal)
    assert "macho-chess" in info(state), info(state)


def test_macho_chess_king_crossing_the_opposite_rank_wins_immediately():
    fen = "7k/4K3/8/8/8/8/8/8 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "macho-chess")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "macho-chess", card_id)
    state = apply(state, "e7e8")
    assert state.is_terminal(), info(state)
    assert state.returns() == [1.0, -1.0], state.returns()
    assert "macho_chess_king_crossing" in info(state), info(state)


def test_missionary_chance_support_excludes_black_holes_and_spawned_identity_starts_moved():
    fen = "7k/8/8/8/8/8/1B6/7K w - - 0 1"
    auth = authority_state(fen, installations=[{"kind": "black-hole", "square": "a1"}])
    card_id = add_active(auth, "missionary")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:missionary:{card_id}:b2" in actions(state)
    state = play_card(state, "missionary", card_id, "b2")
    chance = [a for a in actions(state) if a.startswith("chance:missionary-spawn:")]
    assert chance and all(not a.endswith(":a1") for a in chance), chance
    assert "chance:missionary-spawn:c1" in chance, chance
    state = apply(state, "chance:missionary-spawn:c1")
    text = info(state)
    assert "b2:pi_white_b2:bishop:missionary" in text, text
    assert "c1:ci1_" in text and ":missionary:c1:bishop:missionary:moved=1" in text, text
    assert "transformationSourceType=missionary" in text, text
