#!/usr/bin/env python3
"""Native-owned ON_ACQUIRE and persistent gameplay tests for PASSIVE batch 04.

Fixtures provide only pre-acquisition board state plus APPLIED inventory.
They do not use post-acquisition V19 snapshots or V19-resolved outcomes.
"""
from __future__ import annotations

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state
from test_native_passive_acquisition_batch03 import add_passive, info, action_map, apply_named


def test_hedgehog_acquisition_transforms_queen_and_enables_bear_retaliations():
    fen = "7k/8/8/8/8/8/8/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "hedgehog")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "d1:pi_white_d1:queen:hedgehog:moved=1" in result, result
    assert "bearRetaliationsRemaining=2" in result, result
    actions = action_map(state)
    assert "d1e2" in actions and "d1d3" not in actions, sorted(actions)


def test_hedgehog_retaliates_against_capture_and_is_temporarily_move_locked():
    fen = "7k/8/8/8/8/8/3r4/3QK3 b - - 0 1"
    auth = add_passive(authority_state(fen), "hedgehog")
    state = load_game(fen, authority_state=auth).new_initial_state()
    before = info(state)
    assert "d1:pi_white_d1:queen:hedgehog" in before, before
    apply_named(state, "d2d1")
    after = info(state)
    assert "d1:pi_white_d1:queen:hedgehog" in after, after
    assert "bearRetaliationsRemaining=1" in after, after
    assert "d2:pi_black_d2:rook" not in after, after
    assert not any(name.startswith("d1") for name in action_map(state)), sorted(action_map(state))


def test_herald_acquisition_transforms_rook_and_unlocks_three_square_jump():
    fen = "7k/8/8/8/8/8/P7/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "herald")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a1:pi_white_a1:rook:herald:moved=1" in result, result
    assert "heraldJumpUnlocked=1" in result, result
    actions = action_map(state)
    assert "a1a3" in actions and "a1a4" in actions, sorted(actions)
    assert "a1a5" not in actions, sorted(actions)


def test_holdout_promotes_selected_a_file_pawn_after_28_owner_turns():
    fen = "7k/8/8/8/8/8/P7/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "holdout")
    state = load_game(fen, authority_state=auth).new_initial_state()
    # Keep the selected Pawn alive through 27 owner turns.  The deadline is
    # reached at the beginning of the 28th owner turn.
    for _ in range(13):
        apply_named(state, "e1d1")
        apply_named(state, "h8g8")
        apply_named(state, "d1e1")
        apply_named(state, "g8h8")
    apply_named(state, "e1d1")
    apply_named(state, "h8g8")
    before = info(state)
    assert "a2:pi_white_a2:pawn" in before, before
    apply_named(state, "d1e1")
    apply_named(state, "g8h8")
    after = info(state)
    assert "a2:pi_white_a2:queen" in after, after
    assert "a2:pi_white_a2:pawn" not in after, after


def _apply_next_chance_by_square(state, square: str):
    matches = [(a, state.action_to_string(a)) for a, _ in state.chance_outcomes()]
    selected = [a for a, name in matches if name.endswith(":" + square)]
    assert len(selected) == 1, matches
    state.apply_action(selected[0])


def test_hook_uses_rook_sacrifice_then_queen_conversion_as_two_chance_stages():
    fen = "7k/8/8/8/8/8/8/R2QQ1KR w - - 0 1"
    auth = add_passive(authority_state(fen), "hook")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    first = [state.action_to_string(a) for a, _ in state.chance_outcomes()]
    assert first == ["chance:passive-acquisition:a1", "chance:passive-acquisition:h1"], first
    _apply_next_chance_by_square(state, "a1")
    assert state.is_chance_node(), info(state)
    second = [state.action_to_string(a) for a, _ in state.chance_outcomes()]
    assert second == ["chance:passive-acquisition:d1", "chance:passive-acquisition:e1"], second
    _apply_next_chance_by_square(state, "d1")
    result = info(state)
    assert "d1:pi_white_d1:queen:hook:moved=1" in result, result
    assert "h1:pi_white_h1:rook" in result, result
    assert "e1:pi_white_e1:queen" in result, result
    assert "a1:pi_white_a1" not in result, result
    assert not state.is_chance_node(), info(state)


def test_hook_does_not_sacrifice_rook_when_no_queen_candidate_exists():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "hook")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert not state.is_chance_node(), result
    assert "a1:pi_white_a1:rook" in result, result
    assert ":queen:hook:" not in result and ":rook:hook:" not in result, result


def test_horde_rebuilds_army_in_native_preacquisition_position():
    fen = "7k/8/8/8/8/8/P7/4K2R w - - 0 1"
    auth = add_passive(authority_state(fen), "horde")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    fen_after = result.split("|")[1]
    board = fen_after.split()[0]
    pawn_count = board.count("P")
    assert pawn_count == 35, (pawn_count, board, result)
    assert board == "7k/8/8/1PP2PP1/PPPPPPPP/PPPPPPPP/PPPPPPPP/PPPPKPPP", board
    assert "a2:pi_white_a2" not in result and "h1:pi_white_h1" not in result, result


def test_horde_reconstructs_preexisting_big_rook_formation():
    fen = "7k/8/8/8/8/8/6R1/4K3 w - - 0 1"
    auth = authority_state(fen, large=[{
        "storage_square": "g2", "anchor": "g2", "type": "big-rook",
        "missing": [], "storage": 0, "instance_id": "pi_test_big_rook",
    }])
    add_passive(auth, "big-rook")
    add_passive(auth, "horde")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "g2:" in result and ":rook:big-rook" in result, result
    for square in ("f3", "g3", "h3"):
        assert f"{square}:" in result and ":pawn:" in result, result


def test_imperial_studies_learns_and_unions_captured_piece_movement_types():
    fen = "7k/8/8/1b2r3/4K3/8/8/8 w - - 0 1"
    auth = add_passive(authority_state(fen), "imperial-studies")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "e4e5")
    result = info(state)
    assert 'imperialMoves=["rook"]' in result, result
    apply_named(state, "h8g8")
    apply_named(state, "e5b5")
    result = info(state)
    assert 'imperialMoves=["bishop","rook"]' in result or 'imperialMoves=["rook","bishop"]' in result, result
    apply_named(state, "g8h8")
    actions = action_map(state)
    assert "b5d7" in actions and "b5h5" in actions, sorted(actions)


def test_infiltration_submerges_isolated_unit_on_enemy_home_rank():
    fen = "7k/R7/8/8/8/8/8/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "infiltration")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8")
    own = info(state)
    assert "a8:pi_white_a7:rook" in own, own
    opponent_observation = state.observation_string(1)
    assert "pi_white_a7" not in opponent_observation, opponent_observation


def test_infiltration_does_not_submerge_when_enemy_identity_is_adjacent():
    fen = "1k6/R7/8/8/8/8/8/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "infiltration")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8")
    opponent_observation = state.observation_string(1)
    assert "pi_white_a7" in opponent_observation, opponent_observation


def test_infiltration_reemerges_when_enemy_approaches_any_large_body_cell():
    fen = "8/7k/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen, large=[{
        "storage_square": "a2", "anchor": "a2", "type": "big-rook",
        "missing": [], "storage": 0, "instance_id": "pi_test_big_rook",
    }])
    add_passive(auth, "infiltration")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "a2a8:big-rook" in actions, sorted(actions)
    state.apply_action(actions["a2a8:big-rook"])
    assert "pi_test_big_rook" not in state.observation_string(1), state.observation_string(1)
    # The King eventually reaches c6, diagonally adjacent to b7, a non-anchor
    # cell of the submerged Big Rook's a8/b8/a7/b7 footprint.
    for black_move, white_move in (
        ("h7g6", "e1d1"),
        ("g6f6", "d1e1"),
        ("f6e6", "e1d1"),
        ("e6d6", "d1e1"),
        ("d6c6", "e1d1"),
    ):
        apply_named(state, black_move)
        apply_named(state, white_move)
    assert "pi_test_big_rook" in state.observation_string(1), state.observation_string(1)


def test_initiative_blocks_opponent_captures_until_capture_and_releases_it():
    fen = "r6k/8/8/8/r7/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "initiative")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "e1f1")
    actions = action_map(state)
    assert "a4a1" not in actions and "a8a4" not in actions, sorted(actions)
    apply_named(state, "h8g8")
    apply_named(state, "a1a4")
    result = info(state)
    assert "colorEffect=black:initiative" not in result, result
    actions = action_map(state)
    assert "a8a4" in actions, sorted(actions)


def test_initiative_is_released_when_owner_checks_opponent_king():
    fen = "k7/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "initiative")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a1a7")
    result = info(state)
    assert "colorEffect=black:initiative" not in result, result


def test_injury_blocks_knight_family_leap_over_occupied_intermediate_square():
    fen = "7k/8/8/8/3nP3/8/8/4K3 b - - 0 1"
    auth = add_passive(authority_state(fen), "injury", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "d4f5" not in actions and "d4f3" not in actions, sorted(actions)
    assert "d4c6" in actions, sorted(actions)


def test_iqp_removes_opponent_c_and_e_file_pawns_at_owners_next_turn():
    fen = "7k/8/8/8/2p1p3/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "iqp")
    state = load_game(fen, authority_state=auth).new_initial_state()
    before = info(state)
    assert "c4:pi_black_c4:pawn" in before and "e4:pi_black_e4:pawn" in before, before
    apply_named(state, "e1d1")
    apply_named(state, "h8g8")
    after = info(state)
    assert "pi_black_c4" not in after and "pi_black_e4" not in after, after
