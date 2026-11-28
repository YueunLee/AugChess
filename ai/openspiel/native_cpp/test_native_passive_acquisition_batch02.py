#!/usr/bin/env python3
"""Native-owned ON_ACQUIRE + gameplay tests for PASSIVE batch 02.

Fixtures provide only pre-acquisition board state and APPLIED inventories.
No post-acquisition V19 snapshot or V19 differential oracle is used.
"""
from __future__ import annotations

import hashlib
import json

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"


def add_passive(auth: dict, card_id: str, owner: str = "white") -> dict:
    auth["profile"]["catalogHash"] = CATALOG_HASH
    instance_id = "ci1_" + hashlib.sha256(
        f"task39-native-acquisition:{card_id}:{owner}".encode()
    ).hexdigest()[:43]
    auth["inventories"][owner].append({
        "cardId": card_id,
        "cardInstanceId": instance_id,
        "status": "APPLIED",
        "usesRemaining": None,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return auth


def info(state, player: int = 0) -> str:
    return state.information_state_string(player)


def action_map(state) -> dict[str, int]:
    return {state.action_to_string(action): action for action in state.legal_actions()}


def apply_named(state, name: str) -> None:
    actions = action_map(state)
    assert name in actions, (name, sorted(actions), info(state))
    state.apply_action(actions[name])


def outcome_square(state, square_name: str | None = None) -> int:
    outcomes = state.chance_outcomes()
    assert outcomes, info(state)
    if square_name is None:
        return outcomes[0][0]
    # Chance actions are indexed by the host API; the typed payload is exposed
    # in information_state_string as a source-ordered outcome list.
    marker = "outcomes="
    payload = info(state).split(marker, 1)[1].split("|", 1)[0] if marker in info(state) else ""
    names = [item for item in payload.split(",") if item]
    assert names and names.index(square_name) < len(outcomes), (square_name, names, info(state))
    return outcomes[names.index(square_name)][0]


def test_calling_card_native_random_target_and_followup_removes_a_nonroyal():
    fen = "rr5k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "calling-card")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2 and all(abs(p - 0.5) < 1e-9 for _, p in outcomes), outcomes
    state.apply_action(outcome_square(state, "a8"))
    assert "a8:pi_black_a8:rook" in info(state), info(state)
    assert "callingCard=1" in info(state).split("a8:pi_black_a8:", 1)[1].split("|", 1)[0], info(state)
    apply_named(state, "a1a8")
    assert state.is_chance_node(), info(state)
    # The deferred chance belongs to White even though the capture hands the
    # ordinary turn to Black. It must remain a valid non-turn chance node.
    assert state.current_player() == -1
    assert len(state.chance_outcomes()) == 1
    state.apply_action(outcome_square(state, "b8"))
    result = info(state)
    assert "b8:pi_black_b8" not in result, result
    assert "h8:pi_black_h8:king" in result, result


def test_calling_card_followup_can_hit_the_last_remaining_native_king():
    # Source fallback permits the native King only when no other victim-owned
    # identity (including immune non-royals) remains.
    fen = "7k/r7/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "calling-card")
    state = load_game(fen, authority_state=auth).new_initial_state()
    # Only one initial non-royal target, so its mark is deterministic.
    assert not state.is_chance_node(), info(state)
    apply_named(state, "a1a7")
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 1 and "outcomes=h8" in info(state), info(state)
    state.apply_action(outcomes[0][0])
    result = info(state)
    assert state.is_terminal(), result
    assert state.returns() == [1.0, -1.0], state.returns()


def test_calling_card_does_not_fallback_to_royal_while_an_immune_nonroyal_remains():
    # A Guard-like piece is not a valid follow-up target; its presence also
    # suppresses the last-King fallback in V19.
    fen = "7k/rr6/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "calling-card")
    auth["pieces"]["pi_black_b7"]["typeOverride"] = "guard"
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a1a7")
    assert not state.is_chance_node(), info(state)
    result = info(state)
    assert "h8:pi_black_h8:king" in result, result
    assert "b7:pi_black_b7" in result and ":guard" in result, result


def test_chameleon_mutation_selects_up_to_three_distinct_allied_targets():
    fen = "7k/8/8/8/8/8/PPPP4/RN2K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "chameleon-mutation")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selected = []
    while state.is_chance_node():
        outcomes = state.chance_outcomes()
        assert all(abs(p - 1.0 / len(outcomes)) < 1e-9 for _, p in outcomes), outcomes
        before = info(state)
        payload = before.split("outcomes=", 1)[1].split("|", 1)[0]
        candidate_squares = [name for name in payload.split(",") if name]
        selected.append(candidate_squares[0])
        state.apply_action(outcomes[0][0])
    assert len(selected) == 3, (selected, info(state))
    assert len(set(selected)) == 3, selected
    result = info(state)
    assert sum(f"{square}:" in result and ":chameleon=1" in result.split(f"{square}:", 1)[1].split("|", 1)[0] for square in selected) == 3, result
    assert "pendingChance=passive-acquisition" not in result, result



def test_chameleon_marked_piece_adopts_capture_victim_type():
    fen = "7k/8/8/8/8/1b6/PPPP4/RN2K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "chameleon-mutation")
    state = load_game(fen, authority_state=auth).new_initial_state()
    selected = []
    while state.is_chance_node():
        before = info(state)
        squares = before.split("outcomes=", 1)[1].split("|", 1)[0].split(",")
        selected.append(squares[0])
        state.apply_action(state.chance_outcomes()[0][0])
    assert selected == ["a2", "b2", "c2"], selected
    apply_named(state, "a2b3")
    result = info(state)
    assert "b3:pi_white_a2:pawn:bishop" in result, result


def test_checker_native_acquisition_spawns_four_locked_checkers():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "checker")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    for square in ("a3", "b3", "g3", "h3"):
        assert f"{square}:" in result and ":bishop:checker:moved=1" in result, result
    assert "freshNoCaptureUntilPly=2" in result, result


def test_citadel_native_acquisition_transforms_kingside_bishop_to_rook():
    fen = "7k/8/8/8/8/8/8/4KB2 w - - 0 1"
    auth = add_passive(authority_state(fen), "citadel")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "f1:pi_white_f1:bishop:rook" in result, result
    assert "f1f2" in action_map(state) or "f1f8" in action_map(state), action_map(state)


def test_clone_copies_conversion_and_executes_the_virtual_acquisition_natively():
    fen = "7k/8/8/8/8/8/8/1N2K1n1 w - - 0 1"
    auth = add_passive(authority_state(fen), "clone", "white")
    add_passive(auth, "conversion", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "b1:pi_white_b1:knight:bishop" in result, result
    assert "g1:pi_black_g1:knight:bishop" in result, result
    assert '"grantedCardIds":["conversion"]' in result, result
    assert '"sourceCardInstanceIds"' in result and '"attemptedCardIds":["conversion"]' in result, result


def test_clone_records_failed_virtual_conversion_without_faking_a_grant():
    fen = "7k/6n1/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "clone", "white")
    add_passive(auth, "conversion", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert '"grantedCardIds":[]' in result, result
    assert '"attemptedCardIds":["conversion"]' in result, result
    assert '"skippedCardIds":["conversion"]' in result, result
    assert "e1:pi_white_e1:king" in result, result


def test_conversion_transforms_every_allied_knight_without_setting_moved():
    fen = "7k/8/8/8/8/8/8/RN2K1N1 w - - 0 1"
    auth = add_passive(authority_state(fen), "conversion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "b1:pi_white_b1:knight:bishop:moved=0" in result, result
    assert "g1:pi_white_g1:knight:bishop:moved=0" in result, result


def test_conversion_without_eligible_knights_is_a_resolved_noop():
    fen = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "conversion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a1:pi_white_a1:rook" in result, result
    assert state.legal_actions(), result


def test_corner_kick_grants_bishop_ray_moves_only_to_corner_knights():
    fen = "7k/8/8/8/8/8/8/1N2K2N w - - 0 1"
    auth = add_passive(authority_state(fen), "corner-kick")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "b1c2" in actions and "b1d3" in actions and "b1e4" in actions, sorted(actions)
    # The h1 Knight is also in a board-corner 2x2 region; its diagonal ray
    # should be available as well.
    assert "h1g2" in actions and "h1f3" in actions, sorted(actions)


def test_coronation_protects_promoted_queen_until_owners_next_turn_start():
    fen = "1r5k/P7/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "coronation")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "a7a8q")
    after_promotion = info(state)
    assert "a8:pi_white_a7:queen::moved=1" in after_promotion, after_promotion
    assert "coronationProtected=1" in after_promotion, after_promotion
    actions = action_map(state)
    assert "b8a8" not in actions, sorted(actions)
    apply_named(state, "h8h7")
    after_white_turn_starts = info(state)
    assert "coronationProtected=0" in after_white_turn_starts, after_white_turn_starts
    apply_named(state, "e1d1")
    assert "b8a8" in action_map(state), sorted(action_map(state))


def test_d4_prevents_opponent_landing_and_own_king_landing_but_not_allied_rook():
    fen_enemy = "7k/8/8/3r4/8/8/8/4K3 b - - 0 1"
    auth_enemy = add_passive(authority_state(fen_enemy), "d4", "white")
    state_enemy = load_game(fen_enemy, authority_state=auth_enemy).new_initial_state()
    assert "d5d4" not in action_map(state_enemy), sorted(action_map(state_enemy))

    fen_king = "7k/8/8/8/8/4K3/8/8 w - - 0 1"
    auth_king = add_passive(authority_state(fen_king), "d4", "white")
    state_king = load_game(fen_king, authority_state=auth_king).new_initial_state()
    assert "e3d4" not in action_map(state_king), sorted(action_map(state_king))

    fen_rook = "7k/8/8/8/4R3/8/8/4K3 w - - 0 1"
    auth_rook = add_passive(authority_state(fen_rook), "d4", "white")
    state_rook = load_game(fen_rook, authority_state=auth_rook).new_initial_state()
    assert "e4d4" in action_map(state_rook), sorted(action_map(state_rook))


def test_dutch_transforms_allied_rook_bishop_and_knight_to_bishop_mode_windmills():
    fen = "7k/8/8/8/8/8/8/RNB1K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "dutch")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    for square, pid in (("a1", "pi_white_a1"), ("b1", "pi_white_b1"), ("c1", "pi_white_c1")):
        piece_line = result.split(f"{square}:{pid}:", 1)[1].split("|", 1)[0]
        assert ":windmill:" in piece_line and ":windmillMode=bishop" in piece_line, result
    actions = action_map(state)
    assert "a1c3" in actions and "b1d2" not in actions and "c1a3" in actions, sorted(actions)



def test_native_acquisition_resolution_marker_prevents_replay_on_reimport():
    # A re-import carrying APPLIED inventory must not replay a completed
    # one-shot effect against pieces that appeared after the original grant.
    fen = "7k/8/8/8/8/8/1N6/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "conversion")
    auth["inventories"]["white"][0]["attributes"]["nativePassiveAcquisitionResolved"] = "conversion"
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "b2:pi_white_b2:knight" in result, result
    assert ":bishop" not in result.split("b2:pi_white_b2:knight", 1)[1].split("|", 1)[0], result

    fen_dutch = "7k/8/8/8/8/8/8/R3K3 w - - 0 1"
    auth_dutch = add_passive(authority_state(fen_dutch), "dutch")
    auth_dutch["inventories"]["white"][0]["attributes"]["nativePassiveAcquisitionResolved"] = "dutch"
    state_dutch = load_game(fen_dutch, authority_state=auth_dutch).new_initial_state()
    result_dutch = info(state_dutch)
    assert "a1:pi_white_a1:rook" in result_dutch, result_dutch
    dutch_piece = result_dutch.split("a1:pi_white_a1:", 1)[1].split("|", 1)[0]
    assert dutch_piece.startswith("rook::") and "windmillMode=bishop" not in dutch_piece, result_dutch


def run():
    tests = [
        test_calling_card_native_random_target_and_followup_removes_a_nonroyal,
        test_calling_card_followup_can_hit_the_last_remaining_native_king,
        test_calling_card_does_not_fallback_to_royal_while_an_immune_nonroyal_remains,
        test_chameleon_mutation_selects_up_to_three_distinct_allied_targets,
        test_chameleon_marked_piece_adopts_capture_victim_type,
        test_checker_native_acquisition_spawns_four_locked_checkers,
        test_citadel_native_acquisition_transforms_kingside_bishop_to_rook,
        test_clone_copies_conversion_and_executes_the_virtual_acquisition_natively,
        test_clone_records_failed_virtual_conversion_without_faking_a_grant,
        test_conversion_transforms_every_allied_knight_without_setting_moved,
        test_conversion_without_eligible_knights_is_a_resolved_noop,
        test_corner_kick_grants_bishop_ray_moves_only_to_corner_knights,
        test_coronation_protects_promoted_queen_until_owners_next_turn_start,
        test_d4_prevents_opponent_landing_and_own_king_landing_but_not_allied_rook,
        test_dutch_transforms_allied_rook_bishop_and_knight_to_bishop_mode_windmills,
        test_native_acquisition_resolution_marker_prevents_replay_on_reimport,
    ]
    for test in tests:
        test()
    return {"passed": len(tests), "tests": [t.__name__ for t in tests]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
