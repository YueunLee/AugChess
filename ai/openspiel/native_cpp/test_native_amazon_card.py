#!/usr/bin/env python3
"""Source-oracle tests for the Native V19 Amazon active-card handler."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_amazon_action_oracle.json"
AMAZON_CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
EXCLUDED = [
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup",
    "portal-gun", "premove",
]


def sq_index(name: str) -> int:
    return (8 - int(name[1])) * 8 + ord(name[0]) - ord("a")


def action_text(card_instance_id: str, squares: list[str]) -> str:
    return f"card_action:amazon:{card_instance_id}:{','.join(squares)}"


def action_map(state):
    return {state.action_to_string(a): a for a in state.legal_actions()}


def test_exact_ordered_source_candidates(fixture: dict) -> dict:
    state = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"]).new_initial_state()
    strings = [state.action_to_string(a) for a in state.legal_actions()]
    expected = [action_text(fixture["cardInstanceId"], sqs) for sqs in fixture["candidates"]]
    actual = [value for value in strings if value.startswith("card_action:amazon:")]
    assert actual == expected, (actual, expected)
    assert len(actual) == 4
    assert len(strings) == 24  # 20 ordinary moves + four ordered Queen/Knight selections.
    assert state.get_game().num_distinct_actions() == 2000
    assert state.get_game().information_state_tensor_size() == 36501

    tensor = state.information_state_tensor(0)
    board_stride = 174
    board_size = 64 * board_stride
    candidate_offset = board_size + 1364 + 1
    for text in expected:
        index = strings.index(text)
        row = tensor[candidate_offset + index * 12:candidate_offset + (index + 1) * 12]
        squares = text.split(":")[-1].split(",")
        assert abs(row[0] - 1.0) < 1e-7       # card action discriminator
        assert abs(row[1] - 2.0) < 1e-7       # Amazon token (Death Squad remains token 1)
        assert abs(row[2] - 1.0 / 6.0) < 1e-7 # first inventory slot
        assert abs(row[3] - 2.0 / 3.0) < 1e-7
        assert abs(row[4] - sq_index(squares[0]) / 63.0) < 1e-7
        assert abs(row[5] - sq_index(squares[1]) / 63.0) < 1e-7
        assert abs(row[7] - 0.0) < 1e-7      # White actor
        assert abs(row[8] - 1.0) < 1e-7      # available card use
        assert abs(row[9] - 1.0) < 1e-7      # squares selection

    # Amazon inventory state has its own metadata block (white: 94..100).
    amazon_meta = board_size + 94
    assert abs(tensor[amazon_meta + 0] - 1.0 / 6.0) < 1e-7
    assert abs(tensor[amazon_meta + 1] - 1.0 / 6.0) < 1e-7
    assert abs(tensor[amazon_meta + 2]) < 1e-7
    assert abs(tensor[amazon_meta + 3] - 1.0 / 18.0) < 1e-7
    return {"status": "PASS", "source_candidates": 4, "native_candidates": 4,
            "ordered_sequence_exact_match": True, "total_legal_actions": 24}


def test_all_source_transitions(fixture: dict) -> dict:
    game = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"])
    root = game.new_initial_state()
    root_strings = [root.action_to_string(a) for a in root.legal_actions()]
    expected_by_squares = {tuple(r["squares"]): r for r in fixture["sourceResults"]}
    tested = []
    for squares in fixture["candidates"]:
        source = expected_by_squares[tuple(squares)]
        key = action_text(fixture["cardInstanceId"], squares)
        child = root.child(root_strings.index(key))
        assert child.to_string() == source["fen"], (squares, child.to_string(), source["fen"])
        assert child.current_player() == 0  # PRESERVE_TURN
        info = child.information_state_string(0)
        assert (f"|card=white:amazon:{fixture['cardInstanceId']}:CONSUMED:uses=0:"
                "usedAtPly=0:draftNextUseRulesVersion=1:acquiredPhase=MIDDLE:developerGranted=1") in info

        queen_id = next(entry["id"] for entry in source["selected"] if entry["square"] == "d1")
        sacrificed_id = next(entry["id"] for entry in source["selected"] if entry["square"] != "d1")
        queen_expected = (
            f"|d1:{queen_id}:queen:amazon:moved=0:heraldJumpUnlocked=0:"
            f"regencyHeir=0:windmillMode=:freshNoCaptureUntilPly=2:"
            f"transformationSourceCardInstanceId={fixture['cardInstanceId']}:"
            "transformationSourceType=amazon"
        )
        assert queen_expected in info
        assert f"|{squares[0] if squares[0] != 'd1' else squares[1]}:{sacrificed_id}:" not in info
        assert not any(x.startswith("card_action:") for x in
                       (child.action_to_string(a) for a in child.legal_actions()))

        # Queen identity and Amazon effective movement remain on the same square.
        tensor = child.information_state_tensor(0)
        d1 = sq_index("d1")
        amazon_type_channel = 12 + 8  # VariantTypeChannel("amazon") == 8.
        assert abs(tensor[d1 * 174 + amazon_type_channel] - 1.0) < 1e-7
        tested.append({"selection": squares, "removed_knight": sacrificed_id,
                       "transformed_queen": queen_id, "result": "PASS"})
    return {"status": "PASS", "transitions": tested}


def test_clone_and_consumed_inventory_features(fixture: dict) -> dict:
    state = load_game(fen=fixture["fen"], authority_state=fixture["authority_state_json"]).new_initial_state()
    clone = state.clone()
    assert clone.legal_actions() == state.legal_actions()
    assert clone.information_state_tensor(0) == state.information_state_tensor(0)
    first = next(a for a in state.legal_actions() if state.action_to_string(a).startswith("card_action:amazon:"))
    child = state.child(first)
    tensor = child.information_state_tensor(0)
    amazon_meta = 64 * 174 + 94
    assert abs(tensor[amazon_meta + 0] - 1.0 / 6.0) < 1e-7
    assert abs(tensor[amazon_meta + 1]) < 1e-7
    assert abs(tensor[amazon_meta + 2] - 1.0 / 6.0) < 1e-7
    assert abs(tensor[amazon_meta + 3]) < 1e-7
    assert abs(tensor[amazon_meta + 5] - 1.0) < 1e-7
    return {"status": "PASS", "clone_mapping": "PASS", "consumed_card_features": "PASS"}


def test_mixed_card_instances_keep_tokens_and_slots(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    template = authority["inventories"]["white"][0]
    second = copy.deepcopy(template)
    second["cardInstanceId"] = "amazon-instance-second"
    authority["inventories"]["white"].append(second)
    state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    strings = [state.action_to_string(a) for a in state.legal_actions()]
    card_actions = [s for s in strings if s.startswith("card_action:amazon:")]
    assert len(card_actions) == 8
    assert card_actions[:4] == [action_text(fixture["cardInstanceId"], x) for x in fixture["candidates"]]
    assert card_actions[4:] == [action_text("amazon-instance-second", x) for x in fixture["candidates"]]
    tensor = state.information_state_tensor(0)
    candidate_offset = 64 * 174 + 1364 + 1
    first_index = strings.index(card_actions[0])
    second_index = strings.index(card_actions[4])
    first_row = tensor[candidate_offset + first_index * 12:candidate_offset + (first_index + 1) * 12]
    second_row = tensor[candidate_offset + second_index * 12:candidate_offset + (second_index + 1) * 12]
    assert abs(first_row[1] - 2.0) < 1e-7 and abs(second_row[1] - 2.0) < 1e-7
    assert abs(first_row[2] - 1.0 / 6.0) < 1e-7
    assert abs(second_row[2] - 2.0 / 6.0) < 1e-7
    return {"status": "PASS", "instances": 2, "amazon_actions": 8,
            "token_and_inventory_slot_features": "PASS"}


def test_catalog_hash_and_excluded_cards_fail_closed(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["profile"]["catalogHash"] = "unverified-amazon-catalog-hash"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_STATE_CONTEXT" in str(exc) or "UNSUPPORTED_NATIVE_AMAZON_CATALOG_CONTRACT" in str(exc), str(exc)
    else:
        raise AssertionError("unverified Amazon catalog was accepted")

    blocked = []
    for card_id in EXCLUDED:
        test_authority = copy.deepcopy(fixture["authority_state_json"])
        card = test_authority["inventories"]["white"][0]
        card["cardId"] = card_id
        card["cardInstanceId"] = f"excluded-{card_id}"
        try:
            load_game(fen=fixture["fen"], authority_state=test_authority).new_initial_state()
        except Exception:
            blocked.append(card_id)
        else:
            raise AssertionError(f"excluded card unexpectedly accepted: {card_id}")
    return {"status": "PASS", "unverified_catalog_blocked": True,
            "excluded_cards_blocked": blocked}


def test_unregistered_card_remains_blocked(fixture: dict) -> dict:
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["inventories"]["white"][0]["cardId"] = "not-yet-ported"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception:
        return {"status": "PASS", "unregistered_card_blocked": True}
    raise AssertionError("unregistered card was accepted")


def main() -> None:
    fixture = json.loads(ORACLE.read_text())
    assert fixture["catalogHash"] == AMAZON_CATALOG_HASH
    results = {
        "source": {"source_file": "src/engine-v19-source.js",
                   "source_sha256": "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61",
                   "catalog_hash": fixture["catalogHash"], "card": "amazon"},
        "tests": {
            "exact_ordered_source_candidates": test_exact_ordered_source_candidates(fixture),
            "all_source_transitions": test_all_source_transitions(fixture),
            "clone_and_consumed_inventory_features": test_clone_and_consumed_inventory_features(fixture),
            "mixed_card_instances_keep_tokens_and_slots": test_mixed_card_instances_keep_tokens_and_slots(fixture),
            "catalog_hash_and_excluded_cards_fail_closed": test_catalog_hash_and_excluded_cards_fail_closed(fixture),
            "unregistered_card_remains_blocked": test_unregistered_card_remains_blocked(fixture),
        },
        "overall": "PASS",
    }
    out = HERE / "native_amazon_card_targeted_results.json"
    out.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
