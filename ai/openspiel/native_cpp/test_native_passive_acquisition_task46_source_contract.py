"""Task46 source-contract checks (not a substitute for Native runtime tests).

These checks pin the V19 inputs and ensure all ten Task46 passives are wired
into the Native acquisition and rule/event paths without reducing White Box's
V19 candidate support.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CPP = Path(__file__).with_name("augment_chess_v19_native_pieces.cc")
ENGINE = ROOT / "src" / "engine-v19-source.js"
CATALOG = ROOT / "src" / "data" / "card-catalog-v19.json"

TASK46_IDS = {
    "princess",
    "resolve",
    "vanguard",
    "thief",
    "proficiency",
    "long-en-passant",
    "wanted",
    "synchronization",
    "vigilance",
    "offering",
}
EXPECTED_ENGINE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"
EXPECTED_CATALOG_SHA256 = "2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _function_body(source: str, signature_pattern: str) -> str:
    matches = list(re.finditer(signature_pattern, source, re.MULTILINE))
    assert matches, f"C++ function not found: {signature_pattern}"
    match = matches[-1]
    start = source.find("{", match.end() - 1)
    assert start >= 0, f"function body missing: {signature_pattern}"
    depth = 0
    in_string = False
    escaped = False
    line_comment = False
    block_comment = False
    i = start
    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if char == "\n":
                line_comment = False
            i += 1
            continue
        if block_comment:
            if char == "*" and nxt == "/":
                block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == "/" and nxt == "/":
            line_comment = True
            i += 2
            continue
        if char == "/" and nxt == "*":
            block_comment = True
            i += 2
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : i + 1]
        i += 1
    raise AssertionError(f"unterminated C++ function: {signature_pattern}")


def _quoted_ids(text: str) -> set[str]:
    return set(re.findall(r'"([a-z0-9-]+)"', text))


def test_task46_pins_original_v19_engine_and_fixed_catalog() -> None:
    assert _sha256(ENGINE) == EXPECTED_ENGINE_SHA256
    assert _sha256(CATALOG) == EXPECTED_CATALOG_SHA256


def test_all_ten_task46_cards_are_enabled_v19_passives_and_in_acquisition_pipeline() -> None:
    cards = json.loads(CATALOG.read_text(encoding="utf-8"))
    by_id = {card["id"]: card for card in cards}
    assert len([c for c in cards if c.get("enabled") is True and c.get("activation") == "PASSIVE"]) == 95
    for card_id in TASK46_IDS:
        card = by_id[card_id]
        assert card["enabled"] is True
        assert card["activation"] == "PASSIVE"

    source = CPP.read_text(encoding="utf-8")
    implemented = _function_body(
        source, r"bool IsNativeImplementedPassive\(const std::string& card_id\)"
    )
    queued = _function_body(source, r"void Task38QueuePassiveAcquisitions\(Position& p\)")
    prepare = _function_body(source, r"void Task38PrepareNextPassiveAcquisition\(Position& p\)")
    assert TASK46_IDS <= _quoted_ids(implemented)
    assert TASK46_IDS <= _quoted_ids(queued)
    assert TASK46_IDS <= _quoted_ids(prepare)


def test_task46_random_acquisition_support_is_source_derived_and_uniform() -> None:
    source = CPP.read_text(encoding="utf-8")
    candidate_fn = _function_body(
        source,
        r"std::vector<int> Task41OwnIdentityCandidates\(const Position& p, int actor,",
    )
    wanted_candidates = _function_body(
        source, r"std::vector<int> Task46WantedCandidates\(const Position& p, int actor\)"
    )
    wanted_apply = _function_body(
        source,
        r"void Task46ApplyWanted\(Position& p, const PendingPassiveAcquisition& request, int square\)",
    )
    assert "CardIsRoyal(p, square) || CardIsKingRole(p, square)" in candidate_fn
    assert "CardIsRanged(p, square)" in wanted_candidates
    assert 'piece.attributes["wanted"]' in wanted_apply
    assert '"submerged"' in wanted_apply
    assert '"submergedSourceCardInstanceId"' in wanted_apply
    assert 'request.card_id == "princess" || request.card_id == "thief" ||' in source
    assert 'request.card_id == "wanted"' in source
    # No explicit outcome weights are installed for these source-uniform pools.
    chance_handler = _function_body(source, r"void Task38PrepareNextPassiveAcquisition\(Position& p\)")
    assert "chance.outcomes = candidates;" in chance_handler
    assert "chance.outcome_probabilities" not in chance_handler


def test_task46_movement_rules_are_connected_to_common_native_legality() -> None:
    source = CPP.read_text(encoding="utf-8")
    geometry = _function_body(
        source, r"bool GeometricallyLegal\(const Position& p, int actor, int from, int to,"
    )
    landing_gate = _function_body(
        source,
        r"bool Task39D4LandingAllowed\(const Position& p, int actor, int from,",
    )
    sync = _function_body(
        source,
        r"bool Task46SynchronizationAllowsImpl\(const Position& p, int actor,",
    )
    assert 'HasAppliedPassive(p, actor, "long-en-passant")' in geometry
    assert 'HasAppliedPassive(p, actor, "vanguard")' in geometry
    assert 'HasAppliedPassive(p, actor, "proficiency")' in geometry
    assert 'PrincessUsesDiagonalLeap(p,from)' in geometry
    assert 'type == "thief"' in geometry
    assert 'type == "offering"' in geometry
    assert "Task46SynchronizationAllows(p, actor, landing_cells)" in landing_gate
    assert "LargeFootprint(p, square)" in sync
    assert "landing_cells" in sync and "synchronized_color" in sync

    field_promotion = _function_body(
        source, r"std::vector<Move> EnumerateGeometryCore\(const Position& p, int actor\)"
    )
    assert 'HasAppliedPassive(geometry, actor, "long-en-passant")' in field_promotion
    assert "en_passant_capture" in field_promotion


def test_task46_resolve_vigilance_and_wanted_have_full_native_lifecycle_hooks() -> None:
    source = CPP.read_text(encoding="utf-8")
    removal_reactions = _function_body(
        source,
        r"void Task31RecordNewCardCaptureReactions\(Position& after, const Position& before,",
    )
    turn_boundary = _function_body(
        source, r"void Task31AdvanceTurnBoundary\(Position& p, int completed_actor\)"
    )
    move_transition = _function_body(
        source,
        r"Position ApplyGeometry\(const Position& p, const Move& m, int actor\)",
    )
    assert '"resolve-ready"' in removal_reactions
    assert '"resolve-spent"' in move_transition
    assert '"resolve-ready"' in turn_boundary
    assert '"vigilanceProtectionRemaining"' in removal_reactions
    assert '"vigilanceProtectionRemaining"' in turn_boundary
    assert '"wanted"' in turn_boundary and "Task31DispatchRemovalEvents" in turn_boundary
    assert '"undead-resurrection"' in turn_boundary  # source lifecycle exclusion guard


def test_offering_uses_highest_value_support_delayed_summon_and_common_removal_dispatch() -> None:
    source = CPP.read_text(encoding="utf-8")
    removal_candidates = _function_body(
        source,
        r"std::vector<int> Task46OfferingRemovalCandidatesImpl\(const Position& p, int owner\)",
    )
    spawn_candidates = _function_body(
        source,
        r"std::vector<int> Task46OfferingSpawnCandidatesImpl\(const Position& p, int owner\)",
    )
    prepare_chance = _function_body(
        source, r"void Task46PrepareOfferingChanceImpl\(Position& p\)"
    )
    apply_action = _function_body(source, r"void DoApplyAction\(Action action\) override")
    assert "best_value" in removal_candidates and "Task22MaterialValue" in removal_candidates
    assert "CardIsRoyal(p, square) || CardIsKingRole(p, square)" in removal_candidates
    assert "duePly" in prepare_chance and '"offering-summon"' in prepare_chance
    assert '"offering-removal"' in apply_action and '"offering-summon"' in apply_action
    assert "Task31DispatchRemovalEvents(next, before_victim_removal" in apply_action
    assert '"amazon"' in apply_action and '"freshNoCaptureUntilPly"' in apply_action


def test_white_box_keeps_the_full_v19_ninety_candidate_universe_and_fails_closed() -> None:
    source = CPP.read_text(encoding="utf-8")
    implemented = _function_body(
        source, r"bool IsNativeImplementedPassive\(const std::string& card_id\)"
    )
    white_box = _function_body(
        source, r"std::vector<std::string> Task45WhiteBoxCandidates\(const Position& p, int actor\)"
    )
    candidate_array = re.search(r"catalog_candidates\s*=\s*\{(.*?)\};", white_box, re.S)
    assert candidate_array is not None
    candidates = _quoted_ids(candidate_array.group(1))
    native = _quoted_ids(implemented)
    assert len(candidates) == 90
    assert len(candidates & native) == 90
    assert candidates <= native
    assert 'throw std::runtime_error("TASK45_WHITE_BOX_CANDIDATE_UNSUPPORTED:" + id)' in white_box
    assert "out.push_back(id);" in white_box


def test_task46_completion_accounting_excludes_unfinished_white_box_resolver() -> None:
    source = CPP.read_text(encoding="utf-8")
    implemented = _function_body(
        source, r"bool IsNativeImplementedPassive\(const std::string& card_id\)"
    )
    native = _quoted_ids(implemented)
    cards = json.loads(CATALOG.read_text(encoding="utf-8"))
    enabled_passives = {
        card["id"]
        for card in cards
        if card.get("enabled") is True and card.get("activation") == "PASSIVE"
    }
    # White Box is now complete: every one of its 90 fixed V19 candidates
    # has a Native implementation, and the resolver preserves uniform support.
    assert len(enabled_passives) == 95
    assert len(enabled_passives & native) == 95
    assert enabled_passives <= native
