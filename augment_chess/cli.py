"""Command-line interface for single-position Augment Chess analysis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .cards import assert_cards_supported, coverage_report
from .engine import (
    State,
    generate_actions,
    check_terminal,
    initial_state,
    parse_fen,
    state_from_dict,
)
from .search import Searcher, evaluate


def _read_state(path: str | None, fen: str | None) -> State:
    if path and fen:
        raise ValueError("Pass either --state or --fen, not both")
    if fen:
        return parse_fen(fen)
    if path:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("State JSON root must be an object")
        return state_from_dict(raw)
    return initial_state()


def _add_state_arguments(parser: argparse.ArgumentParser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--state", help="resolved board + card state JSON")
    group.add_argument("--fen", help="ordinary FEN; cannot represent cards or variant effects")


def _write_result(result: Any, output: str | None) -> None:
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="augment-chess",
        description="Analyze one resolved Augment Chess board-and-card state",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="return legal actions, best action, evaluation, and top candidates")
    _add_state_arguments(analyze)
    analyze.add_argument("--depth", type=int, default=4, help="turn changes searched (default: 4)")
    analyze.add_argument("--time-limit", type=float, default=2.0, help="search budget in seconds")
    analyze.add_argument("--nodes", type=int, default=None, help="maximum alpha-beta + quiescence nodes")
    analyze.add_argument("--top-k", type=int, default=5)
    analyze.add_argument("--output", help="also write JSON result to this path")

    moves = sub.add_parser("moves", help="list all generated legal player actions for a state")
    _add_state_arguments(moves)
    moves.add_argument("--output")

    validate = sub.add_parser("validate", help="validate a resolved state and fail on unsupported cards")
    validate.add_argument("--state", required=True)

    init = sub.add_parser("new-state", help="write the standard board as a starting state JSON")
    init.add_argument("--output", required=True)

    cards = sub.add_parser("card-coverage", help="show indexed card implementation/test status")
    cards.add_argument("--output")

    args = parser.parse_args(argv)
    try:
        if args.command == "card-coverage":
            _write_result(coverage_report(), args.output)
            return 0
        if args.command == "new-state":
            Path(args.output).write_text(
                json.dumps(initial_state().to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(f"Wrote {args.output}")
            return 0

        state = _read_state(getattr(args, "state", None), getattr(args, "fen", None))
        assert_cards_supported(state)
        if args.command == "validate":
            terminal = check_terminal(state)
            actions = [] if terminal is not None else generate_actions(state, respect_terminal=False)
            result = {
                "valid": True,
                "supported_card_state": True,
                "terminal": terminal,
                "legal_action_count": len(actions),
                "state_hash": state.state_hash(),
                "transposition_key": state.transposition_key(),
                "evaluation_cp": evaluate(state),
                "evaluation_perspective": state.turn,
            }
        elif args.command == "moves":
            terminal = check_terminal(state)
            actions = [] if terminal is not None else generate_actions(state, respect_terminal=False)
            result = {
                "legal_actions": actions,
                "legal_action_count": len(actions),
                "terminal": terminal,
                "state_hash": state.state_hash(),
            }
        else:
            result = Searcher().search(
                state,
                depth=args.depth,
                time_limit=args.time_limit,
                node_limit=args.nodes,
                top_k=args.top_k,
            )
        _write_result(result, getattr(args, "output", None))
        return 0
    except (ValueError, TypeError, NotImplementedError, KeyError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
