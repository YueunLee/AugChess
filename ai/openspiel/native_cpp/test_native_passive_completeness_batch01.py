#!/usr/bin/env python3
"""Source-path completeness regressions for legacy PASSIVE cards, Task42.

Tests exercise Native-owned movement, capture, promotion, and chance handling.
Fixtures supply pre-acquisition board state and APPLIED inventory only.
"""
from __future__ import annotations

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


def test_sprint_triple_step_creates_primary_and_extra_en_passant_capture():
    fen = "7k/8/8/8/1p6/8/P7/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "sprint")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a2a5")
    after_sprint = info(state)
    # Native serializes the primary target through the FEN en-passant field;
    # the extra target is an internal per-piece attribute consumed by the
    # dedicated source-path legality helper.
    assert " b - a4 " in after_sprint, after_sprint
    actions = action_map(state)
    assert "b4a3" in actions, sorted(actions)
    apply_named(state, "b4a3")
    after_capture = info(state)
    assert "a5:pi_white_a2" not in after_capture, after_capture
    assert "a3:pi_black_b4:pawn" in after_capture, after_capture
    assert "capturesMade=1" in after_capture, after_capture


def test_field_promotion_works_without_recycling_after_second_capture():
    fen = "7k/8/8/3r4/2P5/8/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "field-promotion")
    pawn_id = piece(auth, "c4", capturesMade=1)
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "c4d5q" in actions and "c4d5r" in actions, sorted(actions)
    apply_named(state, "c4d5q")
    result = info(state)
    assert f"d5:{pawn_id}:queen" in result, result
    # The field-promotion marker is intentionally internal; the observable
    # result is that the pawn is promoted immediately after its second capture.
    assert "capturesMade=2" in result, result


def test_geneva_blocks_queen_capture_of_native_pawn_family_but_not_other_variants():
    pawn_fen = "7k/8/8/3q4/4P3/8/8/K7 b - - 0 1"
    auth = add_passive(authority_state(pawn_fen), "geneva-convention")
    state = load_game(pawn_fen, authority_state=auth).new_initial_state()
    assert "d5e4" not in action_map(state), sorted(action_map(state))

    rook_fen = "7k/8/8/3q4/4R3/8/8/K7 b - - 0 1"
    auth2 = add_passive(authority_state(rook_fen), "geneva-convention")
    state2 = load_game(rook_fen, authority_state=auth2).new_initial_state()
    assert "d5e4" in action_map(state2), sorted(action_map(state2))


def test_majesty_blocks_major_destination_adjacent_to_enemy_king_but_exempts_regency_heir():
    fen = "4k3/8/8/4Q3/8/8/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "majesty", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "e5e7" not in action_map(state), sorted(action_map(state))

    auth2 = add_passive(authority_state(fen), "majesty", "black")
    piece(auth2, "e5", regencyHeir=True)
    state2 = load_game(fen, authority_state=auth2).new_initial_state()
    assert "e5e7" in action_map(state2), sorted(action_map(state2))


def test_majesty_uses_exact_v19_november_major_set_for_grappler_and_crown():
    fen = "4k3/8/8/4Q3/8/8/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "majesty", "black")
    piece(auth, "e5", type_override="grappler")
    grappler = load_game(fen, authority_state=auth).new_initial_state()
    assert "e5e7" not in action_map(grappler), sorted(action_map(grappler))

    auth2 = add_passive(authority_state(fen), "majesty", "black")
    piece(auth2, "e5", type_override="crown")
    crown = load_game(fen, authority_state=auth2).new_initial_state()
    # Crown is explicitly filtered from PRE_OCTOBER27_AUTHORITATIVE_MAJOR_TYPES.
    assert "e5e7" in action_map(crown), sorted(action_map(crown))


def test_retreat_applies_to_fanatic_reverse_ray_and_berolina_diagonal_step():
    fen = "7k/8/8/8/3P4/8/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "retreat")
    piece(auth, "d4", type_override="fanatic")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "d4d3" in actions and "d4d2" in actions, sorted(actions)

    fen2 = "7k/8/8/8/2P5/8/8/K7 w - - 0 1"
    auth2 = add_passive(authority_state(fen2), "retreat")
    piece(auth2, "c4", type_override="berolina-pawn")
    state2 = load_game(fen2, authority_state=auth2).new_initial_state()
    assert "c4d3" in action_map(state2), sorted(action_map(state2))


def test_retreat_allows_berolina_pawn_backward_vertical_capture():
    fen = "7k/8/8/8/2P5/2r5/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "retreat")
    piece(auth, "c4", type_override="berolina-pawn")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "c4c3" in action_map(state), sorted(action_map(state))


def test_leap_supports_opposing_non_pawn_blocker_for_ordinary_pawn():
    fen = "7k/8/8/8/8/3r4/3P4/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "leap")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "d2d4" in action_map(state), sorted(action_map(state))


def test_leap_supports_berolina_diagonal_jump_over_opponent():
    fen = "7k/8/8/8/8/2r5/1P6/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "leap")
    piece(auth, "b2", type_override="berolina-pawn")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "b2d4" in action_map(state), sorted(action_map(state))


def test_early_promotion_uses_second_rank_advance_and_fast_growth_limits_types():
    fen_early = "7k/8/8/4P3/8/8/8/K7 w - - 0 1"
    auth_early = add_passive(authority_state(fen_early), "early-promotion")
    early = load_game(fen_early, authority_state=auth_early).new_initial_state()
    assert "e5e6q" in action_map(early), sorted(action_map(early))

    fen_fast = "7k/8/8/8/4P3/8/8/K7 w - - 0 1"
    auth_fast = add_passive(authority_state(fen_fast), "fast-growth")
    fast = load_game(fen_fast, authority_state=auth_fast).new_initial_state()
    moves = action_map(fast)
    assert "e4e5b" in moves and "e4e5n" in moves, sorted(moves)
    assert "e4e5q" not in moves and "e4e5r" not in moves, sorted(moves)


def test_final_weapon_suppresses_early_promotion_and_adds_amazon_at_last_rank():
    fen_early = "7k/8/8/4P3/8/8/8/K7 w - - 0 1"
    auth_early = add_passive(authority_state(fen_early), "early-promotion")
    add_passive(auth_early, "final-weapon")
    early = load_game(fen_early, authority_state=auth_early).new_initial_state()
    moves = action_map(early)
    assert "e5e6" in moves and "e5e6q" not in moves, sorted(moves)

    fen_final = "7k/4P3/8/8/8/8/8/K7 w - - 0 1"
    auth_final = add_passive(authority_state(fen_final), "final-weapon")
    final = load_game(fen_final, authority_state=auth_final).new_initial_state()
    final_moves = action_map(final)
    assert any(name.startswith("e7e8") and "amazon" in name for name in final_moves), sorted(final_moves)


def test_mutation_promotes_to_monster_then_resolves_native_twin_summon_chance():
    fen = "7k/P7/8/8/8/8/8/K7 w - - 0 1"
    auth = add_passive(authority_state(fen), "mutation")
    state = load_game(fen, authority_state=auth).new_initial_state()
    moves = action_map(state)
    mutation_moves = [name for name in moves if name.startswith("a7a8") and "monster" in name]
    assert len(mutation_moves) == 1, sorted(moves)
    apply_named(state, mutation_moves[0])
    assert state.is_chance_node(), info(state)
    choices = [a for a, _ in state.chance_outcomes()]
    assert choices, state.chance_outcomes()
    state.apply_action(choices[0])
    result = info(state)
    monsters = [entry for entry in result.split("|") if ":monster" in entry]
    assert len(monsters) == 2, result
