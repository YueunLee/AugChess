#!/usr/bin/env python3
"""Differential tests for the V19 no-card base movement subgame.

The expected move sets and transitions are generated from the pinned V19 source
engine. This test targets the current Native large-effects Game/State; it does
not load the retired augment_chess_v19_native_base_dev plugin.
"""
from __future__ import annotations

import json
from pathlib import Path

from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
MOVE_ORACLE = HERE / "v19_base_chess_oracle.json"
TRANSITION_ORACLE = HERE / "v19_base_transition_oracle.json"


def position_to_fen(pos: dict) -> str:
    ranks = []
    for row in pos["board"]:
        out, empty = [], 0
        for piece in row:
            if piece is None:
                empty += 1
            else:
                if empty:
                    out.append(str(empty))
                    empty = 0
                out.append(piece[1].lower() if piece[0] == "b" else piece[1].upper())
        if empty:
            out.append(str(empty))
        ranks.append("".join(out))

    rights = pos["castlingRights"]
    castling = "".join(
        flag
        for flag, enabled in (
            ("K", rights["white"]["kingSide"]),
            ("Q", rights["white"]["queenSide"]),
            ("k", rights["black"]["kingSide"]),
            ("q", rights["black"]["queenSide"]),
        )
        if enabled
    ) or "-"
    return (
        "/".join(ranks)
        + (" w " if pos["turn"] == "white" else " b ")
        + castling
        + " "
        + (pos["enPassantTarget"] or "-")
        + f" {pos['halfmoveClock']} {pos['fullmoveNumber']}"
    )


def native_game_for_position(pos: dict):
    return load_game(fen=position_to_fen(pos))


def native_snapshot(state) -> dict:
    fen = state.to_string().split()
    board = []
    for rank in fen[0].split("/"):
        expanded = []
        for char in rank:
            expanded.extend(["."] * int(char) if char.isdigit() else [char])
        board.append([
            None if piece == "." else ("w" if piece.isupper() else "b") + piece.upper()
            for piece in expanded
        ])

    rights = fen[2]
    terminal = bool(state.is_terminal())
    returns = state.returns()
    winner = "white" if returns[0] > 0 else "black" if returns[1] > 0 else None
    info_parts = state.information_state_string(0).split("|")
    info_fields = {
        item.split("=", 1)[0]: item.split("=", 1)[1]
        for item in info_parts[2:] if "=" in item
    }
    termination = info_fields.get("termination") or None

    return {
        "board": board,
        "turn": "white" if fen[1] == "w" else "black",
        "castlingRights": {
            "white": {"kingSide": "K" in rights, "queenSide": "Q" in rights},
            "black": {"kingSide": "k" in rights, "queenSide": "q" in rights},
        },
        "enPassantTarget": None if fen[3] == "-" else fen[3],
        "halfmoveClock": int(fen[4]),
        "fullmoveNumber": int(fen[5]),
        "status": "finished" if terminal else "active",
        "winner": winner,
        "termination": termination,
    }


def compare_transition(case: dict) -> None:
    game = native_game_for_position(case["before"])
    state = game.new_initial_state()
    action_map = {state.action_to_string(a): a for a in state.legal_actions()}
    assert case["move"] in action_map, (
        case["label"], case["move"], sorted(action_map)
    )
    state.apply_action(action_map[case["move"]])
    actual = native_snapshot(state)
    expected = case["after"]
    for field in (
        "board", "turn", "castlingRights", "enPassantTarget",
        "halfmoveClock", "fullmoveNumber", "status", "winner", "termination",
    ):
        assert actual[field] == expected[field], (
            case["label"], case["move"], field, actual[field], expected[field]
        )


def main() -> None:
    move_oracle = json.loads(MOVE_ORACLE.read_text(encoding="utf-8-sig"))
    transition_oracle = json.loads(TRANSITION_ORACLE.read_text(encoding="utf-8-sig"))

    legal_count = 0
    fixture_results = []
    for fixture in move_oracle["fixtures"]:
        game = native_game_for_position(fixture["position"])
        state = game.new_initial_state()
        actual_moves = sorted(state.action_to_string(a) for a in state.legal_actions())
        expected_moves = sorted(fixture["moves"])
        missing = sorted(set(expected_moves) - set(actual_moves))
        extra = sorted(set(actual_moves) - set(expected_moves))
        assert not missing and not extra, {
            "fixture": fixture["label"],
            "missing_native_moves": missing,
            "extra_native_moves": extra,
        }
        clone = state.clone()
        assert clone.to_string() == state.to_string()
        assert sorted(clone.action_to_string(a) for a in clone.legal_actions()) == expected_moves
        legal_count += len(actual_moves)
        fixture_results.append({"fixture": fixture["label"], "legal_actions": len(actual_moves), "result": "PASS"})

    for transition in transition_oracle["transitions"]:
        compare_transition(transition)

    # V19 base rules intentionally allow non-king moves while the King is
    # attacked; the exact source oracle has 19 actions in this position.
    attacked = next(x for x in move_oracle["fixtures"] if x["label"] == "fools_mate_attacked_king")
    attacked_state = native_game_for_position(attacked["position"]).new_initial_state()
    assert not attacked_state.is_terminal()
    assert len(attacked_state.legal_actions()) == 19

    result = {
        "result": "PASS",
        "game": "augment_chess_v19_native_large_effects_dev",
        "source_sha256": move_oracle.get("sourceSha256"),
        "legal_action_fixtures": len(move_oracle["fixtures"]),
        "legal_actions_compared": legal_count,
        "transition_fixtures": len(transition_oracle["transitions"]),
        "v19_attacked_king_semantics": "PASS: 19 legal actions; state not terminal",
        "fixtures": fixture_results,
    }
    output = HERE / "native_v19_base_differential_results.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
