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


    def test_native_card_ids_and_bombardment_global_effect(self):
        setup = empty_setup()
        setup["decks"]["white"] = ["bombardment"]
        session = self.runtime.new_session(setup)
        before = session.snapshot()
        card = next(item for item in before["cards"] if item["cardId"] == "bombardment")
        self.assertRegex(card["cardInstanceId"], r"^ci1_[A-Za-z0-9_-]{43}$")

        candidates = [item for item in before["actionOptions"]
                      if item.get("kind") == "card"
                      and item.get("cardId") == "bombardment"
                      and item.get("cardInstanceId") == card["cardInstanceId"]]
        self.assertEqual(len(candidates), 8)
        self.assertEqual({tuple(item["squares"]) for item in candidates},
                         {(f"{file}8",) for file in "abcdefgh"})
        action_id = next(
            action for action in session.state.legal_actions()
            if session.state.action_to_string(int(action)) == candidates[0]["action"]
        )
        session.state = session.state.child(action_id)
        session.actions.append(candidates[0]["action"])
        session.last_actor = 0
        after = session.snapshot()
        effects = [item for item in after["globalEffects"] if item.startswith("pending-bombardment:")]
        self.assertEqual(len(effects), 1)
        self.assertIn("source=ci1_", effects[0])
        self.assertIn('"by":"white"', effects[0])
        self.assertIn('"col":', effects[0])
        self.assertIn('"remaining":2', effects[0])


    def test_editor_piece_effects_materialize_v19_rule_metadata(self):
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [
                {"id": "sacrificeProtection"}, {"id": "coronationProtection"},
                {"id": "outpostProtection"}, {"id": "queensGambitProtection"},
                {"id": "nullification"}, {"id": "recurrence"}, {"id": "evasion"},
                {"id": "ghost"}, {"id": "chameleon"}, {"id": "basicTraining"},
                {"id": "stealth"}, {"id": "loyalist"}, {"id": "explosive"},
                {"id": "parry"}, {"id": "counterattackReady"}, {"id": "submerge"},
                {"id": "wanted"}, {"id": "metalized"}, {"id": "grapplerBound"},
                {"id": "grudge"}, {"id": "frontline"}, {"id": "chimera"},
                {"id": "witchTrial"}, {"id": "stake"}, {"id": "callingCard"},
                {"id": "emptyLunchbox"}, {"id": "poisonStun"}, {"id": "freeze"},
                {"id": "disarm"}, {"id": "mannerNoCapture"},
                {"id": "saturationNoCapture"}, {"id": "poisonedPawn"},
                {"id": "trojanHorse"}, {"id": "severance"}, {"id": "inertia"},
                {"id": "spy"},
            ],
        }
        _fen, authority = gui.editor_to_native(setup)
        piece_id = authority["board"]["pieceIds"][4][0]
        attrs = authority["pieces"][piece_id]["attributes"]
        statuses = set(authority["pieces"][piece_id]["statuses"])

        self.assertTrue(attrs["protected"])
        self.assertEqual(attrs["sacrificeProtectionRemaining"], 2)
        self.assertEqual(attrs["coronationProtectionAppliedPly"], 0)
        self.assertTrue(attrs["outpostProtected"])
        self.assertTrue(attrs["queensGambitProtection"])
        self.assertTrue(attrs["nullification"])
        self.assertEqual(attrs["recurrenceBy"], "white")
        self.assertEqual(attrs["recurrenceOriginalType"], "rook")
        self.assertTrue(attrs["evasion"])
        self.assertEqual(attrs["hiddenFrom"], "black")
        self.assertTrue(attrs["basicTraining"])
        self.assertTrue(attrs["submerged"])
        self.assertEqual(attrs["submergedBy"], "white")
        self.assertEqual(attrs["wanted"], {"by": "black"})
        self.assertEqual(attrs["parryChance"], 0.4)
        self.assertTrue(attrs["counterattackReady"])
        self.assertTrue(attrs["loyalist"])
        self.assertTrue(attrs["grudge"])
        self.assertTrue(attrs["chimera"])
        self.assertEqual(attrs["frontlineGrantedTo"], piece_id)
        self.assertTrue(attrs["frontlineActive"])
        self.assertEqual(attrs["witchTrialRemaining"], 2)
        self.assertEqual(attrs["stakedRemaining"], 4)
        self.assertEqual(attrs["stakedTickColor"], "black")
        self.assertEqual(attrs["emptyLunchboxRemaining"], 3)
        self.assertEqual(attrs["poisonStunTurns"], 2)
        self.assertEqual(attrs["freezeRemaining"], 3)
        self.assertEqual(attrs["disarmedUntilPly"], 2)
        self.assertTrue(attrs["potionManner"])
        self.assertEqual(attrs["capturesMade"], 3)
        self.assertTrue(attrs["poisonedPawn"])
        self.assertTrue(attrs["trojanHorse"])
        self.assertEqual(attrs["severanceRemaining"], 2)
        self.assertEqual(attrs["severanceTickColor"], "black")
        self.assertEqual(attrs["spyOwner"], "black")
        self.assertEqual(attrs["metalCooldown"], 0)
        self.assertTrue({
            "sacrifice-protection", "coronation-protected", "outpost-protected",
            "permanent-protection", "nullification", "recurrence", "evasion",
            "ghost", "chameleon", "basic-training", "stealth", "loyalist",
            "explosive", "parry", "submerged", "grudge", "chimera",
            "witch-trial", "staked", "calling-card", "empty-lunchbox",
            "poison-stun", "frozen", "disarmed", "manner-no-capture",
            "saturation-no-capture", "poisoned-pawn", "trojan-horse",
            "severed", "inertia", "spy",
        }).issubset(statuses)

    def test_native_snapshot_preserves_piece_statuses(self):
        setup = empty_setup()
        setup["board"][5][2] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "severance", "remaining": 1}, {"id": "inertia"}],
        }
        snapshot = self.runtime.new_session(setup).snapshot()
        piece = snapshot["board"][5][2]
        self.assertIn("severed", piece["statuses"])
        self.assertIn("inertia", piece["statuses"])
        self.assertEqual(piece["attributes"]["severanceRemaining"], "1")
        self.assertTrue(piece["attributes"]["severance"] == "1" or piece["attributes"]["severance"] == 1)


    def _legal_action_strings(self, setup):
        session = self.runtime.new_session(setup)
        return {item["action"] for item in session.snapshot()["actionOptions"]}

    def test_queens_gambit_protection_imports_with_required_previous_state(self):
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "queensGambitProtection"}],
        }
        session = self.runtime.new_session(setup)
        piece = session.snapshot()["board"][4][0]
        self.assertTrue(piece["attributes"]["protected"])
        self.assertEqual(piece["attributes"]["queensGambitProtection"], "1")
        self.assertEqual(piece["attributes"]["queensGambitPreviousProtection"], "0")

    def test_piece_effects_change_native_legal_movement(self):
        # Frozen is a hard movement lock.
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "freeze", "remaining": 2}],
        }
        actions = self._legal_action_strings(setup)
        self.assertFalse(any(action.startswith("a4") for action in actions))

        # Severance permits only one-cell movement while its timer is positive.
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "severance", "remaining": 1}],
        }
        actions = self._legal_action_strings(setup)
        self.assertIn("a4a5", actions)
        self.assertNotIn("a4a6", actions)

        # Inertia removes one-cell movement but retains longer rook rays.
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "inertia"}],
        }
        actions = self._legal_action_strings(setup)
        self.assertNotIn("a4a5", actions)
        self.assertIn("a4a6", actions)

        # Basic Training grants the one-step forward pawn capture to a Rook.
        setup = empty_setup()
        setup["board"][4][0] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "basicTraining"}],
        }
        setup["board"][3][1] = {
            "color": "black", "type": "pawn", "moved": True, "effects": [],
        }
        actions = self._legal_action_strings(setup)
        self.assertIn("a4b5", actions)

        # Frontline is identity-bound: an enemy orthogonal capture into the
        # protected own-half Rook square is not a Native legal action.
        setup = empty_setup()
        setup["details"]["turn"] = "black"
        setup["board"][4][3] = {
            "color": "white", "type": "rook", "moved": False,
            "effects": [{"id": "frontline"}],
        }
        setup["board"][0][3] = {
            "color": "black", "type": "rook", "moved": False, "effects": [],
        }
        actions = self._legal_action_strings(setup)
        self.assertNotIn("d8d4", actions)

    def test_native_action_descriptors_cover_special_move_and_card_target_shapes(self):
        promotion = gui.describe_native_action("e7e8q")
        self.assertEqual(promotion["kind"], "move")
        self.assertEqual((promotion["from"], promotion["to"], promotion["promotion"]), ("e7", "e8", "q"))

        typed_promotion = gui.describe_native_action("a7a8=amazon:transformation")
        self.assertEqual(typed_promotion["promotionType"], "amazon")
        self.assertEqual(typed_promotion["special"], ["transformation"])

        protected = gui.describe_native_action("e4e5:protection-hit")
        self.assertFalse(protected["selectable"])

        card_instance = "ci1_" + "A" * 43
        card = gui.describe_native_action(
            f"card_action:barricade:{card_instance}:c4,d4:choice=horizontal"
        )
        self.assertEqual(card["kind"], "card")
        self.assertEqual(card["cardId"], "barricade")
        self.assertEqual(card["cardInstanceId"], card_instance)
        self.assertEqual(card["squares"], ["c4", "d4"])
        self.assertEqual(card["choice"], "horizontal")

        board = [[None for _ in range(8)] for _ in range(8)]
        board[5][1] = {"type": "big-rook", "attributes": {"missing": "0,"}}
        large = gui.describe_native_action("b3b8:big-rook", board)
        self.assertEqual(large["targetSquares"], ["c8", "b7", "c7"])


    def test_large_move_targets_project_exact_footprint_from_native_storage_cell(self):
        board = [[None for _ in range(8)] for _ in range(8)]
        # Native stores this 2x2 piece at b3 although its geometric anchor is a4.
        board[5][1] = {
            "type": "big-rook",
            "attributes": {
                "largeAnchor": "a4",
                "footprint": "a4,b4,a3,b3,",
                "largeStorageCell": "3",
            },
        }
        projected = gui._large_move_target_squares("b3", "c8", board)
        self.assertEqual(projected, ["c8", "d8", "c7", "d7"])

        # Non-rectangular footprint data must be preserved rather than filling
        # the missing cells back in when mapping the landing anchor.
        board[5][1]["attributes"]["footprint"] = "a4,b4,a3,"
        projected_partial = gui._large_move_target_squares("b3", "c8", board)
        self.assertEqual(projected_partial, ["c8", "d8", "c7"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
