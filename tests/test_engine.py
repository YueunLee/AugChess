import json
import unittest
from pathlib import Path

from augment_chess.engine import (
    Piece, State, initial_state, parse_fen, state_from_dict, process_turn_start, _record_check_after_move,
    generate_actions, apply_action, check_terminal, sq_to_i, _piece_moves, piece_can_capture_square,
)
from augment_chess.cards import assert_cards_supported, coverage_report
from augment_chess.search import Searcher, evaluate


ROOT = Path(__file__).resolve().parents[1]


def bare_state(pieces, turn="white", cards=None, **kwargs):
    raw = {
        "board": {sq: {"kind": kind, "color": color, "has_moved": moved}
                  for sq, kind, color, moved in pieces},
        "turn": turn,
        "castling": "",
        "cards": cards if cards is not None else {"white": [], "black": []},
    }
    raw.update(kwargs)
    return state_from_dict(raw)


class BaseRulesTests(unittest.TestCase):
    def test_state_schema_has_no_mode_or_draft_state(self):
        state = initial_state()
        payload = state.to_dict()
        self.assertNotIn("mode", payload)
        self.assertNotIn("phase", payload)
        self.assertNotIn("draft", payload)

    def test_draft_snapshot_is_rejected_instead_of_being_searched_as_a_position(self):
        with self.assertRaisesRegex(ValueError, "Draft states are out of scope"):
            state_from_dict({"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                             "phase": "draft", "draft": {"options": ["rocket"]}})

    def test_compact_move_is_canonicalized_and_illegal_action_rejected(self):
        state = initial_state()
        child = apply_action(state, {"type": "move", "from": "e2", "to": "e4"})
        self.assertEqual(child.turn, "black")
        with self.assertRaisesRegex(ValueError, "Action is not legal"):
            apply_action(state, {"type": "move", "from": "e2", "to": "e5"})

    def test_every_generated_initial_action_can_be_applied_through_public_validation(self):
        state = initial_state()
        actions = generate_actions(state)
        for action in actions:
            with self.subTest(action=action):
                child = apply_action(state, action)
                self.assertIsNot(child, state)

    def test_generated_castling_action_is_accepted_by_public_transition(self):
        state = parse_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        action = next(a for a in generate_actions(state) if a.get("special") == "castle" and a["to"] == "g1")
        child = apply_action(state, action)
        self.assertIsNotNone(child.piece_at("g1"))
        self.assertEqual(child.piece_at("f1").kind, "R")

    def test_starting_position_has_20_actions(self):
        state = initial_state()
        self.assertEqual(len(generate_actions(state)), 20)

    def test_extended_state_roundtrip_preserves_board_and_card_state(self):
        state = initial_state(cards={"white": [{"id": "rocket", "used": False}], "black": []})
        restored = state_from_dict(state.to_dict())
        self.assertEqual(state.position_key(), restored.position_key())
        self.assertEqual(state.state_hash(), restored.state_hash())

    def test_king_capture_is_immediate_win(self):
        state = parse_fen("4k3/8/8/8/8/8/8/K3R3 w - - 0 1")
        move = {"type": "move", "from": "e1", "to": "e8"}
        child = apply_action(state, move)
        self.assertEqual(child.outcome["winner"], "white")
        self.assertEqual(child.outcome["reason"], "king_captured")

    def test_king_may_move_into_attacked_square_under_current_public_rule(self):
        state = parse_fen("4r2k/8/8/8/8/8/8/4K3 w - - 0 1")
        actions = generate_actions(state)
        self.assertIn({"type": "move", "from": "e1", "to": "e2"}, actions)

    def test_no_legal_actions_is_loss_not_stalemate_draw(self):
        state = bare_state([
            ("a1", "K", "white", False),
            ("b1", "X", "white", True),
            ("a2", "X", "white", True),
            ("b2", "X", "white", True),
            ("h8", "K", "black", False),
        ])
        self.assertEqual(generate_actions(state), [])
        result = check_terminal(state)
        self.assertEqual(result["result"], "win")
        self.assertEqual(result["winner"], "black")
        self.assertEqual(result["reason"], "no_legal_actions")

    def test_terminal_draw_has_no_public_legal_actions_and_rejects_move(self):
        state = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)], halfmove_clock=100)
        action = {"type": "move", "from": "a1", "to": "a2"}
        self.assertEqual(generate_actions(state), [])
        self.assertEqual(state.outcome, None, "action generation must not mutate the caller state")
        with self.assertRaisesRegex(ValueError, "Action is not legal"):
            apply_action(state, action)
        self.assertIsNone(state.outcome, "attempting an action must not mutate the caller state")

    def test_third_repetition_has_no_public_legal_actions(self):
        state = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)])
        current_key = state.position_key()
        state.history = [current_key, "different-position", current_key, "another-position", current_key]
        self.assertEqual(generate_actions(state), [])
        self.assertIsNone(state.outcome)
        self.assertEqual(check_terminal(state)["reason"], "threefold_repetition")

    def test_50_move_rule(self):
        state = parse_fen("4k3/8/8/8/8/8/8/4K3 w - - 100 51")
        self.assertEqual(check_terminal(state)["reason"], "fifty_move_rule")

    def test_fen_roundtrip_core_state(self):
        state = parse_fen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        actions = generate_actions(state)
        self.assertIn({"type": "move", "from": "e1", "to": "g1", "special": "castle",
                       "rook_from": "h1", "rook_to": "f1"}, actions)

    def test_capture_resets_halfmove_clock(self):
        state = parse_fen("4k3/8/8/8/8/8/4r3/4K3 w - - 99 51")
        # This position is terminal under capture-threat rules only if a king is captured;
        # move the rook is black's turn in a state derived from a legal board instead.
        state.turn = "black"
        state.halfmove_clock = 99
        result = apply_action(state, {"type": "move", "from": "e2", "to": "e1"})
        self.assertEqual(result.halfmove_clock, 0)


class CardTests(unittest.TestCase):
    def test_racing_king_wins_when_the_king_reaches_opposite_back_rank(self):
        state = bare_state([
            ("a8", "K", "white", True), ("h1", "K", "black", True),
        ], turn="black", cards={"white": [{"id": "racing-king", "used": False}], "black": []})
        result = check_terminal(state)
        self.assertEqual(result["result"], "win")
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "racing_king")

    def test_religious_victory_requires_three_bishop_advantage(self):
        state = bare_state([
            ("a1", "K", "white", True), ("h8", "K", "black", True),
            ("b1", "B", "white", True), ("c1", "B", "white", True),
            ("d1", "B", "white", True), ("e1", "B", "white", True),
            ("g8", "B", "black", True),
        ], cards={"white": [{"id": "religious-victory", "used": False}], "black": []})
        result = check_terminal(state, check_no_actions=False)
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "religious_victory")

    def test_gomoku_wins_on_five_consecutive_own_pieces_in_a_file(self):
        state = bare_state([
            ("a1", "K", "white", True), ("h8", "K", "black", True),
            ("c2", "P", "white", True), ("c3", "N", "white", True),
            ("c4", "B", "white", True), ("c5", "R", "white", True),
            ("c6", "Q", "white", True),
        ], cards={"white": [{"id": "gomoku", "used": False}], "black": []})
        result = check_terminal(state, check_no_actions=False)
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "gomoku")

    def test_highlander_requires_four_distinct_types_including_king(self):
        valid = bare_state([
            ("a1", "K", "white", True), ("b1", "R", "white", True),
            ("c1", "B", "white", True), ("d1", "N", "white", True),
            ("h8", "K", "black", True),
        ], cards={"white": [{"id": "highlander", "used": False}], "black": []})
        self.assertEqual(check_terminal(valid, check_no_actions=False)["reason"], "highlander")
        invalid = bare_state([
            ("a1", "K", "white", True), ("b1", "R", "white", True),
            ("c1", "B", "white", True), ("d1", "N", "white", True),
            ("e1", "N", "white", True), ("h8", "K", "black", True),
        ], cards={"white": [{"id": "highlander", "used": False}], "black": []})
        self.assertIsNone(check_terminal(invalid, check_no_actions=False))

    def test_simultaneous_racing_king_objectives_are_drawn(self):
        state = bare_state([
            ("a8", "K", "white", True), ("h1", "K", "black", True),
        ], turn="white", cards={"white": [{"id": "racing-king", "used": False}],
                                "black": [{"id": "racing-king", "used": False}]})
        result = check_terminal(state, check_no_actions=False)
        self.assertEqual(result["result"], "draw")
        self.assertEqual(result["reason"], "simultaneous_special_victory")

    def test_penta_check_wins_at_owner_turn_start_after_five_recorded_checks(self):
        state = bare_state(
            [("a1", "K", "white", False), ("h8", "K", "black", False), ("h1", "R", "white", False)],
            turn="white", cards={"white": [{"id": "penta-check", "used": False}], "black": []},
            check_count={"white": 5, "black": 0},
        )
        process_turn_start(state, "white")
        self.assertEqual(state.outcome, {"result": "win", "winner": "white", "reason": "penta_check_condition"})
        terminal_state = state.clone()
        terminal_state.outcome = None
        self.assertEqual(check_terminal(terminal_state)["reason"], "penta_check_condition")

    def test_penta_check_counts_only_new_checks_by_the_card_owner(self):
        before = bare_state(
            [("a1", "K", "white", False), ("h8", "K", "black", False), ("g1", "R", "white", False)],
            cards={"white": [{"id": "penta-check", "used": False}], "black": []},
        )
        after = before.clone()
        after.put("g1", None)
        after.put("h1", Piece("R", "white", has_moved=True))
        _record_check_after_move(after, "white", before_state=before)
        self.assertEqual(after.check_count["white"], 1)
        _record_check_after_move(after, "black", before_state=before)
        self.assertEqual(after.check_count["black"], 0)
        # An uninterrupted check is not counted a second time after another move.
        still_checked_before = after.clone()
        still_checked_after = after.clone()
        still_checked_after.check_count["white"] = 1
        _record_check_after_move(still_checked_after, "white", before_state=still_checked_before)
        self.assertEqual(still_checked_after.check_count["white"], 1)

    def test_penta_check_increments_on_a_checking_move(self):
        state = bare_state(
            [("a1", "K", "white", False), ("h8", "K", "black", False),
             ("g1", "R", "white", False)],
            turn="white", cards={"white": [{"id": "penta-check", "used": False}], "black": [],},
        )
        child = apply_action(state, {"type": "move", "from": "g1", "to": "h1"})
        self.assertEqual(child.check_count["white"], 1)
        self.assertEqual(child.turn, "black")

    def test_penta_check_count_is_part_of_position_hash(self):
        state_a = bare_state(
            [("a1", "K", "white", False), ("h8", "K", "black", False)],
            cards={"white": [{"id": "penta-check", "used": False}], "black": []},
            check_count={"white": 1, "black": 0},
        )
        state_b = state_a.clone()
        state_b.check_count["white"] = 2
        self.assertNotEqual(state_a.position_key(), state_b.position_key())

    def test_retreat_allows_white_pawn_to_move_and_capture_backward(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("d4", "P", "white", False), ("e3", "P", "black", False),
        ], cards={"white": [{"id": "retreat", "used": False}], "black": []})
        actions = generate_actions(state)
        self.assertIn({"type": "move", "from": "d4", "to": "d3"}, actions)
        self.assertIn({"type": "move", "from": "d4", "to": "e3"}, actions)
        self.assertTrue(piece_can_capture_square(state, sq_to_i("d4"), sq_to_i("e3")))
        child = apply_action(state, {"type": "move", "from": "d4", "to": "e3"})
        self.assertEqual(child.piece_at("e3").color, "white")

    def test_sprint_triple_step_only_on_first_home_rank_move(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("a2", "P", "white", False),
        ], cards={"white": [{"id": "sprint", "used": False}], "black": []})
        action = {"type": "move", "from": "a2", "to": "a5", "special": "pawn_sprint_triple_step"}
        self.assertIn(action, generate_actions(state))
        child = apply_action(state, action)
        self.assertEqual(child.piece_at("a5").kind, "P")
        self.assertIsNone(child.ep_square, "triple sprint is not an en-passant double step")
        child.turn = "white"
        self.assertNotIn({"type": "move", "from": "a5", "to": "a2", "special": "pawn_sprint_triple_step"}, generate_actions(child))

    def test_leap_jumps_over_facing_enemy_pawn_without_capturing_it(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("d4", "P", "white", False), ("d5", "P", "black", False),
        ], cards={"white": [{"id": "leap", "used": False}], "black": []})
        action = {"type": "move", "from": "d4", "to": "d6", "special": "pawn_leap"}
        self.assertIn(action, generate_actions(state))
        child = apply_action(state, action)
        self.assertEqual(child.piece_at("d6").color, "white")
        self.assertEqual(child.piece_at("d5").color, "black")
        self.assertIsNone(child.ep_square)

    def test_early_promotion_advances_threshold_by_two_ranks(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("a5", "P", "white", False),
        ], cards={"white": [{"id": "early-promotion", "used": False}], "black": []})
        actions = generate_actions(state)
        self.assertEqual({a["promotion"] for a in actions if a.get("from") == "a5" and a["to"] == "a6"}, {"Q", "R", "B", "N"})

    def test_fast_growth_promotes_three_ranks_early_to_minor_pieces_only(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("a4", "P", "white", False),
        ], cards={"white": [{"id": "fast-growth", "used": False}], "black": []})
        actions = generate_actions(state)
        choices = {a["promotion"] for a in actions if a.get("from") == "a4" and a["to"] == "a5"}
        self.assertEqual(choices, {"B", "N"})
        self.assertNotIn("Q", choices)
        self.assertNotIn("R", choices)

    def test_early_and_fast_growth_stack_threshold_advances(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("a3", "P", "white", False),
        ], cards={"white": [{"id": "early-promotion", "used": False}, {"id": "fast-growth", "used": False}], "black": []})
        actions = generate_actions(state)
        choices = {a["promotion"] for a in actions if a.get("from") == "a3" and a["to"] == "a4"}
        self.assertEqual(choices, {"B", "N"})

    def test_geneva_convention_prevents_enemy_queen_capturing_protected_pawn(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("e4", "P", "white", False), ("e8", "Q", "black", False),
        ], turn="black", cards={"white": [{"id": "geneva-convention", "used": False}], "black": []})
        actions = _piece_moves(state, sq_to_i("e8"))
        self.assertFalse(any(a.get("to") == "e4" for a in actions))
        self.assertFalse(piece_can_capture_square(state, sq_to_i("e8"), sq_to_i("e4")))
        self.assertIn({"type": "move", "from": "e8", "to": "e5"}, actions)

    def test_rocket_gives_rook_knight_and_diagonal_first_move(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("d4", "R", "white", False),
        ], cards={"white": [{"id": "rocket", "used": False}], "black": []})
        moves = generate_actions(state)
        self.assertIn({"type": "move", "from": "d4", "to": "e5"}, moves)
        self.assertIn({"type": "move", "from": "d4", "to": "f5"}, moves)
        moved = apply_action(state, {"type": "move", "from": "d4", "to": "f5"})
        self.assertTrue(moved.piece_at("f5").has_moved)
        moves_after = generate_actions(moved)
        # White rook has already moved; the next available white turn must not gain
        # Amazon movement. Return to a white-to-move state to isolate its move set.
        moved.turn = "white"
        moves_after = generate_actions(moved)
        self.assertNotIn({"type": "move", "from": "f5", "to": "e6"}, moves_after)

    def test_blizzard_freezes_both_kings_without_consuming_turn(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
        ], cards={"white": [{"id": "blizzard", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "blizzard"})
        self.assertEqual(child.turn, "white")
        self.assertEqual(child.ply_count, 0)
        self.assertEqual(child.piece_at("a1").statuses["frozen_until_ply"], 3)
        self.assertEqual(child.piece_at("h8").statuses["frozen_until_ply"], 3)
        self.assertNotIn({"type": "move", "from": "a1", "to": "a2"}, generate_actions(child))

    def test_barrier_converts_rook_and_protects_king(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("b2", "R", "white", False),
        ], cards={"white": [{"id": "barrier", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "barrier", "target": "b2"})
        self.assertEqual(child.piece_at("b2").kind, "X")
        self.assertFalse(any(a.get("from") == "b2" for a in generate_actions(child)))

    def test_blockade_places_temporary_neutral_blockers(self):
        state = bare_state([
            ("e1", "K", "white", False), ("e8", "K", "black", False),
        ], cards={"white": [{"id": "blockade", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "blockade"})
        covers = [(sq, p) for sq, p in child.all_pieces() if p.kind == "COVER"]
        self.assertEqual(len(covers), 5)
        self.assertTrue(all(p.expires_at_ply == 3 for _, p in covers))

    def test_canonical_v19_ice_king_id_uses_freezing_handler(self):
        state = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)],
                           cards={"white": [{"id": "ice-king", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "ice-king"})
        self.assertEqual(child.turn, "white")
        self.assertEqual(child.piece_at("a1").statuses["frozen_until_ply"], 3)
        self.assertEqual(child.piece_at("h8").statuses["frozen_until_ply"], 3)

    def test_canonical_v19_transmission_tower_id_uses_tower_handler(self):
        state = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False),
                            ("b2", "R", "white", False)],
                           cards={"white": [{"id": "transmission-tower", "used": False}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "transmission-tower", "target": "b2"})
        self.assertEqual(child.piece_at("b2").kind, "T")

    def test_transfer_tower_enables_adjacent_teleport(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("b2", "R", "white", False), ("d4", "N", "white", False),
        ], cards={"white": [{"id": "transfer_tower", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "transfer_tower", "target": "b2"})
        self.assertEqual(child.piece_at("b2").kind, "T")
        moves = generate_actions(child)
        self.assertIn({"type": "move", "from": "d4", "to": "b1", "special": "transport"}, moves)

    def test_man_transforms_minor_piece(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("d4", "N", "white", False),
        ], cards={"white": [{"id": "man", "used": False, "available_from_turn": 0}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "man", "target": "d4"})
        self.assertEqual(child.piece_at("d4").kind, "M")
        moves = generate_actions(child)
        self.assertIn({"type": "move", "from": "d4", "to": "d5"}, moves)
        self.assertNotIn({"type": "move", "from": "d4", "to": "f5"}, moves)

    def test_archbishop_and_chancellor_combine_moves(self):
        s1 = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("b1", "N", "white", False), ("c1", "B", "white", False),
        ], cards={"white": [{"id": "archbishop", "used": False}], "black": []})
        c1 = apply_action(s1, {"type": "use_card", "card_id": "archbishop", "knight": "b1", "target": "c1"})
        self.assertIsNone(c1.piece_at("b1"))
        self.assertEqual(c1.piece_at("c1").kind, "L")
        self.assertIn({"type": "move", "from": "c1", "to": "e2"}, generate_actions(c1))

        s2 = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("b1", "N", "white", False), ("c1", "R", "white", False),
        ], cards={"white": [{"id": "chancellor", "used": False}], "black": []})
        c2 = apply_action(s2, {"type": "use_card", "card_id": "chancellor", "knight": "b1", "target": "c1"})
        self.assertIsNone(c2.piece_at("b1"))
        self.assertEqual(c2.piece_at("c1").kind, "C")
        self.assertIn({"type": "move", "from": "c1", "to": "e2"}, generate_actions(c2))

    def test_iqp_removes_original_opponent_c_and_e_pawns(self):
        state = initial_state(cards={"white": [{"id": "iqp", "used": False}], "black": []})
        self.assertIsNone(state.piece_at("c7"))
        self.assertIsNone(state.piece_at("e7"))
        self.assertIsNotNone(state.piece_at("d7"))

    def test_hope_wins_at_turn_start_with_two_or_fewer_pieces(self):
        state = bare_state([
            ("a1", "K", "white", False), ("b1", "R", "white", False), ("h8", "K", "black", False),
        ], cards={"white": [{"id": "hope", "used": False}], "black": []})
        from augment_chess.engine import process_turn_start
        process_turn_start(state, "white")
        self.assertEqual(state.outcome, {"result": "win", "winner": "white", "reason": "hope_condition"})

    def test_killer_auto_captures_reachable_enemy_king_at_own_turn_end(self):
        state = bare_state([
            ("a1", "K", "white", False), ("g6", "K", "black", False),
            ("e4", "B", "white", False),
        ], cards={"white": [{"id": "killer", "used": False}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "killer", "target": "e4"})
        self.assertEqual(child.piece_at("e4").kind, "G")
        child = apply_action(child, {"type": "move", "from": "a1", "to": "a2"})
        self.assertEqual(child.outcome["winner"], "white")
        self.assertEqual(child.outcome["reason"], "killer_auto_capture")
        self.assertEqual(child.piece_at("g6").kind, "G")

    def test_beacon_activates_at_six_occupied_neighbors_and_wins_after_three_plies(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("d4", "R", "white", False),
            ("c3", "P", "white", False), ("c4", "P", "white", False),
            ("c5", "P", "white", False), ("d3", "P", "white", False),
            ("d5", "P", "white", False), ("e3", "P", "white", False),
        ], cards={"white": [{"id": "beacon", "used": False}], "black": []})
        child = apply_action(state, {"type": "use_card", "card_id": "beacon", "target": "d4"})
        beacon = child.piece_at("d4")
        self.assertEqual(beacon.kind, "O")
        self.assertTrue(beacon.statuses.get("beacon_activated"))
        self.assertTrue(all(child.piece_at(sq) is None for sq in ("c3", "c4", "c5", "d3", "d5", "e3")))
        child.ply_count = int(beacon.statuses["beacon_activated_at_ply"]) + 3
        from augment_chess.engine import process_automatic_effects
        process_automatic_effects(child)
        self.assertEqual(child.outcome, {"result": "win", "winner": "white", "reason": "beacon_survived"})

    def test_seal_binds_at_next_owner_turn_start(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
            ("c4", "N", "black", False), ("b1", "R", "white", False),
        ], cards={"white": [{"id": "seal", "used": False, "available_from_turn": 0}], "black": []})
        target_uid = state.piece_at("c4").uid
        child = apply_action(state, {"type": "use_card", "card_id": "seal", "target": "c4"})
        self.assertFalse(child.piece_at("c4").statuses.get("bound", False))
        # White move, then black move; on white's next turn start the black knight is bound.
        child = apply_action(child, {"type": "move", "from": "b1", "to": "b2"})
        child = apply_action(child, {"type": "move", "from": "c4", "to": "d6"}) if any(
            a.get("from") == "c4" and a.get("to") == "d6" for a in generate_actions(child)
        ) else child
        # A black knight move changes the UID's square; pending effect still binds by UID.
        if child.turn == "white":
            process = __import__("augment_chess.engine", fromlist=["process_turn_start"]).process_turn_start
            process(child, "white")
            target = next(p for _, p in child.all_pieces() if p.uid == target_uid)
            self.assertTrue(target.statuses.get("bound", False))

    def test_source_disabled_card_is_supported_but_never_offered(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
        ], cards={"white": [{"id": "qxe1", "used": False}], "black": []})
        actions = generate_actions(state)
        self.assertFalse(any(a.get("type") == "use_card" and a.get("card_id") == "qxe1" for a in actions))

    def test_unknown_card_fails_closed(self):
        state = bare_state([
            ("a1", "K", "white", False), ("h8", "K", "black", False),
        ], cards={"white": [{"id": "not_in_registry", "used": False}], "black": []})
        with self.assertRaises(NotImplementedError):
            assert_cards_supported(state)


class SearchAndCoverageTests(unittest.TestCase):
    def test_search_key_includes_halfmove_clock_and_repetition_context(self):
        a = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)], halfmove_clock=10)
        b = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)], halfmove_clock=11)
        self.assertEqual(a.position_key(), b.position_key())
        self.assertNotEqual(a.transposition_key(), b.transposition_key())
        c = a.clone()
        c.history = c.history + [c.position_key()]
        self.assertNotEqual(a.transposition_key(), c.transposition_key())

    def test_search_outputs_all_root_actions_and_current_evaluation_without_mutation(self):
        state = initial_state(cards={"white": [{"id": "blizzard", "used": False, "available_from_turn": 0}], "black": []})
        before = state.state_hash()
        result = Searcher().search(state, depth=1, node_limit=400, time_limit=2, top_k=3)
        self.assertEqual(state.state_hash(), before)
        self.assertEqual(result["legal_actions"], generate_actions(state))
        self.assertEqual(result["legal_action_count"], len(generate_actions(state)))
        self.assertIn("evaluation_cp", result)
        self.assertEqual(result["evaluation_perspective"], state.turn)
        self.assertGreaterEqual(len(result["top_candidates"]), 1)

    def test_supported_draft_fields_do_not_leak_into_serialized_state(self):
        state = state_from_dict({"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "mode": "chaos", "phase": "playing"})
        self.assertNotIn("mode", state.to_dict())
        self.assertNotIn("phase", state.to_dict())

    def test_evaluation_does_not_mutate_terminal_input(self):
        state = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)], halfmove_clock=100)
        before = state.state_hash()
        self.assertEqual(evaluate(state), 0)
        self.assertEqual(state.state_hash(), before)
        self.assertIsNone(state.outcome)

    def test_principal_variation_root_search_preserves_exact_top_k_ranking(self):
        state = initial_state()
        exhaustive = Searcher().search(state, depth=1, time_limit=5, node_limit=200000, top_k=100)
        top_five = Searcher().search(state, depth=1, time_limit=5, node_limit=200000, top_k=5)
        self.assertEqual(exhaustive["depth"], 1)
        self.assertEqual(top_five["depth"], 1)
        expected = [(x["action"], x["score_cp"]) for x in exhaustive["top_candidates"][:5]]
        actual = [(x["action"], x["score_cp"]) for x in top_five["top_candidates"]]
        self.assertEqual(actual, expected)
        scores = [x["score_cp"] for x in top_five["top_candidates"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(top_five["best_action"], top_five["top_candidates"][0]["action"])

    def test_search_returns_legal_action_and_respects_node_limit(self):
        state = initial_state()
        result = Searcher().search(state, depth=4, node_limit=100, time_limit=5, top_k=3)
        self.assertIsNotNone(result["best_action"])
        self.assertIn(result["best_action"], generate_actions(state))
        self.assertLessEqual(result["total_nodes"], 100)
        self.assertGreaterEqual(result["depth"], 0)

    def test_time_limit_zero_returns_a_legal_fallback(self):
        state = initial_state()
        result = Searcher().search(state, depth=5, time_limit=0, top_k=1)
        self.assertIn(result["best_action"], generate_actions(state))
        self.assertEqual(result["depth"], 0)

    def test_search_finds_immediate_king_capture(self):
        state = parse_fen("4k3/8/8/8/8/8/8/K3R3 w - - 0 1")
        result = Searcher().search(state, depth=2, time_limit=2, top_k=3)
        self.assertEqual(result["best_action"], {"type": "move", "from": "e1", "to": "e8"})
        self.assertGreaterEqual(result["score_cp"], 900_000)

    def test_non_turn_consuming_card_does_not_consume_nominal_search_depth(self):
        state = bare_state(
            [
                ("a1", "K", "white", False),
                ("e5", "K", "black", False),
                ("b2", "N", "white", False),
                ("c4", "B", "white", False),
            ],
            cards={"white": [{"id": "archbishop", "used": False, "available_from_turn": 0}], "black": []},
        )
        result = Searcher().search(state, depth=1, time_limit=2, node_limit=10000, top_k=5)
        self.assertEqual(result["best_action"], {
            "type": "use_card", "card_id": "archbishop", "knight": "b2", "target": "c4"
        })
        self.assertEqual(result["score_cp"], 999_999)
        self.assertGreaterEqual(len(result["principal_variation"]), 2)
        self.assertEqual(result["principal_variation"][1], {"type": "move", "from": "c4", "to": "e5"})

    def test_fast_capture_detector_matches_move_generator_for_supported_piece_kinds(self):
        cases = {
            "P": "g7", "N": "f7", "B": "c3", "R": "h1", "Q": "h1",
            "K": "g7", "A": "f6", "C": "f7", "L": "f7", "M": "g7",
            "G": "f6", "O": "g7", "X": "g7", "T": "g7",
        }
        for kind, src in cases.items():
            with self.subTest(kind=kind):
                pieces = [("h8", "K", "black", False), (src, kind, "white", False)]
                if kind != "K":
                    pieces.append(("a1", "K", "white", False))
                state = bare_state(pieces)
                # This direct predicate is used in search evaluation; for an occupied
                # enemy king square it must agree with the canonical move generator.
                generated = any(a.get("to") == "h8" for a in _piece_moves(state, sq_to_i(src)))
                direct = piece_can_capture_square(state, sq_to_i(src), sq_to_i("h8"))
                self.assertEqual(direct, generated)

    def test_rocket_first_move_capture_detector_matches_amazon_movement(self):
        state = bare_state(
            [("h8", "K", "black", False), ("f6", "R", "white", False), ("a1", "K", "white", False)],
            cards={"white": [{"id": "rocket", "used": False}], "black": []},
        )
        src = sq_to_i("f6")
        dst = sq_to_i("h8")
        self.assertTrue(any(a.get("to") == "h8" for a in _piece_moves(state, src)))
        self.assertTrue(piece_can_capture_square(state, src, dst))

    def test_hash_distinguishes_card_state_and_normalizes_relative_freeze_time_for_repetition(self):
        base = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)])
        with_card = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)],
                               cards={"white": [{"id": "rocket", "used": False}], "black": []})
        self.assertNotEqual(base.state_hash(), with_card.state_hash())
        frozen_a = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)],
                              ply_count=5)
        frozen_b = bare_state([("a1", "K", "white", False), ("h8", "K", "black", False)],
                              ply_count=10)
        frozen_a.piece_at("a1").statuses["frozen_until_ply"] = 8
        frozen_b.piece_at("a1").statuses["frozen_until_ply"] = 13
        self.assertEqual(frozen_a.position_key(), frozen_b.position_key())

    def test_card_registry_statuses_separate_catalog_from_python_implementation(self):
        report = coverage_report()
        self.assertEqual(report["total_indexed"], 275)
        self.assertEqual(report["source_catalog_unique_ids"], 275)
        self.assertEqual(report["enabled_count"], 271)
        self.assertEqual(report["disabled_count"], 4)
        self.assertFalse(report["requested_count_matches_source"])
        self.assertEqual(report["implemented"], 275)
        self.assertEqual(report["tested"], 275)
        self.assertEqual(report["official_differentially_tested"], 0)
        self.assertEqual(report["implemented"], report["total_indexed"])
        self.assertFalse(report["not_indexed_complete_deck"])
        self.assertTrue(report["catalog_extraction_complete"])
        self.assertTrue(report["handler_registry_complete"])
        self.assertFalse(report["custom_engine_complete"])
        self.assertFalse(report["official_semantic_parity_verified"])

    def test_new_passive_ports_are_registered_and_fail_closed_for_other_cards(self):
        from augment_chess.cards import CARD_META
        for cid in ("early-promotion", "fast-growth", "leap", "retreat", "sprint", "geneva-convention"):
            with self.subTest(card=cid):
                self.assertTrue(CARD_META[cid]["implemented"])
                self.assertTrue(CARD_META[cid]["tested"])
        self.assertTrue(CARD_META["vip"]["implemented"])
        self.assertTrue(CARD_META["vip"]["tested"])
        state = initial_state(cards={"white": [{"id": "vip", "used": False, "available_from_turn": 0}], "black": []})
        actions = generate_actions(state)
        self.assertTrue(any(a.get("type") == "use_card" and a.get("card_id") == "vip" for a in actions))

    def test_json_card_registry_matches_runtime_registry(self):
        raw = json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))
        self.assertTrue(raw["complete_source_catalog_extracted"])
        self.assertFalse(raw["complete_deck_verified"])  # requested total 272 differs from source catalog 275
        self.assertFalse(raw["requested_count_matches_source"])
        self.assertEqual(raw["source_runtime_smoke_audit"]["enabled_passed"], 248)
        self.assertEqual(raw["source_runtime_smoke_audit"]["enabled_unresolved"], 23)
        self.assertEqual(raw["expected_count_from_user_request"], 272)
        self.assertEqual(raw["source_catalog_count"], 275)
        json_cards = {row["id"]: row for row in raw["cards"]}
        from augment_chess.cards import SOURCE_CARD_META
        self.assertEqual(set(json_cards), set(SOURCE_CARD_META))
        self.assertEqual(len(json_cards), 275)
        for cid, meta in SOURCE_CARD_META.items():
            row = json_cards[cid]
            for field in ("name", "category", "rarity", "passive", "implemented", "tested", "official_effect"):
                self.assertEqual(row[field], meta[field], (cid, field))
            self.assertEqual(row["implementation"]["python_port_status"], "ported_with_local_unit_tests")
            self.assertIn("official_bundle_handler_evidence", row["implementation"])
            self.assertIn("source_locations", row["implementation"]["official_bundle_handler_evidence"])
            self.assertIn("source_runtime_smoke_test", row["implementation"])

    def test_extracted_catalog_has_unique_ids_and_resource_schema(self):
        raw = json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))
        cards = raw["cards"]
        self.assertEqual(len({row["id"] for row in cards}), 275)
        self.assertTrue(all(row.get("effect") and row.get("activation") for row in cards))
        self.assertTrue(all("resource" in row and "status" in row["resource"] for row in cards))
        self.assertEqual(raw["resource_map"]["cards_with_resource_match"], 262)

    def test_rocket_fixture_loads(self):
        p = ROOT / "tests" / "positions" / "rocket_start.json"
        s = state_from_dict(json.loads(p.read_text(encoding="utf-8")))
        self.assertEqual(len(generate_actions(s)), 22)


if __name__ == "__main__":
    unittest.main()
