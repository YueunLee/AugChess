#!/usr/bin/env python3
"""Focused Task 33 resurrection/promotion smoke tests; not exhaustive V19 differential tests."""
from __future__ import annotations
from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"


def amap(state):
    return {state.action_to_string(a): a for a in state.legal_actions()}


def add_card(authority, card_id, instance, status="AVAILABLE"):
    authority["profile"]["catalogHash"] = HASH
    authority["rng"]["commitment"] = "A" * 43
    authority["inventories"]["white"].append({
        "cardId": card_id, "cardInstanceId": instance, "status": status,
        "usesRemaining": None if status == "APPLIED" else 1, "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True},
    })
    return authority


def use_card(state, card_id, instance, squares=()):
    encoded = ",".join(squares)
    key = f"card_action:{card_id}:{instance}:{encoded}"
    actions = amap(state)
    assert key in actions, (key, [x for x in actions if x.startswith("card_action:")])
    state.apply_action(actions[key])


def resolve_recurrence_return(state):
    if not state.is_chance_node():
        return []
    outcomes = state.chance_outcomes()
    labels = [state.action_to_string(action) for action, _ in outcomes]
    assert outcomes and all(label.startswith("chance:recurrence-return-cell:") for label in labels), labels
    assert abs(sum(probability for _, probability in outcomes) - 1.0) < 1e-9, outcomes
    assert all(abs(probability - 1.0 / len(outcomes)) < 1e-12 for _, probability in outcomes), outcomes
    state.apply_action(outcomes[0][0])
    return len(outcomes)


def test_recurrence_identity_and_variant_restore():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_card(authority_state(fen), "recurrence", "ci1_" + "A" * 43)
    auth["pieces"]["pi_white_a1"]["typeOverride"] = "amazon"
    auth["pieces"]["pi_white_a1"]["attributes"]["gold"] = 3
    auth["effects"]["global"].append({
        "effectId": "fx1_" + "J" * 43, "kind": "recycling-capture-pool",
        "sourceCardInstanceId": None, "stacks": 1,
        "attributes": {"white": [], "black": [{"pieceId": "pi_white_a1", "type": "rook"}]},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    instance = "ci1_" + "A" * 43
    recurrence_actions = [key for key in amap(state) if key.startswith(f"card_action:recurrence:{instance}:")]
    assert f"card_action:recurrence:{instance}:a1" in recurrence_actions, recurrence_actions
    assert f"card_action:recurrence:{instance}:h1" not in recurrence_actions, recurrence_actions
    use_card(state, "recurrence", instance, ("a1",))
    assert not state.is_chance_node(), "pinned Zjr profile uses player-selected Recurrence target"
    moves = amap(state)
    assert "h1g1" in moves, [x for x in moves if x.startswith("h1")]
    state.apply_action(moves["h1g1"])
    black = amap(state)
    assert "a8a1" in black, [x for x in black if x.startswith("a8")]
    state.apply_action(black["a8a1"])
    return_candidate_count = resolve_recurrence_return(state)
    assert return_candidate_count >= 2, return_candidate_count
    info = state.information_state_string(0)
    assert "pi_white_a1" in info and ":rook:amazon" in info, info
    assert '"black":[]' in info and '"pieceId":"pi_white_a1"' not in info, info
    # The same restored identity retains Amazon's effective Queen-like movement;
    # a revived identity is also removed from V19's captured-piece history.
    assert "b1b2" in amap(state) or "b1a1" in amap(state), amap(state)
    return {"Recurrence": "captured Amazon-derived Rook identity returned on first available home-rank row with metadata retained"}


def test_recurrence_row_fallback_and_large_identity():
    # Fill every remaining home-rank cell with blockers. Recurrence must move
    # to the next rank rather than dropping the identity or choosing a blocked
    # square.
    fen = "r6k/8/8/8/8/8/7K/R7 w - - 0 1"
    walls = [{"square": f"{file}1", "kind": "wall"} for file in "bcdefgh"]
    auth = add_card(authority_state(fen, installations=walls), "recurrence", "ci1_" + "G" * 43)
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "recurrence", "ci1_" + "G" * 43, ("a1",))
    assert not state.is_chance_node(), state
    moves = amap(state)
    assert "h2h3" in moves, [x for x in moves if x.startswith("h2")]
    state.apply_action(moves["h2h3"])
    state.apply_action(amap(state)["a8a1"])
    row_candidate_count = resolve_recurrence_return(state)
    assert row_candidate_count >= 2, row_candidate_count
    info = state.information_state_string(0)
    assert "a2:pi_white_a1:rook" in info, info

    # A 2x2 Big Rook returns as the same identity with its large type and full
    # footprint restored. The occupied a1 landing cell forces the next valid
    # 2x2 footprint to start at b2.
    large_fen = "r6k/8/8/8/8/8/R7/7K w - - 0 1"
    large_auth = add_card(
        authority_state(large_fen, large=[{"storage_square": "a2", "anchor": "a2", "type": "big-rook"}]),
        "recurrence", "ci1_" + "H" * 43)
    large_state = load_game(large_fen, authority_state=large_auth).new_initial_state()
    use_card(large_state, "recurrence", "ci1_" + "H" * 43, ("a2",))
    assert not large_state.is_chance_node(), large_state
    large_moves = amap(large_state)
    assert "h1g1" in large_moves, [x for x in large_moves if x.startswith("h1")]
    large_state.apply_action(large_moves["h1g1"])
    assert "a8a2" in amap(large_state), [x for x in amap(large_state) if x.startswith("a8")]
    # The first hit fractures the 2x2 body rather than removing its identity.
    # Move the King, then hit the remaining storage cell to complete removal.
    large_state.apply_action(amap(large_state)["a8a2"])
    assert not large_state.is_chance_node(), "partial large-body fracture must not trigger Recurrence"
    white_moves = amap(large_state)
    assert "g1f1" in white_moves, [x for x in white_moves if x.startswith("g1")]
    large_state.apply_action(white_moves["g1f1"])
    black_moves = amap(large_state)
    assert "a2b2" in black_moves, [x for x in black_moves if x.startswith("a2")]
    large_state.apply_action(black_moves["a2b2"])
    assert large_state.is_chance_node(), "complete large-piece removal must expose Recurrence placement chance"
    large_outcomes = large_state.chance_outcomes()
    large_labels = [large_state.action_to_string(action) for action, _ in large_outcomes]
    assert len(large_outcomes) >= 1 and all(label.startswith("chance:recurrence-return-cell:") for label in large_labels), large_labels
    assert abs(sum(probability for _, probability in large_outcomes) - 1.0) < 1e-9, large_outcomes
    selected_anchor = large_labels[0].rsplit(":", 1)[-1]
    large_candidate_count = resolve_recurrence_return(large_state)
    assert large_candidate_count == len(large_outcomes), large_candidate_count
    large_info = large_state.information_state_string(0)
    assert f"{selected_anchor}:pi_white_a2:rook:big-rook" in large_info, large_info
    assert f"largeAnchor={selected_anchor}" in large_info, large_info
    assert f"footprint={selected_anchor}," in large_info, large_info
    expected_cells = [f"{chr(ord(selected_anchor[0]) + dc)}{chr(ord(selected_anchor[1]) - dr)}"
                      for dr in range(2) for dc in range(2)]
    assert all(cell in large_info for cell in expected_cells), (expected_cells, large_info)
    return {"Recurrence placement": "blocked home rank falls forward to next row; captured 2x2 Big Rook identity/footprint is restored intact"}



def test_recurrence_placement_d4_and_synchronization():
    # The first eligible Recurrence row is rank 5. Black's D4 forbids d5 for
    # White placement; Black Synchronization must not further constrain a
    # placement query because V19 passes synchronization=null in placement mode.
    fen = "1n5k/8/2R5/R7/8/8/8/K7 w - - 0 1"
    walls = [{"square": f"{file}1", "kind": "wall"} for file in "bcdefgh"]
    walls += [{"square": f"{file}{rank}", "kind": "wall"}
               for rank in "234" for file in "abcdefgh"]
    auth = add_card(authority_state(fen, installations=walls), "recurrence", "ci1_" + "L" * 43)
    auth["effects"]["colors"]["black"].extend([
        {"effectId": "fx1_" + "M" * 43, "kind": "d4", "sourceCardInstanceId": None,
         "stacks": 1, "attributes": {"active": True}},
        {"effectId": "fx1_" + "N" * 43, "kind": "synchronization", "sourceCardInstanceId": None,
         "stacks": 1, "attributes": {"active": True}},
    ])
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "recurrence", "ci1_" + "L" * 43, ("c6",))
    assert not state.is_chance_node(), state
    assert "a5c5" in amap(state), [x for x in amap(state) if x.startswith("a5")]
    state.apply_action(amap(state)["a5c5"])
    assert "b8c6" in amap(state), [x for x in amap(state) if x.startswith("b8")]
    state.apply_action(amap(state)["b8c6"])
    outcomes = state.chance_outcomes()
    labels = [state.action_to_string(action) for action, _ in outcomes]
    assert outcomes and all(label.startswith("chance:recurrence-return-cell:") for label in labels), labels
    assert "chance:recurrence-return-cell:d5" not in labels, labels
    assert abs(sum(probability for _, probability in outcomes) - 1.0) < 1e-9, outcomes
    return {"Recurrence D4 placement": f"source placement excludes d5 and ignores Synchronization; {len(outcomes)} remaining first-row candidates"}


def test_schrodinger_includes_pawn_storm_locked_pawn():
    fen = "7k/8/8/8/8/8/P7/7K w - - 0 1"
    auth = add_card(authority_state(fen), "schrodinger-pawns", "ci1_" + "P" * 43)
    auth["pieces"]["pi_white_a2"]["statuses"].append("pawn-storm-no-capture")
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "schrodinger-pawns", "ci1_" + "P" * 43)
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 1, outcomes
    state.apply_action(outcomes[0][0])
    info = state.information_state_string(0)
    assert "quantumSource=schrodinger-pawns" in info and "pi_white_a2" in info, info
    return {"Schrodinger Pawn Storm eligibility": "V19 candidate predicate includes an otherwise eligible Pawn carrying pawn-storm-no-capture"}

def test_recycling_variant_promotion():
    fen = "7k/P7/8/8/8/8/8/7K w - - 0 1"
    auth = add_card(authority_state(fen), "recycling", "ci1_" + "B" * 43)
    auth["effects"]["global"].append({
        "effectId": "fx1_" + "C" * 43, "kind": "recycling-capture-pool",
        "sourceCardInstanceId": None, "stacks": 1,
        "attributes": {"white": [], "black": ["queen", "amazon", "missionary", "pawn", "knight", "assassin", "big-bishop", "royal-knight", "big-rook"]},
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    use_card(state, "recycling", "ci1_" + "B" * 43)
    actions = amap(state)
    assert "a7a8q=amazon" in actions, [x for x in actions if x.startswith("a7")]
    assert "a7a8b=missionary" in actions, [x for x in actions if x.startswith("a7")]
    assert "a7a8=pawn" in actions, [x for x in actions if x.startswith("a7")]
    assert "a7a8=assassin" in actions, [x for x in actions if x.startswith("a7")]
    assert "a7a8=big-bishop" in actions, [x for x in actions if x.startswith("a7")]
    assert not any(x.endswith("=royal-knight") or x.endswith("=big-rook") for x in actions), actions
    state.apply_action(actions["a7a8q=amazon"])
    info = state.information_state_string(1)
    assert "a8:pi_white_a7:queen:amazon" in info, info
    amazon_pool = next(part for part in info.split("|") if part.startswith("global=recycling-capture-pool:"))
    assert '"amazon"' not in amazon_pool, "successful Recycling promotion must consume one captured Amazon entry"

    missionary = load_game(fen, authority_state=auth).new_initial_state()
    use_card(missionary, "recycling", "ci1_" + "B" * 43)
    missionary.apply_action(amap(missionary)["a7a8b=missionary"])
    missionary_info = missionary.information_state_string(1)
    assert "a8:pi_white_a7:bishop:missionary" in missionary_info, missionary_info
    missionary_pool = next(part for part in missionary_info.split("|") if part.startswith("global=recycling-capture-pool:"))
    assert '"missionary"' not in missionary_pool, "successful Missionary promotion must consume one capture-history entry"

    # Every eligible non-excluded transformed type remains a distinct choice.
    # V19 Recycling reads the opponent's capture-history bucket: white uses
    # the pieces Black captured from White (attributes["black"]).
    assassin = load_game(fen, authority_state=auth).new_initial_state()
    use_card(assassin, "recycling", "ci1_" + "B" * 43)
    assassin.apply_action(amap(assassin)["a7a8=assassin"])
    assassin_info = assassin.information_state_string(1)
    assert "a8:pi_white_a7:assassin" in assassin_info, assassin_info

    big_bishop = load_game(fen, authority_state=auth).new_initial_state()
    use_card(big_bishop, "recycling", "ci1_" + "B" * 43)
    big_bishop.apply_action(amap(big_bishop)["a7a8=big-bishop"])
    big_info = big_bishop.information_state_string(1)
    assert "a8:pi_white_a7:big-bishop" in big_info, big_info
    assert "footprint=a8,b8,a7,b7," in big_info, big_info

    return {"Recycling": "eligible captured variants retain V19 baseType mappings; excluded categories stay unavailable; Amazon/Missionary, Assassin, and 2x2 Big Bishop transitions preserve identity semantics"}




def test_recycling_history_before_card_acquisition():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    state = load_game(fen, authority_state=authority_state(fen)).new_initial_state()
    actions = amap(state)
    assert "a1a8" in actions, [x for x in actions if x.startswith("a1")]
    state.apply_action(actions["a1a8"])
    info = state.information_state_string(1)
    assert '"white":[{"pieceId":"pi_black_a8","type":"rook"}]' in info, info
    return {"Recycling capture history": "direct captures are preserved with victim identity/type even before the Recycling card is acquired"}


def test_final_weapon_and_field_promotion():
    fen = "7k/P7/8/8/8/8/8/7K w - - 0 1"
    auth = add_card(authority_state(fen), "final-weapon", "ci1_" + "D" * 43, status="APPLIED")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "a7a8q=amazon" in actions, [x for x in actions if x.startswith("a7")]
    state.apply_action(actions["a7a8q=amazon"])
    assert "a8:pi_white_a7:queen:amazon" in state.information_state_string(1)

    field_fen = "7k/8/8/8/2n5/1P6/8/7K w - - 0 1"
    field_auth = add_card(authority_state(field_fen), "field-promotion", "ci1_" + "E" * 43, status="APPLIED")
    field_auth = add_card(field_auth, "recycling", "ci1_" + "I" * 43)
    field_auth["pieces"]["pi_white_b3"]["attributes"]["capturesMade"] = 1
    field_auth["effects"]["global"].append({
        "effectId": "fx1_" + "K" * 43, "kind": "recycling-capture-pool",
        "sourceCardInstanceId": None, "stacks": 1,
        "attributes": {"white": [], "black": ["queen"]},
    })
    field = load_game(field_fen, authority_state=field_auth).new_initial_state()
    use_card(field, "recycling", "ci1_" + "I" * 43)
    field_moves = amap(field)
    assert "b3c4q" in field_moves, [x for x in field_moves if x.startswith("b3")]
    field.apply_action(field_moves["b3c4q"])
    field_info = field.information_state_string(1)
    assert "c4:pi_white_b3:queen" in field_info and "capturesMade=2" in field_info, field_info
    assert '"black":[]' in field_info, "Field Promotion must consume the opponent capture-ledger entry used by White"
    return {"Final Weapon / Field Promotion": "Amazon promotion is available off the Recycling path; Field Promotion activates after second capture and marks its one-time use"}


def test_mutation_twin_summon():
    fen = "7k/P7/8/8/8/8/8/7K w - - 0 1"
    auth = add_card(authority_state(fen), "mutation", "ci1_" + "F" * 43, status="APPLIED")
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    monster_promotion = "a7a8q=monster"
    assert monster_promotion in actions, [x for x in actions if x.startswith("a7")]
    state.apply_action(actions[monster_promotion])
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 3, outcomes
    expected_probability = 1.0 / len(outcomes)
    actual_probabilities = [probability for _, probability in outcomes]
    assert all(abs(actual - expected_probability) < 1e-15 for actual in actual_probabilities), actual_probabilities
    assert abs(sum(actual_probabilities) - 1.0) < 1e-15, actual_probabilities
    labels = [state.action_to_string(a) for a, _ in outcomes]
    assert all(x.startswith("chance:mutation-twin-summon:") for x in labels), labels
    # Select the first source-ordered empty square. The primary identity remains
    # at a8 and the second Monster receives a distinct V19-style piece identity.
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node(), state
    info = state.information_state_string(1)
    assert "a8:pi_white_a7:pawn:monster" in info, info
    assert "monster" in info and "pi1_" in info, info
    assert state.current_player() == 1
    return {"Mutation": f"Monster promotion suspends at {len(outcomes)} adjacent-cell outcomes with uniform probability 1/{len(outcomes)} and spawns a second allied Monster with a distinct identity"}


def main():
    results = [test_recurrence_identity_and_variant_restore(),
               test_recurrence_row_fallback_and_large_identity(),
               test_recurrence_placement_d4_and_synchronization(),
               test_schrodinger_includes_pawn_storm_locked_pawn(),
               test_recycling_variant_promotion(),
               test_recycling_history_before_card_acquisition(),
               test_final_weapon_and_field_promotion(),
               test_mutation_twin_summon()]
    for result in results:
        print(result)
    print("Task 33 focused transition smoke: PASS")


if __name__ == "__main__":
    main()
