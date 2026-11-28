#!/usr/bin/env python3
"""Focused completion smoke for the first ten ACTIVE transformation cards."""
from __future__ import annotations

import copy
import json
import re
from collections import Counter
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
SOURCE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
KNIGHT_ORACLE = HERE / "v19_knight_transform_action_oracles.json"
GROUP_ORACLE = HERE / "v19_grouped_piece_card_action_oracles.json"

STATUS_SURVIVORS = {
    "assassin": "b1",
    "knightmaster": "b1",
    "paladin": "b1",
    "local-conscription": "d4",
    "wizard": "d4",
    "octopus": "b1",
    "reformation": "c1",
    "windmill": "c1",
    # These two transforms consume the first selected identity and retain the
    # second as the resulting compound piece.
    "chancellor": "h1",
    "archbishop": "c1",
}


def action_strings(state) -> list[str]:
    return [state.action_to_string(action) for action in state.legal_actions()]


def apply_by_string(state, wanted: str):
    actions = action_strings(state)
    assert wanted in actions, (wanted, actions)
    return state.child(actions.index(wanted))


def piece_id_at(authority: dict, square: str) -> str:
    for piece_id, piece in authority["pieces"].items():
        if piece.get("attributes", {}).get("origin") == square:
            return piece_id
    raise AssertionError(f"No authority piece at {square}")


def piece_info(info: str, square: str, piece_id: str) -> str:
    marker = f"|{square}:{piece_id}:"
    for field in info.split("|"):
        if field.startswith(marker[1:]):
            return field
    raise AssertionError(f"Missing {piece_id} at {square} from information state")


def test_ten_transformations_keep_status_and_followup_movement(knight_cards, group_cards):
    cards = {**knight_cards, **group_cards}
    assert set(cards) == set(STATUS_SURVIVORS)
    checks = {}
    for card_id, fixture in cards.items():
        authority = copy.deepcopy(fixture["authority_state_json"])
        square = STATUS_SURVIVORS[card_id]
        piece_id = piece_id_at(authority, square)
        piece = authority["pieces"][piece_id]
        piece["statuses"] = ["submerged"]
        piece["attributes"]["submergedBy"] = "white"

        state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
        before_actions = action_strings(state)
        card_action = next(x for x in before_actions if x.startswith(f"card_action:{card_id}:"))
        after = state.child(before_actions.index(card_action))
        assert after.current_player() == 0

        own_info = after.information_state_string(0)
        opponent_info = after.information_state_string(1)
        own_piece = piece_info(own_info, square, piece_id)
        assert "transformationSourceType=" in own_piece
        assert f"transformationSourceCardInstanceId={fixture['cardInstanceId']}" in own_piece
        assert piece_id not in opponent_info  # submerged status survived transformation
        assert not any(x.startswith(f"card_action:{card_id}:") for x in action_strings(after))

        next_moves = [x for x in action_strings(after) if x.startswith(square)]
        assert next_moves, (card_id, square, action_strings(after))
        checks[card_id] = {
            "selection_action": card_action,
            "status_retained_and_opponent_hidden": True,
            "followup_movement_actions": len(next_moves),
            "sample_followup": next_moves[0],
        }
    return {"status": "PASS", "cards": checks, "card_count": len(checks)}


def test_octopus_full_minor_taxonomy_includes_thief(group_cards):
    fixture = group_cards["octopus"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    thief_id = piece_id_at(authority, "b1")
    authority["pieces"][thief_id]["typeOverride"] = "thief"
    state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    card_actions = [x for x in action_strings(state) if x.startswith("card_action:octopus:")]
    assert any(x.endswith(":b1") for x in card_actions), card_actions
    return {"status": "PASS", "minor_type": "thief", "candidate_actions": card_actions}


def test_assassin_royal_identity_long_range(knight_cards):
    fixture = knight_cards["assassin"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    royal_id = "pi1_task36_royal_knight"
    authority["pieces"][royal_id] = {
        "color": "black", "baseType": "knight", "typeOverride": "royal-knight",
        "statuses": [], "attributes": {"moved": False, "origin": "b8"},
    }
    authority["board"]["pieceIds"][0][1] = royal_id
    fen = "1n2k3/8/8/8/8/8/8/1N2K1N1 w - - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    strings = action_strings(state)
    card_action = next(x for x in strings if x.startswith("card_action:assassin:"))
    after = state.child(strings.index(card_action))
    # The V19 transform lock blocks captures until the transformed piece's
    # freshNoCaptureUntilPly deadline. Advance two ordinary plies without
    # moving the Assassin, then check its royal-only long-range capture.
    white_moves = action_strings(after)
    white_step = "e1d1"
    assert white_step in white_moves, white_moves
    after = after.child(white_moves.index(white_step))
    black_moves = action_strings(after)
    black_step = "e8f8"
    assert black_step in black_moves, black_moves
    after = after.child(black_moves.index(black_step))
    moves = action_strings(after)
    assert "b1b8" in moves, moves
    return {"status": "PASS", "royal_identity": "royal-knight",
            "attack": "b1b8", "fresh_transform_lock_respected": True}


def wizard_fixture(group_cards, mana: int = 5):
    fixture = group_cards["wizard"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    wizard_id = piece_id_at(authority, "d4")
    wizard = authority["pieces"][wizard_id]
    wizard["typeOverride"] = "wizard"
    wizard["attributes"].update({"mana": mana, "maxMana": 5})
    state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    return fixture, authority, wizard_id, state


def test_wizard_four_spell_contracts_and_costs(group_cards):
    _, _, wizard_id, state = wizard_fixture(group_cards, 5)
    strings = action_strings(state)
    spell_actions = [x for x in strings if "=wizard-" in x and x.endswith(":wizard-spell")]
    counts = Counter(x.split("=", 1)[1].split(":", 1)[0] for x in spell_actions)
    expected_counts = {
        "wizard-lightning": 59,
        "wizard-shield": 5,
        "wizard-meteor": 49,
        "wizard-time-stop": 1,
    }
    assert dict(counts) == expected_counts, counts

    costs = {"wizard-lightning": 1, "wizard-shield": 2,
             "wizard-meteor": 3, "wizard-time-stop": 5}
    representatives = {
        "wizard-lightning": "d4a1=wizard-lightning:wizard-spell",
        "wizard-shield": "d4b1=wizard-shield:wizard-spell",
        "wizard-meteor": "d4a2=wizard-meteor:wizard-spell",
        "wizard-time-stop": "d4d4=wizard-time-stop:wizard-spell",
    }
    transitions = {}
    for spell, action in representatives.items():
        child = apply_by_string(state, action)
        info = child.information_state_string(0)
        wizard_state = piece_info(info, "d4", wizard_id)
        mana = int(re.search(r":mana=(\d+):", wizard_state).group(1))
        assert mana == 5 - costs[spell]
        if spell == "wizard-shield":
            target_id = piece_id_at(group_cards["wizard"]["authority_state_json"], "b1")
            target = piece_info(info, "b1", target_id)
            assert "wizardProtectionRemaining=2" in target
            assert "wizardProtectionCountBy=black" in target
        elif spell in ("wizard-lightning", "wizard-meteor"):
            assert "global=wizard-hazard" in info
            assert "duePly" in info
        elif spell == "wizard-time-stop":
            assert child.current_player() == 0
            followups = action_strings(child)
            next_move = "b1a3"
            grandchild = child.child(followups.index(next_move))
            assert grandchild.current_player() == 0
            assert "time-stop" not in grandchild.information_state_string(0)
        transitions[spell] = {"action": action, "mana_after": mana,
                              "turn_after_spell": child.current_player()}
    return {"status": "PASS", "counts": dict(counts), "transitions": transitions}


def test_wizard_barrier_shield_immunity(group_cards):
    fixture, authority, _, _ = wizard_fixture(group_cards, 5)
    barrier_id = piece_id_at(authority, "c1")
    authority["pieces"][barrier_id]["typeOverride"] = "barrier"
    state = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    actions = action_strings(state)
    assert "d4c1=wizard-shield:wizard-spell" not in actions
    assert "d4b1=wizard-shield:wizard-spell" in actions
    return {"status": "PASS", "excluded_target": "c1:barrier"}


def test_wizard_shield_duration_countdown(group_cards):
    fixture, authority, _, state = wizard_fixture(group_cards, 5)
    target_id = piece_id_at(authority, "b1")
    after_spell = apply_by_string(state, "d4b1=wizard-shield:wizard-spell")
    after_black_one = apply_by_string(after_spell, "e8d8")
    protected_one = piece_info(after_black_one.information_state_string(0), "b1", target_id)
    assert "wizardProtectionRemaining=1" in protected_one, protected_one
    after_white = apply_by_string(after_black_one, "e1d1")
    protected_white = piece_info(after_white.information_state_string(0), "b1", target_id)
    assert "wizardProtectionRemaining=1" in protected_white, protected_white
    after_black_two = apply_by_string(after_white, "d8e8")
    expired = piece_info(after_black_two.information_state_string(0), "b1", target_id)
    assert "wizardProtectionRemaining=0" in expired, expired
    assert "wizardProtectionCountBy=" in expired, expired
    return {"status": "PASS", "counted_actor": "black", "remaining_after_first_black_turn": 1,
            "remaining_after_white_turn": 1, "inactive_after_second_black_turn": True}


def test_wizard_capture_mana_regeneration(group_cards):
    fixture = group_cards["wizard"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    wizard_id = piece_id_at(authority, "d4")
    wizard = authority["pieces"][wizard_id]
    wizard["typeOverride"] = "wizard"
    wizard["attributes"].update({"mana": 0, "maxMana": 5})

    # V19 restores mana to Wizards of the captured piece's color. A black
    # Bishop captures the white Knight, so the white Wizard gains one mana.
    c1_id = piece_id_at(authority, "c1")
    del authority["pieces"][c1_id]
    authority["board"]["pieceIds"][7][2] = None
    black_bishop_id = "pi1_task36_black_bishop"
    authority["pieces"][black_bishop_id] = {
        "color": "black", "baseType": "bishop", "typeOverride": None,
        "statuses": [], "attributes": {"moved": False, "origin": "d3"},
    }
    authority["board"]["pieceIds"][5][3] = black_bishop_id
    fen = "4k3/8/8/8/3Q4/3b4/8/1N2K2R b - - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    after = apply_by_string(state, "d3b1")
    wizard_state = piece_info(after.information_state_string(0), "d4", wizard_id)
    assert ":mana=1:maxMana=5" in wizard_state
    return {"status": "PASS", "capture": "d3b1", "wizard_mana_after": 1}


def test_wizard_lightning_delayed_resolution(group_cards):
    fixture = group_cards["wizard"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    wizard_id = piece_id_at(authority, "d4")
    wizard = authority["pieces"][wizard_id]
    wizard["typeOverride"] = "wizard"
    wizard["attributes"].update({"mana": 5, "maxMana": 5})
    rook_id = "pi1_task36_lightning_victim"
    authority["pieces"][rook_id] = {
        "color": "black", "baseType": "rook", "typeOverride": None,
        "statuses": [], "attributes": {"moved": False, "origin": "a1"},
    }
    authority["board"]["pieceIds"][7][0] = rook_id
    fen = "4k3/8/8/8/3Q4/8/8/rNB1K2R w K - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    after_spell = apply_by_string(state, "d4a1=wizard-lightning:wizard-spell")
    assert after_spell.current_player() == 1
    assert "global=wizard-hazard" in after_spell.information_state_string(0)
    after_black = apply_by_string(after_spell, "e8d8")
    after_white = apply_by_string(after_black, "e1d1")
    assert rook_id not in after_white.information_state_string(0)
    return {"status": "PASS", "spell": "wizard-lightning", "delay_completed_plies": 2,
            "victim_removed": True}



def test_wizard_large_body_cell_damage(group_cards):
    fixture = group_cards["wizard"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    wizard_id = piece_id_at(authority, "d4")
    white_king_id = piece_id_at(authority, "e1")
    black_king_id = piece_id_at(authority, "e8")
    wizard = copy.deepcopy(authority["pieces"][wizard_id])
    wizard["typeOverride"] = "wizard"
    wizard["attributes"].update({"mana": 5, "maxMana": 5})
    white_king = copy.deepcopy(authority["pieces"][white_king_id])
    black_king = copy.deepcopy(authority["pieces"][black_king_id])
    large_id = "pi1_task36_wizard_large_body"
    large_rook = {
        "color": "black", "baseType": "rook", "typeOverride": "big-rook",
        "statuses": [],
        "attributes": {
            "origin": "a2", "moved": False, "largeAnchor": "a2",
            "largeStorageCell": 0, "largeMissingCells": [],
            "largeFootprint": ["a2", "b2", "a1", "b1"],
        },
    }
    authority["pieces"] = {
        wizard_id: wizard, white_king_id: white_king,
        black_king_id: black_king, large_id: large_rook,
    }
    authority["board"]["pieceIds"] = [[None for _ in range(8)] for _ in range(8)]
    authority["board"]["pieceIds"][0][4] = black_king_id
    authority["board"]["pieceIds"][4][3] = wizard_id
    authority["board"]["pieceIds"][7][4] = white_king_id
    authority["board"]["pieceIds"][6][0] = large_id
    fen = "4k3/8/8/8/3Q4/8/r7/4K3 w - - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    after_spell = apply_by_string(state, "d4a1=wizard-lightning:wizard-spell")
    after_black = apply_by_string(after_spell, "e8d8")
    after_white = apply_by_string(after_black, "e1d1")
    info = after_white.information_state_string(0)
    assert large_id in info, info
    damaged = piece_info(info, "a2", large_id)
    assert ":largeAnchor=a2:missing=2,:footprint=a2,b2,b1," in damaged, damaged
    return {
        "status": "PASS", "spell": "wizard-lightning",
        "large_piece": "big-rook", "struck_cell": "a1",
        "remaining_footprint": ["a2", "b2", "b1"],
        "piece_identity_survived": True,
    }

def test_wizard_omega_interactions_immunity(group_cards):
    fixture = group_cards["wizard"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    wizard_id = "pi1_task36_omega_wizard"
    white_king_id = "pi1_task36_omega_white_king"
    black_king_id = "pi1_task36_omega_black_king"
    omega_id = "pi1_task36_omega_target"
    authority["pieces"] = {
        wizard_id: {
            "color": "white", "baseType": "queen", "typeOverride": "wizard",
            "statuses": [], "attributes": {"origin": "d4", "moved": False, "mana": 5, "maxMana": 5},
        },
        white_king_id: {
            "color": "white", "baseType": "king", "typeOverride": None,
            "statuses": [], "attributes": {"origin": "h1", "moved": False},
        },
        black_king_id: {
            "color": "black", "baseType": "king", "typeOverride": None,
            "statuses": [], "attributes": {"origin": "h8", "moved": False},
        },
        omega_id: {
            "color": "black", "baseType": "rook", "typeOverride": "colossus",
            "statuses": [], "attributes": {
                "origin": "a3", "moved": False, "omegaChesstron": True,
                "largeAnchor": "a3", "anchorRow": 5, "anchorCol": 0,
                "largeStorageCell": 0,
                "largeFootprint": ["a3", "b3", "c3", "a2", "b2", "c2", "a1", "b1", "c1"],
            },
        },
    }
    authority["board"]["pieceIds"] = [[None for _ in range(8)] for _ in range(8)]
    authority["board"]["pieceIds"][4][3] = wizard_id
    authority["board"]["pieceIds"][7][7] = white_king_id
    authority["board"]["pieceIds"][0][7] = black_king_id
    authority["board"]["pieceIds"][5][0] = omega_id
    authority["effects"]["global"].append({
        "effectId": "fx1_" + "O" * 43, "kind": "omega-interactions",
        "sourceCardInstanceId": None, "stacks": 1, "attributes": {"version": 6},
    })
    fen = "7k/8/8/8/3Q4/r7/8/7K w - - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    after_spell = apply_by_string(state, "d4a1=wizard-lightning:wizard-spell")
    after_black = apply_by_string(after_spell, "h8g8")
    after_white = apply_by_string(after_black, "h1g1")
    info = after_white.information_state_string(0)
    assert omega_id in info, info
    assert "footprint=a3,b3,c3,a2,b2,c2,a1,b1,c1," in piece_info(info, "a3", omega_id)
    return {"status": "PASS", "spell": "wizard-lightning",
            "omega_interactions": "version 6", "omega_identity_survived": True,
            "footprint_preserved": 9}


def test_octopus_submerge_and_reemerge(group_cards):
    fixture = group_cards["octopus"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    black_knight_id = piece_id_at(authority, "d4")
    black_knight = authority["pieces"][black_knight_id]
    black_knight.update({"color": "black", "baseType": "knight", "typeOverride": None})
    fen = "4k3/8/8/8/3n4/8/8/1NB1K2R w - - 0 1"
    state = load_game(fen=fen, authority_state=authority).new_initial_state()
    card_action = next(x for x in action_strings(state) if x.startswith("card_action:octopus:"))
    state = apply_by_string(state, card_action)
    octopus_id = piece_id_at(authority, "b1")

    state = apply_by_string(state, "e1d1")
    submerged_opponent_info = state.information_state_string(1)
    assert octopus_id not in submerged_opponent_info

    state = apply_by_string(state, "d4c2")
    reemerged_opponent_info = state.information_state_string(1)
    assert octopus_id in reemerged_opponent_info
    return {"status": "PASS", "submerge_after_own_turn": True,
            "reemerge_when_enemy_adjacent": True, "enemy_move": "d4c2"}


def main() -> None:
    knight_oracle = json.loads(KNIGHT_ORACLE.read_text())
    group_oracle = json.loads(GROUP_ORACLE.read_text())
    assert knight_oracle["sourceSha256"] == SOURCE_SHA256
    assert group_oracle["sourceSha256"] == SOURCE_SHA256
    knight_cards = knight_oracle["cards"]
    group_cards = group_oracle["cards"]
    assert all(card["catalogHash"] == CATALOG_HASH for card in knight_cards.values())
    assert all(card["catalogHash"] == CATALOG_HASH for card in group_cards.values())

    results = {
        "source": {"v19_source_sha256": SOURCE_SHA256,
                   "catalog_hash": CATALOG_HASH,
                   "active_cards": sorted([*knight_cards, *group_cards])},
        "tests": {
            "ten_transformations_status_and_followup_movement":
                test_ten_transformations_keep_status_and_followup_movement(knight_cards, group_cards),
            "octopus_full_minor_taxonomy_includes_thief":
                test_octopus_full_minor_taxonomy_includes_thief(group_cards),
            "assassin_royal_identity_long_range":
                test_assassin_royal_identity_long_range(knight_cards),
            "wizard_four_spell_contracts_and_costs":
                test_wizard_four_spell_contracts_and_costs(group_cards),
            "wizard_barrier_shield_immunity":
                test_wizard_barrier_shield_immunity(group_cards),
            "wizard_shield_duration_countdown":
                test_wizard_shield_duration_countdown(group_cards),
            "wizard_capture_mana_regeneration":
                test_wizard_capture_mana_regeneration(group_cards),
            "wizard_lightning_delayed_resolution":
                test_wizard_lightning_delayed_resolution(group_cards),
            "wizard_large_body_cell_damage":
                test_wizard_large_body_cell_damage(group_cards),
            "wizard_omega_interactions_immunity":
                test_wizard_omega_interactions_immunity(group_cards),
            "octopus_submerge_and_reemerge":
                test_octopus_submerge_and_reemerge(group_cards),
        },
        "overall": "PASS",
    }
    output = HERE / "native_active_transformations_completion_results.json"
    output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
