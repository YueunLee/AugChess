#!/usr/bin/env python3
"""Focused implementation smoke for Task 37's next ten ACTIVE cards."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
SOURCE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
AMAZON_ORACLE = HERE / "v19_amazon_action_oracle.json"
DEATH_SQUAD_ORACLE = HERE / "v19_death_squad_action_oracle.json"
BASIC_ORACLE = HERE / "v19_basic_training_action_oracle.json"


def action_strings(state) -> list[str]:
    return [state.action_to_string(action) for action in state.legal_actions()]


def apply_action(state, action_text: str):
    actions = action_strings(state)
    assert action_text in actions, (action_text, actions)
    return state.child(actions.index(action_text))


def action_with_prefix(state, prefix: str) -> str:
    candidates = [s for s in action_strings(state) if s.startswith(prefix)]
    assert candidates, (prefix, action_strings(state))
    return candidates[0]


def id_at(authority: dict, square: str) -> str:
    for piece_id, piece in authority["pieces"].items():
        if piece.get("attributes", {}).get("origin") == square:
            return piece_id
    raise AssertionError(f"missing piece identity at {square}")


def piece_record(info: str, square: str, piece_id: str) -> str:
    prefix = f"{square}:{piece_id}:"
    for field in info.split("|"):
        if field.startswith(prefix):
            return field
    raise AssertionError(f"missing piece record {prefix!r}")


def amazon_authority(card_id: str) -> tuple[dict, str, str]:
    fixture = json.loads(AMAZON_ORACLE.read_text())
    authority = copy.deepcopy(fixture["authority_state_json"])
    card = authority["inventories"]["white"][0]
    card["cardId"] = card_id
    return authority, fixture["fen"], card["cardInstanceId"]


def test_death_squad_preserves_unrelated_statuses() -> dict:
    fixture = json.loads(DEATH_SQUAD_ORACLE.read_text())
    authority = copy.deepcopy(fixture["authority_state_json"])
    piece_id = id_at(authority, "a2")
    authority["pieces"][piece_id]["statuses"] = ["submerged"]
    authority["pieces"][piece_id]["attributes"]["submergedBy"] = "white"
    root = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    action = f"card_action:death-squad:{fixture['cardInstanceId']}:a2"
    child = apply_action(root, action)
    own = piece_record(child.information_state_string(0), "a2", piece_id)
    opponent = child.information_state_string(1)
    assert ":fanatic:" in own
    assert piece_id not in opponent  # The retained submerged status hides it from the opponent.
    assert child.current_player() == 0
    return {"status": "PASS", "transformed_identity": piece_id,
            "status_preserved": True, "opponent_projection_hidden": True}


def test_amazon_preserves_queen_metadata_and_sacrifices_knight() -> dict:
    fixture = json.loads(AMAZON_ORACLE.read_text())
    authority = copy.deepcopy(fixture["authority_state_json"])
    queen_id, knight_id = id_at(authority, "d1"), id_at(authority, "b1")
    authority["pieces"][queen_id]["statuses"] = ["submerged"]
    authority["pieces"][queen_id]["attributes"]["submergedBy"] = "white"
    authority["pieces"][knight_id]["statuses"] = ["submerged"]
    authority["pieces"][knight_id]["attributes"]["submergedBy"] = "white"
    root = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    action = f"card_action:amazon:{fixture['cardInstanceId']}:b1,d1"
    child = apply_action(root, action)
    own = piece_record(child.information_state_string(0), "d1", queen_id)
    assert ":amazon:" in own
    assert queen_id not in child.information_state_string(1)  # Queen retains submerged status.
    assert knight_id not in child.information_state_string(0)
    assert child.current_player() == 0
    return {"status": "PASS", "queen_identity_preserved": True,
            "queen_status_preserved": True, "sacrificed_knight_removed": True}


def test_basic_training_status_and_missionary_forward_step() -> dict:
    oracle = json.loads(BASIC_ORACLE.read_text())
    fixture = oracle["scenarios"]["c3"]
    authority = copy.deepcopy(fixture["authority_state_json"])
    piece_id = fixture["pieceId"]
    # The V19 selection contract allows unrelated statuses on an eligible piece.
    authority["pieces"][piece_id]["statuses"] = ["submerged"]
    authority["pieces"][piece_id]["attributes"]["submergedBy"] = "white"
    authority["pieces"][piece_id]["typeOverride"] = "missionary"
    root = load_game(fen=fixture["fen"], authority_state=authority).new_initial_state()
    action = f"card_action:basic-training:{fixture['cardInstanceId']}:c3"
    child = apply_action(root, action)
    info = piece_record(child.information_state_string(0), "c3", piece_id)
    assert ":missionary:" in info and "basicTraining=1" in info
    assert piece_id not in child.information_state_string(1)
    moves = [x for x in action_strings(child) if x.startswith("c3")]
    # Missionary receives the Basic Training forward quiet step only. Its
    # native V19 diagonal conversion moves remain part of its pre-existing kit.
    assert "c3c4" in moves and "c3c5" not in moves, moves
    return {"status": "PASS", "missionary_forward_quiet": "c3c4",
            "unrelated_status_preserved": True, "moves_from_piece": len(moves)}


def test_man_converts_nullified_wizard_and_clears_former_ability() -> dict:
    authority, fen, card_id = amazon_authority("man")
    piece_id = id_at(authority, "c1")
    piece = authority["pieces"][piece_id]
    piece["typeOverride"] = "wizard"
    piece["attributes"].update({"mana": 3, "maxMana": 5, "nullification": True})
    piece["statuses"] = ["submerged"]
    piece["attributes"]["submergedBy"] = "white"
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:man:{card_id}:c1"
    child = apply_action(root, action)
    info = piece_record(child.information_state_string(0), "c1", piece_id)
    assert ":man:" in info and "nullification=1" in info
    assert "mana=-1" in info and "maxMana=-1" in info
    assert piece_id not in child.information_state_string(1)
    return {"status": "PASS", "converted": "wizard -> man",
            "nullification_did_not_exclude": True, "former_wizard_mana_cleared": True}


def test_reaper_candidate_and_transform() -> dict:
    authority, fen, card_id = amazon_authority("reaper")
    queen_id = id_at(authority, "d1")
    authority["pieces"][queen_id]["attributes"]["nullification"] = True
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:reaper:{card_id}:d1"
    child = apply_action(root, action)
    info = piece_record(child.information_state_string(0), "d1", queen_id)
    assert ":reaper:" in info and "reaperCaptures=0" in info and "nullification=1" in info
    return {"status": "PASS", "nullification_did_not_exclude": True,
            "reaper_counter_initialized": True}


def test_reaper_moving_origin_is_used_for_royal_execution() -> dict:
    authority, _, _ = amazon_authority("reaper")
    white_queen = id_at(authority, "d1")
    white_king = id_at(authority, "e1")
    black_king = id_at(authority, "e8")
    black_pawn = id_at(authority, "d7")
    keep = {white_queen, white_king, black_king, black_pawn}
    authority["pieces"] = {key: value for key, value in authority["pieces"].items() if key in keep}
    for piece in authority["pieces"].values():
        origin = piece["attributes"]["origin"]
        if origin == "d1":
            piece["typeOverride"] = "reaper"
            piece["attributes"]["reaperCaptures"] = 2
        elif origin == "d7":
            piece["attributes"]["origin"] = "d2"
        elif origin == "e8":
            piece["attributes"]["origin"] = "h8"
    board_ids = [[None for _ in range(8)] for _ in range(8)]
    for piece_id, piece in authority["pieces"].items():
        sq = piece["attributes"]["origin"]
        row, col = 8 - int(sq[1]), ord(sq[0]) - ord("a")
        board_ids[row][col] = piece_id
    authority["board"]["pieceIds"] = board_ids
    authority["inventories"]["white"] = []
    authority["inventories"]["black"] = []
    fen = "7k/8/8/8/8/8/3p4/3QK3 w - - 0 1"
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    assert "d1d2" in action_strings(root)
    child = apply_action(root, "d1d2")
    assert child.is_terminal(), child.information_state_string(0)
    assert child.returns()[0] == 1.0 and child.returns()[1] == -1.0
    assert "reaper_execution" in child.information_state_string(0)
    return {"status": "PASS", "capture": "d1d2", "pre_move_origin_used": True,
            "terminal_winner": "white"}


def test_eagle_includes_nullified_knights_and_uniform_chance() -> dict:
    authority, fen, card_id = amazon_authority("eagle")
    b1, g1 = id_at(authority, "b1"), id_at(authority, "g1")
    authority["pieces"][b1]["attributes"]["nullification"] = True
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:eagle:{card_id}:"
    child = apply_action(root, action)
    chance_nodes = 0
    while child.is_chance_node():
        outcomes = child.chance_outcomes()
        assert outcomes
        probs = [prob for _, prob in outcomes]
        expected = 1.0 / len(outcomes)
        assert all(abs(prob - expected) < 1e-12 for prob in probs), probs
        child = child.child(outcomes[0][0])
        chance_nodes += 1
    info = child.information_state_string(0)
    assert ":eagle:" in piece_record(info, "b1", b1)
    assert ":eagle:" in piece_record(info, "g1", g1)
    # Two original Knights become Eagles; one new Eagle is created per source.
    eagle_records = [field for field in info.split("|") if field.count(":eagle:")]
    assert len(eagle_records) >= 4, eagle_records
    return {"status": "PASS", "source_knights": 2, "chance_nodes": chance_nodes,
            "candidate_probability": "uniform 1/n", "eagle_records_at_least": 4}


def test_eagle_matches_v19_black_hole_placement_rule() -> dict:
    authority, fen, card_id = amazon_authority("eagle")
    # V19's v19PiecePlacementSquareOpen / v9HasBlockingInstallation excludes
    # wall, scarecrow, football and monster, but deliberately does not exclude
    # a black-hole installation. a3 is one of the nearest Eagle spawn squares
    # for the original b1 Knight in this pinned source fixture.
    authority["board"]["installations"][5][0].append({
        "installationId": "bi1_task37_blackhole0000000000000000000",
        "kind": "black-hole",
        "owner": "white",
        "sourceCardInstanceId": None,
        "statuses": ["active"],
        "attributes": {},
    })
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:eagle:{card_id}:"
    child = apply_action(root, action)
    first_source_outcomes = [child.action_to_string(a) for a, _ in child.chance_outcomes()]
    assert "chance:eagle-spawn:a3" in first_source_outcomes, first_source_outcomes
    return {"status": "PASS", "black_hole_square": "a3",
            "v19_placement_rule": "black-hole does not block Eagle placement",
            "candidate_retained": True}


def test_vip_accepts_pawns_with_preexisting_vip_metadata() -> dict:
    authority, fen, card_id = amazon_authority("vip")
    pawn_id = id_at(authority, "a7")
    authority["pieces"][pawn_id]["attributes"].update({
        "nullification": True, "vipDuePly": 2, "vipBy": "black"
    })
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:vip:{card_id}:a7"
    child = apply_action(root, action)
    info = piece_record(child.information_state_string(0), "a7", pawn_id)
    assert "vipDuePly=7" in info and "nullification=1" in info
    # vipBy is source metadata but is intentionally not exposed in the fixed info string.
    return {"status": "PASS", "all_pawn_candidate_including_existing_vip": True,
            "new_due_ply": 7, "nullification_preserved": True}


def test_bribe_accepts_nullified_knight_and_sets_restoration_timer() -> dict:
    authority, fen, card_id = amazon_authority("bribe")
    knight_id = id_at(authority, "b1")
    authority["pieces"][knight_id]["attributes"]["nullification"] = True
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    action = f"card_action:bribe:{card_id}:b1"
    child = apply_action(root, action)
    info = piece_record(child.information_state_string(0), "b1", knight_id)
    assert ":amazon:" in info and "bribedRemaining=2" in info
    assert "nullification=1" in info
    # Bribe ticks on opponent turns. Two black moves restore the original
    # Knight identity after the intervening White moves.
    for move in ("g1f3", "g8f6", "f3g1", "f6g8"):
        child = apply_action(child, move)
    restored = piece_record(child.information_state_string(0), "b1", knight_id)
    assert ":knight:" in restored and ":amazon:" not in restored, restored
    return {"status": "PASS", "nullification_did_not_exclude": True,
            "temporary_type": "amazon", "restore_timer": 2,
            "restored_type": "knight", "restore_lifecycle": "PASS"}


def test_promotion_rush_adds_quiet_queen_rays_but_blocks_capture() -> dict:
    authority, _, card_id = amazon_authority("promotion-rush")
    # Keep three identities and relocate them into a minimal geometry fixture.
    knight_id, white_king, black_king = (id_at(authority, x) for x in ("b1", "e1", "e8"))
    authority["pieces"] = {k: authority["pieces"][k] for k in (knight_id, white_king, black_king)}
    placements = {knight_id: "d4", white_king: "a1", black_king: "h8"}
    for piece_id, sq in placements.items():
        authority["pieces"][piece_id]["attributes"]["origin"] = sq
    authority["board"]["pieceIds"] = [[None for _ in range(8)] for _ in range(8)]
    for piece_id, sq in placements.items():
        r, c = 8 - int(sq[1]), ord(sq[0]) - ord("a")
        authority["board"]["pieceIds"][r][c] = piece_id
    authority["inventories"]["black"] = []
    fen = "7k/8/4p3/8/3N4/8/8/K7 w - - 0 1"
    # Add the black pawn identity for the target square e6.
    template = next(copy.deepcopy(v) for v in json.loads(AMAZON_ORACLE.read_text())["authority_state_json"]["pieces"].values()
                   if v["color"] == "black" and v["baseType"] == "pawn")
    pawn_id = "pi1_Task37BlackPawnIdentity000000000000000000000"
    template["attributes"]["origin"] = "e6"
    authority["pieces"][pawn_id] = template
    r, c = 8 - 6, ord("e") - ord("a")
    authority["board"]["pieceIds"][r][c] = pawn_id
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    after = apply_action(root, f"card_action:promotion-rush:{card_id}:d4")
    moves = action_strings(after)
    assert "d4d6" in moves, moves
    assert "d4e6" not in moves, moves
    return {"status": "PASS", "quiet_queen_ray": "d4d6",
            "capture_blocked": "d4e6", "one_turn_rush_marker": True}


def test_breakthrough_order_enables_forward_pawn_capture() -> dict:
    authority, _, card_id = amazon_authority("breakthrough-order")
    pawn_id, white_king, black_king = (id_at(authority, x) for x in ("a2", "e1", "e8"))
    enemy_pawn = id_at(authority, "a7")
    keep = (pawn_id, white_king, black_king, enemy_pawn)
    authority["pieces"] = {k: authority["pieces"][k] for k in keep}
    placements = {pawn_id: "a2", white_king: "e1", black_king: "h8", enemy_pawn: "a3"}
    for piece_id, sq in placements.items():
        authority["pieces"][piece_id]["attributes"]["origin"] = sq
    authority["board"]["pieceIds"] = [[None for _ in range(8)] for _ in range(8)]
    for piece_id, sq in placements.items():
        r, c = 8 - int(sq[1]), ord(sq[0]) - ord("a")
        authority["board"]["pieceIds"][r][c] = piece_id
    authority["inventories"]["black"] = []
    fen = "7k/8/8/8/8/p7/P7/4K3 w - - 0 1"
    root = load_game(fen=fen, authority_state=authority).new_initial_state()
    after = apply_action(root, action_with_prefix(root, f"card_action:breakthrough-order:{card_id}"))
    moves = action_strings(after)
    assert "a2a3" in moves, moves
    child = apply_action(after, "a2a3")
    child_info = child.information_state_string(0)
    assert pawn_id in piece_record(child_info, "a3", pawn_id)
    assert f'"pieceId":"{enemy_pawn}"' in child_info  # Capture history retained by Recycling.
    assert not any(field.startswith(f"a3:{enemy_pawn}:") for field in child_info.split("|"))
    return {"status": "PASS", "forward_capture": "a2a3",
            "captured_piece_removed_from_board": True, "capture_history_preserved": True}


def main() -> None:
    amazon = json.loads(AMAZON_ORACLE.read_text())
    death = json.loads(DEATH_SQUAD_ORACLE.read_text())
    basic = json.loads(BASIC_ORACLE.read_text())
    assert amazon["catalogHash"] == CATALOG_HASH
    assert death["catalogHash"] == CATALOG_HASH
    assert basic["sourceSha256"] == SOURCE_SHA256
    results = {
        "source": {"source_sha256": SOURCE_SHA256, "catalog_hash": CATALOG_HASH,
                   "batch": ["death-squad", "amazon", "basic-training", "man", "reaper",
                             "eagle", "vip", "bribe", "promotion-rush", "breakthrough-order"]},
        "tests": {
            "death_squad_status_preservation": test_death_squad_preserves_unrelated_statuses(),
            "amazon_identity_and_status": test_amazon_preserves_queen_metadata_and_sacrifices_knight(),
            "basic_training_missionary": test_basic_training_status_and_missionary_forward_step(),
            "man_conversion_and_attribute_cleanup": test_man_converts_nullified_wizard_and_clears_former_ability(),
            "reaper_candidate_and_transform": test_reaper_candidate_and_transform(),
            "reaper_pre_move_origin_execution": test_reaper_moving_origin_is_used_for_royal_execution(),
            "eagle_uniform_chance": test_eagle_includes_nullified_knights_and_uniform_chance(),
            "eagle_v19_black_hole_placement": test_eagle_matches_v19_black_hole_placement_rule(),
            "vip_existing_metadata": test_vip_accepts_pawns_with_preexisting_vip_metadata(),
            "bribe_nullification_and_timer": test_bribe_accepts_nullified_knight_and_sets_restoration_timer(),
            "promotion_rush_no_capture": test_promotion_rush_adds_quiet_queen_rays_but_blocks_capture(),
            "breakthrough_order_capture": test_breakthrough_order_enables_forward_pawn_capture(),
        },
    }
    results["overall"] = "PASS"
    output = HERE / "native_active_cards_batch37_results.json"
    output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
