#!/usr/bin/env python3
"""Targeted V19 oracle tests for the native card-action executor vertical slice."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_death_squad_action_oracle.json"
EXCLUDED = [
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup",
    "portal-gun", "premove",
]
DEATH_SQUAD_MULTISELECT_HASHES = [
    "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY",
    "RwuA-UM13lt5Yq69JE_JrNx7I7odMTY0acAYKUYX_4k",
    "OuUau4szSDppPTaqi0UAdmma0UxxzNnIvhnYSXnVIhE",
    "DoGa0fTqpdfZn6-HiJAix4CdRbt1iZyljenrHg2uPoc",
    "VR0S31GY4azrMCXMEsXRTUkQuvHG-f-V-b2EIlXsavE",
    "7nvMhDHGVsqWYsjzhSEpKJ-vBNmMBK8YNZzOKzYGgxM",
    "7jDAE9j5MkG0N1smmpcluZvLDTVjP8QuahqyChZ8Wd4",
    "eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8",
]


def square_index(name: str) -> int:
    return (8 - int(name[1])) * 8 + (ord(name[0]) - ord("a"))


def card_action_string(card_instance_id: str, squares: list[str]) -> str:
    return f"card_action:death-squad:{card_instance_id}:{','.join(squares)}"


def action_map(state):
    return {state.action_to_string(action): action for action in state.legal_actions()}


def check_converted_piece(info: str, entry: dict, card_instance_id: str) -> None:
    square = entry["square"]
    piece_id = entry["id"]
    expected = (
        f"|{square}:{piece_id}:pawn:fanatic:moved=0:heraldJumpUnlocked=0:"
        f"regencyHeir=0:windmillMode=:freshNoCaptureUntilPly=2:"
        f"transformationSourceCardInstanceId={card_instance_id}:"
        "transformationSourceType=fanatic"
    )
    assert expected in info, (square, piece_id, expected, info)


def test_exact_v19_candidate_enumeration(fixture: dict) -> dict:
    game = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"])
    state = game.new_initial_state()
    strings = [state.action_to_string(a) for a in state.legal_actions()]
    native_card_actions = [x for x in strings if x.startswith("card_action:")]
    expected = [card_action_string(fixture["cardInstanceId"], xs) for xs in fixture["candidates"]]
    assert native_card_actions == expected
    assert len(native_card_actions) == 400
    assert len(strings) == 420  # 20 ordinary moves + 400 card candidates.
    assert game.num_distinct_actions() == 2000
    assert game.information_state_tensor_size() == 36501

    # The local action slot is paired with the candidate feature row at the
    # exact same position; the network can distinguish each selected square.
    tensor = state.information_state_tensor(0)
    board_stride = 12 + 79 + 77 + 5 + 1
    candidate_offset = 64 * board_stride + 1364 + 1
    action_text = card_action_string(fixture["cardInstanceId"], ["a2", "b2", "c2"])
    action_index = strings.index(action_text)
    row = tensor[candidate_offset + action_index * 12 : candidate_offset + (action_index + 1) * 12]
    expected_square_features = [square_index(x) / 63 for x in ["a2", "b2", "c2"]]
    assert abs(row[0] - 1.0) < 1e-7 and abs(row[1] - 1.0) < 1e-7
    assert abs(row[2] - 1.0/6.0) < 1e-7 and abs(row[3] - 1.0) < 1e-7
    for i, expected_value in enumerate(expected_square_features):
        assert abs(row[4+i] - expected_value) < 1e-7
    assert abs(row[8] - 1.0) < 1e-7 and abs(row[9] - 1.0) < 1e-7 and abs(row[11] - 1.0) < 1e-7

    return {
        "status": "PASS",
        "ordinary_moves": len(strings) - len(native_card_actions),
        "death_squad_candidates": len(native_card_actions),
        "total_legal_actions": len(strings),
        "candidate_order_exact_match": True,
    }


def test_source_representative_transitions(fixture: dict) -> dict:
    game = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"])
    original = game.new_initial_state()
    original_fen = original.to_string()
    card_id = fixture["cardInstanceId"]
    tested = []

    for source_result in fixture["sourceResults"]:
        squares = source_result["squares"]
        expected_action = card_action_string(card_id, squares)
        actions = action_map(original)
        assert expected_action in actions
        child = original.child(actions[expected_action])

        # Death Squad preserves the acting player's turn and does not move the board.
        assert child.current_player() == 0
        assert child.to_string() == original_fen

        info = child.information_state_string(0)
        assert f"|card=white:death-squad:{card_id}:CONSUMED:uses=0:usedAtPly=0:draftNextUseRulesVersion=1:acquiredPhase=END:developerGranted=1" in info
        assert "card_action:" not in "\n".join(child.action_to_string(a) for a in child.legal_actions())

        for converted in source_result["converted"]:
            check_converted_piece(info, converted, card_id)

        # The model tensor includes the per-piece fresh-transform lock.
        tensor = child.information_state_tensor(0)
        board_stride = 12 + 79 + 77 + 5 + 1
        fresh_channel = 12 + 79 + 10
        for converted in source_result["converted"]:
            idx = square_index(converted["square"])
            assert abs(tensor[idx * board_stride + fresh_channel] - 1.0) < 1e-7

        tested.append({"selection": squares, "converted_count": len(squares), "status": "PASS"})

    return {"status": "PASS", "representative_transitions": tested}


def test_fresh_transform_lock_expires_by_ply(fixture: dict) -> dict:
    game = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"])
    state = game.new_initial_state()
    amap = action_map(state)
    card_action = card_action_string(fixture["cardInstanceId"], ["a2"])
    state = state.child(amap[card_action])

    tensor = state.information_state_tensor(0)
    board_stride = 174
    fresh_channel = 101
    a2 = square_index("a2")
    assert abs(tensor[a2 * board_stride + fresh_channel] - 1.0) < 1e-7

    # The transformed Fanatic gets its ordinary one-/two-step forward moves.
    moves = action_map(state)
    assert "a2a3" in moves and "a2a4" in moves
    state = state.child(moves["a2a3"])
    assert state.current_player() == 1

    black_moves = action_map(state)
    assert "a7a5" in black_moves
    state = state.child(black_moves["a7a5"])
    assert state.current_player() == 0

    tensor_after_expiry = state.information_state_tensor(0)
    a3 = square_index("a3")
    assert abs(tensor_after_expiry[a3 * board_stride + fresh_channel]) < 1e-7
    info = state.information_state_string(0)
    assert "freshNoCaptureUntilPly=2" in info  # Original timestamp is retained.

    # At ply 2 the transformed Fanatic may capture forward on its two-step
    # move (a4 is empty; the black pawn has advanced from a7 to a5).
    expired_moves = action_map(state)
    assert "a3a5" in expired_moves
    captured = state.child(expired_moves["a3a5"])
    assert captured.current_player() == 1
    assert captured.to_string().split()[0].split("/")[3][0] != "p"  # a5 is now occupied by white Fanatic.
    return {"status": "PASS", "fresh_until_ply": 2, "expired_at_current_ply": 2,
            "fanatic_capture_after_expiry": "a3a5 PASS"}


def test_clone_and_local_action_mapping(fixture: dict) -> dict:
    game = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"])
    state = game.new_initial_state()
    clone = state.clone()
    assert clone.legal_actions() == state.legal_actions()
    assert clone.information_state_tensor(0) == state.information_state_tensor(0)
    assert [clone.action_to_string(a) for a in clone.legal_actions()] == [
        state.action_to_string(a) for a in state.legal_actions()
    ]
    return {"status": "PASS", "clone_candidate_order_preserved": True}


def test_excluded_cards_fail_closed(fixture: dict) -> dict:
    tested = []
    for excluded in EXCLUDED:
        authority = copy.deepcopy(fixture["authority_state_json"])
        card = authority["inventories"]["white"][0]
        card["cardId"] = excluded
        card["cardInstanceId"] = f"excluded-test-{excluded}"
        try:
            game = load_game(fen=fixture["fen"], authority_state=authority)
            game.new_initial_state()
        except Exception as exc:  # OpenSpiel wraps native exceptions as SpielError.
            message = str(exc)
            assert "AI_CARD_EXCLUSION_VIOLATION" in message or "NATIVE" in message or "supported" in message.lower(), (excluded, message)
            tested.append({"card": excluded, "status": "BLOCKED"})
        else:
            raise AssertionError(f"excluded card was not blocked: {excluded}")
    return {"status": "PASS", "excluded_cards": tested}


def test_unsupported_card_fails_closed(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["inventories"]["white"][0]["cardId"] = "hypothetical-unported-card"
    authority["inventories"]["white"][0]["cardInstanceId"] = "unported-card-instance"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_CARD_ACTION_HANDLER" in str(exc) or "UNSUPPORTED_NATIVE" in str(exc), str(exc)
    else:
        raise AssertionError("unported card unexpectedly entered the legal action set")
    return {"status": "PASS", "unported_card_blocked": True}


def test_multiple_card_instances_and_candidate_slot_features(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    template = authority["inventories"]["white"][0]
    authority["inventories"]["white"] = []
    for slot in range(4):
        card = copy.deepcopy(template)
        card["cardInstanceId"] = f"death-squad-slot-{slot}"
        authority["inventories"]["white"].append(card)
    game = load_game(fen=fixture["fen"], authority_state=authority)
    state = game.new_initial_state()
    legal = state.legal_actions()
    strings = [state.action_to_string(a) for a in legal]
    card_indices = [i for i, text in enumerate(strings) if text.startswith("card_action:")]
    assert len(card_indices) == 1600
    assert len(strings) == 1620

    tensor = state.information_state_tensor(0)
    board_size = 64 * (12 + 79 + 77 + 5 + 1)
    meta_offset = board_size
    card_meta = meta_offset + 80
    assert abs(tensor[card_meta + 0] - 4 / 6) < 1e-7
    assert abs(tensor[card_meta + 1] - 4 / 6) < 1e-7
    assert abs(tensor[card_meta + 3] - 4 / 18) < 1e-7

    candidate_offset = board_size + 1364 + 1
    first_for_slot = {}
    for index in card_indices:
        text = strings[index]
        instance = text.split(":")[2]
        first_for_slot.setdefault(instance, index)
    assert len(first_for_slot) == 4
    for slot, instance in enumerate(first_for_slot):
        index = first_for_slot[instance]
        candidate_slot_feature = tensor[candidate_offset + index * 12 + 2]
        assert abs(candidate_slot_feature - ((slot + 1) / 6)) < 1e-7

    return {"status": "PASS", "card_instances": 4, "card_candidates": 1600,
            "total_legal_actions": 1620, "inventory_slot_features": "PASS"}


def test_action_cap_overflow_fails_without_truncation(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    template = authority["inventories"]["white"][0]
    authority["inventories"]["white"] = []
    for slot in range(5):
        card = copy.deepcopy(template)
        card["cardInstanceId"] = f"death-squad-overflow-{slot}"
        authority["inventories"]["white"].append(card)
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception as exc:
        assert "ACTION_SPACE_OVERFLOW" in str(exc), str(exc)
    else:
        raise AssertionError("2,020 legal actions were not rejected")
    return {"status": "PASS", "observed_untruncated_total": 2020, "cap": 2000}


def test_all_source_multiselect_catalog_hashes(fixture: dict) -> dict:
    verified = []
    for catalog_hash in DEATH_SQUAD_MULTISELECT_HASHES:
        authority = copy.deepcopy(fixture["authority_state_json"])
        authority["profile"]["catalogHash"] = catalog_hash
        state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
        card_count = sum(
            state.action_to_string(action).startswith("card_action:")
            for action in state.legal_actions()
        )
        assert card_count == 400, (catalog_hash, card_count)
        verified.append(catalog_hash)
    return {"status": "PASS", "source_multiselect_hashes": len(verified)}


def test_bad_catalog_contract_fails_closed(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["profile"]["catalogHash"] = "unknown-catalog-hash"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_DEATH_SQUAD_CATALOG_CONTRACT" in str(exc), str(exc)
    else:
        raise AssertionError("unsupported catalog contract unexpectedly accepted")
    return {"status": "PASS", "unsupported_catalog_blocked": True}


def main() -> None:
    fixture = json.loads(ORACLE.read_text())
    results = {
        "source": {
            "source_file": "src/engine-v19-source.js",
            "source_sha256": "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61",
            "catalog_hash": fixture["catalogHash"],
            "card": "death-squad",
        },
        "tests": {
            "exact_v19_candidate_enumeration": test_exact_v19_candidate_enumeration(fixture),
            "source_representative_transitions": test_source_representative_transitions(fixture),
            "fresh_transform_lock_expires_by_ply": test_fresh_transform_lock_expires_by_ply(fixture),
            "clone_and_local_action_mapping": test_clone_and_local_action_mapping(fixture),
            "excluded_cards_fail_closed": test_excluded_cards_fail_closed(fixture),
            "unsupported_card_fail_closed": test_unsupported_card_fails_closed(fixture),
            "multiple_card_instances_and_candidate_slot_features": test_multiple_card_instances_and_candidate_slot_features(fixture),
            "action_cap_overflow_fails_without_truncation": test_action_cap_overflow_fails_without_truncation(fixture),
            "all_source_multiselect_catalog_hashes": test_all_source_multiselect_catalog_hashes(fixture),
            "bad_catalog_contract_fail_closed": test_bad_catalog_contract_fails_closed(fixture),
        },
    }
    results["overall"] = "PASS"
    output = HERE / "native_card_action_targeted_results.json"
    output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
