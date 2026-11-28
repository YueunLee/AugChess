#!/usr/bin/env python3
"""Native-owned ON_ACQUIRE + persistent gameplay tests for PASSIVE batch 03.

Every fixture starts from a pre-acquisition board and APPLIED inventory.  The
suite does not supply post-acquisition V19 state or perform V19 differential
comparisons.
"""
from __future__ import annotations

import hashlib

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"


def add_passive(auth: dict, card_id: str, owner: str = "white") -> dict:
    auth["profile"]["catalogHash"] = CATALOG_HASH
    instance_id = "ci1_" + hashlib.sha256(
        f"task40-native-acquisition:{card_id}:{owner}".encode()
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


def test_elephant_escape_native_acquisition_spawns_two_moved_alfils():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "elephant-escape")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a3:" in result and ":bishop:alfil:moved=1" in result, result
    assert "h3:" in result and ":bishop:alfil:moved=1" in result, result
    assert "origin=a3" in result and "origin=h3" in result, result


def test_elephant_escape_checker_opening_priority_displaces_alfils():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "elephant-escape")
    add_passive(auth, "checker")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    for square in ("a4", "h4"):
        assert f"{square}:" in result and ":bishop:alfil:moved=1" in result, result
    for square in ("a3", "b3", "g3", "h3"):
        assert f"{square}:" in result and ":checker:moved=1" in result, result


def test_elephant_escape_clone_relocates_blocked_summons_without_snapshot():
    # Clone grants the copied passive to the Clone owner (White), so occupy
    # White's fixed a3/h3 spawn cells with enemy pieces and require native
    # nearest-cell placement from pre-acquisition state.
    fen = "7k/8/8/8/8/r6r/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "clone", "white")
    add_passive(auth, "elephant-escape", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    alfil_rows = [x for x in result.split("|") if ":alfil:" in x]
    # Two original Black summons plus two White Clone summons.
    assert len(alfil_rows) == 4, result
    assert all(":pi1_" in x for x in alfil_rows), alfil_rows
    assert '"grantedCardIds":["elephant-escape"]' in result, result
    assert "a3:pi_black_a3:rook" in result and "h3:pi_black_h3:rook" in result, result
    assert any(x.startswith("a4:") and ":alfil:" in x for x in alfil_rows), alfil_rows
    assert any(x.startswith("h4:") and ":alfil:" in x for x in alfil_rows), alfil_rows
    assert any(x.startswith("a6:") and ":alfil:" in x for x in alfil_rows), alfil_rows
    assert any(x.startswith("h6:") and ":alfil:" in x for x in alfil_rows), alfil_rows


def test_false_start_moves_allied_columns_atomically_two_ranks():
    fen = "7k/8/8/8/8/8/P6P/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "false-start")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a4:pi_white_a2:pawn" in result, result
    assert "a3:pi_white_a1:rook" in result, result
    assert "h4:pi_white_h2:pawn" in result, result
    assert "e3:pi_white_e1:king" in result, result


def test_false_start_preserves_large_body_anchor_and_footprint_metadata():
    fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen)
    add_passive(auth, "false-start")
    rook_id = auth["board"]["pieceIds"][6][0]
    assert rook_id in auth["pieces"] and auth["pieces"][rook_id]["baseType"] == "rook"
    rook = auth["pieces"][rook_id]
    rook["typeOverride"] = "big-rook"
    rook["attributes"].update({
        "largeAnchor": "a2", "largeStorageCell": 0, "largeMissingCells": [],
        "largeFootprint": ["a2", "b2", "a1", "b1"],
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert f"a4:{rook_id}:rook:big-rook" in result, result
    assert "largeAnchor=a4" in result, result
    assert "footprint=a4,b4,a3,b3," in result, result
    assert result.count(rook_id) == 1, result


def test_ghost_native_acquisition_marks_allied_pawns_and_allows_ray_transparency():
    fen = "r6k/8/8/8/8/P7/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "ghost")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a3:pi_white_a3:pawn" in result, result
    assert "a1a8" in action_map(state), sorted(action_map(state))


def test_guard_transforms_pawn_in_any_allied_king_role_file():
    fen = "7k/8/8/8/8/8/4P3/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "guard")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "e2:pi_white_e2:pawn:guard:moved=1" in result, result
    assert "e2e3" in action_map(state), sorted(action_map(state))


def test_frontline_response_blocks_orthogonal_capture_of_rook_in_own_half():
    fen = "7k/8/8/8/r3R3/8/8/4K3 b - - 0 1"
    auth = add_passive(authority_state(fen), "frontline-response", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "e4:pi_white_e4:rook" in result, result
    assert "a4e4" not in action_map(state), sorted(action_map(state))


def test_encouragement_protects_allies_manhattan_one_from_king():
    fen = "7k/8/8/8/8/4r3/4R3/4K3 b - - 0 1"
    auth = add_passive(authority_state(fen), "encouragement", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "e3e2" not in action_map(state), sorted(action_map(state))


def test_fianchetto_prevents_pawn_family_from_entering_bishop_diagonal():
    fen = "b6k/8/2r5/1P6/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "fianchetto", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "b5c6" not in action_map(state), sorted(action_map(state))


def test_exhaustion_blocks_fourth_consecutive_direct_move_by_same_piece():
    fen = "r6k/8/8/8/8/8/4R3/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "exhaustion", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    for white_move, black_move in (
        ("e2e3", "a8a7"),
        ("e3e4", "a7a6"),
        ("e4e5", "a6a5"),
    ):
        apply_named(state, white_move)
        apply_named(state, black_move)
    actions = action_map(state)
    assert "e5e6" not in actions, sorted(actions)
    assert "a1" not in actions, sorted(actions)


def test_file_surge_forces_second_move_by_edge_landing_knight():
    fen = "7k/8/8/8/8/8/8/1N2K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "file-surge")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "b1a3")
    assert state.current_player() == 0, info(state)
    actions = action_map(state)
    assert actions and all(name.startswith("a3") for name in actions), sorted(actions)
    apply_named(state, "a3b5")
    assert state.current_player() == 1, info(state)


def test_file_surge_resumes_after_capture_chance_chain():
    # White owns both File Surge and Calling Card. The only non-royal,
    # non-Pawn black target is the Rook on a3, so the acquisition mark is
    # deterministic. Capturing it with b1-a3 opens Calling Card's delayed
    # random removal of the remaining black Pawn on h4. File Surge must stay
    # pending through that chance and then restore White's forced second move.
    fen = "6k1/8/8/8/7p/r7/8/1N2K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "file-surge", "white")
    add_passive(auth, "calling-card", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    # Only one eligible black non-Pawn target exists, so acquisition marks
    # it deterministically without opening an acquisition chance node.
    assert not state.is_chance_node(), info(state)
    assert "a3:pi_black_a3:rook" in info(state), info(state)
    assert "callingCard=1" in info(state).split("a3:pi_black_a3:", 1)[1].split("|", 1)[0], info(state)
    apply_named(state, "b1a3")
    assert state.is_chance_node(), info(state)
    assert state.current_player() == -1
    assert len(state.chance_outcomes()) == 1, state.chance_outcomes()
    state.apply_action(state.chance_outcomes()[0][0])
    assert "h4:pi_black_h4" not in info(state), info(state)
    assert state.current_player() == 0, info(state)
    actions = action_map(state)
    assert actions and all(name.startswith("a3") for name in actions), sorted(actions)
    apply_named(state, "a3c4")
    assert state.current_player() == 1, info(state)


def test_grudge_randomly_marks_one_eligible_piece_and_transfers_loss_on_capture():
    fen = "7k/8/8/4q3/3B4/8/8/K7 b - - 0 1"
    auth = add_passive(authority_state(fen), "grudge", "white")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "d4:pi_white_d4:bishop" in result, result
    apply_named(state, "e5d4")
    after = info(state)
    apply_named(state, "a1b1")
    black_actions = action_map(state)
    assert "d4d5" in black_actions and "d4e5" not in black_actions, sorted(black_actions)


def test_task40_acquisition_effects_are_idempotent_on_state_reimport():
    fen = "7k/8/8/8/8/8/P6P/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "false-start")
    game = load_game(fen, authority_state=auth)
    first = game.new_initial_state()
    snapshot = first.serialize()
    second = game.deserialize_state(snapshot)
    result = info(second)
    assert result.count("pi_white_a2") == 1, result
    assert "a4:pi_white_a2:pawn" in result, result
    assert second.serialize() == snapshot




def test_ghost_transparency_uses_clockwork_neighbor_condition():
    fen = "r6k/8/8/8/8/P7/8/RN2K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "ghost")
    rook_id = auth["board"]["pieceIds"][7][0]
    rook = auth["pieces"][rook_id]
    rook["typeOverride"] = "clockwork"
    rook["attributes"].update({"moved": True})
    state = load_game(fen, authority_state=auth).new_initial_state()
    # The adjacent Knight activates Clockwork's ranged classification; the
    # Ghost Pawn on a3 is then transparent to its ray attack on a8.
    assert "a1a8" in action_map(state), sorted(action_map(state))


def test_exhaustion_king_move_resets_the_consecutive_piece_streak():
    fen = "r6k/8/8/8/8/8/4R3/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "exhaustion", "black")
    state = load_game(fen, authority_state=auth).new_initial_state()
    for white_move, black_move in (
        ("e2e3", "a8a7"),
        ("e3e4", "a7a6"),
        ("e4e5", "a6a5"),
    ):
        apply_named(state, white_move)
        apply_named(state, black_move)
    # King moves are exempt from the fourth-move prohibition but still
    # replace the last-moved identity in V19's exhaustion streak.
    apply_named(state, "e1d1")
    apply_named(state, "a5a4")
    assert "e5e6" in action_map(state), sorted(action_map(state))


def test_grudge_queen_capture_removes_only_orthogonal_and_diagonal_components():
    # In the pinned V19 movement mask, a Queen contributes bits 1|2 (mask 3),
    # not the Amazon/Prime-Minister 1|2|4 mask. A captured Grudge Queen must
    # therefore leave the capturing Amazon's Knight component available.
    fen = "7k/8/8/4q3/4Q3/8/8/K7 b - - 0 1"
    auth = add_passive(authority_state(fen), "grudge", "white")
    amazon_id = auth["board"]["pieceIds"][3][4]
    auth["pieces"][amazon_id]["typeOverride"] = "amazon"
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert "e4:pi_white_e4:queen" in info(state), info(state)
    apply_named(state, "e5e4")
    apply_named(state, "a1a2")
    assert "e4c5" in action_map(state), sorted(action_map(state))


def test_ghost_transparency_uses_trickster_queen_default_profile():
    fen = "r6k/8/8/8/8/P7/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "ghost")
    rook_id = auth["board"]["pieceIds"][7][0]
    trickster = auth["pieces"][rook_id]
    trickster["typeOverride"] = "trickster"
    trickster["attributes"].pop("tricksterMoveType", None)
    state = load_game(fen, authority_state=auth).new_initial_state()
    # V19 defaults an unconfigured Trickster to Queen movement; the friendly
    # Ghost Pawn on a3 must therefore be transparent to the a1-a8 ray.
    assert "a1a8" in action_map(state), sorted(action_map(state))
