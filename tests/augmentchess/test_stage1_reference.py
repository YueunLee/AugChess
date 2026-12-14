import unittest
from stage1_reference import (
    BerolinaEnPassant, Piece, PrimeManagerState,
    apply_berolina_move, apply_prime_manager_move, generate_moves,
)


def moves_from(board, origin, **kwargs):
    return {m.destination: m for m in generate_moves(board, origin, **kwargs)}


class Stage1ReferenceTests(unittest.TestCase):
    def test_berolina_quiet_diagonal_double_and_straight_capture(self):
        board = {
            (3, 1): Piece("BerolinaPawn", "w"),
            (3, 2): Piece("Knight", "b"),
            (2, 2): Piece("Knight", "b"),
        }
        moves = moves_from(board, (3, 1))
        self.assertIn((4, 2), moves)
        self.assertIn((5, 3), moves)
        self.assertEqual(moves[(5, 3)].path, ((4, 2), (5, 3)))
        self.assertEqual(moves[(3, 2)].capture_square, (3, 2))
        self.assertNotIn((2, 2), moves)

    def test_berolina_double_step_en_passant(self):
        board = {
            (4, 6): Piece("BerolinaPawn", "b"),
            (3, 4): Piece("BerolinaPawn", "w"),
        }
        double = moves_from(board, (4, 6))[(2, 4)]
        after, side, ep = apply_berolina_move(board, double, side_to_move="b")
        self.assertEqual(side, "w")
        self.assertEqual(ep, BerolinaEnPassant("w", (3, 5), (2, 4)))
        capture = moves_from(after, (3, 4), en_passant=ep)[(3, 5)]
        self.assertEqual(capture.capture_square, (2, 4))

    def test_berolina_promotion_on_quiet_move_and_capture(self):
        quiet = {(1, 6): Piece("BerolinaPawn", "w")}
        self.assertTrue(moves_from(quiet, (1, 6))[(2, 7)].promotion)
        capture = {(1, 6): Piece("BerolinaPawn", "w"),
                   (1, 7): Piece("Rook", "b")}
        move = moves_from(capture, (1, 6))[(1, 7)]
        self.assertTrue(move.promotion)
        self.assertEqual(move.capture_square, (1, 7))

    def test_monsignor_passes_over_pieces_but_only_lands_on_empty_or_enemy(self):
        board = {(0, 0): Piece("Monsignor", "w"),
                 (1, 1): Piece("Pawn", "w"),
                 (2, 2): Piece("Knight", "b"),
                 (3, 3): Piece("Rook", "b")}
        moves = moves_from(board, (0, 0))
        self.assertNotIn((1, 1), moves)
        self.assertEqual(moves[(2, 2)].capture_square, (2, 2))
        self.assertEqual(moves[(3, 3)].capture_square, (3, 3))

    def test_cannon_requires_exactly_one_screen_for_quiet_and_capture(self):
        self.assertFalse(moves_from({(0, 0): Piece("Cannon", "w")}, (0, 0)))
        board = {(0, 0): Piece("Cannon", "w"),
                 (2, 0): Piece("Pawn", "b"),
                 (4, 0): Piece("Knight", "b")}
        moves = moves_from(board, (0, 0))
        self.assertIn((3, 0), moves)
        self.assertEqual(moves[(4, 0)].capture_square, (4, 0))
        board[(3, 0)] = Piece("Pawn", "w")
        self.assertNotIn((5, 0), moves_from(board, (0, 0)))

    def test_cannon_is_neither_screen_nor_capture_target(self):
        board = {(0, 0): Piece("Cannon", "w"),
                 (2, 0): Piece("Cannon", "b"),
                 (4, 0): Piece("Knight", "b")}
        moves = moves_from(board, (0, 0))
        self.assertNotIn((2, 0), moves)
        self.assertNotIn((4, 0), moves)

    def test_unicorn_global_quiet_and_knight_only_capture(self):
        board = {(0, 0): Piece("Unicorn", "w"),
                 (1, 0): Piece("Pawn", "w"),
                 (7, 7): Piece("Queen", "b"),
                 (1, 2): Piece("Rook", "b")}
        moves = moves_from(board, (0, 0))
        self.assertIn((7, 6), moves)
        self.assertNotIn((7, 7), moves)
        self.assertEqual(moves[(1, 2)].capture_square, (1, 2))

    def test_herald_passes_over_pieces_but_never_captures(self):
        board = {(0, 0): Piece("Herald", "w"),
                 (0, 1): Piece("Pawn", "b"),
                 (0, 3): Piece("Knight", "b")}
        moves = moves_from(board, (0, 0))
        self.assertIn((0, 2), moves)
        self.assertNotIn((0, 3), moves)
        self.assertNotIn((0, 4), moves)

    def test_herald_adjacent_to_enemy_king_is_terminal_win(self):
        board = {(0, 0): Piece("Herald", "w"),
                 (4, 0): Piece("King", "b")}
        self.assertTrue(moves_from(board, (0, 0))[(3, 0)].herald_win)

    def test_cardinal_reflects_at_edge_and_does_not_wrap(self):
        moves = moves_from({(6, 2): Piece("Cardinal", "w")}, (6, 2))
        self.assertIn((7, 3), moves)
        self.assertIn((6, 4), moves)
        self.assertIn((5, 5), moves)
        self.assertIn((4, 6), moves)
        self.assertNotIn((0, 7), moves)
        self.assertLessEqual(len(moves), 63)

    def test_cardinal_stops_at_first_piece(self):
        board = {(3, 3): Piece("Cardinal", "w"),
                 (5, 5): Piece("Pawn", "b")}
        moves = moves_from(board, (3, 3))
        self.assertEqual(moves[(5, 5)].capture_square, (5, 5))
        self.assertNotIn((6, 6), moves)

    def test_prime_minister_is_two_separate_same_player_actions(self):
        board = {(3, 3): Piece("PrimeMinister", "w"),
                 (0, 0): Piece("King", "w")}
        initial = PrimeManagerState("w")
        first = moves_from(board, (3, 3), prime_state=initial)[(4, 3)]
        self.assertTrue(first.keep_turn)
        after_first, mid = apply_prime_manager_move(board, first, initial)
        self.assertEqual(mid.side_to_move, "w")
        self.assertEqual(mid.forced_piece, (4, 3))
        self.assertFalse(moves_from(after_first, (3, 3), prime_state=mid))
        self.assertFalse(moves_from(after_first, (0, 0), prime_state=mid))
        second = moves_from(after_first, (4, 3), prime_state=mid)[(4, 4)]
        self.assertFalse(second.keep_turn)
        after_second, final = apply_prime_manager_move(after_first, second, mid)
        self.assertEqual(final.side_to_move, "b")
        self.assertIsNone(final.forced_piece)
        self.assertIn((4, 4), after_second)

    def test_hook_allows_straight_or_one_right_angle_turn(self):
        moves = moves_from({(3, 3): Piece("Hook", "w")}, (3, 3))
        self.assertIn((3, 6), moves)
        self.assertIn((6, 4), moves)
        self.assertIn((0, 2), moves)

    def test_hook_cannot_pass_blocker_or_capture_before_endpoint(self):
        board = {(3, 3): Piece("Hook", "w"),
                 (3, 5): Piece("Pawn", "w"),
                 (5, 3): Piece("Rook", "b")}
        moves = moves_from(board, (3, 3))
        self.assertNotIn((5, 5), moves)
        self.assertEqual(moves[(5, 3)].capture_square, (5, 3))
        self.assertNotIn((6, 3), moves)


if __name__ == "__main__":
    unittest.main(verbosity=2)
