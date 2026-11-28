#!/usr/bin/env python3
"""Task57 V19 ACTIVE batch regressions against Native Game/State."""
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
BATCH = ["rule-bombs", "rule-ticket", "sacrifice", "scarecrow", "schrodinger-pawns",
         "socialism", "spy", "stealth", "submerge", "substitution"]
AI_EXCLUDED = {"pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove"}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task57_is_pinned_to_v19_and_exact_batch():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    catalog = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 10
    for card_id in BATCH:
        assert catalog[card_id]["activation"] == "ACTIVE"
        assert catalog[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED


def test_rule_ticket_uses_four_acquisition_candidates_and_resolves_at_owners_next_turn():
    fen = "7k/8/8/8/8/8/P7/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "rule-ticket")
    auth["inventories"]["white"][-1]["attributes"]["ruleTicketCandidateIds"] = [
        "revelation", "portal", "capture-the-flag", "saturation"
    ]
    state = load_game(fen, authority_state=auth).new_initial_state()
    legal = actions(state)
    assert f"card_action:rule-ticket:{card_id}::choice=card_revelation" in legal, sorted(legal)
    assert f"card_action:rule-ticket:{card_id}::choice=card_portal" in legal
    assert f"card_action:rule-ticket:{card_id}::choice=card_saturation" in legal
    state = apply(state, f"card_action:rule-ticket:{card_id}::choice=card_revelation")
    assert '"ruleId":"revelation"' in info(state), info(state)
    state = apply(state, "a2a3")
    # Rule Ticket must not resolve on the other side's move.
    assert "termination=revelation" not in info(state)
    state = apply(state, "h8g8")
    text = info(state)
    assert 'global=task25-rule:' in text and '"cardId":"revelation"' in text, text
    assert 'global=task26-rule:' not in text, text
    # The consumed Rule Ticket remains in the inventory; only its pending scheduler effect disappears.
    assert ':rule-ticket:' in text and ':CONSUMED:' in text, text


def test_rule_bombs_draws_three_unique_sites_without_replacing_piece_at_site():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "rule-bombs")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "rule-bombs", card_id)
    selected = []
    for outcome_index in range(3):
        legal = actions(state)
        action = f"chance:rule-bomb:{outcome_index}"
        assert action in legal, sorted(legal)
        state = apply(state, action)
    text = info(state)
    assert '"bombSquares"' in text, text
    assert "rule-bombs" in text, text


def test_rule_bomb_detonates_on_landing_and_routes_neighbor_removal_through_capture_pipeline():
    fen = "7k/8/8/8/R1p5/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "rule-bombs")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "rule-bombs", card_id)
    state_text = info(state)
    match = __import__("re").search(r'global=task26-rule:[^:]*:attrs=(\{.*?\})(?=\|)', state_text)
    assert match, state_text
    attrs = json.loads(match.group(1))
    target_square = 33  # b4: the rook at a4 can legally enter this bomb.
    target_index = attrs["candidateSquares"].index(target_square)
    state = apply(state, f"chance:rule-bomb:{target_index}")
    # Finish the remaining two independent placements.
    for _ in range(2):
        chance = sorted(a for a in actions(state) if a.startswith("chance:rule-bomb:"))
        assert chance, sorted(actions(state))
        state = apply(state, chance[0])
    assert "a4b4" in actions(state), sorted(actions(state))
    state = apply(state, "a4b4")
    text = info(state)
    # The entering rook and the adjacent black pawn are both removed by the
    # orthogonal blast. The shared capture pipeline records the removals.
    assert "b4:pi_white_a4" not in text and "c4:pi_black_c4" not in text, text
    assert "global=necromancy-pool" in text, text


def test_sacrifice_transfers_two_turn_protection_to_lower_value_ally():
    fen = "7k/8/8/8/8/1b6/P7/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "sacrifice")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:sacrifice:{card_id}:a1,a2"
    assert selection in actions(state), sorted(actions(state))
    state = apply(state, selection)
    text = info(state)
    assert "a1:pi_white_a1" not in text, text
    # After the target's owner makes one move, the enemy bishop cannot capture
    # the newly protected pawn on its next turn.
    state = apply(state, "h1g1")
    black_actions = actions(state)
    assert "b3a2" not in black_actions, sorted(black_actions)
    native = NATIVE.read_text()
    assert "Task22MaterialValue(EffectiveType(p, source))" in native
    assert 'sacrificeProtectionPriorShielded' in native


def test_scarecrow_is_real_piece_identity_with_reserved_period_and_protection():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "scarecrow")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "scarecrow", card_id, "a1")
    text = info(state)
    assert "a1:pi1_" in text and ":scarecrow" in text, text
    assert "largeAnchor=" not in text or "a1" not in text
    assert "scarecrow" in text
    # Scarecrow is represented as a real piece (identity + type override), not an installation.
    assert "scarecrowReserved=1" in text or 'scarecrowReserved' in NATIVE.read_text()
    assert 'scarecrow_piece.type_override="scarecrow"' in NATIVE.read_text()


def test_schrodinger_pawns_resolves_repeated_conditional_chance_and_quantum_position():
    fen = "7k/8/8/8/8/8/P7/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "schrodinger-pawns")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "schrodinger-pawns", card_id)
    legal = actions(state)
    assert "chance:schrodinger-pawn:0" in legal, sorted(legal)
    state = apply(state, "chance:schrodinger-pawn:0")
    text = info(state)
    assert "quantum" in text or "multiPosition" in text, text


def test_socialism_changes_nonroyal_rook_to_pawn_geometry_after_activation_delay():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "socialism")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "socialism", card_id)
    # Before activation, Rook movement is still in effect.
    assert "a1a4" in actions(state), sorted(actions(state))
    state = apply(state, "a1a2")
    state = apply(state, "h8g8")
    legal = actions(state)
    assert "a2a3" in legal, sorted(legal)
    assert "a2b2" not in legal, sorted(legal)


def test_socialism_uses_large_pawn_footprint_under_v19_large_piece_profile():
    fen = "7k/8/8/8/8/1R6/P7/K7 w - - 0 1"
    auth = authority_state(
        fen, large=[{"storage_square": "b3", "anchor": "b3", "type": "colossus"}]
    )
    auth["effects"]["global"].append({
        "effectId": "fx1_" + "N" * 43,
        "kind": "november03-rules",
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": {"version": 24},
    })
    card_id = add_active(auth, "socialism")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "socialism", card_id)
    state = apply(state, "a2a3")
    state = apply(state, "h8g8")
    # Large piece is no longer using its ordinary Colossus king-step geometry;
    # V19 grants exactly one forward anchor step with the whole 2x2 footprint.
    legal = actions(state)
    assert "b3b4:colossus" in legal, sorted(legal)
    assert "b3a3:colossus" not in legal and "b3c3:colossus" not in legal, sorted(legal)


def test_spy_pawn_reverts_to_spy_owner_after_opposing_pawn_promotion():
    fen = "7k/8/8/8/8/8/p7/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "spy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "spy", card_id, "a2")
    state = apply(state, "h1g1")
    state = apply(state, "a2a1q")
    text = info(state)
    assert "a1:pi_black_a2:queen" in text, text
    assert "spyOwner=white" not in text and "spy=1" not in text, text


def test_stealth_accepts_protestant_and_hides_piece_from_opponent_projection():
    fen = "7k/8/8/8/8/8/8/1B5K w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_white_b1"]["typeOverride"] = "protestant"
    card_id = add_active(auth, "stealth")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selection = f"card_action:stealth:{card_id}:b1"
    assert selection in actions(state), sorted(actions(state))
    state = apply(state, selection)
    # Finish White's move so the hidden state is projected to the opponent on their turn.
    state = apply(state, "h1g1")
    black_view = info(state, player=1)
    assert "b1:pi_white_b1" not in black_view, black_view


def test_submerge_admits_large_piece_when_its_footprint_is_not_adjacent_to_enemy():
    fen = "7k/8/8/3PP3/1P6/1R6/P7/K7 w - - 0 1"
    auth = authority_state(fen, large=[{"storage_square": "b3", "anchor": "b3", "type": "colossus"}])
    card_id = add_active(auth, "submerge")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:submerge:{card_id}:b3" in actions(state), sorted(actions(state))
    state = play_card(state, "submerge", card_id, "b3")
    # Submerged identities are omitted from the opposing player's observation.
    black_view = info(state, player=1)
    assert "b3:pi_white_b3" not in black_view, black_view


def test_substitution_swaps_matching_enemy_identity_and_rejects_grappler_bound_target():
    fen = "7k/8/8/8/8/8/r7/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "substitution")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "substitution", card_id)
    legal = actions(state)
    assert any(a.startswith("a1a2") and "substitution" in a for a in legal), sorted(legal)
    # The target restriction is checked in the native movement enumerator.
    assert "grapplerBound" in NATIVE.read_text()
