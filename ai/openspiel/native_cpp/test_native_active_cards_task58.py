#!/usr/bin/env python3
"""Task58 ACTIVE batch 11 runtime regressions for the pinned V19 Native game."""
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
    "suicide-bomber", "traitor", "transcendence", "trojan-horse", "trolley",
    "twins", "ultimatum", "vanish", "vortex", "winter-kingdom",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def chance_actions(state, prefix: str) -> list[str]:
    return sorted(action for action in actions(state) if action.startswith(prefix))


def test_task58_is_pinned_to_v19_and_the_exact_ten_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    native = NATIVE.read_text()
    assert "Task27ChooseTrolleyBundles" in native
    assert "Task27V19WinterTarget" in native
    assert "Task27V19UltimatumTarget" in native
    assert "Task27CollectTraitorCandidates" in native
    assert 'V19DerivedOpaqueId("pi1_", trojan_seed, ordinal++)' in native


def test_suicide_bomber_explodes_through_direct_capture_removal_pipeline():
    fen = "r6k/8/8/8/8/8/P7/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "suicide-bomber")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "suicide-bomber", card_id, "a2")
    assert "Task27ResolveExplosions" in NATIVE.read_text()
    state = apply(state, "h1g1")
    assert "a8a2" in actions(state), sorted(actions(state))
    state = apply(state, "a8a2")
    text = info(state)
    assert "a2:pi_white_a2" not in text
    assert "a2:pi_black_a8" not in text
    assert "suicide_bomber_royal_blast" not in text


def test_traitor_prefers_eligible_pawn_then_recolors_identity_and_metadata():
    fen = "7k/p7/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_black_a7"]["attributes"]["moved"] = True
    card_id = add_active(auth, "traitor")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "traitor", card_id)
    assert chance_actions(state, "chance:traitor:") == ["chance:traitor:0"]
    state = apply(state, "chance:traitor:0")
    text = info(state)
    assert "7k/P7/" in text and "a7:pi_black_a7:pawn" in text, text
    assert 'attributes.defected' in NATIVE.read_text() or '"defected"' in NATIVE.read_text()


def test_traitor_uses_royal_fallback_when_no_ordinary_enemy_is_eligible():
    fen = "7k/8/8/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "traitor")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "traitor", card_id)
    text = info(state)
    assert state.is_terminal(), text
    assert "winner=white" in text or "winner=0" in text, text
    assert "7Q/" in text and "termination=king_capture" in text, text


def test_transcendence_upgrades_the_actual_capturing_bishop_after_capture_reactions():
    fen = "7k/8/8/8/8/2p5/1B6/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "transcendence")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "transcendence", card_id)
    assert "b2c3" in actions(state)
    state = apply(state, "b2c3")
    assert chance_actions(state, "chance:transcendence:") == ["chance:transcendence:rook"]
    state = apply(state, "chance:transcendence:rook")
    text = info(state)
    assert "c3:pi_white_b2:rook" in text, text


def test_trojan_horse_respawns_a_new_pawn_identity_after_attacker_is_removed():
    fen = "1r5k/8/8/8/8/8/P7/1N5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "trojan-horse")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "trojan-horse", card_id, "b1,a2")
    assert "b8b1" in actions(state), sorted(actions(state))
    state = apply(state, "b8b1")
    text = info(state)
    assert "b1:pi1_" in text and ":pawn:" in text, text
    assert "a2:pi_white_a2" not in text, text
    assert "b1:pi_white_a2" not in text, text


def test_trolley_uses_v19_material_values_and_four_piece_bundle_limit():
    fen = "7k/2qppppp/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "trolley")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:trolley:{card_id}:" in actions(state)
    state = play_card(state, "trolley", card_id)
    # V19 consumes one random seed to choose a balanced score tuple, a
    # disjoint enemy bundle pair, a friendly bundle, and its orientation.
    # Native exposes the bounded choices as conditional chance stages.
    for phase in ("score", "left", "right", "ally", "orientation"):
        choices = chance_actions(state, f"chance:trolley:{phase}:")
        assert choices, (phase, info(state))
        if phase == "left":
            probabilities = [prob for _, prob in state.chance_outcomes()]
            assert len(probabilities) == 5, probabilities
            assert abs(sum(probabilities) - 1.0) < 1e-9 and all(p > 0 for p in probabilities)
            assert all(abs(prob - 0.2) < 1e-9 for prob in probabilities), probabilities
        state = apply(state, choices[0])
    text = info(state)
    assert '"leftIds"' in text and '"rightIds"' in text, text
    assert "trolley-response" in " ".join(actions(apply(state, "a1a2")))
    native = NATIVE.read_text()
    assert "current.size() >= 4" in native
    assert 'if (type == "missionary") return 3;' in native
    assert "Task22MaterialValue(type)" in native


def test_twins_bonded_identities_exchange_positions_after_one_partner_moves():
    fen = "7k/8/8/8/8/8/8/RN5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "twins")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "twins", card_id, "a1,b1")
    assert "a1a2" in actions(state)
    state = apply(state, "a1a2")
    text = info(state)
    assert "a2:pi_white_b1" in text and "b1:pi_white_a1" in text, text


def test_ultimatum_targets_large_identity_and_removes_it_at_due_ply():
    fen = "7k/8/1r6/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "b6", "anchor": "b6", "type": "big-rook"}])
    card_id = add_active(auth, "ultimatum")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "ultimatum", card_id)
    # Neither King moves into check; the Big Rook deliberately remains unmoved.
    moves = ["a1a2", "h8g8", "a2a1", "g8h8", "a1a2", "h8g8"]
    for move in moves:
        assert move in actions(state), (move, sorted(actions(state)))
        state = apply(state, move)
    text = info(state)
    assert "b6:pi_black_b6" not in text, text
    assert "task27-rule:ultimatum" not in text, text


def test_vanish_selects_one_identity_at_each_turn_boundary():
    fen = "7k/p7/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "vanish")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "vanish", card_id)
    state = apply(state, "a1a2")
    chance = chance_actions(state, "chance:vanish:")
    assert chance, info(state)
    state = apply(state, chance[0])
    assert "pendingChance=vanish-roll" not in info(state)


def test_vortex_uses_the_pinned_pawn_family_filter_and_resolves_identity_shuffle():
    fen = "r6k/7b/8/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "vortex")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "vortex", card_id)
    chance = chance_actions(state, "chance:vortex:")
    assert len(chance) == 2, (chance, info(state))
    # Choose the second identity first; the follow-up chance list is reindexed
    # after removal, so the remaining identity is outcome 0.
    state = apply(state, "chance:vortex:1")
    assert chance_actions(state, "chance:vortex:") == ["chance:vortex:0"]
    state = apply(state, "chance:vortex:0")
    text = info(state)
    assert "candidateIds" not in text
    assert "b6k/7r" in text, text


def test_winter_kingdom_freezes_large_identity_instead_of_skipping_footprint():
    fen = "7k/8/8/8/8/1R6/8/K7 w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "b3", "anchor": "b3", "type": "colossus"}])
    card_id = add_active(auth, "winter-kingdom")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "winter-kingdom", card_id)
    moves = ["a1a2", "h8g8", "a2a1", "g8h8", "a1a2", "h8g8"]
    for move in moves:
        assert move in actions(state), (move, sorted(actions(state)))
        state = apply(state, move)
    chance = chance_actions(state, "chance:winter-kingdom:")
    assert chance, info(state)
    # The fixture has one eligible non-royal White identity: the Colossus.
    # Resolve its actual chance outcome, then verify the 2x2 movement generator
    # honors the same freeze metadata as ordinary-piece movement.
    assert chance == ["chance:winter-kingdom:0"], (chance, info(state))
    state = apply(state, chance[0])
    text = info(state)
    assert "b3:pi_white_b3" in text, text
    assert not [action for action in actions(state) if action.startswith("b3")], actions(state)
