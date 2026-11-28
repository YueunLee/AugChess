#!/usr/bin/env python3
"""Source-path completeness regressions for the remaining legacy PASSIVE set, Task43."""
from __future__ import annotations

import hashlib

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state
from test_native_passive_acquisition_batch03 import add_passive, info, action_map, apply_named


def piece(auth: dict, square: str, *, type_override: str | None = None, **attrs):
    matches = [pid for pid in auth["pieces"] if pid.endswith("_" + square)]
    assert len(matches) == 1, (square, matches)
    piece_id = matches[0]
    target = auth["pieces"][piece_id]
    if type_override is not None:
        target["typeOverride"] = type_override
    target["attributes"].update(attrs)
    return piece_id


def test_racing_king_wins_when_king_reaches_far_rank():
    fen = "1K5k/8/8/8/8/8/8/8 w - - 0 1"
    auth = add_passive(authority_state(fen), "racing-king")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_terminal(), info(state)
    apply_named(state, "b8a8")
    assert state.is_terminal(), info(state)
    assert state.returns()[0] > 0, info(state)


def test_religious_victory_counts_unique_bishop_identities_and_resolves_after_move():
    fen = "7k/8/8/2B1B3/8/2B5/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "religious-victory")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_terminal(), info(state)
    apply_named(state, "c5b4")
    assert state.is_terminal(), info(state)
    assert state.returns()[0] > 0, info(state)


def test_gomoku_resolves_vertical_five_column_after_move():
    fen = "7k/3P4/3P4/3P4/3P4/3P4/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "gomoku")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_terminal(), info(state)
    apply_named(state, "a1b1")
    assert state.is_terminal(), info(state)
    assert state.returns()[0] > 0, info(state)


def test_highlander_requires_four_unique_types_including_king_under_pinned_profile():
    fen = "7k/8/8/8/8/8/8/KRBN4 w - - 0 1"
    auth = add_passive(authority_state(fen), "highlander")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_terminal(), info(state)
    apply_named(state, "b1b2")
    assert state.is_terminal(), info(state)
    assert state.returns()[0] > 0, info(state)


def test_hope_wins_when_owner_turn_begins_with_only_two_allied_pieces():
    fen = "7k/8/8/8/8/8/6r1/K6R b - - 0 1"
    auth = add_passive(authority_state(fen), "hope", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert not state.is_terminal(), info(state)
    apply_named(state, "g2g3")
    assert state.is_terminal(), info(state)
    assert state.returns()[0] > 0, info(state)


def test_moving_grants_evasion_after_five_moves_of_same_identity():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "moving")
    state = load_game(fen, authority_state=auth).new_initial_state()
    sequence = ["a1a2", "a8a7", "a2a1", "a7a8", "a1a2", "a8a7", "a2a1", "a7a8", "a1a2"]
    for move in sequence:
        apply_named(state, move)
    result = info(state)
    assert "a2:pi_white_a1:rook" in result, result
    assert "evasion=1" in result, result


def test_moving_progress_uses_clone_passive_source_card_instance():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "clone", "white")
    add_passive(auth, "moving", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    sequence = ["a1a2", "a8a7", "a2a1", "a7a8", "a1a2", "a8a7", "a2a1", "a7a8", "a1a2"]
    for move in sequence:
        apply_named(state, move)
    result = info(state)
    assert "a2:pi_white_a1:rook" in result, result
    assert "evasion=1" in result, result
    assert '"grantedCardIds":["moving"]' in result, result


def test_mad_horse_friendly_knight_capture_forces_same_knight_continuation():
    fen = "7k/8/8/8/8/8/3P4/1N5K w - - 0 1"
    auth = add_passive(authority_state(fen), "mad-horse")
    state = load_game(fen, authority_state=auth).new_initial_state()
    moves = action_map(state)
    friendly = [name for name in moves if name.startswith("b1d2") and "mad-horse" in name]
    assert len(friendly) == 1, sorted(moves)
    apply_named(state, friendly[0])
    assert state.current_player() == 0, info(state)
    forced = action_map(state)
    assert forced and all(name.startswith("d2") for name in forced), sorted(forced)
    apply_named(state, "d2f3")
    assert state.current_player() == 1, info(state)


def test_rocket_grants_knight_component_only_on_each_rooks_first_move():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_passive(authority_state(fen), "rocket")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "a1b3" in action_map(state), sorted(action_map(state))
    apply_named(state, "a1b3")
    apply_named(state, "h8h7")
    actions = action_map(state)
    assert "b3c5" not in actions, sorted(actions)
    assert any(name.startswith("b3") for name in actions), sorted(actions)


def test_locust_swarm_marks_queen_origin_and_allows_one_grasshopper_move():
    fen = "7k/8/8/8/p7/8/8/Q6K w - - 0 1"
    auth = add_passive(authority_state(fen), "locust-swarm")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a1:pi_white_a1:queen" in result, result
    moves = action_map(state)
    locust = [name for name in moves if name.startswith("a1a5")]
    assert len(locust) == 1, sorted(moves)
    apply_named(state, locust[0])
    result = info(state)
    assert "a5:pi_white_a1:queen" in result, result
    assert "moved=1" in result, result
    # The original hurdle remains behind the queen. A second Grasshopper hop
    # would be a5-a3; V19's one-use Locust flag must suppress it.
    apply_named(state, "h8h7")
    actions_after_use = action_map(state)
    assert "a5a3" not in actions_after_use, sorted(actions_after_use)


def test_summon_colossus_removes_allied_pawns_and_spawns_four_linked_fixed_cores():
    fen = "7k/8/8/8/8/8/1PPPPPPP/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "summon-colossus")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "d3:" in result and ":colossus" in result, result
    for square in ("d5", "e5", "b4", "g4"):
        assert f"{square}:" in result and ":colossus-core" in result, result
    assert ":pawn::" not in result, result
    assert result.count(":pawn:colossus-core") == 4, result


def test_summon_colossus_acquisition_is_idempotent_on_reimport_marker():
    fen = "7k/8/8/8/8/8/1PPPPPPP/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "summon-colossus")
    # Native resolution marker is persisted on the inventory record. An
    # already-resolved APPLIED card must not repeat the initial spawn.
    auth["inventories"]["white"][-1]["attributes"]["nativePassiveAcquisitionResolved"] = "summon-colossus"
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert ":colossus" not in result, result
    assert ":pawn:" in result, result
