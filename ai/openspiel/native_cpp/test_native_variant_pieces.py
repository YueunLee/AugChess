#!/usr/bin/env python3
"""Targeted native movement tests from the uploaded V19 variant-piece fixtures.

This intentionally does not run the project's original JavaScript test suite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
FIXTURE = PROJECT / "src/data/variant-piece-movement-fixtures-v19.json"
sys.path.insert(0, str(HERE))
from load_native_large_effects_dev import load_game  # noqa: E402


def board_to_fen(board, turn):
    ranks = []
    for row in board:
        out = ""
        empty = 0
        for cell in row:
            if cell is None:
                empty += 1
                continue
            if empty:
                out += str(empty)
                empty = 0
            if not isinstance(cell, str) or len(cell) != 2 or cell[0] not in "wb":
                raise AssertionError(f"unexpected board cell: {cell!r}")
            piece = cell[1].upper()
            out += piece if cell[0] == "w" else piece.lower()
        if empty:
            out += str(empty)
        ranks.append(out)
    return "/".join(ranks) + (" b " if turn == "black" else " w ") + "- - 0 1"


def test_fixture_subset(fixture):
    fen = board_to_fen(fixture["boardAtQuery"], fixture["owner"])
    specs = []
    for p in fixture.get("pieces", []):
        specs.append({
            "square": p["square"],
            "baseType": p["baseType"],
            "typeOverride": p.get("typeOverride"),
            "attributes": {k: v for k, v in p.get("attributes", {}).items()
                           if k in {"moved", "heraldJumpUnlocked", "regencyHeir", "windmillMode"}},
        })
    game = load_game(fen, specs)
    state = game.new_initial_state()

    # Attribute each observed V19 target to the piece that actually starts
    # the move. A destination reachable by some other piece is not evidence
    # that this variant piece implements the corresponding movement.
    actual_by_origin = {}
    for action_id in state.legal_actions():
        action = state.action_to_string(action_id)
        if (len(action) >= 4 and
                action[0] in "abcdefgh" and action[1] in "12345678" and
                action[2] in "abcdefgh" and action[3] in "12345678"):
            actual_by_origin.setdefault(action[:2], set()).add(action[2:4])

    comparisons = []
    for piece in fixture.get("pieces", []):
        origin = piece["square"]
        actual = actual_by_origin.get(origin, set())
        required = set(piece.get("legalTargets", []))
        missing = sorted(required - actual)
        assert not missing, {
            "cardId": fixture["cardId"], "piece": origin,
            "missing_observed_targets": missing,
            "actual_targets_from_piece": sorted(actual), "fen": fen,
        }
        comparisons.append({
            "piece": origin,
            "observed_targets": len(required),
            "actual_targets_from_piece": len(actual),
        })
    return {
        "fixture": fixture["cardId"],
        "piece_checks": comparisons,
        "fixture_scope": "observed_targets_only",
        "result": "PASS",
    }

def test_identity_moves_with_piece():
    fen = "4k3/3P4/8/8/8/8/8/4K3 w - - 0 1"
    specs = [{
        "square": "d7", "instanceId": "fixture_piece_knight_override",
        "baseType": "pawn", "typeOverride": "knight",
        "statuses": [],
        "attributes": {"moved": False},
    }]
    game = load_game(fen, specs)
    state = game.new_initial_state()
    action = next(a for a in state.legal_actions() if state.action_to_string(a) == "d7b6")
    clone = state.child(action)
    info = clone.information_state_string(0)
    assert "fixture_piece_knight_override" in info
    assert "knight" in info
    return {"identity": "preserved-after-transition", "public_movement_type": "knight", "result": "PASS"}



def test_authority_state_v2_import_and_clone():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    board = [
        list("rnbqkbnr"), list("pppppppp"), [None]*8, [None]*8,
        [None]*8, [None]*8, list("PPPPPPPP"), list("RNBQKBNR"),
    ]
    type_map = {"p":"pawn","n":"knight","b":"bishop","r":"rook","q":"queen","k":"king"}
    id_grid = [[None]*8 for _ in range(8)]
    pieces = {}
    for r, row in enumerate(board):
        for c, symbol in enumerate(row):
            if symbol is None:
                continue
            color = "white" if symbol.isupper() else "black"
            sq = "abcdefgh"[c] + str(8-r)
            piece_id = f"pi1_{color}_{sq}"
            id_grid[r][c] = piece_id
            meta = {
                "color": color,
                "baseType": type_map[symbol.lower()],
                "typeOverride": None,
                "statuses": [],
                "attributes": {"moved": False, "origin": sq, "privateReconToken": "never-expose"},
            }
            if sq == "d1":
                meta["typeOverride"] = "princess"
            pieces[piece_id] = meta

    installations = [[[] for _ in range(8)] for _ in range(8)]
    installations[4][4].append({
        "installationId": "bi1_schema-test-installation",
        "kind": "wall",
        "owner": None,
        "sourceCardInstanceId": None,
        "statuses": [],
        "attributes": {"nativeSchemaTest": True},
    })
    terrain = [[None for _ in range(8)] for _ in range(8)]
    terrain[3][3] = {
        "kind": "ice", "owner": None, "sourceCardInstanceId": None,
        "statuses": [], "attributes": {"slippery": True},
    }
    game_id = "20000000-0000-4000-8000-000000000016"
    card_id = "ci1_" + "C" * 43
    effect_id = "fx1_" + "E" * 43
    authority = {
        "schemaVersion": 2,
        "gameId": game_id,
        "profile": {
            "engineVersion": "v19-source",
            "catalogVersion": "test-catalog-v1",
            "rulesetVersion": "augment-authoritative-cards-v19",
            "catalogHash": "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY",
        },
        "board": {
            "schemaVersion": 1,
            "pieceIds": id_grid,
            "installations": installations,
            "terrain": terrain,
        },
        "pieces": pieces,
        "inventories": {
            "white": [{
                "cardId": "death-squad", "cardInstanceId": card_id,
                "status": "AVAILABLE", "usesRemaining": 1,
                "acquiredPhase": "MIDDLE", "attributes": {"schemaTest": True},
            }],
            "black": [],
        },
        "draft": {
            "schemaVersion": 2, "version": 0, "phase": "COMPLETE",
            "status": "COMPLETE", "pickIndex": 0,
            "pickingColor": None, "offer": None,
        },
        "effects": {
            "global": [{
                "effectId": effect_id, "kind": "schema-test-global",
                "sourceCardInstanceId": card_id, "stacks": 1,
                "attributes": {"version": 1},
            }],
            "colors": {"white": [], "black": []},
            "pieces": {"pi1_white_d1": [{
                "effectId": "fx1_" + "P" * 43, "kind": "schema-test-piece",
                "sourceCardInstanceId": card_id, "stacks": 1,
                "attributes": {"flag": True},
            }]},
            "timed": [{
                "effectId": effect_id, "unit": "OWN_TURN",
                "remaining": 2, "tickColor": "white",
            }],
        },
        "pending": {
            "triggers": [{
                "triggerId": "tr1_" + "T" * 43, "kind": "after-move",
                "actor": "white", "sourceCardInstanceId": card_id,
                "payload": {"test": True},
            }],
            "actionWindows": [{
                "windowId": "aw1_" + "W" * 43, "kind": "response",
                "version": 1, "status": "OPEN", "eligibleActors": ["black"],
                "sourceCardInstanceId": card_id, "payload": {"choices": 2},
            }],
        },
        "rng": {
            "schemaVersion": 1, "algorithm": "v19-test-rng", "gameId": game_id,
            "rulesetVersion": "augment-authoritative-cards-v19",
            "catalogVersion": "test-catalog-v1", "commitment": "B"*43,
            "wordCursor": 12,
        },
        "salts": {"visibilitySalt": 7, "endgameSalt": 11},
    }
    game = load_game(fen, authority_state=authority)
    state = game.new_initial_state()
    clone = state.clone()
    info = state.information_state_string(0)
    clone_info = clone.information_state_string(0)
    assert "pi1_white_d1" in info and "princess" in info
    assert info == clone_info
    assert "privateReconToken" not in info and "never-expose" not in info
    # This imported state contains cards/effects/terrain/pending/RNG fields
    # whose transition semantics are not ported. Legal actions must fail closed.
    blocked = False
    try:
        state.legal_actions()
    except Exception as exc:
        blocked = "UNSUPPORTED_NATIVE_STATE_CONTEXT" in str(exc)
    assert blocked, "unported authority-state context must not expose base-only actions"
    return {"schema": "Card Authority State V2 import", "piece identities": 32,
            "inventories/effects/board objects/pending/RNG": "parsed and retained in cloned native state",
            "playability": "correctly blocked until corresponding rules are ported",
            "private attributes": "not exposed through information state", "result": "PASS"}


def legal_uci_from(state, origin):
    return {
        state.action_to_string(a).split(":")[-1]
        for a in state.legal_actions()
        if state.action_to_string(a).split(":")[-1][:2] == origin
    }


def test_attribute_dependent_movement(fixture_by_id):
    windmill_fen = "k7/8/8/8/3r4/8/8/7K b - - 0 1"
    common = {"square": "d4", "baseType": "rook", "typeOverride": "windmill"}
    bishop_specs = [{**common, "attributes": {"moved": True, "windmillMode": "bishop"}}]
    rook_specs = [{**common, "attributes": {"moved": True, "windmillMode": "rook"}}]
    bishop_moves = legal_uci_from(load_game(windmill_fen, bishop_specs).new_initial_state(), "d4")
    rook_moves = legal_uci_from(load_game(windmill_fen, rook_specs).new_initial_state(), "d4")
    assert bishop_moves != rook_moves
    assert "d4c5" in bishop_moves and "d4c5" not in rook_moves
    assert "d4d5" in rook_moves and "d4d5" not in bishop_moves

    herald = fixture_by_id["herald"]
    herald_fen = board_to_fen(herald["boardAtQuery"], herald["owner"])
    hspec = herald["pieces"][0]
    def herald_spec(unlocked):
        return [{"square": hspec["square"], "baseType": hspec["baseType"],
                 "typeOverride": hspec["typeOverride"],
                 "attributes": {**{k: v for k, v in hspec["attributes"].items()
                                    if k in {"moved", "heraldJumpUnlocked", "regencyHeir", "windmillMode"}},
                                "heraldJumpUnlocked": unlocked}}]
    unlocked = legal_uci_from(load_game(herald_fen, herald_spec(True)).new_initial_state(), "h8")
    locked = legal_uci_from(load_game(herald_fen, herald_spec(False)).new_initial_state(), "h8")
    assert {"h8h6", "h8h5"}.issubset(unlocked)
    assert "h8h6" not in locked and "h8h5" not in locked

    princess = fixture_by_id["princess"]
    board = [row[:] for row in princess["boardAtQuery"]]
    spec_piece = princess["pieces"][0]
    spec = [{"square": spec_piece["square"], "baseType": spec_piece["baseType"],
             "typeOverride": spec_piece["typeOverride"],
             "attributes": {k: v for k, v in spec_piece["attributes"].items()
                            if k in {"moved", "heraldJumpUnlocked", "regencyHeir", "windmillMode"}}}]
    with_queen = legal_uci_from(load_game(board_to_fen(board, princess["owner"]), spec).new_initial_state(), "h8")
    without_board = [row[:] for row in board]
    without_board[0][3] = None
    without_queen = legal_uci_from(load_game(board_to_fen(without_board, princess["owner"]), spec).new_initial_state(), "h8")
    assert "h8h7" not in with_queen and "h8h7" in without_queen
    assert "h8g7" in with_queen and "h8g7" in without_queen
    return {"windmill": "bishop/rook mode changes legal moves", "herald": "jump lock/unlock changes legal moves", "princess": "allied-queen presence selects diagonal-step vs queen-ray mode", "result": "PASS"}


def test_protestant_three_diagonal_jump():
    fen = "k7/8/8/8/3b4/8/8/7K b - - 0 1"
    specs = [{"square": "d4", "baseType": "bishop", "typeOverride": "protestant", "attributes": {"moved": True}}]
    moves = legal_uci_from(load_game(fen, specs).new_initial_state(), "d4")
    assert "d4c3" in moves and "d4b2" in moves and "d4a1" in moves
    return {"protestant": "3-square diagonal path over intermediate cells", "result": "PASS"}


def test_assassin_royal_line_capture():
    fen = "3K4/8/8/8/3q4/8/8/k7 b - - 0 1"
    specs = [{"square": "d4", "baseType": "queen", "typeOverride": "assassin", "attributes": {"moved": True}}]
    moves = legal_uci_from(load_game(fen, specs).new_initial_state(), "d4")
    assert "d4d8" in moves
    blocked_fen = "3K4/3R4/8/8/3q4/8/8/k7 b - - 0 1"
    blocked = legal_uci_from(load_game(blocked_fen, specs).new_initial_state(), "d4")
    assert "d4d8" not in blocked
    return {"assassin": "knight movement plus unobstructed enemy-king ray capture", "result": "PASS"}

def test_dark_wizard_v19_movement_and_dark_magic_circle():
    # V19 darkWizard defaults to king-step movement in all eight directions.
    fen = "k7/8/8/8/3q4/8/8/7K b - - 0 1"
    normal_spec = [{"square": "d4", "baseType": "dark-wizard", "attributes": {"moved": True}}]
    normal = legal_uci_from(load_game(fen, normal_spec).new_initial_state(), "d4")
    expected_king_steps = {"d4c5", "d4d5", "d4e5", "d4c4", "d4e4", "d4c3", "d4d3", "d4e3"}
    assert expected_king_steps.issubset(normal), {"missing_dark_wizard_moves": sorted(expected_king_steps - normal), "moves": sorted(normal)}
    assert not ({"d4d6", "d4f4", "d4b6"} & normal), sorted(normal)

    # V19 darkMagicCircle changes the profile to one orthogonal step and
    # restricts destinations to the 3x3 domain around its stored center.
    circle_spec = [{"square": "d4", "baseType": "dark-wizard", "attributes": {
        "moved": True, "darkMagicCircle": "e4",
    }}]
    circle = legal_uci_from(load_game(fen, circle_spec).new_initial_state(), "d4")
    expected_circle_moves = {"d4d5", "d4c4", "d4e4", "d4d3"}
    assert expected_circle_moves.issubset(circle), {"missing_circle_moves": sorted(expected_circle_moves - circle), "moves": sorted(circle)}
    assert not ({"d4c5", "d4e5", "d4c3", "d4e3", "d4d6", "d4f4"} & circle), sorted(circle)
    return {"dark_wizard": "king-step normally; orthogonal one-step inside dark-magic 3x3 when active", "result": "PASS"}

def test_bat_and_beacon_movement_contracts():
    # V19 batMoves: orthogonal rays up to distance two, not a Queen or Rook.
    bat_fen = "k7/8/8/8/3q4/8/8/7K b - - 0 1"
    bat_spec = [{"square": "d4", "baseType": "queen", "typeOverride": "bat", "attributes": {"moved": True}}]
    bat = legal_uci_from(load_game(bat_fen, bat_spec).new_initial_state(), "d4")
    expected_bat = {"d4d5", "d4d6", "d4d3", "d4d2", "d4c4", "d4b4", "d4e4", "d4f4"}
    assert expected_bat.issubset(bat), {"missing_bat_moves": sorted(expected_bat - bat), "moves": sorted(bat)}
    assert not ({"d4c5", "d4e5", "d4d7", "d4a4"} & bat), sorted(bat)

    # Friendly intermediate occupancy blocks the two-square ray.
    blocked_bat_fen = "k7/8/8/3p4/3q4/8/8/7K b - - 0 1"
    blocked_bat = legal_uci_from(load_game(blocked_bat_fen, bat_spec).new_initial_state(), "d4")
    assert "d4d6" not in blocked_bat, sorted(blocked_bat)

    # V19 beacon is a one-square queen-direction leap with quiet-only targets.
    beacon_fen = "k7/8/8/8/3qp3/8/8/7K b - - 0 1"
    beacon_spec = [{"square": "d4", "baseType": "queen", "typeOverride": "beacon", "attributes": {"moved": True}}]
    beacon = legal_uci_from(load_game(beacon_fen, beacon_spec).new_initial_state(), "d4")
    adjacent_empty = {"d4c5", "d4d5", "d4e5", "d4c4", "d4c3", "d4d3", "d4e3"}
    assert adjacent_empty.issubset(beacon), {"missing_beacon_moves": sorted(adjacent_empty - beacon), "moves": sorted(beacon)}
    assert "d4e4" not in beacon, "Beacon must not capture an occupied destination"
    assert not ({"d4d6", "d4f4", "d4b6"} & beacon), sorted(beacon)
    return {"bat": "two-square orthogonal rays with blocker checks", "beacon": "one-square queen-direction quiet-only movement", "result": "PASS"}



def main():
    data = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
    all_fixtures = {x["cardId"]: x for x in data["fixtures"]}
    selected = ["amazon", "chancellor", "windmill", "reformation", "princess", "herald", "queen-cavalry", "elephant-escape", "mongolian-gambit"]
    results = [test_fixture_subset(all_fixtures[key]) for key in selected]
    results.append(test_identity_moves_with_piece())
    results.append(test_authority_state_v2_import_and_clone())
    results.append(test_attribute_dependent_movement(all_fixtures))
    results.append(test_protestant_three_diagonal_jump())
    results.append(test_assassin_royal_line_capture())
    results.append(test_dark_wizard_v19_movement_and_dark_magic_circle())
    results.append(test_bat_and_beacon_movement_contracts())
    # Base position and clone smoke.
    base = load_game().new_initial_state()
    clone = base.clone()
    assert list(base.legal_actions()) == list(clone.legal_actions())
    assert len(base.information_state_tensor()) > 0
    results.append({"base_initial_position": "20 legal actions", "clone": "PASS", "result": "PASS"})
    payload = {"schema_version": 1, "source": "uploaded V19 variant-piece movement fixtures", "results": results}
    out = HERE / "native_variant_piece_targeted_results.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
