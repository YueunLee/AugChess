#!/usr/bin/env python3
"""Targeted tests for native Big Rook/Bishop fracture, installations, collapse.

The V19 full JS test suite is intentionally not run.  The source-side legal
move oracle was generated from the uploaded V19 engine's editor-mode API.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from load_native_large_effects_dev import load_game  # noqa: E402

ORACLE = HERE / "v19_large_piece_source_oracle.json"
MOVEMENT_ORACLE = HERE / "v19_large_piece_movement_oracle.json"
LARGE_TRANSITION_ORACLE = HERE / "v19_large_move_transition_oracle.json"
CAPTURE_ORACLE = HERE / "v19_large_body_capture_oracle.json"


def fen_board(fen: str):
    rows = fen.split()[0].split("/")
    board = []
    for row in rows:
        cells = []
        for ch in row:
            if ch.isdigit():
                cells.extend([None] * int(ch))
            else:
                cells.append(ch)
        assert len(cells) == 8
        board.append(cells)
    assert len(board) == 8
    return board


def square_rc(square: str):
    return 8 - int(square[1]), ord(square[0]) - ord("a")


def authority_state(
    fen: str,
    *,
    large: list[dict] | None = None,
    installations: list[dict] | None = None,
    collapse_depth: int | None = None,
):
    board = fen_board(fen)
    id_grid = [[None] * 8 for _ in range(8)]
    pieces = {}
    large_by_square = {x["storage_square"]: x for x in (large or [])}
    for r, row in enumerate(board):
        for c, symbol in enumerate(row):
            if symbol is None:
                continue
            sq = chr(ord("a") + c) + str(8 - r)
            color = "white" if symbol.isupper() else "black"
            base_type = {
                "p": "pawn", "n": "knight", "b": "bishop",
                "r": "rook", "q": "queen", "k": "king",
            }[symbol.lower()]
            spec = large_by_square.get(sq)
            piece_id = spec.get("instance_id", f"pi_{color}_{sq}") if spec else f"pi_{color}_{sq}"
            id_grid[r][c] = piece_id
            attrs = {"moved": False}
            type_override = None
            if spec:
                type_override = spec["type"]
                anchor = spec["anchor"]
                ar, ac = square_rc(anchor)
                missing = sorted(spec.get("missing", []))
                storage = spec.get("storage", 0)
                attrs.update({
                    "largeAnchor": anchor,
                    "anchorRow": ar,
                    "anchorCol": ac,
                    "largeMissingCells": missing,
                    "largeStorageCell": storage,
                    "largeFootprint": [
                        chr(ord("a") + ac + (i & 1)) + str(8 - (ar + (i >> 1)))
                        for i in range(4) if i not in missing
                    ],
                })
            pieces[piece_id] = {
                "color": color,
                "baseType": base_type,
                "typeOverride": type_override,
                "statuses": [],
                "attributes": attrs,
            }

    install_grid = [[[] for _ in range(8)] for _ in range(8)]
    for i, spec in enumerate(installations or []):
        r, c = square_rc(spec["square"])
        install_attrs = spec.get("attributes", {})
        if spec["kind"] == "monster" and not install_attrs:
            install_attrs = {"moved": True, "origin": spec["square"]}
        install_grid[r][c].append({
            "installationId": spec.get("id", f"bi_test_{i}"),
            "kind": spec["kind"],
            "owner": spec.get("owner"),
            "sourceCardInstanceId": None,
            "statuses": spec.get("statuses", ["active"]),
            "attributes": install_attrs,
        })

    terrain = [[None for _ in range(8)] for _ in range(8)]
    globals_ = []
    if collapse_depth is not None:
        globals_.append({
            "effectId": "fx1_" + "C" * 43,
            "kind": "collapse-state",
            "sourceCardInstanceId": None,
            "stacks": 1,
            "attributes": {"depth": collapse_depth},
        })

    return {
        "schemaVersion": 2,
        "gameId": "native-large-effect-test",
        "profile": {
            "engineVersion": "v19-source",
            "catalogVersion": "v19-large-piece-fixture",
            "rulesetVersion": "augment-authoritative-cards-v19",
            "catalogHash": "test-large-fracture-profile",
        },
        "board": {
            "schemaVersion": 1,
            "pieceIds": id_grid,
            "installations": install_grid,
            "terrain": terrain,
        },
        "pieces": pieces,
        "inventories": {"white": [], "black": []},
        "draft": {
            "schemaVersion": 2, "version": 0, "phase": "COMPLETE",
            "status": "COMPLETE", "pickIndex": 0,
            "pickingColor": None, "offer": None,
        },
        "effects": {
            "global": globals_,
            "colors": {"white": [], "black": []},
            "pieces": {}, "timed": [],
        },
        "pending": {"triggers": [], "actionWindows": []},
        "rng": {
            "schemaVersion": 1, "algorithm": "v19-source-test",
            "gameId": "native-large-effect-test",
            "rulesetVersion": "augment-authoritative-cards-v19",
            "catalogVersion": "v19-large-piece-fixture",
            "commitment": "fixture", "wordCursor": 0,
        },
        "salts": {"visibilitySalt": 0, "endgameSalt": 0},
    }


def action_strings(state):
    return [state.action_to_string(a) for a in state.legal_actions()]


def find_action(state, exact: str):
    found = [a for a in state.legal_actions() if state.action_to_string(a) == exact]
    assert len(found) == 1, (exact, action_strings(state))
    return found[0]


def large_targets(state, origin, type_name):
    prefix = origin
    suffix = f":{type_name}"
    found = []
    for action in state.legal_actions():
        text = state.action_to_string(action)
        if text.startswith(prefix) and text.endswith(suffix):
            found.append(text[2:4])
    return sorted(found)


def test_source_oracle():
    # The original oracle file also contains older editor snapshots where an
    # ordinary pawn is placed inside a full 2x2 Big Rook/Bishop footprint.
    # Those snapshots are not valid Card Authority State V2 large-body states,
    # so only the non-overlapping Big Rook oracle case is asserted here.
    data = json.loads(ORACLE.read_text())
    case = next(x for x in data["cases"] if x["name"] == "big_rook_base")
    board = [[None] * 8 for _ in range(8)]
    board[7][7] = "wK"
    board[0][7] = "bK"
    for square, color, _base in case.get("board", []):
        r, c = square_rc(square)
        board[r][c] = "bP" if color == "black" else "wP"
    r, c = square_rc("b3")
    board[r][c] = "wP"
    rows = []
    for row in board:
        out = ""
        empty = 0
        for cell in row:
            if cell is None:
                empty += 1
            else:
                if empty:
                    out += str(empty)
                    empty = 0
                out += cell[1].upper() if cell[0] == "w" else cell[1].lower()
        if empty:
            out += str(empty)
        rows.append(out)
    fen = "/".join(rows) + " w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook", "missing": [], "storage": 0}],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    actual = large_targets(state, "b3", "big-rook")
    expected = sorted(case["allowed"])
    assert actual == expected, {"case": case["name"], "expected": expected, "actual": actual}

    # Exact legal-action sets for isolated, valid 2x2 bodies are generated
    # directly from the uploaded V19 editor-mode source.
    movement_oracle = json.loads(MOVEMENT_ORACLE.read_text())
    assert movement_oracle["sourceSha256"] == "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
    for fixture in movement_oracle["fixtures"]:
        base = "R" if fixture["type"] == "bigRook" else "B"
        type_name = "big-rook" if fixture["type"] == "bigRook" else "big-bishop"
        fen = f"7k/8/8/8/8/1{base}6/8/7K w - - 0 1"
        authority = authority_state(
            fen,
            large=[{"storage_square": "b3", "anchor": "b3", "type": type_name}],
        )
        state = load_game(fen, authority_state=authority).new_initial_state()
        actual_targets = large_targets(state, "b3", type_name)
        assert actual_targets == fixture["allowed"], {
            "piece": fixture["type"], "expected": fixture["allowed"], "actual": actual_targets
        }

    return {
        "source_case": case["name"], "source_targets": len(actual),
        "unobstructed_big_rook_source_targets": 12,
        "unobstructed_big_bishop_source_targets": 8,
        "skipped_overlapping_snapshots": len(data["cases"]) - 1,
        "result": "PASS",
    }


def test_big_rook_transition_and_identity():
    fen = "2p4k/8/8/8/8/1P6/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    action = find_action(state, "b3b8:big-rook")
    next_state = state.child(action)
    info = next_state.information_state_string(0)
    assert "largeAnchor=b8" in info
    assert "missing=" in info
    assert "pi_black_c8" not in info
    assert next_state.to_string().startswith("1P5k/8/8/8/8/8/8/7K")
    source_transition = json.loads(LARGE_TRANSITION_ORACLE.read_text())
    assert source_transition["sourceSha256"] == "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
    assert source_transition["sourceAllowed"] is True
    assert source_transition["blackPawnAtC8Removed"] is True
    assert source_transition["largeRookAttributes"]["largeAnchor"] == "b8"
    assert source_transition["largeRookAttributes"]["largeFootprint"] == ["b8", "c8", "b7", "c7"]
    assert source_transition["largeRookAttributes"]["largeMissingCells"] == []
    assert source_transition["largeRookAttributes"]["moved"] is True
    return {"transition": "Big Rook b3-b8 captures c8 pawn; identity/anchor updated", "result": "PASS"}


def test_fractured_large_piece_storage_relocation():
    fen = "7k/8/8/8/2pR4/8/8/K7 w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "d4", "anchor": "c4", "type": "big-rook", "missing": [0], "storage": 1}],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    nxt = state.child(find_action(state, "d4b4:big-rook"))
    info = nxt.information_state_string(0)
    assert "largeAnchor=b4" in info
    assert "missing=0," in info
    assert "footprint=c4,b3,c3," in info
    assert nxt.to_string().startswith("7k/8/8/8/2R5/8/8/K7")
    return {"fracture": "existing missing cell preserved and identity moved to first surviving cell", "result": "PASS"}



def test_ordinary_piece_fractures_large_body():
    # Compare the two ordinary-capture cases with targeted snapshots produced
    # by the uploaded V19 source. The source session also resolves unrelated
    # random environment effects; these tests compare only large-body metadata.
    source = json.loads(CAPTURE_ORACLE.read_text())
    assert source["sourceSha256"] == "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
    source_by_move = {(x["rookAt"], x["rookTo"]): x for x in source["fixtures"]}

    # An ordinary rook captures a live non-storage footprint cell of a full
    # Big Bishop. V19 fractures one contacted cell; it does not remove the
    # complete large-piece identity on the first contact.
    fen = "7k/8/8/8/3b4/8/4R3/K7 w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "d4", "anchor": "d4", "type": "big-bishop"}],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    action = find_action(state, "e2e3")
    nxt = state.child(action)
    info = nxt.information_state_string(1)
    assert "largeAnchor=d4" in info
    assert "missing=3," in info
    assert "footprint=d4,e4,d3," in info
    src_nonstorage = source_by_move[("e2", "e3")]
    assert src_nonstorage["sourceAllowed"] is True
    assert src_nonstorage["pieceSurvives"] is True
    assert src_nonstorage["afterLargeAttributes"]["largeMissingCells"] == [3]
    assert src_nonstorage["afterLargeAttributes"]["largeFootprint"] == ["d4", "e4", "d3"]
    assert "pi_black_d4" in info
    assert "e3:pi_white_e2:rook" in info
    assert nxt.to_string().startswith("7k/8/8/8/3b4/4R3/8/K7")

    # Capturing the cell that currently stores the large-piece identity must
    # relocate the identity to the first surviving cell before the attacker
    # occupies the captured square.
    storage_fen = "7k/8/8/8/2Rb4/8/8/K7 w - - 0 1"
    storage_authority = authority_state(
        storage_fen,
        large=[{"storage_square": "d4", "anchor": "d4", "type": "big-bishop"}],
    )
    storage_state = load_game(storage_fen, authority_state=storage_authority).new_initial_state()
    storage_next = storage_state.child(find_action(storage_state, "c4d4"))
    storage_info = storage_next.information_state_string(1)
    assert "largeAnchor=d4" in storage_info
    assert "missing=0," in storage_info
    assert "footprint=e4,d3,e3," in storage_info
    src_storage = source_by_move[("c4", "d4")]
    assert src_storage["sourceAllowed"] is True
    assert src_storage["pieceSurvives"] is True
    assert src_storage["afterLargeAttributes"]["largeMissingCells"] == [0]
    assert src_storage["afterLargeAttributes"]["largeStorageCell"] == 1
    assert src_storage["afterLargeAttributes"]["largeFootprint"] == ["e4", "d3", "e3"]
    assert "e4:pi_black_d4:bishop:big-bishop" in storage_info
    assert "d4:pi_white_c4:rook" in storage_info

    # If the large body has already lost one cell, an ordinary contact on a
    # second distinct live cell defeats the whole identity.
    second_fen = "7k/8/8/8/4b3/8/4R3/K7 w - - 0 1"
    second_authority = authority_state(
        second_fen,
        large=[{"storage_square": "e4", "anchor": "d4", "type": "big-bishop", "missing": [0], "storage": 1}],
    )
    second_state = load_game(second_fen, authority_state=second_authority).new_initial_state()
    second_next = second_state.child(find_action(second_state, "e2e3"))
    second_info = second_next.information_state_string(1)
    assert "pi_black_e4" not in second_info
    assert "largeAnchor=d4" not in second_info
    assert second_next.to_string().startswith("7k/8/8/8/8/4R3/8/K7")

    return {
        "ordinary_piece_contact": "non-storage footprint contact fractures one body cell",
        "ordinary_storage_cell_contact": "storage identity relocates before attacker occupies storage cell",
        "ordinary_second_fracture": "second distinct ordinary contact defeats the large identity",
        "result": "PASS",
    }

def test_large_vs_large_cell_damage():
    fen = "k7/8/8/8/1R1b4/8/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[
            {"storage_square": "b4", "anchor": "b4", "type": "big-rook", "missing": [1], "storage": 0},
            {"storage_square": "d4", "anchor": "d4", "type": "big-bishop", "missing": [], "storage": 0},
        ],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    nxt = state.child(find_action(state, "b4c4:big-rook"))
    info = nxt.information_state_string(1)
    assert "largeAnchor=d4" in info
    assert "missing=2," in info
    assert "footprint=d4,e4,e3," in info
    assert any(x.startswith("d4") and x.endswith(":big-bishop") for x in action_strings(nxt))
    return {"large_interaction": "single intersected body cell fractures, does not defeat target", "result": "PASS"}



def test_large_capture_limits():
    # A Big Rook's one-square orthogonal landing has at most two newly occupied
    # cells and may capture both. The two targets share the same landing.
    rook_fen = "7k/8/8/8/1pp5/1P6/8/7K w - - 0 1"
    rook_authority = authority_state(
        rook_fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}],
    )
    rook_state = load_game(rook_fen, authority_state=rook_authority).new_initial_state()
    rook_next = rook_state.child(find_action(rook_state, "b3b4:big-rook"))
    assert "black_b4" not in rook_next.information_state_string(0)
    assert "black_c4" not in rook_next.information_state_string(0)
    assert "b4,c4,b3,c3" in rook_next.information_state_string(0)

    # A Big Bishop's diagonal landing has three new cells; three distinct
    # opponents on those cells are a legal maximum-capture landing.
    bishop_fen = "7k/8/8/8/2pp4/1P1p4/8/7K w - - 0 1"
    bishop_authority = authority_state(
        bishop_fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-bishop"}],
    )
    bishop_state = load_game(bishop_fen, authority_state=bishop_authority).new_initial_state()
    bishop_next = bishop_state.child(find_action(bishop_state, "b3c4:big-bishop"))
    info = bishop_next.information_state_string(0)
    for piece_id in ("pi_black_c4", "pi_black_d4", "pi_black_d3"):
        assert piece_id not in info
    assert "largeAnchor=c4" in info
    return {"capture_limits": "Big Rook captures 2 and Big Bishop captures 3 in one landing", "result": "PASS"}


def test_second_fracture_defeats_large_piece():
    # The black Big Bishop has already lost cell 1. The white Big Rook landing
    # hits cell 2, so the two-cell fracture threshold removes the whole unit.
    fen = "k7/8/8/8/1R1b4/8/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[
            {"storage_square": "b4", "anchor": "b4", "type": "big-rook", "missing": [1], "storage": 0},
            {"storage_square": "d4", "anchor": "d4", "type": "big-bishop", "missing": [1], "storage": 0},
        ],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    nxt = state.child(find_action(state, "b4c4:big-rook"))
    info = nxt.information_state_string(1)
    assert "pi_black_d4" not in info
    assert "largeAnchor=d4" not in info
    return {"large_lifecycle": "second distinct body-cell fracture defeats and removes large piece", "result": "PASS"}


def test_installation_blocking_and_large_scarecrow_capture():
    fen = "7k/8/8/8/8/1P6/8/7K w - - 0 1"
    large = [{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}]

    def has_move(kind, owner):
        authority = authority_state(
            fen, large=large,
            installations=[{"square": "b2", "kind": kind, "owner": owner, "id": f"bi_{kind}_{owner}"}],
        )
        state = load_game(fen, authority_state=authority).new_initial_state()
        return state, "b3b2:big-rook" in action_strings(state)

    neutral_scarecrow, ok = has_move("scarecrow", None)
    assert ok
    after = neutral_scarecrow.child(find_action(neutral_scarecrow, "b3b2:big-rook"))
    assert "bi_scarecrow_None" not in after.information_state_string(0)

    enemy_scarecrow, ok = has_move("scarecrow", "black")
    assert ok
    own_scarecrow, ok = has_move("scarecrow", "white")
    assert not ok

    for kind in ("wall", "football", "monster"):
        _, ok = has_move(kind, None)
        assert not ok, kind

    # Ordinary movers cannot move onto installations, including a scarecrow.
    plain_fen = "7k/8/8/8/8/1R6/8/7K w - - 0 1"
    plain = load_game(plain_fen, authority_state=authority_state(
        plain_fen, installations=[{"square": "b2", "kind": "scarecrow", "owner": "black"}]
    )).new_initial_state()
    assert "b3b2" not in action_strings(plain)
    return {"installations": "neutral/enemy scarecrow capturable only by large body; own scarecrow and wall/football/monster block", "result": "PASS"}


def test_collapse_state_depth():
    fen = "7k/8/8/8/8/1P6/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}],
        collapse_depth=1,
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    moves = action_strings(state)
    assert "b3b4:big-rook" in moves
    assert "b3a3:big-rook" not in moves
    assert "b3b2:big-rook" not in moves

    ordinary_fen = "7k/8/8/8/8/1R6/8/7K w - - 0 1"
    ordinary = load_game(ordinary_fen, authority_state=authority_state(
        ordinary_fen, collapse_depth=1,
    )).new_initial_state()
    assert "b3a3" not in action_strings(ordinary)
    return {"collapse": "depth-1 perimeter blocks both normal and large landing cells", "result": "PASS"}


def test_fail_closed_unknown_installation():
    fen = "7k/8/8/8/8/1P6/8/7K w - - 0 1"
    authority = authority_state(
        fen,
        large=[{"storage_square": "b3", "anchor": "b3", "type": "big-rook"}],
        installations=[{"square": "c4", "kind": "unrecognized-installation", "owner": None}],
    )
    state = load_game(fen, authority_state=authority).new_initial_state()
    try:
        state.legal_actions()
    except Exception as exc:
        assert "UNSUPPORTED_NATIVE_STATE_CONTEXT" in str(exc)
    else:
        raise AssertionError("unknown installation must fail closed")
    return {"unsupported state": "unknown installation is rejected", "result": "PASS"}


def main():
    results = {
        "source_action_oracle": test_source_oracle(),
        "big_rook_transition": test_big_rook_transition_and_identity(),
        "fracture_storage": test_fractured_large_piece_storage_relocation(),
        "ordinary_piece_fracture": test_ordinary_piece_fractures_large_body(),
        "large_vs_large": test_large_vs_large_cell_damage(),
        "capture_limits": test_large_capture_limits(),
        "second_fracture": test_second_fracture_defeats_large_piece(),
        "installations": test_installation_blocking_and_large_scarecrow_capture(),
        "collapse_state": test_collapse_state_depth(),
        "fail_closed": test_fail_closed_unknown_installation(),
    }
    print(json.dumps(results, ensure_ascii=False, indent=2))
    out = HERE / "native_large_effects_targeted_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(f"WROTE {out}")


if __name__ == "__main__":
    main()
