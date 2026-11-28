#!/usr/bin/env python3
"""Targeted Native tests for seven grouped V19 active-card handlers.

Execution requires the OpenSpiel pyspiel runtime and the compiled Native plugin.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_grouped_piece_card_action_oracles.json"
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
SOURCE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CARD_TOKENS = {
    "local-conscription": 6.0,
    "wizard": 7.0,
    "octopus": 8.0,
    "reformation": 9.0,
    "windmill": 10.0,
    "chancellor": 11.0,
    "archbishop": 12.0,
}
INVENTORY_BLOCKS = {
    "local-conscription": 3,
    "wizard": 4,
    "octopus": 5,
    "reformation": 6,
    "windmill": 7,
    "chancellor": 8,
    "archbishop": 9,
}
TYPE_CHANNELS = {
    "octopus": 20,
    "recruiter": 21,
    "wizard": 23,
    "chancellor": 9,
    "archbishop": 10,
    "windmill": 26,
    "protestant": 27,
}
EXCLUDED = [
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup",
    "portal-gun", "premove",
]


def sq_index(name: str) -> int:
    return (8 - int(name[1])) * 8 + ord(name[0]) - ord("a")


def action_text(card_id: str, instance_id: str, squares: list[str]) -> str:
    return f"card_action:{card_id}:{instance_id}:{','.join(squares)}"


def action_strings(state) -> list[str]:
    return [state.action_to_string(action) for action in state.legal_actions()]


def candidate_offset() -> int:
    return 64 * 174 + 1364 + 1


def test_source_candidates_and_candidate_features(cards: dict) -> dict:
    counts = {}
    for card_id, fixture in cards.items():
        state = load_game(
            fen=fixture["fen"], authority_state=fixture["authority_state_json"]
        ).new_initial_state()
        strings = action_strings(state)
        expected = [
            action_text(card_id, fixture["cardInstanceId"], squares)
            for squares in fixture["candidates"]
        ]
        actual = [item for item in strings if item.startswith(f"card_action:{card_id}:")]
        assert actual == expected, (card_id, actual, expected)
        # All seven fixed V19 fixtures share the same 52 ordinary legal moves.
        assert len(strings) == 52 + len(expected)
        assert state.get_game().num_distinct_actions() == 2000
        assert state.get_game().information_state_tensor_size() == 36501
        tensor = state.information_state_tensor(0)
        assert len(tensor) == 36501
        for action_string, squares in zip(expected, fixture["candidates"]):
            index = strings.index(action_string)
            row = tensor[candidate_offset() + index * 12:candidate_offset() + (index + 1) * 12]
            assert abs(row[0] - 1.0) < 1e-7
            assert abs(row[1] - CARD_TOKENS[card_id]) < 1e-7
            assert abs(row[2] - 1.0 / 6.0) < 1e-7
            assert abs(row[3] - len(squares) / 3.0) < 1e-7
            for offset, square in enumerate(squares):
                assert abs(row[4 + offset] - sq_index(square) / 63.0) < 1e-7
            assert abs(row[7]) < 1e-7  # White is the actor.
            assert abs(row[8] - 1.0) < 1e-7
            assert abs(row[9] - (1.0 if squares else 0.0)) < 1e-7
            assert abs(row[11] - 1.0) < 1e-7

        block = INVENTORY_BLOCKS[card_id]
        inventory = tensor[64 * 174 + 108 + block * 5:64 * 174 + 108 + (block + 1) * 5]
        assert abs(inventory[0] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[1] - 1.0 / 6.0) < 1e-7
        assert abs(inventory[2]) < 1e-7
        assert abs(inventory[3] - 1.0 / 18.0) < 1e-7
        assert abs(inventory[4]) < 1e-7
        counts[card_id] = len(expected)

    return {"status": "PASS", "candidate_counts": counts,
            "total_candidates": sum(counts.values()), "tensor_size": 36501}


def test_all_source_transitions(cards: dict) -> dict:
    checked = []
    for card_id, fixture in cards.items():
        game = load_game(
            fen=fixture["fen"], authority_state=fixture["authority_state_json"]
        )
        root = game.new_initial_state()
        strings = action_strings(root)
        source_by_selection = {
            (result["selectionKind"], tuple(result["squares"])): result
            for result in fixture["sourceResults"]
        }
        for squares in fixture["candidates"]:
            kind = "none" if not squares else "squares"
            source = source_by_selection[(kind, tuple(squares))]
            key = action_text(card_id, fixture["cardInstanceId"], squares)
            child = root.child(strings.index(key))
            assert child.to_string() == source["fen"], (card_id, squares, child.to_string(), source["fen"])
            assert child.current_player() == 0
            info = child.information_state_string(0)
            card_marker = (
                f"|card=white:{card_id}:{fixture['cardInstanceId']}:CONSUMED:uses=0:"
                "usedAtPly=0:draftNextUseRulesVersion=1:acquiredPhase=MIDDLE:developerGranted=1"
            )
            assert card_marker in info, (card_id, card_marker)

            for change in source["changedPieces"]:
                piece_id = change["id"]
                after = change["after"]
                if after is None:
                    assert piece_id not in info
                    continue
                origin = after["attributes"]["origin"]
                override = after["typeOverride"]
                base_type = after["baseType"]
                assert f"|{origin}:{piece_id}:{base_type}:{override}:moved=0:" in info
                attrs = after["attributes"]
                assert f"transformationSourceCardInstanceId={fixture['cardInstanceId']}" in info
                assert f"transformationSourceType={override}" in info
                assert "freshNoCaptureUntilPly=2" in info
                if card_id == "local-conscription":
                    assert attrs.get("capturesMade") == 0
                    assert "capturesMade=0" in info
                if card_id == "wizard":
                    assert attrs.get("mana") == 0 and attrs.get("maxMana") == 5
                    assert "mana=0:maxMana=5" in info
                if card_id == "octopus":
                    assert attrs.get("octopusSourceCardInstanceId") == fixture["cardInstanceId"]
                    assert f"octopusSourceCardInstanceId={fixture['cardInstanceId']}" in info
                if card_id == "windmill":
                    assert attrs.get("windmillMode") == "bishop"
                    assert "windmillMode=bishop" in info

            for removed_id in source["removedPieces"]:
                assert f":{removed_id}:" not in info

            tensor = child.information_state_tensor(0)
            for change in source["changedPieces"]:
                after = change["after"]
                if after is None:
                    continue
                square = after["attributes"]["origin"]
                channel = TYPE_CHANNELS.get(after["typeOverride"])
                if channel is not None:
                    board_index = sq_index(square)
                    assert abs(tensor[board_index * 174 + 12 + channel] - 1.0) < 1e-7
            assert not any(item.startswith("card_action:") for item in
                           (child.action_to_string(action) for action in child.legal_actions()))
            checked.append({"card": card_id, "selection": squares,
                            "changed": len(source["changedPieces"]),
                            "removed": len(source["removedPieces"]), "status": "PASS"})
    return {"status": "PASS", "transitions": checked,
            "transition_count": len(checked)}


def test_clone_inventory_and_mixed_instances(cards: dict) -> dict:
    fixture = cards["wizard"]
    state = load_game(
        fen=fixture["fen"], authority_state=fixture["authority_state_json"]
    ).new_initial_state()
    clone = state.clone()
    assert action_strings(clone) == action_strings(state)
    assert clone.information_state_tensor(0) == state.information_state_tensor(0)

    authority = copy.deepcopy(fixture["authority_state_json"])
    second = copy.deepcopy(authority["inventories"]["white"][0])
    second["cardInstanceId"] = "ci1_native_grouped_second_wizard"
    authority["inventories"]["white"].append(second)
    multi = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    strings = action_strings(multi)
    candidates = fixture["candidates"]
    actions = [item for item in strings if item.startswith("card_action:wizard:")]
    expected = [action_text("wizard", fixture["cardInstanceId"], sqs) for sqs in candidates]
    expected += [action_text("wizard", second["cardInstanceId"], sqs) for sqs in candidates]
    assert actions == expected
    tensor = multi.information_state_tensor(0)
    first_index = strings.index(actions[0])
    second_index = strings.index(actions[len(candidates)])
    row1 = tensor[candidate_offset() + first_index * 12:candidate_offset() + (first_index + 1) * 12]
    row2 = tensor[candidate_offset() + second_index * 12:candidate_offset() + (second_index + 1) * 12]
    assert abs(row1[1] - 7.0) < 1e-7 and abs(row2[1] - 7.0) < 1e-7
    assert abs(row1[2] - 1.0 / 6.0) < 1e-7
    assert abs(row2[2] - 2.0 / 6.0) < 1e-7
    return {"status": "PASS", "clone_mapping": "PASS",
            "mixed_instances": len(actions), "inventory_slots": "PASS"}


def test_fail_closed(cards: dict) -> dict:
    fixture = cards["local-conscription"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["profile"]["catalogHash"] = "unsupported-grouped-piece-catalog"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception:
        unsupported_catalog_blocked = True
    else:
        raise AssertionError("unsupported catalog contract was accepted")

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
            raise AssertionError(f"AI-excluded card unexpectedly accepted: {card_id}")

    test_authority = copy.deepcopy(fixture["authority_state_json"])
    test_authority["inventories"]["white"][0]["cardId"] = "not-yet-ported-active-card"
    try:
        load_game(fen=fixture["fen"], authority_state=test_authority).new_initial_state()
    except Exception:
        unknown_blocked = True
    else:
        raise AssertionError("unregistered active card was accepted")
    return {"status": "PASS", "unsupported_catalog_blocked": unsupported_catalog_blocked,
            "six_ai_exclusions_blocked": blocked, "unknown_card_blocked": unknown_blocked}


def main() -> None:
    oracle = json.loads(ORACLE.read_text())
    assert oracle["sourceSha256"] == SOURCE_SHA256
    cards = oracle["cards"]
    assert set(cards) == set(CARD_TOKENS)
    assert all(fixture["catalogHash"] == CATALOG_HASH for fixture in cards.values())
    results = {
        "source": {"source_file": "src/engine-v19-source.js", "sha256": SOURCE_SHA256,
                   "catalog_hash": CATALOG_HASH, "cards": sorted(cards)},
        "tests": {
            "source_candidates_and_candidate_features": test_source_candidates_and_candidate_features(cards),
            "all_source_transitions": test_all_source_transitions(cards),
            "clone_inventory_and_mixed_instances": test_clone_inventory_and_mixed_instances(cards),
            "fail_closed_catalog_contract_exclusions_and_unknown": test_fail_closed(cards),
        },
        "overall": "PASS",
    }
    (HERE / "native_grouped_piece_cards_targeted_results.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
