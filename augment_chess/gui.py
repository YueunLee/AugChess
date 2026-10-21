"""Local browser GUI for editing and analyzing a resolved Augment Chess state.

The GUI only exposes the engine's currently implemented card subset. Unsupported
cards are visible in the catalog but the engine rejects positions containing them.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
import webbrowser

from .cards import CARD_META, assert_cards_supported, coverage_report
from .engine import (
    State,
    add_acquired_card_effects,
    process_turn_start,
    process_automatic_effects,
    apply_action,
    check_terminal,
    generate_actions,
    initial_state,
    state_from_dict,
)
from .search import Searcher, evaluate

GUI_DIR = Path(__file__).with_name("gui")
INDEX_FILE = GUI_DIR / "index.html"


def _parse_state(payload: dict[str, Any]) -> State:
    raw = payload.get("state", payload)
    if not isinstance(raw, dict):
        raise ValueError("state must be a JSON object")
    return state_from_dict(raw)


def _api(payload: dict[str, Any], endpoint: str) -> dict[str, Any]:
    if endpoint == "/api/cards":
        return {"ok": True, **coverage_report()}
    if endpoint == "/api/default":
        return {"ok": True, "state": initial_state().to_dict()}

    state = _parse_state(payload)
    if endpoint == "/api/load":
        return {"ok": True, "state": state.to_dict()}

    if endpoint == "/api/normalize":
        # Used only after explicit state-setup edits/card acquisition in the GUI.
        # This applies implemented, deterministic acquisition-time passive effects.
        add_acquired_card_effects(state)
        state.outcome = None
        process_automatic_effects(state)
        if state.outcome is None:
            process_turn_start(state, state.turn)
        state.history = []
        state.reset_history_context_cache()
        state.append_history(state.position_key())
        return {"ok": True, "state": state.to_dict()}

    if endpoint == "/api/validate":
        assert_cards_supported(state)
        terminal = check_terminal(state)
        actions = [] if terminal else generate_actions(state, respect_terminal=False)
        return {
            "ok": True,
            "valid": True,
            "state": state.to_dict(),
            "terminal": terminal,
            "legal_actions": actions,
            "legal_action_count": len(actions),
            "evaluation_cp": evaluate(state),
            "state_hash": state.state_hash(),
        }

    if endpoint == "/api/moves":
        assert_cards_supported(state)
        terminal = check_terminal(state)
        actions = [] if terminal else generate_actions(state, respect_terminal=False)
        return {
            "ok": True,
            "state": state.to_dict(),
            "terminal": terminal,
            "legal_actions": actions,
            "legal_action_count": len(actions),
            "evaluation_cp": evaluate(state),
            "state_hash": state.state_hash(),
        }

    if endpoint == "/api/analyze":
        result = Searcher().search(
            state,
            depth=int(payload.get("depth", 3)),
            time_limit=float(payload.get("time_limit", 2.0)),
            node_limit=(None if payload.get("node_limit") in (None, "") else int(payload["node_limit"])),
            top_k=int(payload.get("top_k", 5)),
        )
        return {"ok": True, **result}

    if endpoint == "/api/apply":
        assert_cards_supported(state)
        action = payload.get("action")
        if not isinstance(action, dict):
            raise ValueError("action must be an object")
        next_state = apply_action(state, action)
        return {"ok": True, "state": next_state.to_dict(), "action": action,
                "terminal": next_state.outcome}

    raise ValueError(f"Unknown endpoint: {endpoint}")


class _Handler(BaseHTTPRequestHandler):
    server_version = "AugmentChessLocal/0.3"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/index.html"}:
            try:
                data = INDEX_FILE.read_bytes()
            except OSError as exc:
                self._send(500, str(exc).encode(), "text/plain; charset=utf-8")
                return
            self._send(200, data, "text/html; charset=utf-8")
            return
        if self.path == "/health":
            self._send(200, b'{"ok":true}', "application/json; charset=utf-8")
            return
        self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 10_000_000:
                raise ValueError("Request body is empty or exceeds 10 MB")
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Request root must be a JSON object")
            result = _api(raw, self.path)
            data = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8")
        except (ValueError, TypeError, KeyError, NotImplementedError, json.JSONDecodeError) as exc:
            data = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self._send(400, data, "application/json; charset=utf-8")
        except Exception as exc:  # Keep local server alive; expose useful API error.
            data = json.dumps({"ok": False, "error": f"Internal engine error: {exc}"},
                              ensure_ascii=False).encode("utf-8")
            self._send(500, data, "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args: Any) -> None:
        # Compact request logging; no client data beyond local endpoint paths.
        print(f"[gui] {self.address_string()} - {fmt % args}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch local Augment Chess state editor and analyzer")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1; use 0.0.0.0 to expose on LAN)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="do not automatically open a browser")
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), _Handler)
    url = f"http://{args.host if args.host != '0.0.0.0' else '127.0.0.1'}:{args.port}/"
    print(f"Augment Chess local GUI: {url}")
    print("Press Ctrl+C to stop. The server binds to localhost by default.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nStopping local GUI.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
