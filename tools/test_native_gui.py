#!/usr/bin/env python3
"""Focused integration tests for the Native OpenSpiel local GUI adapter."""
from __future__ import annotations

import json
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_gui_server as gui  # noqa: E402


PALETTE_TYPES = (
    "king queen rook bishop knight pawn berolinaPawn fanatic squire checker alfil missionary eagle camel log "
    "standardBearer guard lobster medium protestant killer knightmaster paladin campfire cannon grasshopper man "
    "assassin windmill babyBear revolvingDoor octopus clockwork parrot herald pegasus dragon transmissionTower "
    "barrier offering wanderer siegeRam slime trickster princess magicGirl siren donQuixote archbishop cardinal "
    "berserker bigRook bigBishop chancellor thief hedgehog primeMinister jester reaper recruiter wizard idol undead "
    "brutus colossus grappler amazon hook bear omegaChesstron core monster crown vip royalKnight merchant"
).split()


def empty_setup():
    board = [[None for _ in range(8)] for _ in range(8)]
    board[0][4] = {"color": "black", "type": "king", "moved": False, "effects": []}
    board[7][4] = {"color": "white", "type": "king", "moved": False, "effects": []}
    return {
        "board": board,
        "gameStyle": "normal",
        "ruleId": None,
        "ruleApplicationDisabled": False,
        "ruleObjects": [],
        "decks": {"white": [], "black": []},
        "details": {"turn": "white", "enPassantTargets": []},
    }


def standard_setup():
    setup = empty_setup()
    back = ["rook", "knight", "bishop", "queen", "king", "bishop", "knight", "rook"]
    for col, kind in enumerate(back):
        setup["board"][0][col] = {"color": "black", "type": kind, "moved": False, "effects": []}
        setup["board"][7][col] = {"color": "white", "type": kind, "moved": False, "effects": []}
        setup["board"][1][col] = {"color": "black", "type": "pawn", "moved": False, "effects": []}
        setup["board"][6][col] = {"color": "white", "type": "pawn", "moved": False, "effects": []}
    return setup


class NativeGuiAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = gui.NativeRuntime()

    def test_default_setup_and_move_undo(self):
        session = self.runtime.new_session(standard_setup())
        before = session.snapshot()
        self.assertEqual(before["legalActionCount"], 20)
        self.assertEqual(before["fen"], "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
        action_id = next(a for a in session.state.legal_actions()
                         if session.state.action_to_string(int(a)) == "e2e4")
        session.history.append((session.state.clone(), list(session.actions), session.last_actor))
        session.state = session.state.child(action_id)
        session.actions.append("e2e4")
        after = session.snapshot()
        self.assertEqual(after["currentPlayer"], 1)
        self.assertIn("e3", after["fen"])
        session.state, session.actions, session.last_actor = session.history.pop()
        restored = session.snapshot()
        self.assertEqual(restored["fen"], before["fen"])
        self.assertEqual(restored["legalActionCount"], 20)

    def test_active_and_passive_inventory_translation(self):
        setup = empty_setup()
        setup["board"][5][2] = {"color": "white", "type": "knight", "moved": False, "effects": []}
        setup["decks"]["white"] = ["assassin", "hedgehog"]
        snapshot = self.runtime.new_session(setup).snapshot()
        cards = {card["cardId"]: card for card in snapshot["cards"]}
        self.assertEqual(cards["assassin"]["status"], "AVAILABLE")
        self.assertEqual(cards["hedgehog"]["status"], "APPLIED")
        self.assertTrue(any(option["action"].startswith("card_action:assassin:")
                            for option in snapshot["actionOptions"]))

    def test_en_passant_translation_and_validation(self):
        setup = empty_setup()
        setup["board"][3][3] = {"color": "white", "type": "pawn", "moved": True, "effects": []}
        setup["board"][3][4] = {"color": "black", "type": "pawn", "moved": True, "effects": []}
        setup["details"]["enPassantTargets"] = ["e6"]
        snapshot = self.runtime.new_session(setup).snapshot()
        self.assertTrue(any(item["action"] == "d5e6" for item in snapshot["actionOptions"]))
        setup["details"]["enPassantTargets"] = ["e6", "d6"]
        with self.assertRaisesRegex(ValueError, "목표 칸 하나"):
            gui.editor_to_native(setup)

    def test_native_piece_palette_types(self):
        self.assertEqual(len(PALETTE_TYPES), 76)
        for piece_type in PALETTE_TYPES:
            with self.subTest(piece_type=piece_type):
                setup = empty_setup()
                if piece_type != "king":
                    color = "neutral" if piece_type == "monster" else "white"
                    setup["board"][3][2] = {
                        "color": color, "type": piece_type, "moved": False, "effects": []
                    }
                snapshot = self.runtime.new_session(setup).snapshot()
                self.assertEqual(len(snapshot["board"]), 8)

    def test_native_move_labels_preserve_special_piece_moves(self):
        self.assertEqual(gui.friendly_action("c6a6:big-rook", {}), "이동 c6 → a6 (big-rook)")
        self.assertEqual(gui.friendly_action("e7e8q", {}), "이동 e7 → e8 (승격 q)")

    def test_large_piece_and_neutral_monster(self):
        for kind in ("bigRook", "bigBishop", "colossus", "omegaChesstron"):
            with self.subTest(kind=kind):
                setup = empty_setup()
                setup["board"][2][2] = {"color": "white", "type": kind, "moved": False, "effects": []}
                snapshot = self.runtime.new_session(setup).snapshot()
                piece = snapshot["board"][2][2]
                self.assertIsNotNone(piece)
                if kind in ("bigRook", "bigBishop", "colossus"):
                    self.assertEqual(piece["attributes"]["largeAnchor"], "c6")
                    self.assertEqual(len([x for x in piece["attributes"]["footprint"].split(",") if x]), 4)
                else:
                    self.assertEqual(len([x for x in piece["attributes"]["footprint"].split(",") if x]), 9)
                if kind == "bigRook":
                    special_moves = {item["action"]: item["label"] for item in snapshot["actionOptions"]}
                    self.assertEqual(special_moves["c6a6:big-rook"], "이동 c6 → a6 (big-rook)")
        setup = empty_setup()
        setup["board"][3][2] = {"color": "neutral", "type": "monster", "moved": False, "effects": []}
        snapshot = self.runtime.new_session(setup).snapshot()
        self.assertEqual(snapshot["board"][3][2]["color"], "neutral")

    def test_monster_installation_and_catalog_scope(self):
        setup = empty_setup()
        setup["ruleObjects"] = [{"type": "monster", "row": 3, "col": 3, "owner": "white"}]
        snapshot = self.runtime.new_session(setup).snapshot()
        self.assertEqual(len(snapshot["installations"]), 1)
        selectable = [c for c in gui.CATALOG if c.get("enabled") and
                      c.get("draftCategory") != "RULE" and c["id"] not in gui.EXCLUDED_CARDS]
        self.assertEqual(len(selectable), 241)
        self.assertEqual(sum(c.get("activation") == "ACTIVE" for c in selectable), 146)
        self.assertEqual(sum(c.get("activation") == "PASSIVE" for c in selectable), 95)

    def test_invalid_kings_and_rule_card_fail_closed(self):
        setup = empty_setup()
        setup["board"][7][4] = None
        with self.assertRaisesRegex(ValueError, "킹이 각각 정확히 하나"):
            gui.editor_to_native(setup)
        setup = empty_setup()
        setup["ruleId"] = "some-rule"
        with self.assertRaisesRegex(ValueError, "RULE 카드"):
            gui.editor_to_native(setup)

    def test_http_api_session_action_undo(self):
        gui.RUNTIME = self.runtime
        server = ThreadingHTTPServer(("127.0.0.1", 0), gui.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def request(path, payload=None):
            data = None if payload is None else json.dumps(payload).encode("utf-8")
            req = Request(base + path, data=data,
                          headers={} if data is None else {"Content-Type": "application/json"})
            with urlopen(req, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))

        try:
            self.assertTrue(request("/api/health")["ok"])
            self.assertEqual(len(request("/api/meta")["cards"]), 241)
            with urlopen(base + "/assets/cardimages/default.svg", timeout=10) as response:
                self.assertEqual(response.headers.get_content_type(), "image/svg+xml")
                self.assertGreater(len(response.read()), 100)
            started = request("/api/session", {"setup": standard_setup()})
            self.assertEqual(started["legalActionCount"], 20)
            moved = request("/api/action", {"sessionId": started["sessionId"], "action": "e2e4"})
            self.assertEqual(moved["currentPlayer"], 1)
            restored = request("/api/undo", {"sessionId": started["sessionId"]})
            self.assertEqual(restored["fen"], started["fen"])
        finally:
            server.shutdown(); server.server_close(); thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
