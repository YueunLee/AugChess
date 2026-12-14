#!/usr/bin/env python3
"""UCI/perft regression tests for Stage 1 on a clean Fairy-Stockfish fork."""
from __future__ import annotations

import os
import re
import select
import subprocess
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENGINE = ROOT / "engine" / "src" / "stockfish"
DEFAULT_CONFIG = ROOT / "variants" / "augmentchess_stage1_nnue.ini"
VARIANT = "augmentchess-stage1"
MOVE_RE = re.compile(r"^([a-h][1-8])([a-h][1-8])([qrbn])?:\s*(\d+)$")
FEN_RE = re.compile(r"^Fen:\s*(.*)$")


class Uci:
    def __init__(self, engine: Path, config: Path):
        self.proc = subprocess.Popen(
            [str(engine)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, bufsize=0,
        )
        self.buffer = b""
        self.send("uci")
        self.until(lambda line: line == "uciok")
        self.send(f"setoption name VariantPath value {config}")
        self.send(f"setoption name UCI_Variant value {VARIANT}")
        self.send("setoption name Threads value 1")
        self.send("isready")
        ready = self.until(lambda line: line == "readyok")
        if not any(VARIANT in line for line in ready):
            # Variant info can be printed before the readyok boundary.
            self.send("isready")
            ready = self.until(lambda line: line == "readyok")
        self.send("ucinewgame")
        self.send("isready")
        self.until(lambda line: line == "readyok")

    def send(self, command: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write((command + "\n").encode())
        self.proc.stdin.flush()

    def until(self, predicate, timeout: float = 30.0) -> list[str]:
        assert self.proc.stdout is not None
        lines: list[str] = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            while b"\n" in self.buffer:
                raw, self.buffer = self.buffer.split(b"\n", 1)
                line = raw.decode("utf-8", errors="replace").rstrip("\r")
                lines.append(line)
                if predicate(line):
                    return lines
            remaining = max(0.0, deadline - time.monotonic())
            ready, _, _ = select.select([self.proc.stdout], [], [], remaining)
            if not ready:
                break
            chunk = os.read(self.proc.stdout.fileno(), 65536)
            if not chunk:
                break
            self.buffer += chunk
        raise TimeoutError("UCI timeout; last output:\n" + "\n".join(lines[-50:]))

    def position(self, fen: str, moves: list[str] | None = None) -> None:
        command = f"position fen {fen}"
        if moves:
            command += " moves " + " ".join(moves)
        self.send(command)

    def perft(self, fen: str, depth: int = 1, moves: list[str] | None = None) -> tuple[set[str], list[str]]:
        self.position(fen, moves)
        self.send(f"go perft {depth}")
        lines = self.until(lambda line: line.startswith("Nodes searched:"), timeout=60)
        actual: set[str] = set()
        for line in lines:
            match = MOVE_RE.match(line.strip())
            if match:
                actual.add(match.group(1) + match.group(2) + (match.group(3) or ""))
        return actual, lines

    def dump(self, fen: str, moves: list[str] | None = None) -> tuple[str, list[str]]:
        self.position(fen, moves)
        self.send("d")
        lines = self.until(lambda line: line.startswith("Checkers:"), timeout=20)
        result = next((m.group(1) for line in lines if (m := FEN_RE.match(line))), "")
        if not result:
            raise AssertionError("UCI d output did not contain Fen:\n" + "\n".join(lines))
        return result, lines

    def bestmove(self, fen: str, depth: int = 1, moves: list[str] | None = None) -> tuple[str, list[str]]:
        self.position(fen, moves)
        self.send(f"go depth {depth}")
        lines = self.until(lambda line: line.startswith("bestmove "), timeout=60)
        best = next(line.split()[1] for line in lines if line.startswith("bestmove "))
        return best, lines

    def close(self) -> None:
        if self.proc.poll() is None:
            try:
                self.send("quit")
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
                self.proc.wait(timeout=5)


class Stage1EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Path(os.environ.get("AUGCHESS_ENGINE", DEFAULT_ENGINE)).resolve()
        cls.config = Path(os.environ.get("AUGCHESS_STAGE1_CONFIG", DEFAULT_CONFIG)).resolve()
        if not cls.engine.is_file():
            raise FileNotFoundError(cls.engine)
        cls.uci = Uci(cls.engine, cls.config)

    @classmethod
    def tearDownClass(cls):
        cls.uci.close()

    def destinations(self, fen: str, origin: str, moves: list[str] | None = None) -> set[str]:
        all_moves, _ = self.uci.perft(fen, 1, moves)
        return {move for move in all_moves if move[:2] == origin}

    def test_stage0_roster_and_stage1_variant_load(self):
        actual, _ = self.uci.perft(
            "rnbqkchz/defijosv/payxmglu/8/8/PAYXMGLU/DEFIJOSV/RNBQKCHZ w - - 0 1", 1
        )
        self.assertGreater(len(actual), 0)

    def test_all_ten_stage0_movement_profiles_are_preserved(self):
        standard = lambda piece: f"4k3/8/8/8/3{piece}4/8/8/4K3 w - - 0 1"
        cases = {
            "Fanatic": ("Y", {"d5", "d6"}),
            "Alfil": ("A", {"b2", "b6", "f2", "f6"}),
            "Alibaba": ("X", {"b2", "b4", "b6", "d2", "d6", "f2", "f4", "f6"}),
            "Camel": ("M", {"a3", "a5", "c1", "c7", "e1", "e7", "g3", "g5"}),
            "Man": ("U", {"c3", "c4", "c5", "d3", "d5", "e3", "e4", "e5"}),
            "Archbishop": ("H", {
                "a1", "a7", "b2", "b3", "b5", "b6", "c2", "c3", "c5", "c6",
                "e2", "e3", "e5", "e6", "f2", "f3", "f5", "f6", "g1", "g7", "h8",
            }),
            "Chancellor": ("C", {
                "a4", "b3", "b4", "b5", "c2", "c4", "c6", "d1", "d2", "d3",
                "d5", "d6", "d7", "d8", "e2", "e4", "e6", "f3", "f4", "f5", "g4", "h4",
            }),
            "Amazon": ("Z", {
                "a1", "a4", "a7", "b2", "b3", "b4", "b5", "b6", "c2", "c3",
                "c4", "c5", "c6", "d1", "d2", "d3", "d5", "d6", "d7", "d8",
                "e2", "e3", "e4", "e5", "e6", "f2", "f3", "f4", "f5", "f6",
                "g1", "g4", "g7", "h4", "h8",
            }),
            "Lobster": ("L", {"c5", "d5", "e5"}),
        }
        for name, (letter, expected) in cases.items():
            with self.subTest(piece=name):
                fen = standard(letter)
                if name == "Camel":
                    fen = "7k/8/8/8/3M4/8/8/K7 w - - 0 1"
                actual = self.destinations(fen, "d4")
                self.assertEqual({move[2:4] for move in actual}, expected)

        self.assertEqual(self.destinations(standard("G"), "d4"), set())
        self.assertEqual(
            {move[2:4] for move in self.destinations("4k3/8/8/3p4/3Y4/8/8/4K3 w - - 0 1", "d4")},
            {"d5"},
        )
        self.assertEqual(
            self.destinations("4k3/8/8/3P4/3Y4/8/8/4K3 w - - 0 1", "d4"),
            set(),
        )
        self.assertEqual(
            {move[2:4] for move in self.destinations("4k3/8/8/8/3Gp3/8/8/4K3 w - - 0 1", "d4")},
            {"f4"},
        )

    def test_berolina_quiet_diagonal_and_initial_double_step(self):
        fen = "k7/8/8/8/8/8/3D4/7K w - - 0 1"
        self.assertEqual(self.destinations(fen, "d2"), {"d2c3", "d2e3", "d2b4", "d2f4"})

    def test_berolina_double_step_requires_clear_intermediate_square(self):
        fen = "k7/8/8/8/8/2N5/3D4/7K w - - 0 1"
        self.assertEqual(self.destinations(fen, "d2"), {"d2e3", "d2f4"})

    def test_berolina_captures_straight_not_diagonally(self):
        fen = "k7/8/8/8/8/3p4/3D4/7K w - - 0 1"
        self.assertEqual(self.destinations(fen, "d2"), {"d2b4", "d2c3", "d2e3", "d2f4", "d2d3"})
        fen_diagonal_enemy = "k7/8/8/8/8/2p5/3D4/7K w - - 0 1"
        self.assertEqual(self.destinations(fen_diagonal_enemy, "d2"), {"d2e3", "d2f4"})

    def test_berolina_promotion_and_make_fen_roundtrip(self):
        fen = "k7/3D4/8/8/8/8/8/7K w - - 0 1"
        self.assertEqual(
            self.destinations(fen, "d7"),
            {"d7c8q", "d7c8r", "d7c8b", "d7c8n", "d7e8q", "d7e8r", "d7e8b", "d7e8n"},
        )
        after, _ = self.uci.dump(fen, ["d7c8q"])
        self.assertIn("Q", after.split()[0])
        self.assertIn(" b ", f" {after} ")

    def test_berolina_en_passant_removes_the_actual_diagonal_pawn_square(self):
        fen = "k7/8/8/2dD4/8/8/8/7K w - d6 0 1 s1be=c5"
        self.assertIn("d5d6", self.destinations(fen, "d5"))
        after, lines = self.uci.dump(fen, ["d5d6"])
        board = after.split()[0]
        self.assertNotIn("d", board)
        self.assertIn("D", board)
        self.assertEqual(board.split("/")[2], "3D4")
        self.assertNotIn("s1be=", after)

    def test_berolina_double_step_ep_state_survives_fen_roundtrip(self):
        # White d2-f4 passes over e3; the Black Berolina at e4 captures e3
        # and removes the moved white pawn on f4.
        initial = "k7/8/8/8/4d3/8/3D4/7K w - - 0 1"
        after, _ = self.uci.dump(initial, ["d2f4"])
        self.assertIn("s1be=f4", after)
        replayed, _ = self.uci.dump(after)
        self.assertIn("s1be=f4", replayed)
        self.assertIn("e4e3", self.destinations(replayed, "e4"))
        captured, _ = self.uci.dump(replayed, ["e4e3"])
        self.assertNotIn("D", captured.split()[0])
        self.assertIn("d", captured.split()[0])

    def test_monsignor_passes_over_occupied_squares_but_lands_only_on_empty_or_enemy(self):
        fen = "k7/6P1/1r6/2P1p3/3E4/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertIn("d4b6", moves)  # captures through own pawn c5
        self.assertIn("d4a7", moves)  # continues through the enemy rook on b6
        self.assertIn("d4f6", moves)  # passes through own pawn e5
        self.assertNotIn("d4c5", moves)
        self.assertIn("d4e5", moves)  # captures at the landing square
        self.assertNotIn("d4g7", moves)  # friendly piece at g7 cannot be captured

    def test_cannon_requires_one_non_cannon_screen_and_only_captures_after_it(self):
        fen = "k2r4/8/3p4/8/3F4/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertNotIn("d4d5", moves)  # no hurdle yet
        self.assertNotIn("d4d6", moves)  # screen itself cannot be captured
        self.assertIn("d4d7", moves)     # empty square beyond the screen
        self.assertIn("d4d8", moves)     # enemy rook beyond the screen
        fen_no_screen = "k7/8/8/8/3F4/8/8/7K w - - 0 1"
        self.assertEqual(self.destinations(fen_no_screen, "d4"), set())

    def test_cannon_is_not_a_hurdle_and_blocks_its_ray(self):
        fen = "k2r4/8/3f4/8/3F4/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertEqual(moves, set())

    def test_unicorn_quiet_to_any_empty_square_and_knight_only_capture(self):
        fen = "k7/8/2r5/8/3I1p2/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertIn("d4h8", moves)
        self.assertIn("d4a1", moves)
        self.assertIn("d4c6", moves)  # knight capture
        self.assertNotIn("d4f4", moves)  # occupied non-knight target
        self.assertEqual(len(moves), 60)  # all 59 empty squares plus one Knight-offset capture

    def test_herald_passes_through_pieces_and_never_captures(self):
        fen = "k7/8/8/3p4/3J4/3N4/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertIn("d4d7", moves)
        self.assertNotIn("d4d5", moves)
        self.assertIn("d4d6", moves)  # can pass over d5 and land beyond it
        self.assertNotIn("d4d8", moves)

    def test_herald_adjacent_landing_is_immediate_win_and_search_finds_it(self):
        fen = "4k3/8/8/8/3J4/8/8/K7 w - - 0 1"
        self.assertIn("d4d7", self.destinations(fen, "d4"))
        after, _ = self.uci.dump(fen, ["d4d7"])
        self.assertIn("s1hw=w", after)
        best, lines = self.uci.bestmove(fen, 1)
        self.assertEqual(best, "d4d7", "Herald win must be propagated as a terminal search result")
        self.assertTrue(any("score mate 1" in line for line in lines))
        none, _ = self.uci.bestmove(after, 1)
        self.assertEqual(none, "(none)")

    def test_cannon_screen_change_is_rejected_by_king_safety_filter(self):
        # Two screens mean the Cannon does not attack the King initially.
        # Moving the d4 Pawn leaves exactly one screen (the g4 Knight), so
        # d4-d5 must be rejected because it exposes the h4 King to the Cannon.
        fen = "7k/8/8/8/f2P2NK/8/8/8 w - - 0 1"
        _, lines = self.uci.dump(fen)
        checkers = next(line.split(":", 1)[1].strip() for line in lines if line.startswith("Checkers:"))
        self.assertEqual(checkers, "")
        moves = self.destinations(fen, "d4")
        self.assertNotIn("d4d5", moves)

    def test_cardinal_reflects_at_edges_without_wrapping_or_looping(self):
        fen = "k7/8/8/8/5O2/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "f4")
        for move in ("f4g5", "f4h6", "f4g7", "f4f8", "f4e7", "f4d6", "f4c5", "f4b4", "f4a3"):
            self.assertIn(move, moves)
        self.assertLessEqual(len(moves), 63)
        self.assertNotIn("f4a8", moves)

    def test_cardinal_stops_at_first_occupied_square(self):
        fen = "k7/8/8/6p1/5O2/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "f4")
        self.assertIn("f4g5", moves)
        self.assertIn("f4h6", moves)
        # The reflected diagonal forms a closed orbit. Block both directions
        # adjacent to the origin so no alternate initial direction can reach
        # squares beyond either blocker.
        fen_blocked = "k7/8/8/6p1/5O2/4p3/8/7K w - - 0 1"
        blocked = self.destinations(fen_blocked, "f4")
        self.assertIn("f4g5", blocked)
        self.assertIn("f4e3", blocked)
        self.assertNotIn("f4h6", blocked)
        self.assertNotIn("f4f8", blocked)

    def test_prime_manager_first_and_second_actions_are_separate_same_player_moves(self):
        fen = "k7/8/8/8/3S4/8/P7/7K w - - 0 1"
        first_moves = self.destinations(fen, "d4")
        self.assertEqual(first_moves, {"d4c3", "d4d3", "d4e3", "d4c4", "d4e4", "d4c5", "d4d5", "d4e5"})
        after_first, _ = self.uci.dump(fen, ["d4e4"])
        self.assertIn(" w ", f" {after_first} ")
        self.assertIn("s1pm=e4", after_first)
        continuation, _ = self.uci.perft(after_first, 1)
        self.assertEqual({move[:2] for move in continuation}, {"e4"})
        after_second, _ = self.uci.dump(after_first, ["e4e5"])
        self.assertIn(" b ", f" {after_second} ")
        self.assertNotIn("s1pm=", after_second)

    def test_prime_manager_turn_search_includes_the_second_action(self):
        fen = "k7/8/8/8/3S4/8/P7/7K w - - 0 1"
        after_first, _ = self.uci.dump(fen, ["d4e4"])
        best, lines = self.uci.bestmove(after_first, 1)
        self.assertTrue(best.startswith("e4"), best)
        self.assertTrue(any("depth 1" in line for line in lines))
        _, perft_lines = self.uci.perft(fen, 2)
        self.assertTrue(any(line.startswith("Nodes searched:") for line in perft_lines))

    def test_prime_manager_root_search_returns_both_actions(self):
        fen = "7k/8/8/8/3S4/8/8/K7 w - - 0 1"
        best, lines = self.uci.bestmove(fen, 1)
        self.assertTrue(best.startswith("d4"), best)
        pv_line = next(line for line in lines if line.startswith("info depth 1") and " pv " in line)
        pv = pv_line.split(" pv ", 1)[1].split()
        self.assertGreaterEqual(len(pv), 2, pv)
        self.assertEqual(pv[0][:2], "d4")
        self.assertEqual(pv[1][:2], pv[0][2:4], pv)

    def test_prime_manager_horizon_does_not_force_each_side_to_move_twice(self):
        # Both sides own a Prime Minister. At depth one, the search must finish
        # at the ordinary horizon instead of recursively extending every side
        # merely because it has a Prime Minister on the board.
        fen = "7k/8/8/4s3/3S4/8/8/K7 w - - 0 1"
        best, lines = self.uci.bestmove(fen, 1)
        self.assertRegex(best, r"^[a-h][1-8][a-h][1-8]$")
        self.assertTrue(any(line.startswith("info depth 1") for line in lines))

    def test_hook_straight_and_single_turn_routes(self):
        fen = "k7/8/8/8/3V4/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertIn("d4d7", moves)  # straight
        self.assertIn("d4g7", moves)  # east then north
        self.assertIn("d4a7", moves)  # west then north
        self.assertIn("d4g1", moves)  # south then east

    def test_hook_does_not_jump_over_blockers_or_turn_on_occupied_squares(self):
        fen = "k7/8/8/3P4/3VP3/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertNotIn("d4d7", moves)  # blocked straight path
        self.assertNotIn("d4e6", moves)  # horizontal-first blocked at e5; vertical-first blocked at d5

    def test_attack_maps_use_stage1_capture_geometry_not_betza_placeholders(self):
        def checkers(fen: str) -> str:
            _, lines = self.uci.dump(fen)
            return next(line.split(":", 1)[1].strip() for line in lines if line.startswith("Checkers:"))

        # Berolina captures straight forward, not on its quiet diagonal.
        self.assertEqual(checkers("k7/8/8/8/4d3/5K2/8/8 w - - 0 1"), "")
        self.assertEqual(checkers("k7/8/8/8/4d3/4K3/8/8 w - - 0 1"), "e4")

        # Monsignor passes through an occupied intermediate square.
        self.assertEqual(checkers("8/6k1/8/4P3/3E4/8/8/K7 b - - 0 1"), "d4")

        # Cannon needs exactly one screen; an empty ray does not attack the King.
        self.assertEqual(checkers("3k4/8/3P4/8/3F4/8/8/K7 b - - 0 1"), "d4")
        self.assertEqual(checkers("3k4/8/8/8/3F4/8/8/K7 b - - 0 1"), "")

        # Unicorn attacks only Knight offsets; Herald has no capture attack.
        self.assertEqual(checkers("8/8/8/5k2/3I4/8/8/K7 b - - 0 1"), "d4")
        self.assertEqual(checkers("8/8/8/4k3/3I4/8/8/K7 b - - 0 1"), "")
        self.assertEqual(checkers("8/3k4/8/8/3J4/8/8/K7 b - - 0 1"), "")

        # Cardinal reflects at edges, but an occupied square blocks its ray.
        self.assertEqual(checkers("8/8/7k/8/5O2/8/8/K7 b - - 0 1"), "f4")
        self.assertEqual(checkers("8/8/7k/6p1/5O2/4p3/8/K7 b - - 0 1"), "")

        # Prime Minister is a King-step attacker; Hook uses a clear L-path.
        self.assertEqual(checkers("8/8/8/4k3/3S4/8/8/K7 b - - 0 1"), "d4")
        self.assertEqual(checkers("8/8/4k3/8/3V4/8/8/K7 b - - 0 1"), "d4")
        self.assertEqual(checkers("8/8/4k3/3N4/3VN3/8/8/K7 b - - 0 1"), "")

    def test_hook_captures_only_at_the_endpoint(self):
        fen = "k7/8/4r3/8/3V4/8/8/7K w - - 0 1"
        moves = self.destinations(fen, "d4")
        self.assertIn("d4e6", moves)


if __name__ == "__main__":
    unittest.main(verbosity=2)
