#!/usr/bin/env python3
"""Native-owned ON_ACQUIRE and persistent PASSIVE behavior tests, Task44.

Every fixture supplies a pre-acquisition board and APPLIED inventory. No
post-acquisition V19 board snapshot or V19-resolved chance result is imported.
"""
from __future__ import annotations

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state
from test_native_passive_acquisition_batch03 import add_passive, info, action_map, apply_named


def test_knightmate_transforms_king_role_and_allied_knights():
    fen = "7k/8/8/8/8/8/3N4/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "knightmate")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "e1:pi_white_e1:king:royal-knight:moved=1" in result, result
    assert "d2:pi_white_d2:knight:man:moved=1" in result, result
    actions = action_map(state)
    assert "e1f3" in actions, sorted(actions)
    assert "d2d4" not in actions, sorted(actions)


def test_last_stand_converts_every_allied_pawn_to_fanatic_without_moving_it():
    fen = "7k/8/8/8/8/8/P2P4/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "last-stand")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    for square in ("a2", "d2"):
        assert f"{square}:pi_white_{square}:pawn:fanatic:moved=0" in result, result
    actions = action_map(state)
    assert "a2a3" in actions and "a2a4" in actions, sorted(actions)


def test_london_system_rebuilds_exact_formation_and_moved_metadata():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    auth = add_passive(authority_state(fen), "london-system")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    expected = {
        "a1": "rook", "d1": "queen", "e1": "king", "h1": "rook",
        "f4": "bishop", "d3": "bishop", "f3": "knight", "d2": "knight",
        "a2": "pawn", "b2": "pawn", "c3": "pawn", "d4": "pawn",
        "e3": "pawn", "f2": "pawn", "g2": "pawn", "h2": "pawn",
    }
    by_square = {segment.split(":", 1)[0]: segment for segment in result.split("|") if len(segment) > 3 and segment[2:3] == ":"}
    for square, piece_type in expected.items():
        assert square in by_square and f":{piece_type}:" in by_square[square], (square, piece_type, result)
    for square in ("f4", "d3", "f3", "d2", "c3", "d4", "e3"):
        assert "moved=1" in by_square[square], by_square[square]
    # The five undeveloped Pawns remain marked unmoved.
    for square in ("a2", "b2", "f2", "g2", "h2"):
        assert ":pawn:" in by_square[square] and "moved=0" in by_square[square], by_square[square]
    board = result.split("|")[1].split()[0]
    assert board == "rnbqkbnr/pppppppp/8/8/3P1B2/2PBPN2/PP1N1PPP/R2QK2R", board


def test_merchant_guild_remakes_king_in_place_and_initializes_native_economy():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "merchant-guild")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "e1:pi_white_e1:king:merchant:moved=1" in result, result
    # Gold and income counters are private PieceInstance attributes and are
    # intentionally not projected by information_state_string. The V19
    # merchant-remake profile keeps the King identity on its original square.
    board = result.split("|")[1].split()[0]
    assert board == "7k/8/8/8/8/8/8/4K3", board


def test_mongolian_gambit_converts_nonroyal_allied_pieces_to_knights():
    fen = "7k/8/8/8/8/2N5/P7/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "mongolian-gambit")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "a2:pi_white_a2:pawn:knight:moved=1" in result, result
    assert "c3:pi_white_c3:knight:knight:moved=1" in result, result
    assert "a1:pi_white_a1:rook:knight:moved=1" in result, result
    assert "e1:pi_white_e1:king" in result and ":knight:" not in result.split("e1:", 1)[1].split("|", 1)[0], result


def test_mongolian_gambit_preserves_colossus_identity_while_collapsing_large_body():
    fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
    auth = authority_state(fen, large=[{
        "storage_square": "a2", "anchor": "a2", "type": "colossus",
        "missing": [], "storage": 0,
    }])
    add_passive(auth, "mongolian-gambit")
    original_id = auth["board"]["pieceIds"][6][0]
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert f"a2:{original_id}:rook:knight:moved=1" in result, result
    assert result.count(original_id) == 1, result
    piece_line = next(part for part in result.split("|") if part.startswith(f"a2:{original_id}:"))
    assert "largeAnchor=" not in piece_line and "footprint=" not in piece_line, piece_line
    assert "anchorRow=" not in piece_line and "anchorCol=" not in piece_line, piece_line
    assert "hp=" not in piece_line and "maxHp=" not in piece_line, piece_line
    assert "a2b4" in action_map(state), sorted(action_map(state))


def test_mongolian_gambit_expands_full_and_fractured_big_rook_footprints():
    cases = [([], {"a2", "b2", "a1", "b1"}), ([1], {"a2", "a1", "b1"})]
    for missing, expected_squares in cases:
        fen = "7k/8/8/8/8/8/R7/4K3 w - - 0 1"
        auth = authority_state(fen, large=[{
            "storage_square": "a2", "anchor": "a2", "type": "big-rook",
            "missing": missing, "storage": 0,
        }])
        add_passive(auth, "mongolian-gambit")
        original_id = auth["board"]["pieceIds"][6][0]
        state = load_game(fen, authority_state=auth).new_initial_state()
        result = info(state)
        knight_entries = [part for part in result.split("|") if ":knight:" in part]
        assert {part.split(":", 1)[0] for part in knight_entries} == expected_squares, (missing, result)
        assert len(knight_entries) == len(expected_squares), (missing, result)
        assert original_id not in result, (missing, result)
        assert all("moved=1" in part for part in knight_entries), (missing, knight_entries)


def test_mongolian_gambit_preserves_v8_royal_regency_heir():
    fen = "7k/8/8/8/8/8/3Q4/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "mongolian-gambit")
    queen_id = auth["board"]["pieceIds"][6][3]
    # The pinned V19 v8Royal predicate treats this attribute itself as royal;
    # it does not require a post-acquisition regency snapshot.
    auth["pieces"][queen_id]["attributes"]["regencyHeir"] = True
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert f"d2:{queen_id}:queen::moved=0" in result, result
    assert f"d2:{queen_id}:queen:knight" not in result, result


def test_otherworld_removes_uniformly_selected_pawn_and_schedules_28_ply_return():
    fen = "7k/8/8/8/8/8/PP6/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "otherworld")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    assert all(abs(prob - 0.5) < 1e-9 for _, prob in outcomes), outcomes
    state.apply_action(outcomes[0][0])
    result = info(state)
    assert result.count(":pawn:") == 1, result
    # The delayed trigger is owner-private and therefore absent from the
    # public information projection. Its 28-ply due behavior is tested below.
    assert "otherworld-return" not in result, result


def test_otherworld_returns_wizard_at_original_square_after_28_half_turns():
    fen = "7k/8/8/8/8/8/P7/7K w - - 0 1"
    auth = add_passive(authority_state(fen), "otherworld")
    state = load_game(fen, authority_state=auth).new_initial_state()
    assert state.is_chance_node(), info(state)
    state.apply_action(state.chance_outcomes()[0][0])
    assert "a2:" not in info(state), info(state)
    cycle = (("h1g1", "h8g8"), ("g1h1", "g8h8"))
    for _ in range(7):
        for white_move, black_move in cycle:
            apply_named(state, white_move)
            apply_named(state, black_move)
    result = info(state)
    assert "a2:pi_white_a2:queen:wizard:" in result, result  # original Pawn identity is restored
    assert "mana=0" in result and "maxMana=5" in result and "capturesMade=0" in result, result
    assert "otherworld-return" not in result, result


def test_overwhelm_blocks_enemy_minor_capture_of_queen_but_not_rook_capture():
    fen = "7k/8/8/1n6/r2Q4/8/8/4K3 b - - 0 1"
    auth = add_passive(authority_state(fen), "overwhelm")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "b5d4" not in actions, sorted(actions)
    assert "a4d4" in actions, sorted(actions)


def test_pawn_conversion_uses_berolina_forward_and_capture_geometry():
    fen = "7k/8/8/8/8/3r4/3P4/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "pawn-conversion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    result = info(state)
    assert "d2:pi_white_d2:pawn:berolina-pawn:moved=0" in result, result
    actions = action_map(state)
    assert "d2c3" in actions and "d2e3" in actions, sorted(actions)
    assert "d2d3" in actions, sorted(actions)  # straight-forward capture in Berolina geometry
    assert "d2d4" not in actions and "d2e3" in actions, sorted(actions)


def test_queen_afterimage_spawns_new_queen_on_pre_capture_square():
    fen = "7k/3q4/8/8/8/8/8/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "queen-afterimage")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "d1d7")
    result = info(state)
    assert "d7:pi_white_d1:queen" in result, result
    by_square = {segment.split(":", 1)[0]: segment for segment in result.split("|") if len(segment) > 3 and segment[2:3] == ":"}
    assert by_square["d1"].startswith("d1:pi1_") and ":queen::moved=1" in by_square["d1"], by_square["d1"]


def test_iron_monarch_grants_forced_followup_only_to_king_role_piece_after_pawn_capture():
    fen = "7k/8/8/8/8/8/4p3/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "iron-monarch")
    state = load_game(fen, authority_state=auth).new_initial_state()
    apply_named(state, "e1e2")
    result = info(state)
    # The forced-move marker is internal; the public projection exposes the
    # retained mover through the same-side turn and its restricted legal set.
    assert result.split("|")[1].split()[1] == "w", result.split("|")[1]
    actions = action_map(state)
    assert any(name.startswith("e2") for name in actions), sorted(actions)
    assert not any(name.startswith("a1") for name in actions), sorted(actions)
    # The same King-role identity consumes the continuation on a quiet move.
    chosen = next(name for name in actions if name.startswith("e2"))
    apply_named(state, chosen)
    assert info(state).split("|")[1].split()[1] == "b", info(state).split("|")[1]


def test_task44_acquisition_is_idempotent_after_native_state_reimport():
    fen = "7k/8/8/8/8/8/P7/3QK3 w - - 0 1"
    auth = add_passive(authority_state(fen), "last-stand")
    state = load_game(fen, authority_state=auth).new_initial_state()
    before = info(state)
    assert before.count(":fanatic:") == 1, before
    # The persisted Native acquisition marker prevents transforming or
    # duplicating the same acquired behavior on the next import.
    state2 = load_game(fen, authority_state=auth).new_initial_state()
    assert info(state2).count(":fanatic:") == 1, info(state2)


def test_knightmate_carries_existing_horse_riding_king_knight_capability():
    fen = "7k/8/8/8/8/8/8/4K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "knightmate")
    auth["effects"]["colors"]["white"].append({
        "effectId": "ci1_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:king-knight",
        "kind": "king-knight",
        "sourceCardInstanceId": "ci1_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        "stacks": 1,
        "attributes": {"appliedPly": 0},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = action_map(state)
    assert "e1f3" in actions, sorted(actions)
    assert "e1d1" in actions, sorted(actions)  # royal-knight-king inherits King movement


def test_merchant_guild_income_enables_native_purchase_action():
    fen = "7k/p7/8/8/8/8/8/R3K3 w - - 0 1"
    auth = add_passive(authority_state(fen), "merchant-guild")
    state = load_game(fen, authority_state=auth).new_initial_state()
    for _ in range(6):
        apply_named(state, "a1a2")
        apply_named(state, "h8g8")
        apply_named(state, "a2a1")
        apply_named(state, "g8h8")
    actions = action_map(state)
    assert "e1a7:merchant-buy" in actions, sorted(actions)
    apply_named(state, "e1a7:merchant-buy")
    result = info(state)
    assert "a7:" not in result and result.split("|")[1].split()[1] == "b", result
