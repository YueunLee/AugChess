"""One behavior-focused regression test per second-batch card port."""
from __future__ import annotations
import json
import unittest
from pathlib import Path

from augment_chess.engine import (
    Piece, add_acquired_card_effects, apply_action, generate_actions,
    piece_can_capture_square, state_from_dict, sq_to_i, _piece_moves,
)
from augment_chess.cards import CARD_META, coverage_report
from augment_chess.card_ports import PORTED_EXTENSION_IDS

BATCH2 = {
    "amazon", "armistice", "barricade", "basic-training", "castling", "chain",
    "charge", "cleanup-sacrifice", "collapse", "conscription", "conveyor", "cool-guy",
    "emergency-evacuation", "en-passant-bang", "exile", "gale", "grasshopper", "highway",
    "inertia", "insight", "judgment", "monochrome-chess", "reverse-pawns", "sacrifice",
    "scarecrow", "snipe", "socialism", "suicide-bomber", "twins", "zugzwang",
    "fleeting-dream", "relay", "greek-gift", "solidarity", "brainwash", "ascension",
    "joker", "final-weapon", "synchronization", "d4", "killer-king", "elephant-escape",
    "long-en-passant",
}


def card(cid, **kw):
    return {"id": cid, "used": False, "available_from_turn": 0, "acquired_turn_count": 0, **kw}


def state(pieces, *, turn="white", white=(), black=(), **extra):
    board = {}
    for item in pieces:
        if len(item) == 3:
            sq, kind, color = item; attrs = {}
        else:
            sq, kind, color, attrs = item
        board[sq] = {"kind": kind, "color": color, "has_moved": attrs.get("has_moved", False),
                     **({"statuses": attrs["statuses"]} if "statuses" in attrs else {}),
                     **({"extra": attrs["extra"]} if "extra" in attrs else {})}
    raw = {"board": board, "turn": turn, "castling": "", "cards": {"white": list(white), "black": list(black)}}
    raw.update(extra)
    return state_from_dict(raw)


def use(s, cid, **params):
    actions = [a for a in generate_actions(s) if a.get("type") == "use_card" and a.get("card_id") == cid]
    candidate = next((a for a in actions if all(a.get(k) == v for k, v in params.items())), None)
    if candidate is None:
        raise AssertionError(f"No generated {cid} action matches {params}; candidates={actions[:8]}")
    return apply_action(s, candidate)


def move(s, src, dst, special=None, promotion=None):
    actions = [a for a in generate_actions(s) if a.get("type") == "move" and a.get("from") == src and a.get("to") == dst]
    if special is not None: actions = [a for a in actions if a.get("special") == special]
    if promotion is not None: actions = [a for a in actions if a.get("promotion") == promotion]
    if not actions: raise AssertionError(f"No move {src}->{dst} special={special} promotion={promotion}")
    return apply_action(s, actions[0])


class SecondBatchCardTests(unittest.TestCase):
    def test_batch2_registry_and_coverage(self):
        self.assertEqual(BATCH2 - PORTED_EXTENSION_IDS, set())
        for cid in BATCH2:
            self.assertTrue(CARD_META[cid]["implemented"], cid)
            self.assertTrue(CARD_META[cid]["tested"], cid)
        report = coverage_report()
        self.assertEqual((report["implemented"], report["tested"]), (275, 275))

    def test_unimplemented_json_is_an_exact_complement_of_python_ports(self):
        path = Path(__file__).resolve().parents[1] / "data" / "unimplemented_card_ids.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        remaining = {row["id"] for row in report["unimplemented_cards"]}
        canonical_ids = set(CARD_META) - {"blizzard", "transfer_tower"}
        implemented = {cid for cid in canonical_ids if CARD_META[cid]["implemented"]}
        self.assertEqual(report["total_cards"], 275)
        self.assertEqual(report["implemented_cards"], 275)
        self.assertEqual(report["unimplemented_count"], 0)
        self.assertEqual(len(remaining), 0)
        self.assertFalse(remaining & implemented)
        self.assertEqual(remaining | implemented, canonical_ids)

    def test_amazon_consumes_knight_and_converts_queen(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white"), ("b1", "N", "white")], white=[card("amazon")])
        c = use(s, "amazon", queen="d1", knight="b1")
        self.assertEqual(c.piece_at("d1").kind, "A"); self.assertIsNone(c.piece_at("b1"))

    def test_armistice_blocks_captures_for_two_plies(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white"), ("d6", "P", "black")], white=[card("armistice")])
        c = use(s, "armistice")
        self.assertFalse(any(a.get("from") == "d4" and a.get("to") == "d6" for a in generate_actions(c)))

    def test_barricade_places_three_adjacent_neutral_blocks(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("barricade")])
        c = use(s, "barricade", squares=["c4", "d4", "e4"])
        self.assertTrue(all(c.piece_at(x).kind == "COVER" for x in ["c4", "d4", "e4"]))

    def test_basic_training_adds_pawn_style_step_to_rook(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white")], white=[card("basic-training")])
        c = use(s, "basic-training", target="d4")
        self.assertIn({"type": "move", "from": "d4", "to": "d5", "special": "basic_training"}, generate_actions(c))

    def test_castling_card_swaps_aligned_king_and_rook(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a4", "R", "white")], white=[card("castling")])
        c = use(s, "castling", king="a1", rook="a4")
        self.assertEqual(c.piece_at("a4").kind, "K"); self.assertEqual(c.piece_at("a1").kind, "R")

    def test_chain_limits_linked_enemy_distance(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "N", "black"), ("d6", "R", "black")], white=[card("chain")])
        c = use(s, "chain", targets=["d6", "d4"])
        c.turn = "black"
        self.assertFalse(any(a.get("from") == "d4" and a.get("to") == "d3" for a in generate_actions(c)))

    def test_charge_pawn_dies_after_nonpromotion_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white")], white=[card("charge")])
        c = use(s, "charge", target="d4")
        c = move(c, "d4", "d6")
        self.assertIsNone(c.piece_at("d6"))

    def test_cleanup_sacrifice_removes_selected_pair(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white"), ("b8", "N", "black")], white=[card("cleanup-sacrifice")])
        c = use(s, "cleanup-sacrifice", target="b1", enemy_target="b8")
        self.assertIsNone(c.piece_at("b1")); self.assertIsNone(c.piece_at("b8"))

    def test_collapse_removes_perimeter_after_owner_move(self):
        s = state([("d4", "K", "white"), ("e5", "K", "black"), ("a1", "R", "white")], white=[card("collapse")])
        c = use(s, "collapse")
        c = move(c, "d4", "d3")
        self.assertIsNone(c.piece_at("a1"))

    def test_conscription_summons_central_second_rank_pawns(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("conscription")])
        c = use(s, "conscription")
        self.assertTrue(all(c.piece_at(x) and c.piece_at(x).kind == "P" for x in ["c2", "d2", "e2", "f2"]))

    def test_conveyor_rotates_perimeter_piece_clockwise(self):
        s = state([("d4", "K", "white"), ("e5", "K", "black"), ("a8", "R", "white")], white=[card("conveyor")])
        c = use(s, "conveyor")
        c = move(c, "d4", "d3")
        self.assertIsNone(c.piece_at("a8")); self.assertEqual(c.piece_at("b8").kind, "R")

    def test_cool_guy_cannot_capture_twice_without_quiet_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white"), ("d5", "P", "black"), ("e5", "P", "black")], white=[card("cool-guy")])
        c = use(s, "cool-guy")
        c = move(c, "d4", "d5")
        c = move(c, "h8", "h7")
        self.assertFalse(any(a.get("from") == "d5" and a.get("to") == "e5" for a in generate_actions(c)))

    def test_emergency_evacuation_moves_piece_toward_home_rank(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white")], white=[card("emergency-evacuation")])
        c = use(s, "emergency-evacuation", targets=["d4"])
        self.assertIsNone(c.piece_at("d4")); self.assertEqual(c.piece_at("d3").kind, "R")

    def test_en_passant_bang_enables_horizontal_pawn_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("e4", "P", "black")], white=[card("en-passant-bang")])
        c = use(s, "en-passant-bang")
        c = move(c, "d4", "e4", special="en_passant_bang")
        self.assertEqual(c.piece_at("e4").color, "white")

    def test_exile_returns_enemy_to_recorded_origin(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a5", "R", "black", {"extra": {"origin_square": "a8"}})], white=[card("exile")])
        c = use(s, "exile", target="a5", to="a8")
        self.assertIsNone(c.piece_at("a5")); self.assertEqual(c.piece_at("a8").kind, "R")
        self.assertTrue(c.piece_at("a8").statuses["protected_until_move"])

    def test_gale_removes_isolated_major_after_three_plies(self):
        s = state([("e4", "K", "white"), ("e5", "K", "black"), ("a1", "R", "white")], white=[card("gale")])
        c = use(s, "gale")
        c = move(c, "e4", "e3"); c = move(c, "e5", "e6"); c = move(c, "e3", "e2")
        self.assertIsNone(c.piece_at("a1"))

    def test_grasshopper_jumps_one_blocker(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b2", "N", "white"), ("c3", "P", "black")], white=[card("grasshopper")])
        c = use(s, "grasshopper", target="b2")
        self.assertIn({"type": "move", "from": "b2", "to": "d4", "special": "grasshopper"}, generate_actions(c))

    def test_highway_grants_vertical_rook_move_on_b_file(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("highway")])
        c = use(s, "highway")
        self.assertIn({"type": "move", "from": "b1", "to": "b4", "special": "highway"}, generate_actions(c))

    def test_inertia_forbids_one_square_move_for_target_slider(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("a8", "R", "black")], white=[card("inertia")])
        c = use(s, "inertia", target="a8")
        c = move(c, "a1", "a2")
        c.turn = "black"
        moves = _piece_moves(c, sq_to_i("a8"))
        self.assertNotIn({"type": "move", "from": "a8", "to": "a7"}, moves)
        self.assertIn({"type": "move", "from": "a8", "to": "a6"}, moves)

    def test_insight_clears_enemy_positive_and_own_negative_statuses(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("d4", "R", "white", {"statuses": {"frozen_until_ply": 9}}),
                   ("d8", "R", "black", {"statuses": {"protected": True}})], white=[card("insight")])
        c = use(s, "insight")
        self.assertNotIn("frozen_until_ply", c.piece_at("d4").statuses)
        self.assertNotIn("protected", c.piece_at("d8").statuses)

    def test_judgment_removes_piece_with_highest_capture_count(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"),
                   ("b1", "R", "white", {"statuses": {"capture_count": 1}}),
                   ("b8", "N", "black", {"statuses": {"capture_count": 3}})], white=[card("judgment")])
        c = use(s, "judgment", target="b8")
        self.assertIsNone(c.piece_at("b8"))

    def test_monochrome_chess_turns_knight_into_camel_and_preserves_square_colour(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("monochrome-chess")])
        c = use(s, "monochrome-chess")
        self.assertEqual(c.piece_at("b1").kind, "Y")
        self.assertIn({"type": "move", "from": "b1", "to": "c4"}, generate_actions(c))

    def test_reverse_pawns_reverses_enemy_pawn_direction(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d5", "P", "black")], white=[card("reverse-pawns")])
        c = use(s, "reverse-pawns")
        c = move(c, "a1", "a2")
        self.assertIn({"type": "move", "from": "d5", "to": "d6"}, generate_actions(c))

    def test_sacrifice_removes_stronger_piece_and_protects_weaker_piece(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "R", "white"), ("b1", "N", "white")], white=[card("sacrifice")])
        c = use(s, "sacrifice", sacrifice="d4", protect="b1")
        self.assertIsNone(c.piece_at("d4")); self.assertTrue(c.piece_at("b1").statuses.get("protected_until_turn_count"))

    def test_scarecrow_places_block_after_three_plies(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white")], white=[card("scarecrow")])
        c = use(s, "scarecrow", target="b1")
        self.assertIsNone(c.piece_at("b1"))
        c = move(c, "a1", "a2"); c = move(c, "h8", "h7"); c = move(c, "a2", "a3")
        self.assertEqual(c.piece_at("b1").kind, "COVER")

    def test_snipe_bishop_can_jump_pawn_for_one_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b2", "B", "white"), ("c3", "P", "white")], white=[card("snipe")])
        c = use(s, "snipe")
        self.assertIn({"type": "move", "from": "b2", "to": "d4", "special": "snipe"}, generate_actions(c))

    def test_socialism_forces_enemy_rook_to_pawn_style_movement(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d5", "R", "black")], white=[card("socialism")])
        c = use(s, "socialism")
        c = move(c, "a1", "a2")
        black_moves = generate_actions(c)
        self.assertIn({"type": "move", "from": "d5", "to": "d4"}, black_moves)
        self.assertNotIn({"type": "move", "from": "d5", "to": "d6"}, black_moves)

    def test_suicide_bomber_explodes_on_capture(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d4", "P", "white"), ("d8", "R", "black")], white=[card("suicide-bomber")])
        c = use(s, "suicide-bomber", target="d4")
        c = move(c, "a1", "a2")
        c = move(c, "d8", "d4")
        self.assertIsNone(c.piece_at("d4")); self.assertIsNone(c.piece_at("d8"))

    def test_twins_swap_places_after_one_linked_piece_moves(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white"), ("d1", "R", "white")], white=[card("twins")])
        c = use(s, "twins", targets=["b1", "d1"])
        c = move(c, "b1", "c3")
        self.assertEqual(c.piece_at("d1").kind, "N"); self.assertEqual(c.piece_at("c3").kind, "R")

    def test_zugzwang_removes_all_nonking_moves_for_next_side(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d5", "R", "black")], white=[card("zugzwang")])
        c = use(s, "zugzwang"); c = move(c, "a1", "a2")
        self.assertFalse(any(a.get("from") == "d5" for a in generate_actions(c)))
        self.assertTrue(any(a.get("from") == "h8" for a in generate_actions(c)))

    def test_fleeting_dream_reverts_marked_enemy_promotions_to_pawns(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d5", "Q", "black", {"extra": {"promoted_from_pawn": True}})], white=[card("fleeting-dream")])
        c = use(s, "fleeting-dream")
        self.assertEqual(c.piece_at("d5").kind, "P")

    def test_relay_swaps_aligned_allies_as_a_turn_consuming_move(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "R", "white"), ("b4", "B", "white")], white=[card("relay")])
        c = use(s, "relay")
        c = move(c, "b1", "b4", special="relay_swap")
        self.assertEqual(c.piece_at("b1").kind, "B"); self.assertEqual(c.piece_at("b4").kind, "R")
        self.assertEqual(c.turn, "black")

    def test_greek_gift_sacrifices_bishop_and_removes_nearby_enemy_pawns(self):
        s = state([("a1", "K", "white"), ("e5", "K", "black"), ("d4", "B", "white"), ("d5", "P", "black")], white=[card("greek-gift")])
        c = use(s, "greek-gift", target="d4")
        self.assertIsNone(c.piece_at("d4"))
        c = move(c, "a1", "a2")
        self.assertIsNone(c.piece_at("d5"))

    def test_solidarity_swaps_aligned_minor_pieces(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("b1", "N", "white"), ("b4", "B", "white")], white=[card("solidarity")])
        c = use(s, "solidarity")
        c = move(c, "b1", "b4", special="solidarity_swap")
        self.assertEqual(c.piece_at("b1").kind, "B"); self.assertEqual(c.piece_at("b4").kind, "N")

    def test_brainwash_sacrifices_stronger_piece_and_converts_weaker_enemy(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white"), ("d8", "N", "black")], white=[card("brainwash")])
        c = use(s, "brainwash", sacrifice="d1", target="d8")
        self.assertIsNone(c.piece_at("d1")); self.assertEqual(c.piece_at("d8").color, "white")

    def test_ascension_lands_queen_at_reserved_square_after_three_plies(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d1", "Q", "white")], white=[card("ascension")])
        c = use(s, "ascension", queen="d1", to="h5")
        self.assertIsNone(c.piece_at("d1"))
        c = move(c, "a1", "a2"); c = move(c, "h8", "h7"); c = move(c, "a2", "a3")
        self.assertEqual(c.piece_at("h5").kind, "Q")

    def test_joker_resets_another_used_active_card(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black")], white=[card("armistice", used=True), card("joker")])
        c = use(s, "joker", target_card="armistice")
        self.assertFalse(c.card_instances("white", "armistice")[0]["used"])
        self.assertTrue(c.card_instances("white", "joker")[0]["used"])

    def test_final_weapon_allows_amazon_promotion(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d7", "P", "white")], white=[card("final-weapon")])
        self.assertIn({"type": "move", "from": "d7", "to": "d8", "promotion": "A"}, generate_actions(s))
        c = move(s, "d7", "d8", promotion="A")
        self.assertEqual(c.piece_at("d8").kind, "A")

    def test_synchronization_restricts_enemy_to_holder_colour_squares(self):
        s = state([("d4", "K", "white"), ("b2", "R", "white"), ("d8", "R", "black"), ("h8", "K", "black")], turn="black", white=[card("synchronization")])
        moves = _piece_moves(s, sq_to_i("d8"))
        self.assertNotIn({"type": "move", "from": "d8", "to": "d7"}, moves)
        self.assertIn({"type": "move", "from": "d8", "to": "d6"}, moves)

    def test_d4_blocks_enemy_arrival(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("d5", "R", "black")], turn="black", white=[card("d4")])
        self.assertNotIn({"type": "move", "from": "d5", "to": "d4"}, generate_actions(s))

    def test_killer_king_can_capture_king_along_rook_ray(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("killer-king")])
        self.assertIn({"type": "move", "from": "e1", "to": "e8", "special": "killer_king"}, generate_actions(s))

    def test_elephant_escape_spawns_two_alfil_pieces(self):
        s = state([("e1", "K", "white"), ("e8", "K", "black")], white=[card("elephant-escape")])
        add_acquired_card_effects(s)
        self.assertEqual(s.piece_at("a3").kind, "F"); self.assertEqual(s.piece_at("h3").kind, "F")
        self.assertIn({"type": "move", "from": "a3", "to": "c5"}, _piece_moves(s, sq_to_i("a3")))

    def test_long_en_passant_can_capture_nonadjacent_double_step_pawn(self):
        s = state([("a1", "K", "white"), ("h8", "K", "black"), ("h5", "P", "white"), ("b5", "P", "black")], white=[card("long-en-passant")], ep_square="b6")
        self.assertTrue(any(a.get("from") == "h5" and a.get("to") == "b6" and a.get("en_passant") for a in generate_actions(s)))
        c = move(s, "h5", "b6", special="long_en_passant")
        self.assertIsNone(c.piece_at("b5")); self.assertEqual(c.piece_at("b6").color, "white")


if __name__ == "__main__":
    unittest.main()
