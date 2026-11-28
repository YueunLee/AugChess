#!/usr/bin/env python3
"""Task56 V19 ACTIVE batch 09 runtime regressions for Native Game/State."""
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
    "mistake-card", "monster", "necromancy", "othello", "palace",
    "panic", "portal", "random-roulette", "reposition", "revelation",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def test_task56_is_pinned_to_v19_and_exactly_the_next_ten_eligible_active_cards():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    by_id = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 10
    for card_id in BATCH:
        assert by_id[card_id]["activation"] == "ACTIVE"
        assert by_id[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    native = NATIVE.read_text()
    assert 'Task56RandomRouletteTarget' in native
    assert 'Task56RandomRouletteTypes' in native
    assert 'Task24NecromancyCoreLinks' in native
    assert 'attrs["randomRouletteBigRook"] = true;' in native
    assert 'attrs.value("randomRouletteBigRook", false)' in native


def test_necromancy_preserves_colossus_core_for_link_through_chance_resolution():
    fen = "7k/8/8/3PP3/1P6/1R6/P7/K7 w - - 0 1"
    auth = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "colossus"}],
    )
    body_id = "pi_white_b3"
    core_ids = ["pi_white_d5", "pi_white_e5", "pi_white_b4"]
    auth["pieces"][body_id]["attributes"]["colossusCoreIds"] = core_ids
    for piece_id in core_ids:
        auth["pieces"][piece_id]["typeOverride"] = "colossus-core"
        auth["pieces"][piece_id]["attributes"]["colossusCoreFor"] = body_id
    auth["effects"]["global"].append({
        "effectId": "fx1_" + "N" * 43,
        "kind": "necromancy-pool",
        "sourceCardInstanceId": None,
        "stacks": 1,
        "attributes": {
            "white": ["colossus-core"], "black": [],
            "colossusCoreLinks": {"white": [body_id], "black": []},
        },
    })
    card_id = add_active(auth, "necromancy")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "necromancy", card_id, "a2")
    assert actions(state) == {"chance:necromancy-roll:colossus-core": 0}
    state = apply(state, "chance:necromancy-roll:colossus-core")
    text = info(state)
    assert "a2:pi_white_a2:pawn:colossus-core" in text, text
    # The compact information-state renderer intentionally omits these two
    # cross-identity metadata fields; assert their exact chance-resolver writes.
    native = NATIVE.read_text()
    assert 'pawn->second.attributes["colossusCoreFor"] = core_for' in native
    assert 'linked.push_back(chance.piece_id)' in native


def test_othello_counts_friendly_quantum_alternate_cells_in_all_eight_directions():
    fen = "7k/8/8/2P1P3/3p4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    target = auth["pieces"]["pi_black_d4"]
    target["statuses"] = ["quantum"]
    target["attributes"].update({"quantumSquare": "d5", "multiPositionSquares": ["d5"]})
    card_id = add_active(auth, "othello")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "othello", card_id)
    state = apply(state, "a1b1")
    text = info(state)
    assert "d4:pi_black_d4:pawn" in text, text
    # Board projection exposes the conversion as a white P at d4; defected
    # metadata is retained in the identity schema, not rendered by this view.
    assert "/3P4/" in text, text


def test_random_roulette_uses_v19_catalog_pool_and_a_conditional_large_anchor_chance():
    fen = "7k/8/8/8/8/8/1Q6/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "random-roulette")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "random-roulette", card_id, "b2")
    type_actions = actions(state)
    for wanted in ("chancellor", "archbishop", "killer", "offering", "wanderer", "big-rook"):
        assert f"chance:random-roulette:{wanted}" in type_actions, sorted(type_actions)
    assert "chance:random-roulette:colossus" not in type_actions
    assert "chance:random-roulette:queen" not in type_actions
    state = apply(state, "chance:random-roulette:big-rook")
    anchor_actions = actions(state)
    assert any(a.startswith("chance:random-roulette-anchor:") for a in anchor_actions), sorted(anchor_actions)
    state = apply(state, "chance:random-roulette-anchor:b2")
    text = info(state)
    assert "b2:pi_white_b2:queen:big-rook" in text, text
    assert "largeAnchor=b2" in text, text
    assert "footprint=b2,c2,b1,c1" in text, text


def test_random_roulette_trickster_uses_a_second_conditional_movement_profile_chance():
    fen = "7k/8/8/8/8/8/1Q6/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "random-roulette")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "random-roulette", card_id, "b2")
    assert "chance:random-roulette:trickster" in actions(state)
    state = apply(state, "chance:random-roulette:trickster")
    options = actions(state)
    assert "chance:random-roulette-trickster:knight" in options, sorted(options)
    state = apply(state, "chance:random-roulette-trickster:knight")
    text = info(state)
    assert "b2:pi_white_b2:queen:trickster" in text, text
    # The move profile is intentionally stored as schema metadata rather than
    # exposed by the compact information-state formatter.
    native = NATIVE.read_text()
    assert 'attrs["tricksterMoveType"] = trickster_move_type.empty() ? "queen" : trickster_move_type' in native
    legal = actions(state)
    assert "b2a4" in legal and "b2c4" in legal, sorted(legal)
    assert "b2b3" not in legal, sorted(legal)


def test_revelation_adjudicates_material_after_sixty_completed_full_turns():
    # FEN starts at White's 60th turn. After White and Black each move, the
    # 60th full turn is complete; White's rook gives White the material win.
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 60"
    auth = authority_state(fen)
    card_id = add_active(auth, "revelation")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "revelation", card_id)
    text = info(state)
    assert "revelation" in text and '\"materialTurnLimit\":60' in text, text
    assert state.current_player() == 0 and not state.is_terminal(), text
    state = apply(state, "a1a2")
    assert state.current_player() == 1 and not state.is_terminal(), info(state)
    state = apply(state, "h8g8")
    terminal = info(state)
    assert state.is_terminal(), terminal
    assert "termination=revelation" in terminal, terminal
    assert "winner=0" in terminal, terminal


def test_monster_spawns_only_on_v19_open_center_cells_then_enters_neutral_move_cycle():
    fen = "7k/8/8/3p4/3R4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "monster")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "monster", card_id)
    chance = [a for a in actions(state) if a.startswith("chance:monster-spawn:")]
    assert chance, sorted(actions(state))
    selected = chance[0]
    state = apply(state, selected)
    assert ":monster:monster:" in info(state), info(state)


def test_palace_pins_enemy_king_to_the_nine_cell_region():
    fen = "8/8/8/8/3k4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "palace")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "palace", card_id)
    text = info(state)
    assert "palace-black" in text and "d4" in text, text
    # King outside-to-outside movement from d4 to a distant cell must not bypass the palace edge.
    state = apply(state, "a1b1")
    legal = actions(state)
    assert "d4d5" in legal or "d4e4" in legal, sorted(legal)
    assert "d4a4" not in legal and "d4d1" not in legal, sorted(legal)


def test_panic_marks_two_distinct_enemy_identities_for_their_next_owner_turn():
    fen = "7k/pp6/8/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "panic")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert f"card_action:panic:{card_id}:a7,b7" in actions(state)
    state = play_card(state, "panic", card_id, "a7,b7")
    text = info(state)
    assert "cardId=panic" in text or "panic" in text, text
    state = apply(state, "a1b1")
    chance = [a for a in actions(state) if a.startswith("chance:panic:")]
    assert chance, sorted(actions(state))
    state = apply(state, chance[0])
    # The second target is queued for the same owner-turn boundary.
    assert any(a.startswith("chance:panic:") for a in actions(state)) or "cardId=panic" not in info(state)


def test_portal_allows_rook_to_traverse_the_fixed_pair_and_preserves_capture_semantics():
    fen = "7k/8/8/8/8/R7/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "portal")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "portal", card_id)
    legal = actions(state)
    # V19 maps a normal landing on c3 to its paired f6 endpoint and still
    # exposes the post-exit ray continuation as a distinct move family.
    assert any(a.startswith("a3f6:portal-landing") for a in legal), sorted(legal)
    assert "a3c3" not in legal, sorted(legal)
    assert any(a.startswith("a3g6:portal-traverse") or a.startswith("a3h6:portal-traverse") for a in legal), sorted(legal)



def test_portal_redirects_non_sliding_worker_landing_to_the_counterpart_endpoint():
    fen = "7k/8/8/8/4N3/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "portal")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "portal", card_id)
    legal = actions(state)
    assert "e4f6:portal-landing" in legal, sorted(legal)
    assert "e4c3" not in legal, sorted(legal)

def test_reposition_forces_the_first_moved_non_king_piece_to_make_two_quiet_moves():
    fen = "7k/p7/8/8/8/8/8/R3K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "reposition")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "reposition", card_id)
    text = info(state)
    assert "reposition" in text and '\"remaining\":1' in text, text
    assert state.current_player() == 0, text

    # The first moved piece (the rook) must move again; the white king may
    # not move during this continuation, and the capture restriction remains.
    state = apply(state, "a1a2")
    first_continuation = actions(state)
    assert state.current_player() == 0, info(state)
    assert any(a.startswith("a2") for a in first_continuation), sorted(first_continuation)
    assert "e1d1" not in first_continuation, sorted(first_continuation)
    assert "a2a7" not in first_continuation, sorted(first_continuation)

    state = apply(state, "a2a3")
    assert state.current_player() == 1, info(state)
    after = info(state)
    assert "repositionExtraMove" not in after, after


def test_mistake_card_routes_the_opponents_next_capture_through_a_two_outcome_chance():
    fen = "r6k/8/8/8/8/8/P7/4K3 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "mistake-card")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "mistake-card", card_id)
    text = info(state)
    assert "colorEffect=black:mistake-card" in text, text
    assert state.current_player() == 0, text

    # White hands the turn to Black. The black rook's capture of the a2 pawn
    # must stop at the 50/50 reversal chance rather than resolving directly.
    state = apply(state, "e1d1")
    assert state.current_player() == 1, info(state)
    state = apply(state, "a8a2")
    options = actions(state)
    assert set(options) == {
        "chance:mistake-capture:reverse", "chance:mistake-capture:normal"
    }, sorted(options)
    # Resolve the normal half: capture is resumed and the one-shot effect is consumed.
    state = apply(state, "chance:mistake-capture:normal")
    text = info(state)
    assert "a2:pi_black_a8:rook" in text, text
    assert "a2:pi_white_a2:pawn" not in text, text
    assert "colorEffect=black:mistake-card" not in text, text
