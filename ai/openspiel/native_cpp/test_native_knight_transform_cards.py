#!/usr/bin/env python3
"""Source-oracle tests for batched Native Knight->variant transform cards."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_knight_transform_action_oracles.json"
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
CARD_TOKENS = {"assassin": 3.0, "knightmaster": 4.0, "paladin": 5.0}
TYPE_CHANNELS = {"assassin": 7, "knightmaster": 16, "paladin": 22}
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


def prefix_tensor_offset(tensor: list[float]) -> int:
    # Tensor = board(64*65) + metadata(218) + candidate_count(1)
    #        + 2000 candidate rows(12 each).
    return len(tensor) - 2000 * 12


def test_source_candidates_and_candidate_features(cards: dict) -> dict:
    per_card = {}
    for card_id, fixture in cards.items():
        state = load_game(
            fen=fixture["fen"],
            authority_state=fixture["authority_state_json"],
        ).new_initial_state()
        strings = action_strings(state)
        expected = [
            action_text(card_id, fixture["cardInstanceId"], squares)
            for squares in fixture["candidates"]
        ]
        actual = [x for x in strings if x.startswith(f"card_action:{card_id}:")]
        assert actual == expected, (card_id, actual, expected)
        assert len(expected) == 2
        assert len(strings) == 13  # 11 moves from the editor fixture + 2 card targets.
        assert state.get_game().num_distinct_actions() == 2000
        assert state.get_game().information_state_tensor_size() == 36501

        tensor = state.information_state_tensor(0)
        candidate_offset = prefix_tensor_offset(tensor)
        observed_rows = []
        for text in expected:
            action_index = strings.index(text)
            row = tensor[candidate_offset + action_index * 12:
                         candidate_offset + (action_index + 1) * 12]
            square = text.split(":")[-1]
            assert abs(row[0] - 1.0) < 1e-7
            assert abs(row[1] - CARD_TOKENS[card_id]) < 1e-7
            assert abs(row[2] - 1.0 / 6.0) < 1e-7
            assert abs(row[3] - 1.0 / 3.0) < 1e-7
            assert abs(row[4] - sq_index(square) / 63.0) < 1e-7
            assert abs(row[7] - 0.0) < 1e-7  # white actor
            assert abs(row[8] - 1.0) < 1e-7
            assert abs(row[9] - 1.0) < 1e-7
            observed_rows.append({"action": text, "token": row[1], "square": square})

        # Player-relative inventory summary occupies the three five-feature
        # blocks at metadata offset 108, one block per transform card.
        card_order = ["assassin", "knightmaster", "paladin"]
        block = card_order.index(card_id)
        inventory_offset = 64 * 174 + 108 + block * 5
        assert abs(tensor[inventory_offset + 0] - 1.0 / 6.0) < 1e-7
        assert abs(tensor[inventory_offset + 1] - 1.0 / 6.0) < 1e-7
        assert abs(tensor[inventory_offset + 2]) < 1e-7
        assert abs(tensor[inventory_offset + 3] - 1.0 / 18.0) < 1e-7
        per_card[card_id] = {"candidate_count": len(actual), "rows": observed_rows}

    return {"status": "PASS", "per_card": per_card, "total_actions_each": 13}


def test_all_source_transitions(cards: dict) -> dict:
    tested = {}
    for card_id, fixture in cards.items():
        game = load_game(
            fen=fixture["fen"],
            authority_state=fixture["authority_state_json"],
        )
        root = game.new_initial_state()
        root_strings = action_strings(root)
        source_by_square = {tuple(row["squares"]): row for row in fixture["sourceResults"]}
        per_card = []
        for squares in fixture["candidates"]:
            source = source_by_square[tuple(squares)]
            key = action_text(card_id, fixture["cardInstanceId"], squares)
            child = root.child(root_strings.index(key))
            assert source["ok"] is True
            assert child.to_string() == source["fen"]
            assert child.current_player() == 0  # PRESERVE_TURN
            info = child.information_state_string(0)
            card_prefix = (
                f"|card=white:{card_id}:{fixture['cardInstanceId']}:CONSUMED:uses=0:"
                "usedAtPly=0:draftNextUseRulesVersion=1:acquiredPhase=MIDDLE:developerGranted=1"
            )
            assert card_prefix in info

            selected = source["selected"][0]
            square = selected["square"]
            piece_id = selected["id"]
            expected_piece = (
                f"|{square}:{piece_id}:knight:{card_id}:moved=0:heraldJumpUnlocked=0:"
                f"regencyHeir=0:windmillMode=:freshNoCaptureUntilPly=2:"
                f"transformationSourceCardInstanceId={fixture['cardInstanceId']}:"
                f"transformationSourceType={card_id}"
            )
            assert expected_piece in info, (card_id, square, expected_piece, info)
            assert not any(
                text.startswith(f"card_action:{card_id}:")
                for text in action_strings(child)
            )

            tensor = child.information_state_tensor(0)
            board_offset = sq_index(square) * 174
            type_channel = 12 + TYPE_CHANNELS[card_id]
            assert abs(tensor[board_offset + type_channel] - 1.0) < 1e-7

            card_order = ["assassin", "knightmaster", "paladin"]
            block = card_order.index(card_id)
            inventory_offset = 64 * 174 + 108 + block * 5
            assert abs(tensor[inventory_offset + 0] - 1.0 / 6.0) < 1e-7
            assert abs(tensor[inventory_offset + 1]) < 1e-7
            assert abs(tensor[inventory_offset + 2] - 1.0 / 6.0) < 1e-7
            assert abs(tensor[inventory_offset + 3]) < 1e-7
            assert abs(tensor[inventory_offset + 4] - 1.0) < 1e-7
            per_card.append({"selection": squares, "piece_id": piece_id, "result": "PASS"})
        tested[card_id] = per_card
    return {"status": "PASS", "transitions": tested}


def test_mixed_instances_slots_and_clone(cards: dict) -> dict:
    # Combine each card's verified owned instance into one inventory, then add
    # another Assassin instance to check local-index and slot separation.
    authority = copy.deepcopy(cards["assassin"]["authority_state_json"])
    inventory = []
    for card_id in ["assassin", "knightmaster", "paladin"]:
        inventory.append(copy.deepcopy(cards[card_id]["authority_state_json"]["inventories"]["white"][0]))
    second_assassin = copy.deepcopy(inventory[0])
    second_assassin["cardInstanceId"] = "ci1_native_batch_second_assassin"
    inventory.append(second_assassin)
    authority["inventories"] = {"white": inventory, "black": []}

    state = load_game(
        fen=cards["assassin"]["fen"], authority_state=authority
    ).new_initial_state()
    strings = action_strings(state)
    card_actions = [x for x in strings if x.startswith("card_action:")]
    assert len(card_actions) == 8
    expected = []
    for card_id in ["assassin", "knightmaster", "paladin"]:
        fixture = cards[card_id]
        expected.extend(
            action_text(card_id, fixture["cardInstanceId"], squares)
            for squares in fixture["candidates"]
        )
    expected.extend(
        action_text("assassin", "ci1_native_batch_second_assassin", squares)
        for squares in cards["assassin"]["candidates"]
    )
    assert card_actions == expected

    clone = state.clone()
    assert action_strings(clone) == strings
    assert clone.information_state_tensor(0) == state.information_state_tensor(0)

    tensor = state.information_state_tensor(0)
    candidate_offset = prefix_tensor_offset(tensor)
    rows = []
    for text in card_actions:
        idx = strings.index(text)
        row = tensor[candidate_offset + idx * 12:candidate_offset + (idx + 1) * 12]
        rows.append((text, row[1], row[2]))
    expected_tokens = [3.0, 3.0, 4.0, 4.0, 5.0, 5.0, 3.0, 3.0]
    expected_slots = [1/6, 1/6, 2/6, 2/6, 3/6, 3/6, 4/6, 4/6]
    for (_, token, slot), expected_token, expected_slot in zip(rows, expected_tokens, expected_slots):
        assert abs(token - expected_token) < 1e-7
        assert abs(slot - expected_slot) < 1e-7
    return {"status": "PASS", "card_instances": 4, "card_actions": 8,
            "tokens_and_inventory_slots": "PASS", "clone_local_mapping": "PASS"}


def test_fail_closed_catalog_exclusions_and_unknown(cards: dict) -> dict:
    fixture = cards["assassin"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["profile"]["catalogHash"] = "unverified-knight-transform-profile"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception:
        pass
    else:
        raise AssertionError("unsupported transform catalog accepted")

    blocked = []
    for card_id in EXCLUDED:
        authority = copy.deepcopy(fixture["authority_state_json"])
        card = authority["inventories"]["white"][0]
        card["cardId"] = card_id
        card["cardInstanceId"] = f"excluded-{card_id}"
        try:
            load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
        except Exception:
            blocked.append(card_id)
        else:
            raise AssertionError(f"AI-excluded card unexpectedly accepted: {card_id}")

    authority = copy.deepcopy(fixture["authority_state_json"])
    authority["inventories"]["white"][0]["cardId"] = "unregistered-active-card"
    try:
        load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    except Exception:
        unknown_blocked = True
    else:
        raise AssertionError("unregistered card unexpectedly accepted")

    return {"status": "PASS", "unsupported_catalog_blocked": True,
            "six_exclusions_blocked": blocked, "unknown_card_blocked": unknown_blocked}


def main() -> None:
    oracle = json.loads(ORACLE.read_text())
    assert oracle["sourceSha256"] == "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
    cards = oracle["cards"]
    assert set(cards) == set(CARD_TOKENS)
    assert all(card["catalogHash"] == CATALOG_HASH for card in cards.values())

    results = {
        "source": {
            "file": "src/engine-v19-source.js",
            "sha256": oracle["sourceSha256"],
            "catalog_hash": CATALOG_HASH,
            "cards": sorted(cards),
        },
        "tests": {
            "source_candidates_and_candidate_features": test_source_candidates_and_candidate_features(cards),
            "all_source_transitions": test_all_source_transitions(cards),
            "mixed_instances_slots_and_clone": test_mixed_instances_slots_and_clone(cards),
            "fail_closed_catalog_exclusions_and_unknown": test_fail_closed_catalog_exclusions_and_unknown(cards),
        },
        "overall": "PASS",
    }
    (HERE / "native_knight_transform_cards_targeted_results.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
