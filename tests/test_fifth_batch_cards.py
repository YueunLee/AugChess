"""Behavior-oriented local tests for batch five (40 catalog IDs).

These tests cover the Python port's declared deterministic semantics; they do not
claim exact parity with the official browser runtime or its RNG.
"""
from __future__ import annotations
import unittest

from augment_chess.engine import (
    State, Piece, initial_state, state_from_dict, apply_action, generate_actions,
    _piece_moves, _can_be_captured, sq_to_i, process_turn_start,
)
from augment_chess.card_ports_batch5 import FIFTH_BATCH_IDS
from augment_chess.card_ports import PORTED_EXTENSION_IDS


def card(cid, **kw):
    return {"id": cid, "used": False, "available_from_turn": 0, **kw}


def state(pieces, *, turn="white", white=(), black=(), pending=(), ply_count=0,
          turns_taken=None, history=None):
    board = {}
    for square, kind, color, *attrs in pieces:
        attr = attrs[0] if attrs else {}
        p = {"kind": kind, "color": color, "has_moved": bool(attr.get("has_moved", False))}
        if attr.get("statuses"): p["statuses"] = attr["statuses"]
        if attr.get("extra"): p["extra"] = attr["extra"]
        if attr.get("uid"): p["uid"] = attr["uid"]
        board[square] = p
    raw = {"board": board, "turn": turn, "castling": "", "cards": {
        "white": list(white), "black": list(black)}, "pending": list(pending),
        "ply_count": ply_count, "turns_taken": turns_taken or {"white": 0, "black": 0}}
    if history is not None: raw["history"] = history
    return state_from_dict(raw)


def use(s, cid, **params):
    actions = [a for a in generate_actions(s) if a.get("type") == "use_card" and a.get("card_id") == cid]
    action = next((a for a in actions if all(a.get(k) == v for k, v in params.items())), None)
    if action is None:
        raise AssertionError(f"Missing {cid} action with {params}; candidates={actions[:12]}")
    return apply_action(s, action)


def move(s, src, dst, *, special=None):
    actions = [a for a in generate_actions(s) if a.get("type") == "move" and a.get("from") == src and a.get("to") == dst]
    if special is not None: actions = [a for a in actions if a.get("special") == special]
    if not actions: raise AssertionError(f"Missing move {src}->{dst}; candidates={actions[:8]}")
    return apply_action(s, actions[0])


class FifthBatchCardTests(unittest.TestCase):
    def test_registry_has_40_ids_and_all_are_connected(self):
        self.assertEqual(len(FIFTH_BATCH_IDS), 40)
        self.assertEqual(len(FIFTH_BATCH_IDS), len(set(FIFTH_BATCH_IDS)))
        self.assertTrue(FIFTH_BATCH_IDS <= PORTED_EXTENSION_IDS)

    def test_acceleration_installs_timed_double_action_rule(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("acceleration")])
        c = use(s, "acceleration")
        e = next(e for e in c.pending if e["kind"] == "acceleration")
        self.assertEqual(e["activate_after_ply"], 2)
        self.assertEqual(e["move_counts"], {"white": 0, "black": 0})

    def test_baby_bear_sacrifices_queen_and_sets_evolution_clock(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("baby-bear")])
        c = use(s, "baby-bear", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "BB")
        self.assertEqual(c.piece_at("d1").statuses["baby_bear_due_turn"], 7)

    def test_big_rook_passive_deploys_hp_two_unit(self):
        s = initial_state({"white": [card("big-rook")], "black": []})
        bigs = [(i, p) for i, p in s.all_pieces("white") if p.kind == "BR"]
        self.assertEqual(len(bigs), 1)
        self.assertEqual(bigs[0][1].statuses["big_rook_hp"], 2)
        self.assertEqual(bigs[0][1].statuses["big_rook_size"], [2, 2])

    def test_black_box_activates_an_available_supported_card(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")],
                  white=[card("black-box"), card("barrier")])
        c = use(s, "black-box")
        self.assertTrue(c.card_instances("white", "black-box")[0]["used"])
        self.assertTrue(c.card_instances("white", "barrier")[0]["used"])
        self.assertEqual(c.piece_at("a1").kind, "X")

    def test_calling_card_marks_one_enemy_nonpawn(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a8", "R", "black"), ("h8", "B", "black")],
                  white=[card("calling-card")])
        marked = [p for _, p in s.all_pieces("black") if p.statuses.get("calling_card_owner") == "white"]
        self.assertEqual(len(marked), 1)

    def test_chess_344200_rearranges_home_rank_when_board_is_standard(self):
        s = initial_state({"white": [card("chess-344200")], "black": []})
        old = [s.piece_at(f"{f}1").kind for f in "abcdefgh"]
        c = use(s, "chess-344200")
        new = [c.piece_at(f"{f}1").kind for f in "abcdefgh"]
        self.assertEqual(sorted(old), sorted(new))
        self.assertTrue(all(c.piece_at(f"{f}1").statuses.get("opening_layout") == "chess-344200" for f in "abcdefgh"))

    def test_chess960_generates_a_valid_backrank_permutation(self):
        s = initial_state({"white": [card("chess-960")], "black": []})
        c = use(s, "chess-960")
        layout = [c.piece_at(f"{f}1").kind for f in "abcdefgh"]
        self.assertEqual(sorted(layout), sorted("RNBQKBNR"))
        bishop_files = [i for i, k in enumerate(layout) if k == "B"]
        self.assertNotEqual(bishop_files[0] % 2, bishop_files[1] % 2)
        rook_files = [i for i, k in enumerate(layout) if k == "R"]
        king_file = layout.index("K")
        self.assertLess(rook_files[0], king_file)
        self.assertLess(king_file, rook_files[1])
        self.assertEqual(c.castling, "")

    def test_chimera_changes_major_form_after_move(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("chimera")])
        c = use(s, "chimera", target="a1")
        old = c.piece_at("a1").kind
        c = move(c, "a1", "a2")
        self.assertIn(c.piece_at("a2").kind, {"Q", "R", "B"})
        self.assertTrue(c.piece_at("a2").statuses.get("chimera"))
        self.assertNotEqual(c.piece_at("a2").kind, old)

    def test_clone_copies_supported_passive_opponent_card(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")],
                  white=[card("clone")], black=[card("geneva-convention")])
        self.assertTrue(any(x.get("id") == "geneva-convention" and x.get("clone_copy")
                            for x in s.card_instances("white")))

    def test_constitutional_monarchy_converts_queen_to_king_step_unit(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")],
                  white=[card("constitutional-monarchy")])
        c = use(s, "constitutional-monarchy", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "M")
        self.assertTrue(any(m["to"] == "d2" for m in _piece_moves(c, sq_to_i("d1"))))
        self.assertFalse(any(m["to"] == "d4" for m in _piece_moves(c, sq_to_i("d1"))))

    def test_desperado_piece_moves_twice_then_disappears(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("desperado")])
        c = use(s, "desperado", target="a1")
        c = move(c, "a1", "a2")
        self.assertEqual(c.turn, "white")
        self.assertEqual(c.piece_at("a2").statuses["desperado_moves_left"], 1)
        c = move(c, "a2", "a3")
        self.assertIsNone(c.piece_at("a3"))
        self.assertEqual(c.turn, "black")

    def test_diagonal_chess_uses_the_declared_fixed_layout(self):
        s = initial_state({"white": [card("diagonal-chess")], "black": []})
        c = use(s, "diagonal-chess")
        self.assertEqual([c.piece_at(f"{f}1").kind for f in "abcdefgh"], list("BNRQK RNB".replace(" ", "")))

    def test_dice_seals_a_deterministically_selected_enemy_piece_type(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a8", "R", "black"), ("b8", "N", "black")], white=[card("dice")])
        c = use(s, "dice")
        seal = next(e for e in c.pending if e["kind"] == "dice-seal")
        self.assertIn(seal["piece_kind"], {"R", "N"})
        from augment_chess.engine import _piece_moves
        blocked = [p for _, p in c.all_pieces("black") if p.kind == seal["piece_kind"]]
        if blocked:
            self.assertEqual(_piece_moves(c, next(i for i, p in c.all_pieces("black") if p is blocked[0])), [])

    def test_dragon_rook_has_rook_and_knight_moves(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a1", "R", "white")], white=[card("dragon")])
        c = use(s, "dragon", target="a1")
        self.assertEqual(c.piece_at("a1").kind, "DR")
        self.assertTrue(any(m["to"] == "b3" for m in _piece_moves(c, sq_to_i("a1"))))

    def test_dutch_passive_converts_rooks_and_minors_to_windmills(self):
        s = initial_state({"white": [card("dutch")], "black": []})
        self.assertEqual([s.piece_at(q).kind for q in ("a1", "b1", "c1", "h1")], ["WH"] * 4)

    def test_feudal_contract_links_pawn_to_guardian(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white"), ("b1", "N", "white")], white=[card("feudal-contract")])
        c = use(s, "feudal-contract", target="a2", protect="b1")
        self.assertEqual(c.piece_at("a2").statuses["feudal_guardian_uid"], c.piece_at("b1").uid)

    def test_football_places_neutral_cover_ball(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("football")])
        c = use(s, "football")
        self.assertEqual(sum(1 for _, p in c.all_pieces() if p.statuses.get("football")), 1)
        ball = next(p for _, p in c.all_pieces() if p.statuses.get("football"))
        self.assertIsNone(ball.color)
        self.assertEqual(ball.kind, "COVER")

    def test_hallucination_marks_allied_pieces_for_five_plies(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("hallucination")])
        c = use(s, "hallucination")
        self.assertTrue(all(p.statuses.get("hallucinated_as_queen_until_ply") == 5 for _, p in c.all_pieces("white")))

    def test_idol_transforms_queen_and_has_queen_rays(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("idol")])
        c = use(s, "idol", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "IDOL")
        self.assertTrue(any(m["to"] == "d4" for m in _piece_moves(c, sq_to_i("d1"))))

    def test_injury_passive_installs_opponent_knight_restriction(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("injury")])
        self.assertTrue(any(e.get("kind") == "injury" and e.get("target_color") == "black" for e in s.pending))

    def test_jester_converts_queen_to_jester_piece(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white")], white=[card("jester")])
        c = use(s, "jester", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "JESTER")
        self.assertTrue(any(m["to"] == "d4" for m in _piece_moves(c, sq_to_i("d1"))))

    def test_knightmaster_has_king_step_and_knight_moves(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("knightmaster")])
        c = use(s, "knightmaster", target="b1")
        moves = _piece_moves(c, sq_to_i("b1"))
        self.assertTrue(any(m["to"] == "b2" for m in moves))
        self.assertTrue(any(m["to"] == "c3" for m in moves))

    def test_local_conscription_piece_has_rook_and_knight_moves(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white")], white=[card("local-conscription")])
        c = use(s, "local-conscription", target="d1")
        self.assertEqual(c.piece_at("d1").kind, "LC")
        self.assertTrue(any(m["to"] == "e3" for m in _piece_moves(c, sq_to_i("d1"))))

    def test_london_system_applies_canonical_opening_moves(self):
        s = initial_state({"white": [card("london-system")], "black": []})
        self.assertIsNone(s.piece_at("d2")); self.assertEqual(s.piece_at("d4").kind, "P")
        self.assertEqual(s.piece_at("c3").kind, "P")
        self.assertEqual(s.piece_at("f4").kind, "B")
        self.assertEqual(s.piece_at("f3").kind, "N")

    def test_mad_horse_installs_capture_followup(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "white"), ("e6", "P", "black")], white=[card("mad-horse")])
        c = move(s, "d4", "e6")
        self.assertEqual(c.turn, "white")

    def test_merchant_guild_turns_king_into_merchant_and_accumulates_gold(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a8", "R", "black")], white=[card("merchant-guild")])
        self.assertEqual(s.piece_at("e1").kind, "M")
        process_turn_start(s, "white")
        self.assertEqual(s.piece_at("e1").statuses["merchant_gold"], 1)

    def test_missionary_makes_two_missionaries_from_bishop(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c1", "B", "white")], white=[card("missionary")])
        c = use(s, "missionary", target="c1")
        self.assertGreaterEqual(sum(1 for _, p in c.all_pieces("white") if p.kind == "MIS"), 2)

    def test_mistake_installs_capture_reversal_probability_rule(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a8", "N", "black")], white=[card("mistake")])
        c = use(s, "mistake")
        self.assertTrue(any(e.get("kind") == "mistake" for e in c.pending))
        # Different plies alter the deterministic hash. At least one available
        # capture is resolved as a reversed capture over this small probe set.
        found = False
        for ply in range(12):
            probe = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a8", "N", "black")],
                          white=[card("mistake")], ply_count=ply, pending=[{"kind":"mistake", "owner":"white", "remaining_captures":10}])
            found |= any(m.get("special") == "mistake_reversed_capture" for m in _piece_moves(probe, sq_to_i("a1")))
        self.assertTrue(found)

    def test_mistake_card_installs_opponents_next_capture_rule(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white"), ("a8", "N", "black")], white=[card("mistake-card")])
        c = use(s, "mistake-card")
        event = next(e for e in c.pending if e["kind"] == "mistake-card")
        self.assertEqual(event["target_color"], "black")
        self.assertEqual(event["remaining_captures"], 1)

    def test_monster_deploys_neutral_piece_and_moves_every_three_plies(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("monster")])
        c = use(s, "monster")
        event = next(e for e in c.pending if e.get("kind") == "monster")
        old = event["square"]
        c.ply_count = 3
        from augment_chess.card_ports_batch5 import fifth_turn_end
        fifth_turn_end(c, "white")
        event2 = next(e for e in c.pending if e.get("kind") == "monster")
        self.assertNotEqual(event2["square"], old)
        self.assertTrue(c.piece_at(event2["square"]).statuses.get("monster"))

    def test_necromancy_uses_graveyard_piece_and_restores_pawn_after_duration(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white")],
                  white=[card("necromancy", graveyard=["R"])])
        c = use(s, "necromancy", target="a2")
        self.assertEqual(c.piece_at("a2").kind, "R")
        self.assertEqual(c.piece_at("a2").statuses["resurrected_until_ply"], 8)
        c.ply_count = 8
        process_turn_start(c, "white")
        self.assertEqual(c.piece_at("a2").kind, "P")

    def test_ordination_converts_bishop_to_cardinal(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("c1", "B", "white")], white=[card("ordination")])
        c = use(s, "ordination", target="c1")
        self.assertEqual(c.piece_at("c1").kind, "CD")
        self.assertTrue(any(m["to"] == "c2" for m in _piece_moves(c, sq_to_i("c1"))))

    def test_otherworld_removes_pawn_and_schedules_wizard(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a2", "P", "white"), ("b2", "P", "white")], white=[card("otherworld")])
        self.assertEqual(sum(1 for _, p in s.all_pieces("white") if p.kind == "P"), 1)
        event = next(e for e in s.pending if e.get("kind") == "otherworld")
        self.assertEqual(event["due_ply"], 14)

    def test_palace_marks_enemy_kings_3x3_zone(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("palace")])
        c = use(s, "palace")
        event = next(e for e in c.pending if e["kind"] == "palace")
        self.assertIn("e8", event["squares"])
        self.assertIn("d8", event["squares"])
        self.assertEqual(len(event["squares"]), 6)  # edge king has a clipped 3x3 neighborhood

    def test_panic_teleports_two_selected_enemy_pieces(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a8", "R", "black"), ("b8", "N", "black")], white=[card("panic")])
        c = use(s, "panic", targets=["a8", "b8"])
        self.assertNotIn(c.piece_at("a8").kind if c.piece_at("a8") else None, {"R", "N"})
        self.assertEqual(sum(1 for _, p in c.all_pieces("black") if p.statuses.get("panic_until_ply")), 2)

    def test_pegasus_rook_has_knight_moves(self):
        s = state([("e1", "K", "white"), ("h8", "K", "black"), ("a1", "R", "white")], white=[card("pegasus")])
        c = use(s, "pegasus", target="a1")
        self.assertEqual(c.piece_at("a1").kind, "PEG")
        self.assertTrue(any(m["to"] == "b3" for m in _piece_moves(c, sq_to_i("a1"))))

    def test_premove_arms_one_to_three_pieces(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("premove")])
        c = use(s, "premove", targets=["a1"])
        self.assertEqual(c.piece_at("a1").statuses["premove_armed_until_ply"], 2)
        self.assertTrue(any(e.get("kind") == "premove" for e in c.pending))

    def test_prophecy_sets_three_ply_victory_window(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "R", "white")], white=[card("prophecy")])
        c = use(s, "prophecy")
        event = next(e for e in c.pending if e["kind"] == "prophecy")
        self.assertEqual(event["due_ply"], 3)

    def test_quantum_mechanics_forces_next_move_quiet_and_teleports(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("a1", "R", "white")], white=[card("quantum-mechanics")])
        c = use(s, "quantum-mechanics")
        before = c.piece_at("a1").uid
        c = move(c, "a1", "a2")
        self.assertIsNone(c.piece_at("a2"))
        self.assertTrue(any(p.uid == before for _, p in c.all_pieces("white")))
        self.assertFalse(any(e.get("kind") == "quantum-mechanics" for e in c.pending))

    def test_queens_gambit_protects_pawns_on_selected_files(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black"), ("d1", "Q", "white"), ("d4", "P", "white")], white=[card("queens-gambit")])
        self.assertTrue(s.piece_at("d4").statuses.get("queens_gambit_protected"))
        self.assertFalse(_can_be_captured(s, s.piece_at("d4")))


if __name__ == "__main__":
    unittest.main()
