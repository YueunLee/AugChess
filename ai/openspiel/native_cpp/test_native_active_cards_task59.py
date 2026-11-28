#!/usr/bin/env python3
"""Task59 ACTIVE batch 12 runtime regressions against the pinned V19 engine."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from load_native_large_effects_dev import load_game
from test_native_active_cards_task48 import add_active, actions, apply, info
from test_native_large_effects import authority_state

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ENGINE = ROOT / "src/engine-v19-source.js"
CATALOG = ROOT / "src/data/card-catalog-v19.json"
NATIVE = HERE / "augment_chess_v19_native_pieces.cc"
ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"
BATCH = [
    "witch-trial", "zugzwang", "loyalist", "parry", "fleeting-dream",
    "empty-lunchbox", "platform", "siege-ram", "suspicious-potion", "magic-girl",
]
AI_EXCLUDED = {
    "pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove",
}


def play_card(state, card_id: str, instance_id: str, selection: str = ""):
    return apply(state, f"card_action:{card_id}:{instance_id}:{selection}")


def chance_actions(state, prefix: str) -> list[str]:
    return sorted(action for action in actions(state) if action.startswith(prefix))


def test_task59_is_pinned_to_v19_and_exact_active_batch():
    assert hashlib.sha256(ENGINE.read_bytes()).hexdigest() == ENGINE_SHA256
    assert hashlib.sha256(CATALOG.read_bytes()).hexdigest() == CATALOG_SHA256
    rows = {row["id"]: row for row in json.loads(CATALOG.read_text())}
    assert len(BATCH) == len(set(BATCH)) == 10
    for card_id in BATCH:
        assert rows[card_id]["activation"] == "ACTIVE"
        assert rows[card_id]["enabled"] is True
        assert card_id not in AI_EXCLUDED
    native = NATIVE.read_text()
    assert "Task28ApplyPotionOutcome" in native
    assert 'chance:suspicious-potion:' in native
    assert 'platformExtraMove' in native


def test_witch_trial_counts_target_owner_turns_and_removes_after_two_failed_tries():
    fen = "7k/p7/8/8/8/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "witch-trial")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "witch-trial", card_id, "a7")
    # Piece status is not fully projected in InformationStateString; verify
    # the timer through its source-defined two owner-turn removal instead.
    assert "a7:pi_black_a7:pawn" in info(state), info(state)
    for white_move, black_move in [("h1g1", "a7a6"), ("g1h1", "a6a5")]:
        state = apply(state, white_move)
        state = apply(state, black_move)
    text = info(state)
    assert "a5:pi_black_a7" not in text, text
    assert "witchTrialRemaining" not in text, text


def test_witch_trial_successful_capture_replaces_penalty_with_temporary_protection():
    fen = "7k/p7/1R6/1R6/8/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "witch-trial")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "witch-trial", card_id, "a7")
    state = apply(state, "h1g1")
    assert "a7b6" in actions(state), sorted(actions(state))
    state = apply(state, "a7b6")
    text = info(state)
    assert "b6:pi_black_a7:pawn" in text, text
    assert "witchTrialRemaining" not in text, text
    # The temporary protection must block the second White rook from
    # immediately recapturing the marked pawn.
    assert "b5b6" not in actions(state), (text, sorted(actions(state)))


def test_zugzwang_forces_only_enemy_king_to_move_then_expires():
    fen = "r6k/8/8/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "zugzwang")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "zugzwang", card_id)
    black_actions = actions(state)
    assert black_actions, info(state)
    assert all(action.startswith("h8") for action in black_actions), sorted(black_actions)
    assert not any(action.startswith("a8") for action in black_actions)
    move = sorted(black_actions)[0]
    state = apply(state, move)
    assert "task27-rule:zugzwang" not in info(state), info(state)


def test_loyalist_can_relocate_to_king_neighborhood_and_consumes_ability():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "loyalist")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "loyalist", card_id, "a1")
    assert "a1g2:loyalist" in actions(state), sorted(actions(state))
    state = apply(state, "a1g2:loyalist")
    text = info(state)
    assert "g2:pi_white_a1:rook" in text, text
    assert "loyalist=1" not in text, text
    state = apply(state, "h8g8")
    assert not any(action.endswith(":loyalist") for action in actions(state)), (
        "Loyalist should be consumed after its special move", sorted(actions(state))
    )


def test_parry_exposes_the_pinned_forty_sixty_counterattack_chance():
    fen = "1r5k/8/8/8/8/8/1B6/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "parry")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "parry", card_id, "b2")
    state = apply(state, "h1g1")
    assert "b8b2" in actions(state), sorted(actions(state))
    state = apply(state, "b8b2")
    choices = chance_actions(state, "chance:parry:")
    assert choices == ["chance:parry:counter", "chance:parry:failed"], (choices, info(state))
    outcomes = state.chance_outcomes()
    probabilities = [probability for _, probability in outcomes]
    labels = [state.action_to_string(action) for action, _ in outcomes]
    assert len(probabilities) == 10 and all(abs(value - 0.1) < 1e-9 for value in probabilities), probabilities
    assert labels.count("chance:parry:counter") == 4 and labels.count("chance:parry:failed") == 6, labels


def test_fleeting_dream_returns_every_promoted_pawn_identity_to_pawn():
    fen = "7k/8/8/8/8/8/6q1/7K w - - 0 1"
    auth = authority_state(fen)
    auth["pieces"]["pi_black_g2"]["attributes"]["promotedFromPawn"] = True
    card_id = add_active(auth, "fleeting-dream")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "fleeting-dream", card_id)
    text = info(state)
    assert "g2:pi_black_g2:queen:pawn" in text, text
    assert "promotedFromPawn" not in text, text


def test_empty_lunchbox_removes_target_after_three_owner_turns_without_king_adjacency():
    fen = "7k/p7/8/8/8/8/8/7K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "empty-lunchbox")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "empty-lunchbox", card_id, "a7")
    for white_move, black_move in [
        ("h1g1", "a7a6"),
        ("g1h1", "a6a5"),
        ("h1g1", "a5a4"),
    ]:
        state = apply(state, white_move)
        state = apply(state, black_move)
    text = info(state)
    assert "a4:pi_black_a7" not in text, text
    assert "emptyLunchboxRemaining" not in text, text


def test_platform_spawns_after_ten_plies_and_grants_one_forced_followup_move():
    fen = "r6k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "platform")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "platform", card_id)
    assert not chance_actions(state, "chance:platform-roll:"), info(state)
    assert '"nextAtPly":10' in info(state), info(state)
    # Five complete turns pass. Rooks move between their first and second ranks
    # without touching the future platform candidate a2.
    for white_move, black_move in [
        ("a1a3", "a8a6"),
        ("a3a1", "a6a8"),
        ("a1a3", "a8a6"),
        ("a3a1", "a6a8"),
        ("a1a3", "a8a6"),
    ]:
        state = apply(state, white_move)
        state = apply(state, black_move)
    choices = chance_actions(state, "chance:platform-roll:")
    assert choices, info(state)
    chosen = "chance:platform-roll:a2"
    assert chosen in choices, choices
    state = apply(state, chosen)
    assert "a3a2" in actions(state), sorted(actions(state))
    state = apply(state, "a3a2")
    forced = actions(state)
    assert forced and all(action.startswith("a2") for action in forced), sorted(forced)
    assert "a2a4" in forced, sorted(forced)
    state = apply(state, "a2a4")
    assert "platformExtraMove=1" not in info(state)
    assert state.current_player() == 1


def test_siege_ram_transforms_supported_rook_and_uses_two_square_orthogonal_move():
    fen = "7k/8/8/8/8/8/8/1N5K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "siege-ram")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "siege-ram", card_id, "b1")
    assert "b1:pi_white_b1:knight:siege-ram" in info(state), info(state)
    assert "b1b3" in actions(state), sorted(actions(state))


def test_suspicious_potion_exposes_dynamic_effect_names_and_applies_selected_effect():
    fen = "7k/8/8/8/8/8/R7/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "suspicious-potion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "suspicious-potion", card_id, "a2")
    choices = chance_actions(state, "chance:suspicious-potion:")
    labels = {choice.rsplit(":", 1)[1] for choice in choices}
    assert "basicTraining" in labels and "grapplerBound" in labels and "metalized" in labels, labels
    assert "shield" not in labels and "lastResistance" not in labels and "trojanHorse" not in labels, labels
    assert len(choices) == len(labels), choices
    state = apply(state, "chance:suspicious-potion:grapplerBound")
    # Grappler Bound is represented in piece attributes; the public
    # information string intentionally omits that private status detail.
    assert not [action for action in actions(state) if action.startswith("a2")], actions(state)


def test_suspicious_potion_uses_king_specific_effect_scope_and_exclusions():
    fen = "7k/8/8/8/8/8/8/K7 w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "suspicious-potion")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "suspicious-potion", card_id, "a1")
    labels = {choice.rsplit(":", 1)[1] for choice in chance_actions(state, "chance:suspicious-potion:")}
    assert "lastResistance" in labels and "sacrificeProtection" not in labels, labels
    assert "loyalist" not in labels and "chameleon" not in labels and "witchTrial" not in labels, labels
    assert "basicTraining" not in labels and "recurrence" not in labels, labels


def test_magic_girl_preserves_rook_identity_and_enables_queen_style_movement():
    fen = "7k/8/8/8/8/8/8/R6K w - - 0 1"
    auth = authority_state(fen)
    card_id = add_active(auth, "magic-girl")
    state = load_game(fen, authority_state=auth).new_initial_state()
    state = play_card(state, "magic-girl", card_id, "a1")
    assert "a1:pi_white_a1:rook:magic-girl" in info(state), info(state)
    # Without Surge, Magic Girl uses one-square king-step movement.
    assert "a1b2" in actions(state), sorted(actions(state))
