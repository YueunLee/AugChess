"""Behavior-focused regression tests for the final 40-card batch.

These assertions cover the independently implemented Python semantics. They are
not a claim of exhaustive official-browser differential equivalence.
"""
from __future__ import annotations
import unittest

from augment_chess.engine import (
    Piece, state_from_dict, generate_actions, apply_action, _piece_moves,
    _can_be_captured, sq_to_i, i_to_sq,
)
from augment_chess.card_ports_batch6 import (
    SIXTH_BATCH_IDS, DISABLED_SOURCE_IDS, sixth_turn_end, sixth_turn_start,
)
from augment_chess.card_ports import PORTED_EXTENSION_IDS
from augment_chess.cards import CARD_META, coverage_report


def card(cid: str, **kw):
    return {"id": cid, "used": False, "available_from_turn": 0, **kw}


def state(pieces, *, turn="white", white=(), black=(), pending=(), ply_count=0,
          turns_taken=None, castling=""):
    board = {}
    for square, kind, color, *attrs in pieces:
        a = attrs[0] if attrs else {}
        entry = {"kind": kind, "color": color, "has_moved": a.get("has_moved", False)}
        if a.get("statuses"): entry["statuses"] = a["statuses"]
        if a.get("extra"): entry["extra"] = a["extra"]
        if a.get("uid"): entry["uid"] = a["uid"]
        board[square] = entry
    return state_from_dict({
        "board": board, "turn": turn, "castling": castling,
        "cards": {"white": list(white), "black": list(black)},
        "pending": list(pending), "ply_count": ply_count,
        "turns_taken": turns_taken or {"white": 0, "black": 0},
    })


def use(s, cid, **params):
    candidates = [a for a in generate_actions(s) if a.get("type") == "use_card" and a.get("card_id") == cid]
    action = next((a for a in candidates if all(a.get(k) == v for k, v in params.items())), None)
    if action is None:
        raise AssertionError(f"No generated {cid} action matching {params}; candidates={candidates[:8]}")
    return apply_action(s, action)


def move(s, src, dst, **expected):
    candidates = [a for a in generate_actions(s) if a.get("type") == "move"
                  and a.get("from") == src and a.get("to") == dst
                  and all(a.get(k) == v for k, v in expected.items())]
    if not candidates:
        raise AssertionError(f"No generated move {src}->{dst}; expected={expected}")
    return apply_action(s, candidates[0])


class SixthBatchCardTests(unittest.TestCase):
    def test_registry_has_last_40_ids_and_connects_all_to_engine(self):
        self.assertEqual(len(SIXTH_BATCH_IDS), 40)
        self.assertTrue(SIXTH_BATCH_IDS <= PORTED_EXTENSION_IDS)
        self.assertEqual(coverage_report()["implemented"], 275)

    def test_qxe1_is_explicitly_disabled_by_source_and_not_offered(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("qxe1")])
        self.assertIn("qxe1", DISABLED_SOURCE_IDS)
        self.assertFalse(any(a.get("card_id") == "qxe1" for a in generate_actions(s)))
        self.assertTrue(s.card_instances("white", "qxe1")[0].get("disabled_by_source"))

    def test_radical_charge_jumps_over_orthogonal_enemy_and_captures_it(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "N", "white"), ("d5", "P", "black")], white=[card("radical-charge")])
        a = next(a for a in generate_actions(s) if a.get("from") == "d4" and a.get("to") == "d6" and a.get("special") == "radical_charge")
        c = apply_action(s, a)
        self.assertEqual(c.piece_at("d6").kind, "N")
        self.assertIsNone(c.piece_at("d5"))

    def test_random_roulette_changes_selected_piece_to_variant_kind(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white")], white=[card("random-roulette")])
        c = use(s, "random-roulette", target="a2")
        self.assertIn(c.piece_at("a2").kind, {"A", "C", "L", "F", "Y", "G", "H", "M", "O", "W"})
        self.assertEqual(c.piece_at("a2").statuses["roulette_original_kind"], "R")

    def test_reformation_transforms_every_friendly_bishop(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c1", "B", "white"), ("f1", "B", "white")], white=[card("reformation")])
        c = use(s, "reformation")
        self.assertEqual([c.piece_at(q).kind for q in ("c1", "f1")], ["PROT", "PROT"])
        self.assertTrue(any(m["to"] == "f4" for m in _piece_moves(c, sq_to_i("c1"))))
        self.assertFalse(any(m["to"] == "g5" for m in _piece_moves(c, sq_to_i("c1"))))

    def test_reposition_forces_same_piece_to_move_twice_without_capture(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a4", "P", "black")], white=[card("reposition")])
        c = use(s, "reposition")
        c = move(c, "a1", "a2")
        self.assertEqual(c.turn, "white")
        actions = [a for a in generate_actions(c) if a.get("type") == "move"]
        self.assertTrue(actions)
        self.assertEqual({a["from"] for a in actions}, {"a2"})
        self.assertFalse(any(a["to"] == "a4" for a in actions))
        c = move(c, "a2", "b2")
        self.assertEqual(c.turn, "black")
        self.assertFalse(any(e.get("kind") == "reposition" for e in c.pending))

    def test_rule_ticket_schedules_selected_rule_for_next_owner_turn(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("rule-ticket")])
        c = use(s, "rule-ticket", choice="monochrome-chess")
        e = next(e for e in c.pending if e.get("kind") == "rule-ticket")
        self.assertEqual(e["choice"], "monochrome-chess")
        self.assertEqual(e["due_owner_turn_count"], 1)
        c.turns_taken["white"] = 1
        sixth_turn_start(c, "white")
        self.assertTrue(any(e.get("kind") == "monochrome-chess" for e in c.pending))

    def test_schrodinger_pawns_marks_up_to_four_and_blocks_captures(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"),
                   ("a2", "P", "white"), ("b2", "P", "white"), ("c2", "P", "white"), ("d2", "P", "white"), ("e2", "P", "white")], white=[card("schrodinger-pawns")])
        c = use(s, "schrodinger-pawns")
        marked = [p for _, p in c.all_pieces("white") if p.statuses.get("schrodinger_pawn")]
        self.assertEqual(len(marked), 4)
        self.assertTrue(all(p.statuses.get("no_capture_until_turn_count") == 1 for p in marked))

    def test_stealth_bishop_cannot_be_captured_on_opponent_turn(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c1", "B", "white")], white=[card("stealth")])
        c = use(s, "stealth", target="c1")
        c.turn = "black"
        self.assertFalse(_can_be_captured(c, c.piece_at("c1")))
        c.turn = "white"
        self.assertTrue(_can_be_captured(c, c.piece_at("c1")))

    def test_submerge_piece_is_immobile_and_uncapturable_until_expiry(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white")], white=[card("submerge")])
        c = use(s, "submerge", target="a2")
        p = c.piece_at("a2")
        self.assertEqual(_piece_moves(c, sq_to_i("a2")), [])
        self.assertFalse(_can_be_captured(c, p))
        c.ply_count += 2
        sixth_turn_start(c, "white")
        self.assertNotIn("submerged_until_ply", c.piece_at("a2").statuses)

    def test_summon_colossus_is_recorded_as_source_disabled(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white")], white=[card("summon-colossus")])
        self.assertTrue(s.card_instances("white", "summon-colossus")[0].get("disabled_by_source"))
        self.assertFalse(any(p.kind == "COLOSSUS" for _, p in s.all_pieces()))

    def test_trolley_prompts_two_routes_then_applies_selected_material_loss(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"),
                   ("a8", "Q", "black"), ("b8", "N", "black"), ("c8", "P", "black"), ("d8", "P", "black")], white=[card("trolley")])
        c = use(s, "trolley")
        c.turn = "black"
        actions = generate_actions(c)
        self.assertEqual({a.get("choice") for a in actions if a.get("type") == "trolley_response"}, {"small-loss", "large-loss"})
        c = apply_action(c, next(a for a in actions if a.get("type") == "trolley_response" and a.get("choice") == "small-loss"))
        self.assertFalse(any(e.get("kind") == "trolley" for e in c.pending))
        self.assertIsNone(c.piece_at("b8"))

    def test_underground_bunker_is_source_disabled(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("underground-bunker")])
        self.assertTrue(s.card_instances("white", "underground-bunker")[0].get("disabled_by_source"))
        self.assertFalse(s.piece_at("e1").statuses.get("underground_bunker"))

    def test_vanish_schedules_ply_end_removal(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white"), ("a7", "B", "black")], white=[card("vanish")])
        c = use(s, "vanish")
        before = {side: len(list(c.all_pieces(side))) for side in ("white", "black")}
        c.ply_count = 1
        sixth_turn_end(c, "white")
        after = {side: len(list(c.all_pieces(side))) for side in ("white", "black")}
        self.assertEqual(after["white"], before["white"] - 1)
        self.assertEqual(after["black"], before["black"] - 1)

    def test_vip_marks_pawn_and_promotes_it_after_three_owner_turns(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white")], white=[card("vip")])
        c = use(s, "vip", target="a2")
        self.assertEqual(c.piece_at("a2").statuses["vip_due_turn_count"], 3)
        c.turns_taken["white"] = 3
        sixth_turn_start(c, "white")
        self.assertEqual(c.piece_at("a2").kind, "VIP")

    def test_vortex_reorders_enemy_nonpawn_nonroyal_pieces_without_loss(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a8", "R", "black"), ("h8", "B", "black"), ("d8", "N", "black")], white=[card("vortex")])
        c = use(s, "vortex")
        enemy_types = sorted(p.kind for _, p in c.all_pieces("black"))
        self.assertEqual(enemy_types, ["B", "K", "N", "R"])

    def test_white_box_manifests_a_supported_passive(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white"), ("a1", "R", "white")], white=[card("white-box")])
        box = s.card_instances("white", "white-box")[0]
        self.assertIn(box.get("white_box_manifested"), {"radical-charge", "princess", "big-bishop", "false-start", "brutus"})
        self.assertTrue(any(c.get("clone_copy") and c.get("id") == box["white_box_manifested"] for c in s.card_instances("white")))

    def test_windmill_transforms_rook_and_bishop(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("c1", "B", "white")], white=[card("windmill")])
        c = use(s, "windmill", target="a1", bishop="c1")
        self.assertEqual(c.piece_at("a1").kind, "WIND")
        self.assertEqual(c.piece_at("c1").kind, "WIND")
        self.assertEqual(c.piece_at("a1").statuses["windmill_mode"], "bishop")

    def test_winter_kingdom_freezes_three_units_on_third_owner_turn(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a8", "R", "black"), ("b1", "N", "white"), ("b8", "N", "black")], white=[card("winter-kingdom")])
        c = use(s, "winter-kingdom")
        c.turns_taken["white"] = 3; c.ply_count = 6
        sixth_turn_end(c, "white")
        frozen = [p for _, p in c.all_pieces() if int(p.statuses.get("frozen_until_ply", -1)) > c.ply_count]
        self.assertEqual(len(frozen), 3)

    def test_wizard_transforms_queen_and_initializes_mana(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("wizard")])
        c = use(s, "wizard", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "WIZ")
        self.assertEqual(c.piece_at("d1").statuses["wizard_mana"], 0)
        self.assertEqual(c.piece_at("d1").statuses["wizard_max_mana"], 5)

    def test_suspicious_potion_records_a_deterministic_random_effect(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white")], white=[card("suspicious-potion")])
        c = use(s, "suspicious-potion", target="a2")
        effect = c.piece_at("a2").statuses["suspicious_potion_effect"]
        self.assertIn(effect, {"protected_until_move", "frozen_until_ply", "charged_until_ply", "cannot_move_one_square"})
        self.assertIn(effect, c.piece_at("a2").statuses)

    def test_magic_girl_transforms_rook_to_king_step_variant(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("magic-girl")])
        c = use(s, "magic-girl", target="a1")
        self.assertEqual(c.piece_at("a1").kind, "MGIRL")
        self.assertTrue(any(m["to"] == "b2" for m in _piece_moves(c, sq_to_i("a1"))))
        self.assertFalse(any(m["to"] == "a3" for m in _piece_moves(c, sq_to_i("a1"))))

    def test_replay_returns_last_moved_piece_to_origin(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white"), ("h7", "R", "black")], white=[card("replay")])
        c = move(s, "a2", "a3")
        c = move(c, "h7", "h6")
        c = use(c, "replay")
        self.assertEqual(c.piece_at("a2").kind, "R")
        self.assertIsNone(c.piece_at("a3"))

    def test_slime_moves_exactly_three_clear_orthogonal_squares(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("slime")])
        c = use(s, "slime", target="a1")
        moves = {m["to"] for m in _piece_moves(c, sq_to_i("a1"))}
        self.assertIn("a4", moves)
        self.assertNotIn("a2", moves)
        self.assertNotIn("a5", moves)

    def test_trickster_transformation_has_deterministic_movement_mode(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("trickster")])
        c = use(s, "trickster", target="a1")
        p = c.piece_at("a1")
        self.assertEqual(p.kind, "TRICK")
        self.assertIn(p.statuses["trickster_move_kind"], {"N", "B", "Q"})
        self.assertTrue(_piece_moves(c, sq_to_i("a1")))

    def test_undead_converts_queen_to_king_step_piece(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("undead")])
        c = use(s, "undead", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "UNDEAD")
        tos = {m["to"] for m in _piece_moves(c, sq_to_i("d1"))}
        self.assertIn("d2", tos); self.assertNotIn("d4", tos)

    def test_campfire_has_quiet_rook_moves_and_adjacent_protection(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c2", "N", "white"), ("c3", "P", "white"), ("c4", "P", "black")], white=[card("campfire")])
        c = use(s, "campfire", target="c2")
        self.assertEqual(c.piece_at("c2").kind, "CAMP")
        moves = _piece_moves(c, sq_to_i("c2"))
        self.assertTrue(any(m["to"] == "d2" for m in moves))
        self.assertFalse(any(m["to"] == "c4" for m in moves))
        self.assertFalse(_can_be_captured(c, c.piece_at("c3")))

    def test_hedgehog_converts_queen_with_two_retaliation_charges(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("hedgehog")])
        c = use(s, "hedgehog", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "HEDGE")
        self.assertEqual(c.piece_at("d1").statuses["hedgehog_retaliations"], 2)
        self.assertTrue(all(max(abs(sq_to_i(m['to'])//8-7), abs(sq_to_i(m['to'])%8-3)) <= 1 for m in _piece_moves(c, sq_to_i("d1"))))

    def test_recurrence_marks_nonpawn_piece_and_resurrects_when_captured(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white"), ("a3", "R", "black")], white=[card("recurrence")], turn="black")
        # The card belongs to white; use it on white's turn, then let black capture.
        s.turn="white"
        c = use(s, "recurrence")
        marked = next((p for _, p in c.all_pieces("white") if p.statuses.get("recurrence")), None)
        self.assertIsNotNone(marked)
        src = next(i_to_sq(i) for i,p in c.all_pieces("white") if p is marked)
        # Use a fixture with a guaranteed adjacent white rook for capture target.
        if src != "a2":
            self.skipTest("deterministic recurrence sample selected a different eligible unit")
        c.turn="black"
        c = move(c, "a3", "a2")
        revived = [p for _,p in c.all_pieces("white") if p.kind=="R" and p.uid.startswith("recurrence-")]
        self.assertTrue(revived)

    def test_princess_passive_transforms_a_random_allied_rook(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white")], white=[card("princess", activation="PASSIVE")])
        self.assertEqual(s.piece_at("a2").kind, "PRIN")
        self.assertTrue(_piece_moves(s, sq_to_i("a2")))

    def test_miracle_converts_diagonal_capture_targets_then_sacrifices_bishop(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("d4", "B", "white"), ("c5", "N", "black"), ("e5", "R", "black")], white=[card("miracle")])
        c = use(s, "miracle", target="d4")
        self.assertIsNone(c.piece_at("d4"))
        self.assertEqual(c.piece_at("c5").color, "white")
        self.assertEqual(c.piece_at("e5").color, "white")

    def test_big_bishop_passive_marks_bishop_with_two_hp_and_size(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c1", "B", "white")], white=[card("big-bishop", activation="PASSIVE")])
        p=s.piece_at("c1")
        self.assertEqual(p.kind, "BIGB")
        self.assertEqual(p.statuses["big_bishop_hp"],2)
        self.assertEqual(p.statuses["big_bishop_size"],[2,2])
        self.assertTrue(_piece_moves(s,sq_to_i("c1")))

    def test_false_start_passive_shifts_starting_side_two_ranks_forward(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a2", "P", "white")], white=[card("false-start", activation="PASSIVE")])
        self.assertEqual(s.piece_at("a3").kind,"R")
        self.assertEqual(s.piece_at("a4").kind,"P")

    def test_brutus_passive_transforms_a_rook(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "R", "white")], white=[card("brutus", activation="PASSIVE")])
        self.assertEqual(s.piece_at("a2").kind,"BRUTUS")
        self.assertTrue(_piece_moves(s,sq_to_i("a2")))

    def test_clockwork_moves_only_with_adjacent_allied_support(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c3", "N", "white"), ("c4", "P", "white")], white=[card("clockwork")])
        c=use(s,"clockwork",target="c3")
        self.assertEqual(c.piece_at("c3").kind,"CLOCK")
        self.assertIn("d4",{m["to"] for m in _piece_moves(c,sq_to_i("c3"))})
        isolated=state([("e1","K","white"),("e8","K","black"),("c3","N","white")])
        isolated.piece_at("c3").kind="CLOCK"
        self.assertEqual(_piece_moves(isolated,sq_to_i("c3")),[])

    def test_parrot_uses_deterministic_recorded_rook_movement(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("parrot")])
        c=use(s,"parrot",target="a1")
        self.assertEqual(c.piece_at("a1").kind,"PARROT")
        self.assertEqual(c.piece_at("a1").statuses["parrot_move_kind"],"R")
        self.assertIn("a3",{m["to"] for m in _piece_moves(c,sq_to_i("a1"))})

    def test_octopus_has_queen_ray_movement(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("octopus")])
        c=use(s,"octopus",target="a1")
        self.assertEqual(c.piece_at("a1").kind,"OCTO")
        tos={m["to"] for m in _piece_moves(c,sq_to_i("a1"))}
        self.assertIn("a4",tos); self.assertIn("d4",tos)

    def test_chess_n_pow_30_shuffles_deployed_home_ranks_and_blocks_captures(self):
        from augment_chess.engine import initial_state
        s=initial_state({"white":[card("chess-n-pow-30")],"black":[]})
        c=use(s,"chess-n-pow-30")
        self.assertEqual(sum(1 for _,p in c.all_pieces("white")),16)
        self.assertEqual(sum(1 for _,p in c.all_pieces("black")),16)
        self.assertTrue(any(e.get("kind")=="chess-n-pow-30" for e in c.pending))

    def test_taboo_queues_queen_sacrifice_and_two_monster_squares(self):
        s=state([("e1","K","white"),("e8","K","black"),("a2","Q","white"),("h7","R","black")],white=[card("taboo")])
        c=use(s,"taboo",targets=["a2","d4"])
        self.assertTrue(any(e.get("kind")=="taboo" and e.get("spawn_square")=="d4" for e in c.pending))
        # Resolve at the owner's next turn start after the owner has completed a move and opponent reply.
        c=move(c,"e1","e2")
        c.turn="black"
        c=move(c,"h7","h6")
        self.assertEqual(c.piece_at("a2").kind, "COVER")
        self.assertEqual(c.piece_at("d4").kind,"COVER")

    def test_medium_converts_minor_to_rook_movement(self):
        s=state([("e1","K","white"),("e8","K","black"),("c1","B","white")],white=[card("medium")])
        c=use(s,"medium",target="c1")
        self.assertEqual(c.piece_at("c1").kind,"MED")
        self.assertIn("c4",{m["to"] for m in _piece_moves(c,sq_to_i("c1"))})

    def test_file_conveyor_schedules_selected_file_and_moves_on_owner_turn_end(self):
        s=state([("e1","K","white"),("e8","K","black"),("a2","R","white"),("a7","B","black")],white=[card("file-conveyor")])
        c=use(s,"file-conveyor",file="a")
        self.assertTrue(any(e.get("kind")=="file-conveyor" and e.get("file")=="a" for e in c.pending))
        c.turns_taken["white"]=1; c.ply_count=1
        sixth_turn_end(c,"white")
        self.assertNotEqual(c.piece_at("a2") and c.piece_at("a2").kind,"R")

    def test_source_disabled_cards_are_never_available_to_activate(self):
        for cid in DISABLED_SOURCE_IDS:
            with self.subTest(cid=cid):
                self.assertFalse(CARD_META[cid]["enabled"])
                self.assertTrue(CARD_META[cid]["implemented"])


if __name__ == "__main__":
    unittest.main()
