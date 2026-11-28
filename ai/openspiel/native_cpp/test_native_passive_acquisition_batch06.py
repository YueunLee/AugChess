#!/usr/bin/env python3
"""Native-owned PASSIVE Batch 06 tests for Task45 / v0.43."""
from __future__ import annotations

import pytest

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state
from test_native_passive_acquisition_batch03 import add_passive, info, action_map, apply_named


def choose_chance(state, index=0):
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert outcomes, outcomes
    assert abs(sum(prob for _, prob in outcomes) - 1.0) < 1e-8, outcomes
    action = outcomes[index % len(outcomes)][0]
    state.apply_action(action)
    return outcomes


def test_queen_cavalry_changes_queen_file_pawn_to_knight_on_acquisition():
    fen = "7k/8/8/8/8/8/3P4/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "queen-cavalry")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "d2:pi_white_d2:pawn:knight:moved=1" in result, result
    assert "d2d4" not in action_map(state), sorted(action_map(state))
    assert "d2d3" not in action_map(state), sorted(action_map(state))


def test_queens_gambit_sacrifices_queen_and_protects_fixed_and_selected_pawn_files():
    fen = "r6k/8/8/8/8/8/P2P4/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "queens-gambit")
    state = load_game(fen, authority_state=auth).new_initial_state()
    # Queen file d is always protected. Of the separated candidate files,
    # only a is occupied, so the source-defined candidate support is singleton.
    assert not state.is_chance_node(), info(state)
    result = info(state)
    assert "d1:" not in result, result
    apply_named(state, "e1e2")
    # The rook's capture ray reaches a2, but the gambit protection must make
    # this capture unavailable after the turn changes to Black.
    actions = action_map(state)
    assert "a8a2" not in actions, sorted(actions)


def test_queens_gambit_uniform_file_support_contains_only_occupied_separated_files():
    fen = "r6k/8/8/8/8/8/P3PP2/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "queens-gambit")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes  # a- and f-files are occupied candidates
    assert all(abs(prob - .5) < 1e-8 for _, prob in outcomes), outcomes


def test_siren_randomly_transforms_an_owned_rook_on_acquisition():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "siren")
    state = load_game(fen, authority_state=auth).new_initial_state()
    if state.is_chance_node():
        choose_chance(state)
    result = info(state)
    assert "a1:pi_white_a1:rook:siren:" in result, result


def test_undead_randomly_transforms_an_owned_queen_on_acquisition():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "undead")
    state = load_game(fen, authority_state=auth).new_initial_state()
    if state.is_chance_node():
        choose_chance(state)
    result = info(state)
    assert "d1:pi_white_d1:queen:undead:" in result, result


def test_siren_uses_uniform_chance_when_multiple_allied_rooks_exist():
    fen = "7k/8/8/8/8/8/8/R2K2R1 w - - 0 1"
    auth = add_passive(authority_state(fen), "siren")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(prob - .5) < 1e-8 for _, prob in outcomes), outcomes


def test_undead_uses_uniform_chance_when_multiple_allied_queens_exist():
    fen = "7k/8/8/8/8/8/8/Q2K2Q1 w - - 0 1"
    auth = add_passive(authority_state(fen), "undead")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(prob - .5) < 1e-8 for _, prob in outcomes), outcomes


def test_white_box_uses_full_v19_ninety_candidate_support_without_renormalization():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "white-box")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 90, outcomes
    assert abs(sum(probability for _, probability in outcomes) - 1.0) < 1e-9
    assert all(abs(probability - 1.0 / 90.0) < 1e-9 for _, probability in outcomes), outcomes


def test_king_of_the_hill_grants_amazon_like_king_movement_from_center():
    fen = "7k/8/8/8/3K4/8/8/8 w - - 0 1"
    auth = add_passive(authority_state(fen), "king-of-the-hill")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "d4d6" in actions, sorted(actions)
    assert "d4f5" in actions, sorted(actions)  # Amazon Knight component
    assert "d4a1" in actions, sorted(actions)


def test_king_of_the_hill_does_not_grant_long_range_movement_outside_center():
    fen = "7k/8/8/8/8/8/8/3K4 w - - 0 1"
    auth = add_passive(authority_state(fen), "king-of-the-hill")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "d1d3" not in actions, sorted(actions)
    assert "d1f2" not in actions, sorted(actions)


def test_radical_charge_captures_orthogonally_jumped_enemy_on_knight_move():
    fen = "7k/8/8/8/2p5/2N5/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "radical-charge")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    charge = next((name for name in actions if name.startswith("c3d5")), None)
    assert charge is not None, sorted(actions)
    apply_named(state, charge)
    result = info(state)
    assert "c4:" not in result, result
    assert "d5:pi_white_c3:knight" in result, result


def test_radical_charge_does_not_capture_protected_intermediate_target():
    fen = "7k/8/8/8/2p5/2N5/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "radical-charge")
    enemy_id = auth["board"]["pieceIds"][4][2]
    auth["pieces"][enemy_id]["attributes"]["protected"] = True
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, next(name for name in action_map(state) if name.startswith("c3d5")))
    result = info(state)
    assert "c4:" in result, result


def test_rook_lift_grants_forced_optional_extra_move_after_quiet_corner_landing():
    fen = "8/R7/7k/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "rook-lift")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8")
    result = info(state)
    assert result.split("|")[1].split()[1] == "w", result
    actions = action_map(state)
    assert any(name.startswith("a8") and name != "a8a8:rook-lift-skip" for name in actions), sorted(actions)
    assert "a8a8:rook-lift-skip" in actions, sorted(actions)
    apply_named(state, "a8a8:rook-lift-skip")
    assert info(state).split("|")[1].split()[1] == "b", info(state)


def test_rook_lift_blocks_return_to_previous_corner_on_chained_continuation():
    fen = "8/R7/7k/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "rook-lift")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8")
    apply_named(state, "a8h8")
    actions = action_map(state)
    assert "h8a8" not in actions, sorted(actions)
    assert "h8h8:rook-lift-skip" in actions, sorted(actions)


def test_underpromotion_grants_immediate_forced_followup_after_rook_promotion():
    fen = "7k/P7/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "underpromotion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8r")
    result = info(state)
    assert result.split("|")[1].split()[1] == "w", result
    actions = action_map(state)
    assert any(name.startswith("a8") for name in actions), sorted(actions)
    assert not any(name.startswith("e1") for name in actions), sorted(actions)
    apply_named(state, next(name for name in actions if name.startswith("a8")))
    assert info(state).split("|")[1].split()[1] == "b", info(state)


def test_underpromotion_does_not_grant_followup_after_queen_promotion():
    fen = "7k/P7/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "underpromotion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8q")
    result = info(state)
    assert result.split("|")[1].split()[1] == "b", result


def test_killer_king_only_generates_orthogonal_royal_capture_ray():
    fen = "4k3/8/8/4K3/8/8/8/8 w - - 0 1"
    auth = add_passive(authority_state(fen), "killer-king")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "e5e8:killer-king" in actions, sorted(actions)
    assert "e5e7:killer-king" not in actions, sorted(actions)
    apply_named(state, "e5e8:killer-king")
    result = info(state)
    assert "|1|" in result or "king_capture" in result, result


def test_killer_king_ray_stops_at_nonroyal_blocker():
    fen = "4k3/4p3/8/4K3/8/8/8/8 w - - 0 1"
    auth = add_passive(authority_state(fen), "killer-king")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "e5e8:killer-king" not in actions, sorted(actions)
