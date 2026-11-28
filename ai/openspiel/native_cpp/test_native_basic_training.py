#!/usr/bin/env python3
"""Differential tests for the V19 Basic Training card and granted pawn moves."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_basic_training_action_oracle.json"
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
SOURCE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
EXCLUDED = [
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup",
    "portal-gun", "premove",
]
BOARD_STRIDE = 174
BOARD_SIZE = 64 * BOARD_STRIDE
META_SIZE = 1364
CANDIDATE_OFFSET = BOARD_SIZE + META_SIZE + 1
TENSOR_SIZE = CANDIDATE_OFFSET + 2000 * 12
STATUS_CHANNEL = 12 + 32
CARD_TOKEN = 13.0


def sq_index(name: str) -> int:
    return (8 - int(name[1])) * 8 + ord(name[0]) - ord("a")


def action_text(card_id: str, instance_id: str, square: str) -> str:
    return f"card_action:{card_id}:{instance_id}:{square}"


def action_strings(state) -> list[str]:
    return [state.action_to_string(action) for action in state.legal_actions()]


def test_source_candidates_and_features(oracle: dict) -> dict:
    expected_candidates = oracle["candidates"]
    assert expected_candidates == ["a3", "c3", "f3"]
    summaries = {}
    for square, fixture in oracle["scenarios"].items():
        if square == "black-c6":
            continue
        state = load_game(
            fen=fixture["fen"], authority_state=fixture["authority_state_json"]
        ).new_initial_state()
        strings = action_strings(state)
        expected = [
            action_text("basic-training", fixture["cardInstanceId"], target)
            for target in expected_candidates
        ]
        actual = [item for item in strings if item.startswith("card_action:basic-training:")]
        assert actual == expected, (square, actual, expected)
        assert len(actual) == 3
        assert len(strings) == 30
        assert state.get_game().information_state_tensor_size() == TENSOR_SIZE
        tensor = state.information_state_tensor(0)
        assert len(tensor) == TENSOR_SIZE

        for expected_action, target in zip(expected, expected_candidates):
            idx = strings.index(expected_action)
            row = tensor[CANDIDATE_OFFSET + idx * 12:CANDIDATE_OFFSET + (idx + 1) * 12]
            assert abs(row[0] - 1.0) < 1e-7
            assert abs(row[1] - CARD_TOKEN) < 1e-7
            assert abs(row[2] - 1.0 / 6.0) < 1e-7
            assert abs(row[3] - 1.0 / 3.0) < 1e-7
            assert abs(row[4] - sq_index(target) / 63.0) < 1e-7
            assert abs(row[7]) < 1e-7
            assert abs(row[8] - 1.0) < 1e-7
            assert abs(row[9] - 1.0) < 1e-7
            assert abs(row[11] - 1.0) < 1e-7

        inventory = tensor[BOARD_SIZE + 208:BOARD_SIZE + 213]
        assert abs(inventory[0] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[1] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[2]) < 1e-7
        assert abs(inventory[3] - 1.0 / 18.0) < 1e-7
        assert abs(inventory[4]) < 1e-7
        summaries[square] = {"candidate_count": len(actual), "native_legal_actions": len(strings)}
    return {"status": "PASS", "candidates": expected_candidates, "scenarios": summaries,
            "tensor_size": TENSOR_SIZE}


def test_effect_and_full_granted_move_set(oracle: dict) -> dict:
    verified = {}
    expected_piece_channels = {"a3": 3, "c3": 1, "f3": 2}
    for square, fixture in oracle["scenarios"].items():
        if square == "black-c6":
            continue
        root = load_game(
            fen=fixture["fen"], authority_state=fixture["authority_state_json"]
        ).new_initial_state()
        strings = action_strings(root)
        selected_action = action_text("basic-training", fixture["cardInstanceId"], square)
        assert selected_action in strings
        child = root.child(strings.index(selected_action))
        assert child.to_string() == fixture["fen"]  # The card changes no board square.
        assert child.current_player() == 0  # PRESERVE_TURN.

        info = child.information_state_string(0)
        assert f"|card=white:basic-training:{fixture['cardInstanceId']}:CONSUMED:uses=0:" in info
        assert f"|{square}:{fixture['pieceId']}:" in info
        assert ":basicTraining=1:" in info
        assert ":statuses=" not in info  # statuses are represented explicitly by basicTraining.
        assert fixture["pieceAfter"]["statuses"] == ["basic-training"]
        assert fixture["cardAfter"]["status"] == "CONSUMED"
        assert fixture["cardAfter"]["usesRemaining"] == 0
        assert fixture["appliedEffect"] == "basic_training"
        assert fixture["appliedTurn"] == "white"

        tensor = child.information_state_tensor(0)
        board_offset = sq_index(square) * BOARD_STRIDE
        assert abs(tensor[board_offset + STATUS_CHANNEL] - 1.0) < 1e-7
        assert abs(tensor[board_offset + 12 + expected_piece_channels[square]] - 1.0) < 1e-7
        inventory = tensor[BOARD_SIZE + 208:BOARD_SIZE + 213]
        assert abs(inventory[0] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[1]) < 1e-7
        assert abs(inventory[2] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[3]) < 1e-7
        assert abs(inventory[4] - 1.0) < 1e-7

        # Compare the entire Native legal-move set originating at this piece
        # against V19 CanonicalMoveQuerySnapshot, not just the new pawn moves.
        native_targets = sorted(
            action[2:4] for action in action_strings(child)
            if len(action) >= 4 and action[:2] == square and action[2:4] in {
                f"{file}{rank}" for file in "abcdefgh" for rank in "12345678"
            }
        )
        source_targets = sorted(move["to"] for move in fixture["moves"])
        assert native_targets == source_targets, (square, native_targets, source_targets)

        # Candidate features also distinguish captures from quiet added moves.
        child_strings = action_strings(child)
        source_capture = {move["to"]: move["capture"] for move in fixture["moves"]}
        for target, is_capture in source_capture.items():
            move_text = square + target
            idx = child_strings.index(move_text)
            offset = CANDIDATE_OFFSET + idx * 12
            capture_feature = tensor[offset + 4]
            assert (capture_feature > 0.0) == bool(is_capture), (square, target, capture_feature, is_capture)

        # Basic Training is a one-step ability, not the pawn's double-step or
        # en-passant rule. For the Knight fixture, c4 is allowed but c5 is not.
        if square == "c3":
            assert "c4" in native_targets
            assert "c5" not in native_targets

        clone = child.clone()
        assert action_strings(clone) == child_strings
        assert clone.information_state_tensor(0) == tensor
        verified[square] = {
            "source_move_count": len(source_targets),
            "native_move_count": len(native_targets),
            "exact_move_set": "PASS",
            "status_feature": "PASS",
            "inventory_features": "PASS",
        }
    return {"status": "PASS", "scenarios": verified, "source_native_moves_compared": 27}


def test_black_direction_and_capture(oracle: dict) -> dict:
    fixture = oracle["scenarios"]["black-c6"]
    assert oracle["blackCandidates"] == ["c6"]
    root = load_game(
        fen=fixture["fen"], authority_state=fixture["authority_state_json"]
    ).new_initial_state()
    strings = action_strings(root)
    selected_action = action_text("basic-training", fixture["cardInstanceId"], "c6")
    assert selected_action in strings
    child = root.child(strings.index(selected_action))
    assert child.current_player() == 1  # Black PRESERVE_TURN.
    assert f"|card=black:basic-training:{fixture['cardInstanceId']}:CONSUMED:uses=0:" in child.information_state_string(1)
    assert ":basicTraining=1:" in child.information_state_string(1)

    native_targets = sorted(
        action[2:4] for action in action_strings(child)
        if len(action) >= 4 and action[:2] == "c6" and action[2:4] in {
            f"{file}{rank}" for file in "abcdefgh" for rank in "12345678"
        }
    )
    source_targets = sorted(move["to"] for move in fixture["moves"])
    assert native_targets == source_targets, (native_targets, source_targets)
    assert "c5" in native_targets  # Black's forward quiet step.
    assert "d5" in native_targets  # Black's forward diagonal capture.
    assert "c7" not in native_targets  # Not the whiteward direction.
    tensor = child.information_state_tensor(1)
    board_offset = sq_index("c6") * BOARD_STRIDE
    assert abs(tensor[board_offset + STATUS_CHANNEL] - 1.0) < 1e-7
    black_inventory = tensor[BOARD_SIZE + 213:BOARD_SIZE + 218]
    assert abs(black_inventory[0] - 1.0 / 6.0) < 1e-7
    assert abs(black_inventory[1]) < 1e-7
    assert abs(black_inventory[2] - 1.0 / 6.0) < 1e-7

    child_strings = action_strings(child)
    source_capture = {move["to"]: move["capture"] for move in fixture["moves"]}
    for target, is_capture in source_capture.items():
        idx = child_strings.index("c6" + target)
        offset = CANDIDATE_OFFSET + idx * 12
        capture_feature = tensor[offset + 4]
        assert (capture_feature > 0.0) == bool(is_capture), (target, capture_feature, is_capture)
    return {"status": "PASS", "source_move_count": len(source_targets),
            "native_move_count": len(native_targets), "exact_move_set": "PASS",
            "black_forward_quiet": "c5", "black_forward_capture": "d5"}


def test_guard_target_capture_restriction(oracle: dict) -> dict:
    fixture = oracle["scenarios"]["c3"]["guardTargetCase"]
    root = load_game(
        fen=fixture["fen"], authority_state=fixture["authority_state_json"]
    ).new_initial_state()
    strings = action_strings(root)
    selected_action = action_text("basic-training", fixture["cardInstanceId"], "c3")
    assert selected_action in strings
    child = root.child(strings.index(selected_action))
    native_targets = sorted(
        action[2:4] for action in action_strings(child)
        if len(action) >= 4 and action[:2] == "c3" and action[2:4] in {
            f"{file}{rank}" for file in "abcdefgh" for rank in "12345678"
        }
    )
    source_targets = sorted(move["to"] for move in fixture["moves"])
    assert native_targets == source_targets, (native_targets, source_targets)
    assert "d4" not in native_targets  # V19 forbids captures of guard-like targets.
    return {"status": "PASS", "source_move_count": len(source_targets),
            "native_move_count": len(native_targets), "guard_capture_blocked": True,
            "exact_move_set": "PASS"}


def test_fresh_capture_lock(oracle: dict) -> dict:
    fixture = oracle["scenarios"]["c3"]["freshCaptureLockCase"]
    root = load_game(
        fen=fixture["fen"], authority_state=fixture["authority_state_json"]
    ).new_initial_state()
    strings = action_strings(root)
    selected_action = action_text("basic-training", fixture["cardInstanceId"], "c3")
    assert selected_action in strings
    child = root.child(strings.index(selected_action))
    native_targets = sorted(
        action[2:4] for action in action_strings(child)
        if len(action) >= 4 and action[:2] == "c3" and action[2:4] in {
            f"{file}{rank}" for file in "abcdefgh" for rank in "12345678"
        }
    )
    source_targets = sorted(move["to"] for move in fixture["moves"])
    assert native_targets == source_targets, (native_targets, source_targets)
    assert all(not move["capture"] for move in fixture["moves"])
    return {"status": "PASS", "source_move_count": len(source_targets),
            "native_move_count": len(native_targets), "all_captures_blocked": True,
            "exact_move_set": "PASS"}


def test_multiple_instances_and_fail_closed(oracle: dict) -> dict:
    fixture = oracle["scenarios"]["c3"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    second = copy.deepcopy(authority["inventories"]["white"][0])
    second["cardInstanceId"] = "ci1_basic_training_second_instance"
    authority["inventories"]["white"].append(second)
    state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    strings = action_strings(state)
    actions = [s for s in strings if s.startswith("card_action:basic-training:")]
    expected = [action_text("basic-training", authority["inventories"]["white"][0]["cardInstanceId"], x)
                for x in oracle["candidates"]]
    expected += [action_text("basic-training", second["cardInstanceId"], x)
                 for x in oracle["candidates"]]
    assert actions == expected
    tensor = state.information_state_tensor(0)
    inventory = tensor[BOARD_SIZE + 208:BOARD_SIZE + 213]
    assert abs(inventory[0] - 2.0 / 6.0) < 1e-7
    assert abs(inventory[1] - 2.0 / 6.0) < 1e-7
    assert abs(inventory[3] - 2.0 / 18.0) < 1e-7
    assert len(state.clone().legal_actions()) == len(state.legal_actions())

    unsupported_catalog = copy.deepcopy(fixture["authority_state_json"])
    unsupported_catalog["profile"]["catalogHash"] = "unknown-basic-training-catalog"
    try:
        load_game(fen=fixture["fen"], authority_state=unsupported_catalog).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_BASIC_TRAINING_CATALOG_CONTRACT" in str(exc)
    else:
        raise AssertionError("unsupported Basic Training catalog was accepted")

    # Recruiter is an eligible V19 target, but its restricted-capture bypass
    # is not implemented here. Reject the whole state rather than omitting it.
    unsupported_recruiter = copy.deepcopy(fixture["authority_state_json"])
    piece_id = unsupported_recruiter["board"]["pieceIds"][5][0]
    assert piece_id
    unsupported_recruiter["pieces"][piece_id]["typeOverride"] = "recruiter"
    try:
        load_game(fen=fixture["fen"], authority_state=unsupported_recruiter).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_BASIC_TRAINING_TARGET_MOVEMENT: recruiter" in str(exc)
    else:
        raise AssertionError("unsupported recruiter training target was silently omitted")

    # Paladin is V19-eligible but its ordinary capture prohibition needs a
    # separate source-aware movement handler. Keep the entire state closed.
    unsupported_paladin = copy.deepcopy(fixture["authority_state_json"])
    paladin_id = unsupported_paladin["board"]["pieceIds"][5][0]
    unsupported_paladin["pieces"][paladin_id]["typeOverride"] = "paladin"
    try:
        load_game(fen=fixture["fen"], authority_state=unsupported_paladin).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_BASIC_TRAINING_TARGET_MOVEMENT: paladin" in str(exc)
    else:
        raise AssertionError("unsupported paladin training target was silently omitted")

    excluded = []
    for card_id in EXCLUDED:
        test_authority = copy.deepcopy(fixture["authority_state_json"])
        card = test_authority["inventories"]["white"][0]
        card["cardId"] = card_id
        card["cardInstanceId"] = f"excluded-{card_id}"
        try:
            load_game(fen=fixture["fen"], authority_state=test_authority).new_initial_state()
        except Exception:
            excluded.append(card_id)
        else:
            raise AssertionError(f"AI-excluded card accepted: {card_id}")
    return {"status": "PASS", "two_instances": len(actions),
            "unsupported_catalog_blocked": True, "unsupported_recruiter_blocked": True,
            "unsupported_paladin_blocked": True,
            "six_ai_exclusions_blocked": excluded}


def main() -> None:
    oracle = json.loads(ORACLE.read_text())
    assert oracle["sourceSha256"] == SOURCE_SHA256
    # This fixture uses a clean V19 editor authority state, with unrelated
    # default global effects and triggers removed as in prior source oracles.
    assert all(s["authority_state_json"]["profile"]["catalogHash"] == CATALOG_HASH
               for s in oracle["scenarios"].values())
    results = {
        "source": {"file": "src/engine-v19-source.js", "sha256": SOURCE_SHA256,
                   "catalog_hash": CATALOG_HASH, "card": "basic-training"},
        "tests": {
            "source_candidates_and_features": test_source_candidates_and_features(oracle),
            "effect_and_full_granted_move_set": test_effect_and_full_granted_move_set(oracle),
            "black_direction_and_capture": test_black_direction_and_capture(oracle),
            "guard_target_capture_restriction": test_guard_target_capture_restriction(oracle),
            "fresh_capture_lock": test_fresh_capture_lock(oracle),
            "multiple_instances_and_fail_closed": test_multiple_instances_and_fail_closed(oracle),
        },
        "overall": "PASS",
    }
    (HERE / "native_basic_training_targeted_results.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
