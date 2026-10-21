"""Behavior-focused regression tests for the fourth Python card-port batch.

These tests establish the independent Python port's local contract; they are not
claims of official-browser differential equivalence.
"""
from __future__ import annotations
import unittest

from augment_chess.engine import (
    apply_action, generate_actions, process_turn_start, state_from_dict,
    _piece_moves, _can_be_captured, sq_to_i, i_to_sq,
)
from augment_chess.card_ports_batch4 import FOURTH_BATCH_IDS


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
        raise AssertionError(f"No generated action for {cid} with {params}; candidates={actions[:8]}")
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


class FourthBatchCardTests(unittest.TestCase):
    def test_registry_contains_40_batch_four_ids(self):
        self.assertEqual(len(FOURTH_BATCH_IDS), 40)
        self.assertEqual(len(set(FOURTH_BATCH_IDS)), 40)

    def test_apprentice_knights_converts_home_b_and_g_pawns_to_seed(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("b2", "P", "white"), ("g2", "P", "white")],
                  white=[card("apprentice-knights")])
        self.assertEqual(s.piece_at("b2").kind, "S")
        self.assertEqual(s.piece_at("g2").kind, "S")
        self.assertTrue(any(m.get("from") == "b2" and m.get("to") == "b3" for m in generate_actions(s)))
        self.assertFalse(any(m.get("from") == "b2" and m.get("to") == "b4" for m in generate_actions(s)))

    def test_assassin_converts_selected_knight_to_assassin_piece(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")],
                  white=[card("assassin")])
        c = use(s, "assassin", target="b1")
        self.assertEqual(c.piece_at("b1").kind, "AS")
        self.assertTrue(any(m.get("from") == "b1" and m.get("to") == "d2" for m in generate_actions(c) if c.turn == "white") or
                        any(m.get("from") == "b1" and m.get("to") == "d2" for m in _piece_moves(c, sq_to_i("b1"))))

    def test_backward_knight_capture_keeps_white_turn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "N", "white"), ("e2", "P", "black")],
                  white=[card("backward-knight")])
        c = move(s, "d4", "e2")
        self.assertEqual(c.turn, "white")
        self.assertIsNone(c.piece_at("e2").statuses.get("retain_turn_after_move"))

    def test_camouflage_color_protects_piece_on_its_color_class(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("b2", "R", "white")],
                  white=[card("camouflage-color")])
        c = use(s, "camouflage-color")
        self.assertTrue(any(e.get("kind") == "camouflage-color" for e in c.pending))
        self.assertFalse(_can_be_captured(c, c.piece_at("b2")))

    def test_checker_deploys_four_checkers_and_checker_can_jump_capture(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("b4", "P", "black")], white=[card("checker")])
        checkers = [(i, p) for i, p in s.all_pieces("white") if p.kind == "D"]
        self.assertEqual(len(checkers), 4)
        jump = next((m for i, p in checkers for m in _piece_moves(s, i)
                     if m.get("special") == "checker_jump"), None)
        self.assertIsNotNone(jump)
        c = apply_action(s, jump)
        self.assertIsNone(c.piece_at("b4"))
        self.assertEqual(c.piece_at(jump["to"]).kind, "D")

    def test_eastern_policy_converts_selected_minor_to_prisoner(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")],
                  white=[card("eastern-policy")])
        c = use(s, "eastern-policy", target="b1")
        self.assertEqual(c.piece_at("b1").kind, "PR")
        moves = _piece_moves(c, sq_to_i("b1"))
        self.assertTrue(any(m.get("to") == "b2" for m in moves))
        self.assertFalse(any(m.get("to") == "c3" for m in moves))

    def test_evasion_arms_exactly_one_allied_piece(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "R", "white"), ("b2", "N", "white")], white=[card("evasion")])
        c = use(s, "evasion")
        armed = [p for _, p in c.all_pieces("white") if p.statuses.get("evasion_charges", 0) > 0]
        self.assertEqual(len(armed), 1)
        self.assertTrue(any(p.statuses.get("evasion_charges") for p in armed))

    def test_fanatical_ritual_converts_an_enemy_non_king_to_killer(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a7", "R", "black")],
                  white=[card("fanatical-ritual")])
        c = use(s, "fanatical-ritual")
        self.assertTrue(any(p.kind == "G" and p.color == "black" and p.statuses.get("fanatic")
                            for _, p in c.all_pieces("black")))

    def test_file_surge_knight_reaching_edge_file_retains_turn(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"), ("b4", "N", "white")],
                  white=[card("file-surge")])
        c = move(s, "b4", "a6")
        self.assertEqual(c.turn, "white")

    def test_freeze_marks_up_to_three_enemy_pieces_for_six_plies(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a7", "R", "black"), ("b7", "N", "black"), ("c7", "P", "black"),
                   ("a2", "R", "white")], white=[card("freeze")])
        c = use(s, "freeze")
        frozen = [p for _, p in c.all_pieces("black") if p.statuses.get("frozen_until_ply", -1) > c.ply_count]
        self.assertEqual(len(frozen), 3)

    def test_frenzy_marks_selected_pawn_until_next_owner_turn(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "P", "white")],
                  white=[card("frenzy")])
        c = use(s, "frenzy", target="a2")
        self.assertEqual(c.piece_at("a2").statuses.get("frenzy_until_turn_count"), 1)

    def test_ghost_pawn_can_move_forward_over_an_occupied_intermediate_square(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "P", "white"), ("a3", "R", "white")], white=[card("ghost")])
        self.assertTrue(s.piece_at("a2").statuses.get("ghost_pawn"))
        self.assertTrue(any(m.get("to") == "a4" and m.get("special") == "ghost_pawn"
                            for m in _piece_moves(s, sq_to_i("a2"))))

    def test_guard_converts_pawns_on_king_file_to_killers(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("e2", "P", "white"), ("e3", "P", "white"), ("d2", "P", "white")],
                  white=[card("guard")])
        self.assertEqual(s.piece_at("e2").kind, "G")
        self.assertEqual(s.piece_at("e3").kind, "G")
        self.assertEqual(s.piece_at("d2").kind, "P")

    def test_herald_converts_one_allied_rook_to_reaper(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a1", "R", "white"), ("h1", "R", "white")],
                  white=[card("herald")])
        self.assertEqual(sum(1 for _, p in s.all_pieces("white") if p.kind == "W"), 1)

    def test_holdout_promotes_marked_pawn_to_queen_at_due_turn_count(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "P", "white")],
                  white=[card("holdout")])
        pawn = s.piece_at("a2")
        due = pawn.statuses["holdout_due_turn_count"]
        s.turns_taken["white"] = due
        process_turn_start(s, "white")
        self.assertEqual(s.piece_at("a2").kind, "Q")
        self.assertNotIn("holdout_due_turn_count", s.piece_at("a2").statuses)

    def test_hook_sacrifices_rook_to_transform_queen_into_grasshopper(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("a4", "R", "white")], white=[card("hook")])
        c = use(s, "hook", queen="d4", rook="a4")
        self.assertEqual(c.piece_at("d4").kind, "H")
        self.assertIsNone(c.piece_at("a4"))

    def test_horde_changes_allied_non_king_non_pawn_pieces_to_pawns(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a1", "R", "white"), ("b1", "N", "white"), ("c1", "P", "white")],
                  white=[card("horde")])
        self.assertEqual(s.piece_at("a1").kind, "P")
        self.assertEqual(s.piece_at("b1").kind, "P")
        self.assertEqual(s.piece_at("c1").kind, "P")
        self.assertEqual(s.piece_at("e1").kind, "K")

    def test_imperial_studies_king_learns_captured_rook_movement(self):
        s = state([("e7", "K", "white"), ("h8", "K", "black"), ("e8", "R", "black")],
                  white=[card("imperial-studies")])
        c = move(s, "e7", "e8")
        self.assertIn("R", c.piece_at("e8").extra.get("imperial_studies_kinds", []))
        self.assertTrue(any(m.get("to") == "e6" for m in _piece_moves(c, sq_to_i("e8"))))

    def test_iron_monarch_king_capture_keeps_same_turn(self):
        s = state([("e7", "K", "white"), ("h8", "K", "black"), ("e8", "R", "black")],
                  white=[card("iron-monarch")])
        c = move(s, "e7", "e8")
        self.assertEqual(c.turn, "white")

    def test_capture_the_flag_places_one_flag_on_each_home_rank(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black")],
                  white=[card("capture-the-flag")])
        c = use(s, "capture-the-flag")
        event = next(e for e in c.pending if e.get("kind") == "capture-the-flag")
        self.assertEqual(event["white_flag"][1], "1")
        self.assertEqual(event["black_flag"][1], "8")
        self.assertIsNone(c.piece_at(event["white_flag"]))
        self.assertIsNone(c.piece_at(event["black_flag"]))

    def test_infiltration_grants_temporary_stealth_on_isolated_back_rank_entry(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a7", "R", "white")],
                  white=[card("infiltration")])
        c = move(s, "a7", "a8")
        self.assertGreater(c.piece_at("a8").statuses.get("stealth_until_ply", -1), c.ply_count)
        self.assertFalse(_can_be_captured(c, c.piece_at("a8")))

    def test_hypocrisy_spawns_four_enemy_pawns_on_selected_empty_squares(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("hypocrisy")])
        c = use(s, "hypocrisy")
        spawned = [(i, p) for i, p in c.all_pieces("black") if p.statuses.get("hypocrisy_spawn") == "white"]
        self.assertEqual(len(spawned), 4)

    def test_parry_arms_selected_allied_piece_against_one_capture(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("parry")])
        c = use(s, "parry", target="a2")
        self.assertEqual(c.piece_at("a2").statuses.get("evasion_charges"), 1)
        self.assertFalse(_can_be_captured(c, c.piece_at("a2")))

    def test_platform_sets_a_persistent_destination_event(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("platform")])
        c = use(s, "platform")
        event = next(e for e in c.pending if e.get("kind") == "platform")
        self.assertIsNone(c.piece_at(event["square"]))
        self.assertTrue(event.get("persistent"))

    def test_siege_ram_converts_rook_to_grasshopper(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("siege-ram")])
        c = use(s, "siege-ram", target="a2")
        self.assertEqual(c.piece_at("a2").kind, "H")
        self.assertTrue(c.piece_at("a2").statuses.get("siege_ram"))

    def test_berserker_marks_rook_for_extra_turn_after_capture(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("berserker")])
        c = use(s, "berserker", target="a2")
        self.assertTrue(c.piece_at("a2").statuses.get("berserker"))

    def test_mutation_adds_killer_promotion_choice(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a7", "P", "white")],
                  white=[card("mutation")])
        choices = [m.get("promotion") for m in _piece_moves(s, sq_to_i("a7")) if m.get("to") == "a8"]
        self.assertIn("G", choices)

    def test_counterattack_pawn_takes_attacker_with_it(self):
        s = state([("h1", "K", "white"), ("h8", "K", "black"),
                   ("a2", "P", "white"), ("a8", "R", "black")], white=[card("counterattack")])
        c = use(s, "counterattack", target="a2")
        c.turn = "black"
        c = move(c, "a8", "a2")
        self.assertIsNone(c.piece_at("a2"))
        self.assertEqual(c.turn, "white")

    def test_metal_limits_selected_slider_to_adjacent_moves_until_expiry(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("metal")])
        c = use(s, "metal", target="a2")
        moves = _piece_moves(c, sq_to_i("a2"))
        self.assertTrue(any(m.get("to") == "a3" for m in moves))
        self.assertFalse(any(m.get("to") == "a4" for m in moves))

    def test_grappler_sacrifices_minor_and_queen_becomes_grasshopper(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("b1", "N", "white")], white=[card("grappler")])
        c = use(s, "grappler", queen="d4", sacrifice="b1")
        self.assertEqual(c.piece_at("d4").kind, "H")
        self.assertIsNone(c.piece_at("b1"))

    def test_don_quixote_converts_rook_to_knight(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "R", "white")],
                  white=[card("don-quixote")])
        c = use(s, "don-quixote", target="a2")
        self.assertEqual(c.piece_at("a2").kind, "N")

    def test_wanted_marks_an_enemy_slider_and_initially_protects_it(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("a8", "R", "black"), ("b8", "Q", "black")], white=[card("wanted")])
        marked = [(i, p) for i, p in s.all_pieces("black") if p.statuses.get("wanted_by") == "white"]
        self.assertEqual(len(marked), 1)
        self.assertFalse(_can_be_captured(s, marked[0][1]))

    def test_grudge_marks_one_eligible_allied_piece(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "Q", "white"), ("a2", "P", "white")], white=[card("grudge")])
        self.assertEqual(sum(1 for _, p in s.all_pieces("white") if p.statuses.get("grudge")), 1)

    def test_standard_bearer_converts_pawn_to_alfil(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a2", "P", "white")],
                  white=[card("standard-bearer")])
        c = use(s, "standard-bearer", target="a2")
        self.assertEqual(c.piece_at("a2").kind, "F")

    def test_siren_converts_queen_to_amazon(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("d4", "Q", "white")],
                  white=[card("siren")])
        c = use(s, "siren", target="d4")
        self.assertEqual(c.piece_at("d4").kind, "A")

    def test_thief_passive_converts_one_allied_queen_to_grasshopper(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("d4", "Q", "white"), ("a1", "R", "white")],
                  white=[card("thief")])
        self.assertEqual(sum(1 for _, p in s.all_pieces("white") if p.kind == "H" and p.statuses.get("thief")), 1)

    def test_black_magic_spawns_one_killer_next_to_allied_king(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black")], white=[card("black-magic")])
        c = use(s, "black-magic")
        self.assertEqual(sum(1 for _, p in c.all_pieces("white") if p.kind == "G" and p.statuses.get("black_magic_monster")), 1)
        king_i = c.locate_kings()["white"]
        spawned_i = next(i for i, p in c.all_pieces("white") if p.statuses.get("black_magic_monster"))
        self.assertLessEqual(max(abs(king_i//8-spawned_i//8), abs(king_i%8-spawned_i%8)), 1)

    def test_witch_trial_marks_selected_enemy_non_king(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a7", "R", "black")],
                  white=[card("witch-trial")])
        c = use(s, "witch-trial", target="a7")
        self.assertEqual(c.piece_at("a7").statuses.get("witch_trial_owner"), "white")
        self.assertGreater(c.piece_at("a7").statuses.get("witch_trial_until_ply", -1), c.ply_count)

    def test_paladin_converts_knight_to_archbishop(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")],
                  white=[card("paladin")])
        c = use(s, "paladin", target="b1")
        self.assertEqual(c.piece_at("b1").kind, "L")

    def test_lobster_spawns_killer_on_generated_empty_square(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black")], white=[card("lobster")])
        c = use(s, "lobster")
        self.assertEqual(sum(1 for _, p in c.all_pieces("white") if p.kind == "G" and p.statuses.get("lobster")), 1)


if __name__ == "__main__":
    unittest.main()
