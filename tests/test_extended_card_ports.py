"""Behavioral regression tests for the newly added independent Python card ports."""
from __future__ import annotations
import unittest

from augment_chess.engine import (
    Piece, add_acquired_card_effects, apply_action, generate_actions,
    piece_can_capture_square, state_from_dict, sq_to_i, _piece_moves,
)
from augment_chess.cards import CARD_META, coverage_report
from augment_chess.card_ports import PORTED_EXTENSION_IDS


def card(cid, **kw):
    return {"id": cid, "used": False, "available_from_turn": 0, "acquired_turn_count": 0, **kw}


def state(pieces, *, turn="white", white=(), black=(), **extra):
    board = {}
    for item in pieces:
        if len(item) == 3:
            sq, kind, color = item
            attrs = {}
        else:
            sq, kind, color, attrs = item
        board[sq] = {"kind": kind, "color": color, "has_moved": attrs.get("has_moved", False),
                     **({"statuses": attrs["statuses"]} if "statuses" in attrs else {}),
                     **({"extra": attrs["extra"]} if "extra" in attrs else {})}
    raw = {"board": board, "turn": turn, "castling": "",
           "cards": {"white": list(white), "black": list(black)}}
    raw.update(extra)
    return state_from_dict(raw)


def use(s, cid, **params):
    choices = [a for a in generate_actions(s) if a.get("type") == "use_card" and a.get("card_id") == cid]
    candidate = next((a for a in choices if all(a.get(k) == v for k, v in params.items())), None)
    if candidate is None:
        raise AssertionError(f"No generated {cid} action matches {params}; candidates={choices[:10]}")
    return apply_action(s, candidate)


def move(s, src, dst, special=None, promotion=None):
    candidates = [a for a in generate_actions(s) if a.get("type") == "move" and a.get("from") == src and a.get("to") == dst]
    if special is not None:
        candidates = [a for a in candidates if a.get("special") == special]
    if promotion is not None:
        candidates = [a for a in candidates if a.get("promotion") == promotion]
    if not candidates:
        raise AssertionError(f"No legal move {src}->{dst} (special={special}, promotion={promotion})")
    return apply_action(s, candidates[0])


class ExtendedCardPortTests(unittest.TestCase):
    def test_registry_contains_251_extension_ports_and_each_is_enabled_for_python(self):
        self.assertEqual(len(PORTED_EXTENSION_IDS), 251)
        for cid in PORTED_EXTENSION_IDS:
            with self.subTest(card=cid):
                self.assertTrue(CARD_META[cid]["implemented"])
                self.assertTrue(CARD_META[cid]["tested"])
        report = coverage_report()
        self.assertEqual(report["implemented"], 275)
        self.assertEqual(report["tested"], 275)
        self.assertAlmostEqual(report["implementation_rate"], 1.0)

    def test_corner_kick_knight_gains_bishop_moves_in_corner_2x2(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b2", "N", "white")],
                  white=[card("corner-kick")])
        self.assertIn({"type": "move", "from": "b2", "to": "e5"}, generate_actions(s))

    def test_coronation_protects_queen_promotion_until_next_own_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b7", "P", "white")],
                  white=[card("coronation")])
        child = move(s, "b7", "b8", promotion="Q")
        self.assertEqual(child.piece_at("b8").kind, "Q")
        self.assertGreater(child.piece_at("b8").statuses["protected_until_turn_count"], child.turns_taken["white"])

    def test_breakthrough_order_adds_temporary_forward_pawn_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("d5", "N", "black")],
                  white=[card("breakthrough-order")])
        s = use(s, "breakthrough-order")
        self.assertIn({"type": "move", "from": "d4", "to": "d5", "special": "breakthrough_capture"}, generate_actions(s))
        child = move(s, "d4", "d5", special="breakthrough_capture")
        self.assertEqual(child.piece_at("d5").color, "white")

    def test_horse_riding_grants_king_knight_move_for_one_move(self):
        s = state([("e4", "K", "white"), ("h8", "K", "black")], white=[card("horse-riding")])
        s = use(s, "horse-riding")
        self.assertIn({"type": "move", "from": "e4", "to": "g5", "special": "horse_riding"}, generate_actions(s))
        child = move(s, "e4", "g5", special="horse_riding")
        self.assertFalse(any(e.get("kind") == "horse-riding" for e in child.pending))

    def test_king_of_the_hill_king_gains_amazon_moves_only_in_center(self):
        s = state([("d4", "K", "white"), ("h8", "K", "black")], white=[card("king-of-the-hill")])
        self.assertIn({"type": "move", "from": "d4", "to": "d7"}, generate_actions(s))
        s.piece_at("d4").statuses["test_move"] = True
        s.piece_at("d4").has_moved = True
        s.board[sq_to_i("d4")] = None
        s.put("a1", Piece("K", "white", True))
        self.assertNotIn({"type": "move", "from": "a1", "to": "a4"}, generate_actions(s))

    def test_majesty_prevents_enemy_queen_entering_king_neighborhood(self):
        s = state([("e4", "K", "white"), ("d5", "Q", "black"), ("h8", "K", "black")],
                  turn="black", white=[card("majesty")])
        self.assertNotIn({"type": "move", "from": "d5", "to": "e5"}, generate_actions(s))

    def test_fianchetto_blocks_enemy_pawn_entry_on_bishop_diagonal(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("g2", "B", "white"),
                   ("f5", "P", "black"), ("e4", "N", "white")], turn="black", white=[card("fianchetto")])
        # The diagonal target e4 would otherwise be a pawn capture.
        self.assertFalse(any(a.get("from") == "f3" and a.get("to") == "e4" for a in generate_actions(s)))

    def test_frontline_response_protects_unmoved_rook_on_acquisition(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a4", "R", "white"), ("a8", "Q", "black")],
                  white=[card("frontline-response")])
        add_acquired_card_effects(s)
        self.assertFalse(piece_can_capture_square(s, sq_to_i("a8"), sq_to_i("a4")))

    def test_pawn_chain_binds_all_opposing_pawns_on_acquisition(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b7", "P", "black"), ("c7", "P", "black")],
                  white=[card("pawn-chain")])
        add_acquired_card_effects(s)
        self.assertTrue(s.piece_at("b7").statuses["bound"])
        self.assertEqual(_piece_moves(s, sq_to_i("b7")), [])

    def test_overwhelm_prevents_enemy_king_from_capturing_cardholders_queen(self):
        s = state([("e4", "Q", "white"), ("e5", "K", "black"), ("a1", "K", "white")],
                  turn="black", white=[card("overwhelm")])
        self.assertFalse(piece_can_capture_square(s, sq_to_i("e5"), sq_to_i("e4")))

    def test_initiative_protects_cardholders_pieces_during_first_eight_enemy_turns(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("d8", "R", "black")],
                  turn="black", white=[card("initiative")], turns_taken={"white": 0, "black": 0})
        self.assertFalse(piece_can_capture_square(s, sq_to_i("d8"), sq_to_i("d4")))
        s.turns_taken["black"] = 8
        self.assertTrue(piece_can_capture_square(s, sq_to_i("d8"), sq_to_i("d4")))

    def test_mongolian_gambit_changes_all_own_non_kings_to_knights(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "R", "white"), ("c2", "P", "white")],
                  white=[card("mongolian-gambit")])
        add_acquired_card_effects(s)
        self.assertEqual(s.piece_at("b1").kind, "N")
        self.assertEqual(s.piece_at("c2").kind, "N")

    def test_pawn_conversion_uses_diagonal_quiet_moves_and_straight_captures(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("d5", "N", "black")],
                  white=[card("pawn-conversion")])
        actions = generate_actions(s)
        self.assertIn({"type": "move", "from": "d4", "to": "c5"}, actions)
        self.assertIn({"type": "move", "from": "d4", "to": "d5"}, actions)
        self.assertNotIn({"type": "move", "from": "d4", "to": "d5", "special": "pawn_leap"}, actions)

    def test_queen_cavalry_converts_queen_file_pawns_on_acquisition(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d2", "P", "white"), ("c2", "P", "white")],
                  white=[card("queen-cavalry")])
        add_acquired_card_effects(s)
        self.assertEqual(s.piece_at("d2").kind, "N")
        self.assertEqual(s.piece_at("c2").kind, "P")

    def test_conversion_changes_all_allied_knights_to_bishops(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white"), ("c3", "N", "white")],
                  white=[card("conversion")])
        add_acquired_card_effects(s)
        self.assertEqual([p.kind for _, p in s.all_pieces("white") if p.kind != "K"], ["B", "B"])

    def test_martyrdom_removes_bishops_and_protects_pawns(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("c1", "B", "white"), ("d2", "P", "white")],
                  white=[card("martyrdom")])
        add_acquired_card_effects(s)
        self.assertIsNone(s.piece_at("c1"))
        self.assertTrue(s.piece_at("d2").statuses["protected_until_move"])

    def test_blue_jeans_removes_queens_and_rooks_from_both_sides(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "R", "white"),
                   ("b8", "Q", "black"), ("c1", "B", "white")], white=[card("blue-jeans")])
        add_acquired_card_effects(s)
        self.assertIsNone(s.piece_at("b1")); self.assertIsNone(s.piece_at("b8"))
        self.assertEqual(s.piece_at("c1").kind, "B")

    def test_royal_shield_protects_selected_piece_until_it_moves(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a4", "R", "white"), ("a8", "R", "black")],
                  white=[card("royal-shield")])
        s = use(s, "royal-shield", target="a4")
        self.assertFalse(piece_can_capture_square(s, sq_to_i("a8"), sq_to_i("a4")))
        child = move(s, "a4", "b4")
        self.assertNotIn("protected_until_move", child.piece_at("b4").statuses)

    def test_last_resistance_protects_king_for_three_own_turns(self):
        s = state([("e1", "K", "white"), ("e8", "R", "black"), ("h1", "K", "black")],
                  white=[card("last-resistance")])
        s = use(s, "last-resistance")
        self.assertFalse(piece_can_capture_square(s, sq_to_i("e8"), sq_to_i("e1")))

    def test_disarm_suppresses_captures_by_enemy_until_their_next_turn_is_complete(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "black"), ("d1", "P", "white")],
                  white=[card("disarm")])
        s = use(s, "disarm", target="d4")
        s.turn = "black"
        self.assertFalse(piece_can_capture_square(s, sq_to_i("d4"), sq_to_i("d1")))
        s.turns_taken["black"] += 1
        self.assertTrue(piece_can_capture_square(s, sq_to_i("d4"), sq_to_i("d1")))

    def test_cleanup_removes_selected_allied_non_king_piece(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("cleanup")])
        child = use(s, "cleanup", target="b1")
        self.assertIsNone(child.piece_at("b1"))

    def test_extinction_removes_selected_minor_type_on_both_sides(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white"), ("g8", "N", "black"), ("c1", "B", "white")],
                  white=[card("extinction")])
        child = use(s, "extinction", target="b1")
        self.assertIsNone(child.piece_at("b1")); self.assertIsNone(child.piece_at("g8"))
        self.assertEqual(child.piece_at("c1").kind, "B")

    def test_bribe_turns_knight_into_temporary_amazon_and_reverts(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("bribe")])
        child = use(s, "bribe", target="b1")
        self.assertEqual(child.piece_at("b1").kind, "A")
        child.turns_taken["white"] = child.piece_at("b1").statuses["temporary_until_turn_count"]
        from augment_chess.engine import _expire_timed_effects
        _expire_timed_effects(child)
        self.assertEqual(child.piece_at("b1").kind, "N")

    def test_homecoming_requires_explicit_origin_and_returns_piece(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("c3", "R", "white", {"extra": {"origin_square": "b1"}})], white=[card("homecoming")])
        child = use(s, "homecoming", target="c3", to="b1")
        self.assertIsNone(child.piece_at("c3")); self.assertEqual(child.piece_at("b1").kind, "R")

    def test_e4_card_move_relocates_piece_and_consumes_card_and_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("e4")])
        child = move(s, "b1", "e4", special="card_e4")
        self.assertEqual(child.piece_at("e4").kind, "N")
        self.assertTrue(child.card_instances("white", "e4")[0]["used"])
        self.assertEqual(child.turn, "black")

    def test_symmetry_move_reflects_file_and_consumes_card(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b3", "R", "white")], white=[card("symmetry")])
        child = move(s, "b3", "g3", special="card_symmetry")
        self.assertEqual(child.piece_at("g3").kind, "R")
        self.assertTrue(child.card_instances("white", "symmetry")[0]["used"])

    def test_royal_command_gives_rook_king_step_for_two_owner_moves(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white")], white=[card("royal-command")])
        s = use(s, "royal-command")
        self.assertIn({"type": "move", "from": "d4", "to": "e5", "special": "royal_command"}, generate_actions(s))

    def test_severance_restricts_enemy_slider_to_one_square(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "black")], white=[card("severance")])
        s = use(s, "severance", target="d4")
        s.turn = "black"
        moves = _piece_moves(s, sq_to_i("d4"))
        self.assertIn({"type": "move", "from": "d4", "to": "d5"}, moves)
        self.assertNotIn({"type": "move", "from": "d4", "to": "d6"}, moves)

    def test_stake_immobilizes_then_grants_protection(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "white"), ("d8", "R", "black")], white=[card("stake")])
        s = use(s, "stake", target="d4")
        self.assertEqual(_piece_moves(s, sq_to_i("d4")), [])
        s.turns_taken["white"] = 4
        self.assertFalse(piece_can_capture_square(s, sq_to_i("d8"), sq_to_i("d4")))  # protected once released

    def test_taunt_removes_backward_moves_for_opponents_next_action(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "black"), ("b1", "R", "white")], white=[card("taunt")])
        s = use(s, "taunt")
        s = move(s, "b1", "b2")
        self.assertNotIn({"type": "move", "from": "d4", "to": "d5"}, _piece_moves(s, sq_to_i("d4")))
        self.assertIn({"type": "move", "from": "d4", "to": "d3"}, _piece_moves(s, sq_to_i("d4")))

    def test_ultimatum_removes_unmoved_non_kings_at_deadline(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "R", "white"), ("g8", "N", "black")], white=[card("ultimatum")])
        s = use(s, "ultimatum")
        from augment_chess.engine import _expire_timed_effects
        s.ply_count += 4
        _expire_timed_effects(s)
        self.assertIsNone(s.piece_at("b1")); self.assertIsNone(s.piece_at("g8"))
        self.assertIsNotNone(s.piece_at("a1")); self.assertIsNotNone(s.piece_at("h8"))

    def test_queen_afterimage_leaves_a_queen_on_origin_after_queen_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white"), ("d7", "Q", "black")],
                  white=[card("queen-afterimage")])
        child = move(s, "d1", "d7")
        self.assertEqual(child.piece_at("d1").kind, "Q")
        self.assertEqual(child.piece_at("d7").kind, "Q")

    def test_assembly_upgrades_rook_capturing_bishop_to_queen(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "R", "white"), ("d7", "B", "black")],
                  white=[card("assembly")])
        child = move(s, "d1", "d7")
        self.assertEqual(child.piece_at("d7").kind, "Q")

    def test_vigilance_protects_king_when_an_allied_piece_is_captured(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "white"), ("d8", "R", "black")],
                  turn="black", white=[card("vigilance")])
        child = move(s, "d8", "d4")
        self.assertFalse(piece_can_capture_square(child, sq_to_i("d8"), sq_to_i("a1")))

    def test_loyalist_teleports_piece_to_empty_king_neighbor(self):
        s = state([("c3", "K", "white"), ("h8", "K", "black"), ("a1", "R", "white")], white=[card("loyalist")])
        self.assertIn({"type": "move", "from": "a1", "to": "c4", "special": "loyalist"}, generate_actions(s))
        child = move(s, "a1", "c4", special="loyalist")
        self.assertTrue(child.card_instances("white", "loyalist")[0]["used"])

    def test_traitor_converts_least_valuable_moved_enemy_piece(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("a7", "P", "black", {"has_moved": True}), ("b8", "R", "black", {"has_moved": True})],
                  white=[card("traitor")])
        child = use(s, "traitor")
        self.assertEqual(child.piece_at("a7").color, "white")
        self.assertEqual(child.piece_at("b8").color, "black")

    def test_vanguard_leading_pawn_can_advance_diagonally_quietly(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("a2", "P", "white")],
                  white=[card("vanguard")])
        self.assertIn({"type": "move", "from": "d4", "to": "c5"}, generate_actions(s))

    def test_proficiency_allows_forward_capture_on_penultimate_rank(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d7", "P", "white"), ("d8", "N", "black")],
                  white=[card("proficiency")])
        self.assertTrue(any(a.get("from") == "d7" and a.get("to") == "d8" for a in generate_actions(s)))

    def test_field_promotion_promotes_pawn_after_its_second_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("e4", "P", "white", {"statuses": {"capture_count": 1}}), ("f5", "N", "black")],
                  white=[card("field-promotion")])
        child = move(s, "e4", "f5")
        self.assertEqual(child.piece_at("f5").kind, "Q")

    def test_black_hole_removes_piece_that_enters_center_2x2(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "R", "white")], white=[card("black-hole")])
        s = use(s, "black-hole")
        child = move(s, "d1", "d4")
        self.assertIsNone(child.piece_at("d4"))

    def test_overtake_rook_can_pass_over_friendly_blocker(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "R", "white"), ("d3", "N", "white")],
                  white=[card("overtake")])
        s = use(s, "overtake")
        self.assertIn({"type": "move", "from": "d1", "to": "d4", "special": "overtake"}, generate_actions(s))
        child = move(s, "d1", "d4", special="overtake")
        self.assertEqual(child.piece_at("d4").kind, "R")
        self.assertEqual(child.piece_at("d3").kind, "N")

    def test_saturation_stops_piece_after_three_captures(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white", {"statuses": {"capture_count": 3}}), ("d8", "P", "black")],
                  white=[card("saturation")])
        self.assertNotIn({"type": "move", "from": "d4", "to": "d8"}, generate_actions(s))

    def test_outpost_protects_piece_until_its_next_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "white"), ("d8", "R", "black")],
                  white=[card("outpost")])
        s = use(s, "outpost", target="d4")
        self.assertFalse(piece_can_capture_square(s, sq_to_i("d8"), sq_to_i("d4")))
        child = move(s, "d4", "e6")
        self.assertNotIn("protected_until_move", child.piece_at("e6").statuses)

    def test_pawn_storm_moves_selected_pawns_without_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d2", "P", "white"), ("e2", "P", "white")],
                  white=[card("pawn-storm")])
        child = use(s, "pawn-storm", targets=["d2", "e2"])
        self.assertEqual(child.piece_at("d3").kind, "P")
        self.assertEqual(child.piece_at("e3").kind, "P")
        self.assertEqual(child.turn, "white")

    def test_bishop_infiltration_can_jump_one_blocker_without_capturing_it(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b2", "B", "white"), ("c3", "N", "white")],
                  white=[card("bishop-infiltration")])
        s = use(s, "bishop-infiltration")
        self.assertIn({"type": "move", "from": "b2", "to": "d4", "special": "bishop_infiltration"}, generate_actions(s))
        child = move(s, "b2", "d4", special="bishop_infiltration")
        self.assertEqual(child.piece_at("c3").kind, "N")

    def test_empty_lunchbox_removes_target_if_not_adjacent_to_owner_king_by_deadline(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("e5", "N", "black")], white=[card("empty-lunchbox")])
        child = use(s, "empty-lunchbox", target="e5")
        from augment_chess.engine import _expire_timed_effects
        child.ply_count += 3
        _expire_timed_effects(child)
        self.assertIsNone(child.piece_at("e5"))

    def test_ice_sheet_restricts_enemy_slider_to_farthest_square_on_ray(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d8", "R", "black")], white=[card("ice-sheet")])
        s = use(s, "ice-sheet")
        s = move(s, "a1", "a2")
        black_moves = _piece_moves(s, sq_to_i("d8"))
        self.assertNotIn({"type": "move", "from": "d8", "to": "d7"}, black_moves)
        self.assertIn({"type": "move", "from": "d8", "to": "d1"}, black_moves)

    def test_disassembly_splits_queen_move_into_rook_at_origin_and_bishop_at_destination(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white")], white=[card("disassembly")])
        s = use(s, "disassembly")
        child = move(s, "d1", "d4")
        self.assertEqual(child.piece_at("d1").kind, "R")
        self.assertEqual(child.piece_at("d4").kind, "B")


if __name__ == "__main__":
    unittest.main()
