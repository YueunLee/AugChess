#!/usr/bin/env python3
"""Task47 native-owned PASSIVE batch regressions (v0.45)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state
from test_native_passive_acquisition_batch03 import add_passive, info, action_map, apply_named

ROOT = Path(__file__).resolve().parents[3]
ENGINE = ROOT / "src/engine-v19-source.js"
CATALOG = ROOT / "src/data/card-catalog-v19.json"


def test_task47_is_bound_to_the_immutable_v19_engine_and_catalog():
    import hashlib
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == (
        "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
    )
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == (
        "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"
    )


def test_wanderer_transforms_one_owned_rook_and_uses_one_step_movement_once_per_turn():
    fen = "7k/8/8/8/8/8/8/R1N1K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "wanderer")
    state = load_game(fen, authority_state=auth).new_initial_state()
    before = info(state)
    assert "a1:pi_white_a1:rook:wanderer:" in before, before
    actions = action_map(state)
    assert {name for name in actions if name.startswith("a1")} == {"a1a2", "a1b1"}, sorted(actions)
    apply_named(state, "a1a2")
    after = info(state)
    assert after.split("|")[1].split()[1] == "w", after
    assert "a2:pi_white_a1:rook:wanderer:" in after, after
    actions = action_map(state)
    assert not any(name.startswith("a2") for name in actions), sorted(actions)
    assert any(name.startswith("c1") for name in actions), sorted(actions)


def test_wanderer_random_candidate_support_is_uniform_for_multiple_rooks():
    fen = "7k/8/8/8/8/8/8/R2K2R1 w - - 0 1"
    auth = add_passive(authority_state(fen), "wanderer")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(prob - 0.5) < 1e-9 for _, prob in outcomes), outcomes


def test_pawn_chain_links_eligible_enemy_pawns_and_enforces_maximum_separation():
    fen = "7k/pp6/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "pawn-chain")
    state = load_game(fen, authority_state=auth).new_initial_state()
    initial = info(state)
    assert 'global=chain-bond:' in initial and '"pawnChain":true' in initial, initial
    assert '"aId":"pi_black_a7"' in initial and '"bId":"pi_black_b7"' in initial, initial
    apply_named(state, "e1d1")
    assert "b7b5" in action_map(state), sorted(action_map(state))
    apply_named(state, "b7b5")
    assert "pawnChain" in info(state), info(state)
    apply_named(state, "d1e1")
    assert "b5b4" not in action_map(state), sorted(action_map(state))


def test_penta_check_counts_a_new_royal_attacker_signature_once():
    fen = "7k/8/8/8/8/8/8/R3K2R w - - 0 1"
    auth = add_passive(authority_state(fen), "penta-check")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert 'colorEffect=white:penta-check:{"count":0,"lastPly":-1}' in info(state), info(state)
    apply_named(state, "a1a8")
    after = info(state)
    assert 'colorEffect=white:penta-check:{"count":1,"lastPly":0}' in after, after


def test_killer_transform_is_uniform_and_automatic_execution_captures_royal():
    multi_fen = "7k/8/8/8/8/2B4B/8/4K3 w - - 0 1"
    multi = load_game(multi_fen, authority_state=add_passive(
        authority_state(multi_fen), "killer")).new_initial_state()
    assert multi.is_chance_node(), info(multi)
    outcomes = multi.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(prob - 0.5) < 1e-9 for _, prob in outcomes), outcomes

    fen = "8/8/8/4k3/8/2B5/P7/7K w - - 0 1"
    state = load_game(fen, authority_state=add_passive(
        authority_state(fen), "killer")).new_initial_state()
    assert "c3e5" in action_map(state), sorted(action_map(state))
    apply_named(state, "a2a3")
    result = info(state)
    assert "terminal=1" in result and "termination=king_capture" in result, result
    assert "e5:pi_white_c3:bishop:killer:" in result, result


def test_omega_chesstron_retains_royal_identities_and_summons_after_six_owner_turns():
    fen = "7k/8/8/8/8/8/8/R3K2R w - - 0 1"
    auth = add_passive(authority_state(fen), "omega-chesstron")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2 and all(abs(p - 0.5) < 1e-9 for _, p in outcomes), outcomes
    state.apply_action(outcomes[0][0])
    result = info(state)
    assert "e1:pi_white_e1:king" in result, result
    assert "a1:pi_white_a1:rook" not in result and "h1:pi_white_h1:rook" not in result, result
    assert 'global=pending-omega-chesstron:' in result, result
    assert '"duePly":12' in result and '"remaining":6' in result, result

    for move in ["e1d1", "h8g8", "d1e1", "g8h8"] * 3:
        apply_named(state, move)
    result = info(state)
    assert "global=pending-omega-chesstron:" not in result, result
    assert "a3:" in result and ":omega-chesstron:" in result, result
    assert "terminal=0" in result, result


def test_white_box_uses_all_ninety_v19_supported_passive_candidates_uniformly():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "white-box")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 90, outcomes
    assert abs(sum(p for _, p in outcomes) - 1.0) < 1e-9
    assert all(abs(p - 1.0 / 90.0) < 1e-9 for _, p in outcomes), outcomes



def test_native_registry_covers_exactly_all_95_enabled_passive_v19_catalog_cards():
    catalog = json.loads(CATALOG.read_text())
    enabled = {
        card["id"] for card in catalog
        if card.get("enabled") is True
        and card.get("activation") == "PASSIVE"
        and card.get("draftCategory") != "RULE"
    }
    source = (ROOT / "ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc").read_text()
    registry = source.split("bool IsNativeImplementedPassive(const std::string& card_id) {", 1)[1].split(
        "bool HasAppliedPassive(", 1)[0
    ]
    implemented = set(re.findall(r'"([a-z0-9-]+)"', registry))
    assert len(enabled) == 95
    assert implemented == enabled, {
        "missing": sorted(enabled - implemented),
        "unexpected": sorted(implemented - enabled),
    }

def test_native_implementation_registry_includes_all_remaining_white_box_candidates():
    source = (ROOT / "ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc").read_text()
    for card_id in ("wanderer", "pawn-chain", "penta-check", "killer"):
        assert f'"{card_id}"' in source
    assert '"omega-chesstron"' in source
    implemented = source.split("bool IsNativeImplementedPassive(", 1)[1].split("bool HasAppliedPassive(", 1)[0]
    for card_id in ("wanderer", "pawn-chain", "penta-check", "killer"):
        assert f'"{card_id}"' in implemented
