import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_m1_uci_match import (  # noqa: E402
    _bootstrap_ci,
    _score_from_info,
    apply_uci_move,
    normalize_fen,
    position_key,
    read_fen_families,
)


class M1UciMatchFenTests(unittest.TestCase):
    def test_normalize_four_field_fen(self):
        fen = "8/8/8/8/8/8/4P3/4K2k w - -"
        self.assertEqual(normalize_fen(fen), fen + " 0 1")

    def test_double_pawn_move_updates_ep_and_counters(self):
        fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        fen = apply_uci_move(fen, "e2e4")
        self.assertEqual(fen, "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1")
        fen = apply_uci_move(fen, "e7e5")
        self.assertEqual(fen, "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2")
        fen = apply_uci_move(fen, "g1f3")
        self.assertEqual(fen.split()[1:], ["b", "KQkq", "-", "1", "2"])

    def test_en_passant_capture_removes_captured_pawn(self):
        fen = "8/8/8/3pP3/8/8/8/4K2k w - d6 0 1"
        fen = apply_uci_move(fen, "e5d6")
        self.assertEqual(fen, "8/8/3P4/8/8/8/8/4K2k b - - 0 1")

    def test_castling_moves_rook_and_clears_rights(self):
        fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
        fen = apply_uci_move(fen, "e1g1")
        self.assertEqual(fen, "r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1")

    def test_promotion_and_black_fullmove_counter(self):
        fen = "7k/P7/8/8/8/8/8/7K w - - 0 1"
        fen = apply_uci_move(fen, "a7a8q")
        self.assertEqual(fen, "Q6k/8/8/8/8/8/8/7K b - - 0 1")
        fen = apply_uci_move(fen, "h8g8")
        self.assertEqual(fen.split()[-1], "2")

    def test_position_key_ignores_move_counters(self):
        a = "8/8/8/8/8/8/4K3/7k w - - 0 1"
        b = "8/8/8/8/8/8/4K3/7k w - - 47 24"
        self.assertEqual(position_key(a), position_key(b))

    def test_position_key_ignores_unusable_en_passant_target(self):
        no_ep = "8/8/8/8/8/8/4K3/7k b - - 0 1"
        unusable_ep = "8/8/8/8/8/8/4K3/7k b - e3 0 1"
        self.assertEqual(position_key(no_ep), position_key(unusable_ep))
        usable_ep = "8/8/8/3pP3/8/8/8/4K2k w - d6 0 1"
        self.assertNotEqual(position_key(usable_ep), position_key(usable_ep.replace(" d6 ", " - ")))

    def test_score_parser_uses_last_reported_score(self):
        lines = ["info depth 1 score cp 12", "info depth 2 score mate -3", "bestmove e2e4"]
        self.assertEqual(_score_from_info(lines), ("mate", -3))

    def test_cluster_bootstrap_is_deterministic(self):
        values = [0.55, 0.60, 0.52, 0.58, 0.61]
        self.assertEqual(_bootstrap_ci(values, seed=17), _bootstrap_ci(values, seed=17))

    def test_cluster_bootstrap_adjusted_confidence_is_wider(self):
        values = [0.52, 0.55, 0.56, 0.58, 0.60, 0.61, 0.62, 0.63]
        ci95 = _bootstrap_ci(values, seed=19, confidence_level=0.95)
        ci99 = _bootstrap_ci(values, seed=19, confidence_level=0.99)
        self.assertLessEqual(ci99[0], ci95[0])
        self.assertGreaterEqual(ci99[1], ci95[1])

    def test_fake_uci_engine_end_to_end(self):
        import json
        import os
        import subprocess
        import tempfile

        fake_engine = """#!/usr/bin/env python3
import sys
position = ""
for raw in sys.stdin:
    line = raw.strip()
    if line == "uci":
        print("id name Fake M1 UCI", flush=True)
        print("uciok", flush=True)
    elif line == "isready":
        print("readyok", flush=True)
    elif line.startswith("position fen "):
        position = line[len("position fen "):]
    elif line.startswith("go nodes "):
        fen_part, _, move_part = position.partition(" moves ")
        fields = fen_part.split()
        side = fields[1]
        if move_part:
            for _ in move_part.split():
                side = "b" if side == "w" else "w"
        print("info string NNUE evaluation using fake-network enabled", flush=True)
        print("info depth 1 score cp 0 nodes 1", flush=True)
        print("bestmove e2e3" if side == "w" else "bestmove h1g1", flush=True)
    elif line == "quit":
        break
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "fake_engine.py"
            engine.write_text(fake_engine, encoding="utf-8")
            engine.chmod(0o755)
            (root / "a.nnue").write_bytes(b"candidate A")
            (root / "b.nnue").write_bytes(b"candidate B")
            (root / "variant.ini").write_text("", encoding="utf-8")
            fen = "8/8/8/8/8/8/4K3/7k w - - 0 1"
            (root / "book.epd").write_text("\n".join([fen] * 8) + "\n", encoding="utf-8")
            out = root / "matchout"
            command = [
                sys.executable, str(ROOT / "scripts" / "run_m1_uci_match.py"),
                "--root", str(root), "--engine", str(engine),
                "--candidate-a", "a.nnue", "--candidate-b", "b.nnue",
                "--book", "book.epd", "--out-dir", "matchout",
                "--variant-config", "variant.ini", "--nodes", "1",
                "--max-plies", "2", "--max-families", "2", "--timeout", "5",
            ]
            subprocess.run(command, check=True, capture_output=True, text=True)
            summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["games"], 16)
            self.assertEqual(summary["candidate_a_score"], 0.5)
            self.assertEqual(summary["candidate_a_elo_ci95"], [0.0, 0.0])
            self.assertEqual(summary["candidate_a_elo_ci_adjusted"], [0.0, 0.0])
            self.assertEqual(summary["candidate_a_elo_ci_adjusted_confidence_level"], 0.95)
            self.assertFalse(summary["promote_a_over_b"])
            self.assertEqual(summary["termination_counts"], {"max_plies": 16})

    def test_read_fen_families_requires_four_lines_per_layout(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / "book.epd"
            fen = "8/8/8/8/8/8/4K3/7k w - - 0 1"
            book.write_text("\n".join([fen] * 4) + "\n", encoding="utf-8")
            self.assertEqual(len(read_fen_families(book)), 1)
            book.write_text(fen + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_fen_families(book)


if __name__ == "__main__":
    unittest.main()
