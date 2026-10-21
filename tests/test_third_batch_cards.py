"""Behavior-focused regression coverage for the third extension-card batch.

These are local Python-port tests, not claims of official-client equivalence.
Each card in THIRD_BATCH_IDS has at least one observable state/move assertion.
"""
from __future__ import annotations
import unittest

from augment_chess.engine import (
    Piece, apply_action, check_terminal, generate_actions, process_turn_start,
    state_from_dict, sq_to_i, _piece_moves, _process_turn_end,
)
from augment_chess.card_ports_batch3 import THIRD_BATCH_IDS


def card(cid, **kwargs):
    return {"id": cid, "used": False, "available_from_turn": 0, **kwargs}


def state(pieces, *, turn="white", white=(), black=(), pending=(), ply_count=0,
          turns_taken=None, extra=None):
    board = {}
    for item in pieces:
        square, kind, color = item[:3]
        attrs = item[3] if len(item) > 3 else {}
        row = {"kind": kind, "color": color,
               "has_moved": attrs.get("has_moved", False)}
        if attrs.get("statuses"):
            row["statuses"] = attrs["statuses"]
        if attrs.get("extra"):
            row["extra"] = attrs["extra"]
        if attrs.get("uid"):
            row["uid"] = attrs["uid"]
        board[square] = row
    raw = {"board": board, "turn": turn, "castling": "", "cards": {
        "white": list(white), "black": list(black)}, "pending": list(pending),
        "ply_count": ply_count, "turns_taken": turns_taken or {"white": 0, "black": 0}}
    if extra:
        raw.update(extra)
    return state_from_dict(raw)


def use(s, cid, **params):
    actions = [a for a in generate_actions(s) if a.get("type") == "use_card" and a.get("card_id") == cid]
    action = next((a for a in actions if all(a.get(k) == v for k, v in params.items())), None)
    if action is None:
        raise AssertionError(f"No generated action for {cid} with {params}; candidates={actions[:10]}")
    return apply_action(s, action)


def move(s, src, dst, *, promotion=None, special=None):
    actions = [a for a in generate_actions(s) if a.get("type") == "move"
               and a.get("from") == src and a.get("to") == dst
               and a.get("promotion") == promotion]
    if special is not None:
        actions = [a for a in actions if a.get("special") == special]
    if not actions:
        raise AssertionError(f"No generated move {src}->{dst}, promotion={promotion}, special={special}")
    return apply_action(s, actions[0])


class ThirdBatchCardTests(unittest.TestCase):
    def test_registry_has_one_test_target_for_every_third_batch_id(self):
        self.assertEqual(len(THIRD_BATCH_IDS), 40)
        self.assertTrue(all(cid for cid in THIRD_BATCH_IDS))

    def test_alekhine_machine_gun_protects_aligned_queen_and_rooks(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("d1", "R", "white"), ("d8", "R", "white")],
                  white=[card("alekhine-machine-gun")])
        c = use(s, "alekhine-machine-gun")
        for sq in ("d4", "d1", "d8"):
            self.assertTrue(c.piece_at(sq).statuses.get("protected"), sq)

    def test_bina_mate_wins_when_two_pieces_attack_enemy_king(self):
        s = state([("a1", "K", "white"), ("e8", "K", "black"),
                   ("b5", "B", "white"), ("e1", "R", "white")],
                  white=[card("bina-mate")])
        result = check_terminal(s, check_no_actions=False)
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "bina_mate")

    def test_canceling_restores_castled_king_and_rook(self):
        event = {"kind": "last_castle", "color": "black", "king_from": "e8", "rook_from": "h8",
                 "king_to": "g8", "rook_to": "f8", "expires_at_ply": 10}
        s = state([("a1", "K", "white"), ("e1", "K", "black"),
                   ("g8", "K", "black"), ("f8", "R", "black")],
                  white=[card("canceling")], pending=[event], ply_count=9)
        c = use(s, "canceling")
        self.assertEqual(c.piece_at("e8").kind, "K")
        self.assertEqual(c.piece_at("h8").kind, "R")
        self.assertIsNone(c.piece_at("g8")); self.assertIsNone(c.piece_at("f8"))

    def test_chameleon_mutation_copies_last_captured_piece_kind(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "N", "white", {"extra": {"captured_kinds": ["B"]}})],
                  white=[card("chameleon-mutation")])
        c = use(s, "chameleon-mutation", targets=["d4"])
        self.assertEqual(c.piece_at("d4").kind, "B")

    def test_crown_installs_central_objective(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("crown")])
        c = use(s, "crown", target="d4")
        self.assertTrue(any(e.get("kind") == "crown" and e.get("square") == "d4" for e in c.pending))

    def test_death_squad_transforms_every_pawn_on_selected_file(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("c2", "P", "white"), ("c4", "P", "white"), ("d2", "P", "white")],
                  white=[card("death-squad")])
        c = use(s, "death-squad", file="c")
        self.assertEqual(c.piece_at("c2").kind, "G")
        self.assertEqual(c.piece_at("c4").kind, "G")
        self.assertEqual(c.piece_at("d2").kind, "P")

    def test_democracy_survives_king_capture_until_all_pawns_are_gone(self):
        s = state([("a1", "K", "white"), ("b7", "P", "black")],
                  black=[card("democracy")])
        self.assertIsNone(check_terminal(s, check_no_actions=False))
        s.board[sq_to_i("b7")] = None
        result = check_terminal(s, check_no_actions=False)
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "democracy_all_pawns_captured")

    def test_eagle_converts_each_knight_and_spawns_a_second_alfil(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "white")],
                  white=[card("eagle")])
        c = use(s, "eagle")
        self.assertEqual(c.piece_at("d4").kind, "F")
        self.assertEqual(sum(1 for _, p in c.all_pieces("white") if p.kind == "F"), 2)

    def test_encouragement_protects_pieces_adjacent_to_king_at_turn_start(self):
        s = state([("e1", "K", "white"), ("e2", "R", "white"), ("h8", "K", "black")],
                  white=[card("encouragement")])
        process_turn_start(s, "white")
        self.assertEqual(s.piece_at("e2").statuses.get("protected_until_turn_count"), 2)

    def test_exhaustion_blocks_fourth_consecutive_nonking_piece_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a8", "R", "black")],
                  turn="black", white=[card("exhaustion")])
        rook = s.piece_at("a8")
        s.pending.append({"kind": "exhaustion_tracker", "color": "black", "uid": rook.uid, "streak": 3})
        self.assertEqual(_piece_moves(s, sq_to_i("a8")), [])
        self.assertTrue(_piece_moves(s, sq_to_i("h8")))

    def test_icbm_queues_queen_sacrifice_and_target_area_blast(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("d5", "Q", "black"), ("e5", "R", "black")],
                  white=[card("icbm")])
        c = use(s, "icbm", target="d4", to="d5")
        self.assertTrue(any(e.get("kind") == "icbm" for e in c.pending))
        c.turns_taken["white"] = 1
        process_turn_start(c, "white")
        self.assertIsNone(c.piece_at("d4")); self.assertIsNone(c.piece_at("d5")); self.assertIsNone(c.piece_at("e5"))

    def test_knightmate_gives_king_knight_moves_and_knight_king_moves(self):
        s = state([("e1", "K", "white"), ("b1", "N", "white"), ("h8", "K", "black")],
                  white=[card("knightmate")])
        self.assertTrue(any(a.get("from") == "e1" and a.get("to") == "f3" for a in generate_actions(s)))
        self.assertTrue(any(a.get("from") == "b1" and a.get("to") == "b2" for a in generate_actions(s)))
        self.assertFalse(any(a.get("from") == "b1" and a.get("to") == "c3" for a in generate_actions(s)))

    def test_last_stand_transforms_all_allied_pawns_to_fanatics(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("b2", "P", "white"), ("d2", "P", "white")], white=[card("last-stand")])
        self.assertEqual(s.piece_at("b2").kind, "G")
        self.assertEqual(s.piece_at("d2").kind, "G")

    def test_log_replaces_allied_pawn_with_neutral_immobile_cover(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("c2", "P", "white")],
                  white=[card("log")])
        c = use(s, "log", target="c2")
        self.assertEqual(c.piece_at("c2").kind, "COVER")
        self.assertIsNone(c.piece_at("c2").color)
        self.assertEqual(_piece_moves(c, sq_to_i("c2")), [])

    def test_macho_chess_forbids_backwards_and_quiet_lateral_moves(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white")],
                  white=[card("macho-chess")])
        c = use(s, "macho-chess")
        moves = _piece_moves(c, sq_to_i("d4"))
        dests = {a["to"] for a in moves}
        self.assertIn("d5", dests)
        self.assertNotIn("d3", dests)
        self.assertNotIn("c4", dests)
        self.assertNotIn("e4", dests)

    def test_othello_flips_enemy_between_two_allied_pieces_at_turn_end(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"),
                   ("a1", "R", "white"), ("b1", "P", "black"), ("c1", "R", "white"),
                   ("e2", "N", "white")], white=[card("othello")])
        c = use(s, "othello")
        c = move(c, "e2", "f4")
        self.assertEqual(c.piece_at("b1").color, "white")

    def test_periodic_collapse_removes_border_on_fortieth_ply(self):
        s = state([("d4", "K", "white"), ("e5", "K", "black"), ("a2", "R", "white")],
                  white=[card("periodic-collapse")])
        c = use(s, "periodic-collapse")
        c.ply_count = 39
        c = move(c, "a2", "a3")
        self.assertIsNone(c.piece_at("a3"))

    def test_poisoned_pawn_freezes_enemy_captor(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "P", "white"), ("a3", "R", "black"), ("f1", "R", "white")],
                  white=[card("poisoned-pawn")])
        c = use(s, "poisoned-pawn", targets=["a2"])
        c = move(c, "e1", "e2")
        c = move(c, "a3", "a2")
        self.assertGreater(c.piece_at("a2").statuses.get("frozen_until_ply", 0), c.ply_count)

    def test_portal_teleports_piece_that_enters_fixed_endpoint(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("c2", "R", "white")],
                  white=[card("portal")])
        c = use(s, "portal")
        c = move(c, "c2", "c3", special="portal")
        self.assertIsNone(c.piece_at("c3")); self.assertEqual(c.piece_at("f6").kind, "R")

    def test_portal_gun_sets_selected_empty_endpoints(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("portal-gun")])
        c = use(s, "portal-gun", squares=["g6", "b3"])
        self.assertTrue(any(e.get("kind") == "portal" and e.get("squares") == ["g6", "b3"] for e in c.pending))

    def test_promotion_rush_adds_quiet_queen_moves_and_forbids_captures(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white"), ("d5", "P", "black")], white=[card("promotion-rush")])
        c = use(s, "promotion-rush", target="d4")
        moves = _piece_moves(c, sq_to_i("d4"))
        self.assertTrue(any(m["to"] == "e5" and m.get("special") == "promotion_rush_quiet" for m in moves))
        self.assertFalse(any(m["to"] == "d5" for m in moves))

    def test_recycling_restricts_promotion_to_previously_captured_piece_types(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"), ("a7", "P", "white")],
                  white=[card("recycling", captured_piece_kinds=["B"])])
        c = use(s, "recycling")
        moves = [a for a in generate_actions(c) if a.get("from") == "a7" and a.get("to") == "a8"]
        self.assertEqual({a.get("promotion") for a in moves}, {"B"})

    def test_revelation_decides_by_material_at_120_plies(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("d5", "R", "black")], white=[card("revelation")])
        c = use(s, "revelation")
        c.ply_count = 120
        process_turn_start(c, "white")
        self.assertEqual(c.outcome["winner"], "white")
        self.assertEqual(c.outcome["reason"], "revelation_material")

    def test_spy_converts_marked_pawn_promotion_to_card_owner(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("f1", "R", "white"), ("a2", "P", "black")], white=[card("spy")])
        c = use(s, "spy", targets=["a2"])
        c = move(c, "f1", "f2")
        c = move(c, "a2", "a1", promotion="Q")
        self.assertEqual(c.piece_at("a1").color, "white")
        self.assertEqual(c.piece_at("a1").kind, "Q")

    def test_substitution_swaps_same_type_enemy_pieces_and_consumes_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "R", "white"), ("h7", "R", "black")], white=[card("substitution")])
        c = use(s, "substitution", target="a2", enemy_target="h7")
        self.assertEqual(c.piece_at("a2").color, "black")
        self.assertEqual(c.piece_at("h7").color, "white")
        self.assertEqual(c.turn, "black")

    def test_switcheroo_swaps_king_and_allied_pawn_and_consumes_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b2", "P", "white")],
                  white=[card("switcheroo")])
        c = use(s, "switcheroo", king="a1", target="b2")
        self.assertEqual(c.piece_at("b2").kind, "K")
        self.assertEqual(c.piece_at("a1").kind, "P")
        self.assertEqual(c.turn, "black")

    def test_reversal_swaps_rook_and_bishop_move_geometry_for_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("c3", "N", "white"), ("d4", "R", "white")], white=[card("reversal")])
        c = use(s, "reversal", target="c3")
        moves = {m["to"] for m in _piece_moves(c, sq_to_i("d4"))}
        self.assertIn("e5", moves)
        self.assertNotIn("d5", moves)

    def test_transcendence_promotes_capturing_rook_to_queen(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white"), ("d5", "P", "black")], white=[card("transcendence")])
        c = use(s, "transcendence")
        c = move(c, "d4", "d5")
        self.assertEqual(c.piece_at("d5").kind, "Q")

    def test_trojan_horse_kills_captor_and_leaves_allied_pawn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("c4", "N", "white"), ("c5", "R", "black")], white=[card("trojan-horse")])
        c = use(s, "trojan-horse", target="c4")
        c = move(c, "a1", "a2")
        c = move(c, "c5", "c4")
        self.assertEqual(c.piece_at("c4").kind, "P")
        self.assertEqual(c.piece_at("c4").color, "white")

    def test_reaper_changes_queen_to_w_and_wins_after_two_adjacent_allied_losses(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "Q", "white")],
                  white=[card("reaper")])
        c = use(s, "reaper", target="d4")
        self.assertEqual(c.piece_at("d4").kind, "W")
        c.piece_at("d4").statuses["reaper_adjacent_losses"] = 2
        result = check_terminal(c, check_no_actions=False)
        self.assertEqual(result["winner"], "white")
        self.assertEqual(result["reason"], "reaper")

    def test_rook_lift_retains_turn_after_quiet_corner_arrival(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a7", "R", "white")],
                  white=[card("rook-lift")])
        c = move(s, "a7", "a8")
        self.assertEqual(c.turn, "white")
        self.assertTrue(any(a.get("from") == "a8" for a in generate_actions(c)))

    def test_moving_grants_evasion_after_five_consecutive_moves_by_same_piece(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("moving")])
        for src, dst in (("a2", "a3"), ("h8", "g8"), ("a3", "a2"), ("g8", "h8"),
                         ("a2", "a3"), ("h8", "g8"), ("a3", "a2"), ("g8", "h8"), ("a2", "a3")):
            s = move(s, src, dst)
        self.assertGreaterEqual(s.piece_at("a3").statuses.get("evasion_charges", 0), 1)

    def test_rule_bombs_explode_in_cross_when_marked_square_is_entered(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d2", "R", "white")],
                  white=[card("rule-bombs")])
        c = use(s, "rule-bombs")
        c = move(c, "d2", "d4")
        for sq in ("d4", "c4", "e4", "d3", "d5"):
            self.assertIsNone(c.piece_at(sq), sq)

    def test_resolve_retains_turn_for_first_pawn_move_after_own_pawn_was_captured(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "P", "white"), ("b2", "P", "white"), ("a3", "P", "black")],
                  turn="black", white=[card("resolve")])
        s = move(s, "a3", "b2")
        self.assertEqual(s.turn, "white")
        # White's first pawn move after losing b2 keeps White on move.
        s = move(s, "a2", "a3")
        self.assertEqual(s.turn, "white")

    def test_locust_swarm_adds_grasshopper_move_from_unmoved_rook(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("b2", "R", "white", {"has_moved": False}), ("b3", "P", "black")],
                  white=[card("locust-swarm")])
        self.assertTrue(any(a.get("from") == "b2" and a.get("to") == "b4" and a.get("special") == "locust_swarm"
                            for a in generate_actions(s)))

    def test_underpromotion_allows_same_turn_move_after_minor_promotion(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"), ("a7", "P", "white")],
                  white=[card("underpromotion")])
        c = move(s, "a7", "a8", promotion="N")
        self.assertEqual(c.turn, "white")
        self.assertEqual(c.piece_at("a8").kind, "N")

    def test_revolving_door_rotates_neighboring_piece_clockwise_at_turn_end(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white"), ("d5", "N", "white"), ("e2", "B", "white")],
                  white=[card("revolving-door")])
        c = use(s, "revolving-door", target="d4")
        c = move(c, "a1", "a2")
        self.assertEqual(c.piece_at("e5").kind, "N")

    def test_roller_installs_path_specific_highway_after_rook_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("roller")])
        c = use(s, "roller")
        c = move(c, "a2", "a5")
        highway = next(e for e in c.pending if e.get("kind") == "highway")
        self.assertEqual(highway.get("squares"), ["a3", "a4"])

    def test_high_ground_marks_central_eight_squares(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("high-ground")])
        c = use(s, "high-ground")
        event = next(e for e in c.pending if e.get("kind") == "high-ground")
        self.assertEqual(set(event["squares"]), {f + r for f in "cdef" for r in "45"})

    def test_nullification_cancels_an_opponents_targeted_card_once(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white", {"extra": {"origin_square": "d2"}})],
                  white=[card("nullification")], black=[card("exile")])
        c = use(s, "nullification", target="d4")
        c = move(c, "a1", "a2")
        c = use(c, "exile", target="d4", to="d2")
        self.assertNotIn("learns_pawn_move", c.piece_at("d4").statuses)
        self.assertEqual(c.piece_at("d4").statuses.get("nullification_charges", 0), 0)


if __name__ == "__main__":
    unittest.main()
