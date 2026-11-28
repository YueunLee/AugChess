#!/usr/bin/env python3
"""Focused Task 34 smoke tests for identity-preserving multi-position pieces.

These tests are intended to run after build_native_large_effects_dev.sh in the
pinned OpenSpiel 2.0.2 / CPython environment. They are implementation smokes,
not an exhaustive V19 differential suite.
"""
from __future__ import annotations

from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"

def amap(state):
    return {state.action_to_string(a): a for a in state.legal_actions()}


def add_card(auth, card_id, instance):
    auth["profile"]["catalogHash"] = HASH
    auth["rng"]["commitment"] = "A" * 43
    auth["inventories"]["white"].append({
        "cardId": card_id,
        "cardInstanceId": instance,
        "status": "AVAILABLE",
        "usesRemaining": 1,
        "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return auth


def use_card(state, card_id, instance):
    key = f"card_action:{card_id}:{instance}:"
    actions = amap(state)
    assert key in actions, (key, [x for x in actions if x.startswith("card_action:")])
    state.apply_action(actions[key])


def install_quantum_branch(auth, piece_id, alternate, source="schrodinger-pawns", capture_lock=1):
    piece = auth["pieces"][piece_id]
    if "quantum" not in piece["statuses"]:
        piece["statuses"].append("quantum")
    piece["attributes"].update({
        "quantumSquare": alternate,
        "multiPositionSquares": [alternate],
        "quantumFirstObservationFails": True,
        "quantumNoCaptureUntilPly": capture_lock,
        "quantumSource": source,
    })
    return auth


def test_quantum_mechanics_uses_legal_alternate_support():
    fen = "7k/8/8/8/8/8/2P5/4K3 w - - 0 1"
    auth = add_card(authority_state(fen), "quantum-mechanics", "ci1_" + "Q" * 43)
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "quantum-mechanics", "ci1_" + "Q" * 43)
    assert not state.is_chance_node(), state
    actions = amap(state)
    assert "c2c3" in actions, [x for x in actions if x.startswith("c2")]
    state.apply_action(actions["c2c3"])
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert outcomes, outcomes
    assert abs(sum(probability for _, probability in outcomes) - 1.0) < 1e-9, outcomes
    labels = [state.action_to_string(action) for action, _ in outcomes]
    assert all(label.startswith("chance:quantum:") for label in labels), labels
    # V19-compatible distributional semantics are preserved; this project
    # does not require reproducing V19's hidden seed or internal random stream.
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node(), state
    info = state.information_state_string(0)
    assert ":quantum=1" in info, info
    assert ":multiPositions=" in info, info
    assert ":quantumFirstObservationFails=1" in info, info
    assert len(state.information_state_tensor(0)) == 36501
    opponent_view = state.information_state_string(1)
    assert opponent_view.count("pi_white_c2") == 1, opponent_view
    assert ":quantum=1" not in opponent_view, opponent_view
    # The formatter retains a stable empty field, but the hidden source value
    # must not be projected to the opponent.
    assert ":quantumSource=quantum-mechanics" not in opponent_view, opponent_view
    assert ":quantumSource=schrodinger-pawns" not in opponent_view, opponent_view
    assert ":quantumFirstObservationFails=1" not in opponent_view, opponent_view
    assert ":multiPositions=c2," not in opponent_view and ":multiPositions=c3," not in opponent_view, opponent_view
    opponent_tensor = state.information_state_tensor(1)
    white_pawn_channel = 0  # PieceChannel('P') in the fixed native base alphabet.
    assert sum(opponent_tensor[sq * 174 + white_pawn_channel] for sq in range(64)) == 1.0, opponent_tensor
    return {"Quantum Mechanics": f"{len(outcomes)} legal alternate destination(s), normalized chance, forced first-observation illusion, one opponent-projected branch and expanded tensor"}


def test_schrodinger_pawns_sequential_identity_and_forced_first_illusion():
    # c4 has a free backward square c3. The black pawn at b4 is positioned to
    # exercise the branch after the no-capture lock expires in a later turn.
    fen = "7k/8/8/8/1pP5/8/8/4K3 w - - 0 1"
    auth = add_card(authority_state(fen), "schrodinger-pawns", "ci1_" + "S" * 43)
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "schrodinger-pawns", "ci1_" + "S" * 43)
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 1, outcomes
    assert abs(outcomes[0][1] - 1.0) < 1e-9, outcomes
    state.apply_action(outcomes[0][0])
    info = state.information_state_string(0)
    assert "pi_white_c4" in info and ":multiPositions=c3," in info, info
    assert ":quantumFirstObservationFails=1" in info, info
    assert ":quantumCaptureLockUntil=" in info, info
    # The alternate square is occupancy of the same PieceId, not a second ID.
    assert info.count("c4:pi_white_c4:") == 1, info
    assert len(state.information_state_tensor(0)) == 36501
    return {"Schrodinger's Pawns": "sequential without-replacement chance creates a virtual alternate branch under the original pieceId; first observation is forced illusion"}


def test_alias_move_materializes_the_same_piece_identity():
    fen = "7k/8/8/8/1pP5/8/8/4K3 w - - 0 1"
    auth = authority_state(fen)
    piece = auth["pieces"]["pi_white_c4"]
    piece["statuses"].append("quantum")
    piece["attributes"].update({
        "quantumSquare": "c3",
        "multiPositionSquares": ["c3"],
        "quantumFirstObservationFails": True,
        "quantumSource": "schrodinger-pawns",
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "c3b4" in actions, [x for x in actions if x.startswith("c3")]
    state.apply_action(actions["c3b4"])
    info = state.information_state_string(1)
    assert "b4:pi_white_c4:pawn" in info, info
    assert "quantumSource=schrodinger-pawns" not in info, info
    assert "c4:pi_white_c4:pawn" not in info, info
    assert not state.is_chance_node(), state
    return {"Alias move": "move from an alternate location materializes and moves the original identity; no duplicate PieceInstance is created"}


def test_quantum_first_observation_pawn_vacated_move_preserves_capture_lock():
    # The black Pawn attacks whichever branch is projected to the opponent.
    # On the forced first illusion, V19 permits the Pawn to move to the vacated
    # branch without capturing the hidden identity.
    # Import the post-card branch with Black already to move. The lock is
    # intentionally live so the collapse path must preserve it for White.
    fen = "7k/8/8/8/2pP4/8/8/7K b - - 0 1"
    auth = install_quantum_branch(authority_state(fen), "pi_white_d4", "d3")
    state = load_game(fen, authority_state=auth).new_initial_state()
    black_actions = amap(state)
    attack = next((uci for uci in ("c4d3", "c4d4") if uci in black_actions), None)
    assert attack is not None, [x for x in black_actions if x.startswith("c4")]
    state.apply_action(black_actions[attack])
    assert state.is_chance_node(), state
    observations = state.chance_outcomes()
    assert len(observations) == 1, observations
    assert state.action_to_string(observations[0][0]) == "chance:quantum-observation:illusion"
    state.apply_action(observations[0][0])
    white_view = state.information_state_string(0)
    assert white_view.count("pi_white_d4") == 1, white_view
    assert ":quantum=1" not in white_view, white_view
    assert ":quantumCaptureLockUntil=1" in white_view, white_view
    black_view = state.information_state_string(1)
    observed_square = attack[2:4]
    assert f"{observed_square}:pi_black_c4:pawn" in black_view, black_view
    assert state.current_player() == 0, state
    return {"Quantum observation": "first-observation illusion performs the V19 vacated-Pawn move without capture; Schrödinger capture lock survives collapse"}


def test_quantum_first_observation_nonpawn_capture_is_rejected():
    # A Rook sees one projected branch, but the forced illusion is not a
    # universal capture bypass. V19 rejects this non-Pawn attack and retains
    # the same actor/turn and still-quantum target for a different action.
    fen = "3r3k/8/8/8/3P4/8/8/7K b - - 0 1"
    auth = install_quantum_branch(authority_state(fen), "pi_white_d4", "d3")
    state = load_game(fen, authority_state=auth).new_initial_state()
    black_actions = amap(state)
    attack = next((uci for uci in ("d8d3", "d8d4") if uci in black_actions), None)
    assert attack is not None, [x for x in black_actions if x.startswith("d8")]
    state.apply_action(black_actions[attack])
    assert state.is_chance_node(), state
    observation = state.chance_outcomes()
    assert len(observation) == 1, observation
    assert state.action_to_string(observation[0][0]) == "chance:quantum-observation:illusion"
    state.apply_action(observation[0][0])
    assert not state.is_chance_node(), state
    assert state.current_player() == 1, state
    owner_view = state.information_state_string(0)
    assert ":quantum=1" in owner_view and ":quantumFirstObservationFails=1" in owner_view, owner_view
    assert "d8:pi_black_d8:rook" in owner_view, owner_view
    return {"Non-Pawn illusion": "failed non-Pawn capture returns to the same actor without collapsing or consuming the quantum target"}


def test_schrodinger_sequential_without_replacement():
    fen = "7k/8/8/8/2P2P2/8/8/4K3 w - - 0 1"
    auth = add_card(authority_state(fen), "schrodinger-pawns", "ci1_" + "T" * 43)
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "schrodinger-pawns", "ci1_" + "T" * 43)
    assert state.is_chance_node(), state
    first = state.chance_outcomes()
    assert len(first) == 2, first
    assert all(abs(probability - 0.5) < 1e-12 for _, probability in first), first
    first_labels = [state.action_to_string(action) for action, _ in first]
    assert all(label.startswith("chance:schrodinger-pawn:") for label in first_labels), first_labels
    state.apply_action(first[0][0])
    assert state.is_chance_node(), state
    second = state.chance_outcomes()
    assert len(second) == 1 and abs(second[0][1] - 1.0) < 1e-12, second
    state.apply_action(second[0][0])
    info = state.information_state_string(0)
    assert ":multiPositions=c3," in info and ":multiPositions=f3," in info, info
    assert info.count("pi_white_c4") == 1 and info.count("pi_white_f4") == 1, info
    assert not state.is_chance_node(), state
    return {"Schrodinger sequential support": "two initial Pawn candidates become one remaining candidate after without-replacement selection; both original identities retained"}


def test_quantum_observation_70_30_distribution():
    fen = "8/7k/8/8/2pP4/8/8/7K b - - 0 1"
    auth = authority_state(fen)
    piece = auth["pieces"]["pi_white_d4"]
    piece["statuses"].append("quantum")
    piece["attributes"].update({
        "quantumSquare": "d3", "multiPositionSquares": ["d3"],
        "quantumFirstObservationFails": False, "quantumNoCaptureUntilPly": 0,
        "quantumSource": "quantum-mechanics",
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    attack = next((uci for uci in ("c4d3", "c4d4") if uci in amap(state)), None)
    assert attack is not None, [x for x in amap(state) if x.startswith("c4")]
    state.apply_action(amap(state)[attack])
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 2, outcomes
    probs = [probability for _, probability in outcomes]
    assert abs(probs[0] - 0.7) < 1e-12 and abs(probs[1] - 0.3) < 1e-12, outcomes
    labels = [state.action_to_string(action) for action, _ in outcomes]
    assert len(set(labels)) == 2, labels
    return {"Quantum observation distribution": "non-forced first observation exposes source 7/10 actual and 3/10 illusion outcomes"}

def test_omega_3x3_footprint_import_and_observation():
    fen = "7k/8/8/8/8/3R4/8/7K w - - 0 1"
    auth = authority_state(fen)
    piece = auth["pieces"]["pi_white_d3"]
    piece["typeOverride"] = "colossus"
    piece["attributes"].update({
        "omegaChesstron": True,
        "largeAnchor": "d3",
        "anchorRow": 5,
        "anchorCol": 3,
        "largeStorageCell": 0,
        "largeFootprint": ["d3", "e3", "f3", "d2", "e2", "f2", "d1", "e1", "f1"],
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    info = state.information_state_string(0)
    assert "d3:pi_white_d3:rook:omega-chesstron" in info, info
    assert "footprint=d3,e3,f3,d2,e2,f2,d1,e1,f1," in info, info
    assert info.count("pi_white_d3") == 1, info
    assert len(state.information_state_tensor(0)) == 36501
    actions = amap(state)
    omega_moves = [label for label in actions if label.endswith(":omega-chesstron")]
    assert "d3d4:omega-chesstron" in omega_moves, omega_moves
    state.apply_action(actions["d3d4:omega-chesstron"])
    moved = state.information_state_string(0)
    assert "d4:pi_white_d3:rook:omega-chesstron" in moved, moved
    assert "footprint=d4,e4,f4,d3,e3,f3,d2,e2,f2," in moved, moved
    return {"Omega footprint": "3x3 cardinal dash moves one identity and updates all nine footprint cells"}


def main():
    results = [
        test_quantum_mechanics_uses_legal_alternate_support(),
        test_schrodinger_pawns_sequential_identity_and_forced_first_illusion(),
        test_alias_move_materializes_the_same_piece_identity(),
        test_quantum_first_observation_pawn_vacated_move_preserves_capture_lock(),
        test_quantum_first_observation_nonpawn_capture_is_rejected(),
        test_schrodinger_sequential_without_replacement(),
        test_quantum_observation_70_30_distribution(),
        test_omega_3x3_footprint_import_and_observation(),
    ]
    for result in results:
        print(result)
    print("Task 34 focused transition smoke: PASS")


if __name__ == "__main__":
    main()
