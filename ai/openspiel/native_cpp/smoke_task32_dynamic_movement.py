#!/usr/bin/env python3
"""Focused Task 32 implementation smoke tests; not exhaustive V19 differential tests."""
from __future__ import annotations
import copy
from load_native_large_effects_dev import load_game
from test_native_large_effects import authority_state

HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"

def add_card(authority, card_id, instance="ci_task32"):
    authority["profile"]["catalogHash"] = HASH
    authority["rng"]["commitment"] = "A" * 43
    authority["inventories"]["white"] = [{
        "cardId": card_id, "cardInstanceId": instance, "status": "AVAILABLE",
        "usesRemaining": 1, "acquiredPhase": "MIDDLE",
        "attributes": {"developerGranted": True}
    }]
    return authority

def amap(state):
    return {state.action_to_string(a): a for a in state.legal_actions()}


def board_has_identity(info, piece_id):
    return any(
        len(part) > 3 and part[0] in "abcdefgh" and part[1] in "12345678" and
        part[2] == ":" and part.split(":", 2)[1] == piece_id
        for part in info.split("|")
    )

def card_action(state, card_id, instance, squares):
    choices = ",".join(squares)
    needle = f"card_action:{card_id}:{instance}:{choices}"
    actions = amap(state)
    assert needle in actions, (needle, [x for x in actions if x.startswith("card_action:")])
    return actions[needle]

def test_grappler_pull():
    fen = "r6k/8/8/8/8/8/8/QN5K w - - 0 1"
    auth = add_card(authority_state(fen), "grappler")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(card_action(state, "grappler", "ci_task32", ["a1", "b1"]))
    info = state.information_state_string(0)
    assert "a1:pi_white_a1:queen:grappler" in info, info
    moves = amap(state)
    assert "a1a8:grappler-pull" in moves, [x for x in moves if "grappler" in x]
    state.apply_action(moves["a1a8:grappler-pull"])
    info = state.information_state_string(1)
    assert "a2:pi_black_h8" not in info  # King remains at h8, no collateral capture.
    assert "a2:pi_white_a1:queen:grappler" in info or "a1:pi_white_a1:queen:grappler" in info
    assert "a8:pi_black_a8" not in info
    assert "a2:pi_black_a8:rook" in info, info
    black_moves = amap(state)
    king_move = next((key for key in black_moves if key.startswith("h8") and key[2:4] in {"g8", "g7", "h7"}), None)
    assert king_move is not None, [x for x in black_moves if x.startswith("h8")]
    state.apply_action(black_moves[king_move])
    assert not any(key.startswith("a1") for key in amap(state)), [x for x in amap(state) if x.startswith("a1")]
    return {"Grappler": "queen transformed to Grappler; distant enemy pulled to adjacent cell; binding blocks Grappler's next move"}

def test_trickster_choice():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_card(authority_state(fen), "trickster")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(card_action(state, "trickster", "ci_task32", ["a1"]))
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 59, len(outcomes)
    assert all(abs(probability - 1.0 / 59.0) < 1e-12 for _, probability in outcomes), outcomes
    selected = state.action_to_string(outcomes[0][0])
    assert selected == "chance:trickster-ability:queen", selected
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node()
    movement = [x for x in amap(state) if x.startswith("a1")]
    assert "a1a2" in movement and "a1b1" in movement, movement
    return {"Trickster": f"explicit initial ability chance with {len(outcomes)} outcomes; selected Queen movement is active"}

def test_parrot_copies_last_movement():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_card(authority_state(fen), "parrot")
    auth["effects"]["colors"]["white"].append({
        "effectId": "fx1_" + "B" * 43, "kind": "internal-last-movement",
        "sourceCardInstanceId": None, "stacks": 1,
        "attributes": {"movement": {"type": "rook"}}
    })
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(card_action(state, "parrot", "ci_task32", ["a1"]))
    moves = [x for x in amap(state) if x.startswith("a1")]
    assert "a1a8" in moves and "a1h1" not in moves, moves

    # A later allied Bishop move replaces the side-level memory. Once the
    # opponent moves, Parrot must generate Bishop rather than Rook geometry.
    dynamic_fen = "7k/8/8/8/8/8/8/R1B4K w - - 0 1"
    dynamic_auth = add_card(authority_state(dynamic_fen), "parrot", "ci_parrot_dynamic")
    dynamic_auth["effects"]["colors"]["white"].append({
        "effectId": "fx1_" + "C" * 43, "kind": "internal-last-movement",
        "sourceCardInstanceId": None, "stacks": 1,
        "attributes": {"movement": {"type": "rook"}}
    })
    dynamic = load_game(dynamic_fen, authority_state=dynamic_auth).new_initial_state()
    dynamic.apply_action(card_action(dynamic, "parrot", "ci_parrot_dynamic", ["a1"]))
    white_moves = amap(dynamic)
    assert "c1d2" in white_moves
    dynamic.apply_action(white_moves["c1d2"])
    black_moves = amap(dynamic)
    king = next(x for x in black_moves if x.startswith("h8g8"))
    dynamic.apply_action(black_moves[king])
    parrot_moves = [x for x in amap(dynamic) if x.startswith("a1")]
    assert "a1b2" in parrot_moves and "a1a2" not in parrot_moves, parrot_moves
    return {"Parrot": "copies the side's stored movement; allied moves update the memory; no arbitrary fallback"}

def test_don_quixote_choice_and_windmill_rampage():
    # No Windmill: the automatic start-of-turn Knight move becomes a chance node.
    fen = "7k/8/8/8/3q4/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    auth["profile"]["catalogHash"] = HASH
    auth["rng"]["commitment"] = "C" * 43
    auth["pieces"]["pi_black_d4"]["typeOverride"] = "don-quixote"
    game = load_game(fen, authority_state=auth)
    state = game.new_initial_state()
    white_move = next((x for x in amap(state) if x.startswith("a1b1")), None)
    assert white_move is not None
    state.apply_action(amap(state)[white_move])
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) >= 4, len(outcomes)
    assert abs(sum(probability for _, probability in outcomes) - 1.0) < 1e-12, outcomes
    assert all(abs(probability - 1.0 / len(outcomes)) < 1e-12 for _, probability in outcomes), outcomes
    selected = state.action_to_string(outcomes[0][0])
    assert selected.startswith("chance:don-quixote:"), selected
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node() and state.current_player() == 1
    selected_square = selected.rsplit(":", 1)[1]
    assert f"{selected_square}:pi_black_d4:queen:don-quixote" in state.information_state_string(1)

    # Windmill present: Don Quixote automatically rampages to and removes it.
    rampage_fen = "7k/8/4B3/8/3q4/8/8/K7 w - - 0 1"
    rampage_auth = authority_state(rampage_fen)
    rampage_auth["profile"]["catalogHash"] = HASH
    rampage_auth["rng"]["commitment"] = "D" * 43
    rampage_auth["pieces"]["pi_black_d4"]["typeOverride"] = "don-quixote"
    rampage_auth["pieces"]["pi_white_e6"]["typeOverride"] = "windmill"
    rampage_auth["pieces"]["pi_white_e6"]["attributes"]["windmillMode"] = "bishop"
    state2 = load_game(rampage_fen, authority_state=rampage_auth).new_initial_state()
    state2.apply_action(amap(state2)[next(x for x in amap(state2) if x.startswith("a1b1"))])
    assert not state2.is_chance_node() and state2.current_player() == 1, state2
    info2 = state2.information_state_string(1)
    assert board_has_identity(info2, "pi_black_d4") and not board_has_identity(info2, "pi_white_e6"), info2
    assert '"pieceId":"pi_white_e6"' in info2, "removed Windmill identity must remain in V19 capture history"

    # Two Windmills exercise the global shortest-route planner rather than a
    # single-target special case. Both victim identities must be removed.
    multi_fen = "7k/8/4B3/8/3q4/8/2B5/K7 w - - 0 1"
    multi_auth = authority_state(multi_fen)
    multi_auth["profile"]["catalogHash"] = HASH
    multi_auth["rng"]["commitment"] = "E" * 43
    multi_auth["pieces"]["pi_black_d4"]["typeOverride"] = "don-quixote"
    for piece_id in ("pi_white_e6", "pi_white_c2"):
        multi_auth["pieces"][piece_id]["typeOverride"] = "windmill"
        multi_auth["pieces"][piece_id]["attributes"]["windmillMode"] = "bishop"
    state3 = load_game(multi_fen, authority_state=multi_auth).new_initial_state()
    moves3 = amap(state3)
    state3.apply_action(moves3[next(x for x in moves3 if x.startswith("a1b1"))])
    assert not state3.is_chance_node() and state3.current_player() == 1, state3
    info3 = state3.information_state_string(1)
    assert board_has_identity(info3, "pi_black_d4")
    assert not board_has_identity(info3, "pi_white_e6") and not board_has_identity(info3, "pi_white_c2"), info3
    assert '"pieceId":"pi_white_e6"' in info3 and '"pieceId":"pi_white_c2"' in info3, info3
    return {"Don Quixote": "turn-start Knight chance plus one- and two-Windmill Rampage/removal execute"}

def test_trickster_grappler_and_don_quixote_abilities():
    # A Trickster with the Grappler movement ability must use the pull action,
    # not an ordinary Queen capture.
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = add_card(authority_state(fen), "trickster", "ci_trickster_grappler")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state.apply_action(card_action(state, "trickster", "ci_trickster_grappler", ["a1"]))
    outcomes = {state.action_to_string(a): a for a, _ in state.chance_outcomes()}
    choice = "chance:trickster-ability:grappler"
    assert choice in outcomes, list(outcomes)[:10]
    state.apply_action(outcomes[choice])
    moves = amap(state)
    assert "a1a8:grappler-pull" in moves, [x for x in moves if x.startswith("a1")]
    state.apply_action(moves["a1a8:grappler-pull"])
    info = state.information_state_string(1)
    assert "a2:pi_black_a8:rook" in info and "a1:pi_white_a1:rook:trickster" in info, info

    # A Trickster with Don Quixote ability participates in automatic turn-start
    # movement, despite retaining the physical Trickster identity.
    fen2 = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth2 = add_card(authority_state(fen2), "trickster", "ci_trickster_donq")
    state2 = load_game(fen2, authority_state=auth2).new_initial_state()
    state2.apply_action(card_action(state2, "trickster", "ci_trickster_donq", ["a1"]))
    outcomes2 = {state2.action_to_string(a): a for a, _ in state2.chance_outcomes()}
    chosen = "chance:trickster-ability:don-quixote"
    assert chosen in outcomes2
    state2.apply_action(outcomes2[chosen])
    white_actions = amap(state2)
    state2.apply_action(white_actions[next(x for x in white_actions if x.startswith("h1g1"))])
    black_actions = amap(state2)
    state2.apply_action(black_actions[next(x for x in black_actions if x.startswith("h8g8"))])
    assert state2.is_chance_node(), state2
    assert "pendingChance=don-quixote-choice" in state2.information_state_string(0)

    # With a Windmill target, a Trickster-Don Quixote rerolls after each
    # rampage step; selecting Queen ends the automatic rampage immediately.
    fen3 = "7k/8/4B3/8/8/8/8/R6K w - - 0 1"
    auth3 = add_card(authority_state(fen3), "trickster", "ci_trickster_reroll")
    auth3["rng"]["commitment"] = "F" * 43
    auth3["pieces"]["pi_white_e6"]["typeOverride"] = "windmill"
    auth3["pieces"]["pi_white_e6"]["attributes"]["windmillMode"] = "bishop"
    state3 = load_game(fen3, authority_state=auth3).new_initial_state()
    state3.apply_action(card_action(state3, "trickster", "ci_trickster_reroll", ["a1"]))
    outcomes3 = {state3.action_to_string(a): a for a, _ in state3.chance_outcomes()}
    state3.apply_action(outcomes3["chance:trickster-ability:don-quixote"])
    white_actions3 = amap(state3)
    state3.apply_action(white_actions3[next(x for x in white_actions3 if x.startswith("h1g1"))])
    black_actions3 = amap(state3)
    state3.apply_action(black_actions3[next(x for x in black_actions3 if x.startswith("h8g8"))])
    assert state3.is_chance_node(), state3
    info3 = state3.information_state_string(0)
    assert "pendingChance=trickster-rampage-reroll" in info3, info3
    reroll_outcomes = state3.chance_outcomes()
    assert len(reroll_outcomes) == 59, reroll_outcomes
    assert all(abs(probability - 1.0 / 59.0) < 1e-12 for _, probability in reroll_outcomes), reroll_outcomes
    reroll = {state3.action_to_string(a): a for a, _ in reroll_outcomes}
    assert "chance:trickster-rampage-reroll:queen" in reroll, list(reroll)[:10]
    state3.apply_action(reroll["chance:trickster-rampage-reroll:queen"])
    info_after = state3.information_state_string(0)
    assert not state3.is_chance_node() and "tricksterMoveType" not in info_after, info_after
    assert "pi_white_e6" in info_after, info_after
    return {"Trickster ability inheritance": "Grappler pull and Don Quixote automatic turn-start/rampage reroll are active"}


def test_parry_response():
    fen = "7k/8/8/8/1p6/8/1R6/7K w - - 0 1"
    auth = authority_state(fen)
    auth["profile"]["catalogHash"] = HASH
    auth["rng"]["commitment"] = "A" * 43
    victim_id = "pi_black_b4"
    auth["pieces"][victim_id]["statuses"] = ["parry"]
    auth["pieces"][victim_id]["attributes"]["parryChance"] = 0.4
    state = load_game(fen, authority_state=auth).new_initial_state()
    actions = amap(state)
    assert "b2b4" in actions, [x for x in actions if x.startswith("b2")]
    state.apply_action(actions["b2b4"])
    assert state.is_chance_node(), state
    outcomes = state.chance_outcomes()
    assert len(outcomes) == 10, len(outcomes)
    assert all(abs(probability - 0.1) < 1e-12 for _, probability in outcomes), outcomes
    state.apply_action(outcomes[0][0])
    assert not state.is_chance_node()
    info = state.information_state_string(1)
    # A direct-capture Parry defender stays on the capture destination, which
    # the attacker would otherwise have occupied (not the attacker's origin).
    assert board_has_identity(info, "pi_black_b4") and not board_has_identity(info, "pi_white_b2"), info
    assert '"pieceId":"pi_white_b2"' in info, "removed attacker must remain in capture history"
    assert state.current_player() == 1

    # The six failure outcomes must resume the original capture unchanged.
    failed = load_game(fen, authority_state=auth).new_initial_state()
    failed.apply_action(amap(failed)["b2b4"])
    assert failed.is_chance_node()
    failed.apply_action(failed.chance_outcomes()[4][0])
    failed_info = failed.information_state_string(1)
    assert not failed.is_chance_node() and board_has_identity(failed_info, "pi_white_b2"), failed_info
    assert not board_has_identity(failed_info, "pi_black_b4") and failed.current_player() == 1
    assert '"pieceId":"pi_black_b4"' in failed_info

    # En passant has distinct contact and landing cells. On Parry success the
    # defender must be relocated from d5 to the attacker's d6 landing square.
    ep_fen = "7k/8/8/3pP3/8/8/8/7K w - d6 0 1"
    ep_auth = authority_state(ep_fen)
    ep_auth["rng"]["commitment"] = "G" * 43
    ep_auth["pieces"]["pi_black_d5"]["statuses"] = ["parry"]
    ep_auth["pieces"]["pi_black_d5"]["attributes"]["parryChance"] = 0.4
    ep = load_game(ep_fen, authority_state=ep_auth).new_initial_state()
    ep_actions = amap(ep)
    assert "e5d6" in ep_actions, [x for x in ep_actions if x.startswith("e5")]
    ep.apply_action(ep_actions["e5d6"])
    assert ep.is_chance_node()
    ep.apply_action(ep.chance_outcomes()[0][0])
    ep_info = ep.information_state_string(1)
    assert board_has_identity(ep_info, "pi_black_d5") and not board_has_identity(ep_info, "pi_white_e5"), ep_info
    assert '"pieceId":"pi_white_e5"' in ep_info
    return {"Parry": "10 equiprobable outcomes; 4/10 preserve defender at attacker landing square (including En passant), 6/10 resume capture"}

def main():
    results = [test_grappler_pull(), test_trickster_choice(), test_parrot_copies_last_movement(),
               test_trickster_grappler_and_don_quixote_abilities(),
               test_don_quixote_choice_and_windmill_rampage(), test_parry_response()]
    for item in results: print(item)
    print("Task 32 focused transition smoke: PASS")

if __name__ == "__main__": main()
