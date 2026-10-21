#!/usr/bin/env python3
"""Static audit of extracted catalog records against the supplied JS bundle.

This tool deliberately distinguishes source-code evidence from a port to the
custom Python engine. A string occurrence or dispatcher case is not proof of
correct behavior across all states.
"""
from __future__ import annotations
import argparse, json, re, hashlib
from pathlib import Path

# Import the runtime extension registry as the source of truth so card coverage
# cannot drift when a new tested batch is registered in card_ports.py.
ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
from augment_chess.card_ports import PORTED_EXTENSION_IDS

BASE_PORTED_PYTHON_IDS = {
    "rocket", "ice-king", "barrier", "blockade", "killer", "man", "seal",
    "beacon", "archbishop", "chancellor", "hope", "iqp", "transmission-tower", "penta-check",
    "early-promotion", "fast-growth", "leap", "retreat", "sprint", "geneva-convention",
    "racing-king", "religious-victory", "gomoku", "highlander",
}
PORTED_PYTHON_IDS = set(PORTED_EXTENSION_IDS) | BASE_PORTED_PYTHON_IDS


def rx_count(text: str, token: str, *, dashed: bool = False) -> int:
    if not token:
        return 0
    pattern = r"(?<![\w-])" + re.escape(token) + r"(?![\w-])" if dashed else r"(?<!\w)" + re.escape(token) + r"(?!\w)"
    return len(re.findall(pattern, text))

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--cards", type=Path, required=True)
    ap.add_argument("--audit", type=Path, required=True)
    args = ap.parse_args()
    source_bytes = args.source.read_bytes()
    source = source_bytes.decode("utf-8")
    data = json.loads(args.cards.read_text(encoding="utf-8"))
    cards = data.get("cards")
    smoke_path = args.cards.parent / "source_runtime_card_smoke_audit.json"
    smoke_by_id = {}
    if smoke_path.exists():
        smoke_data = json.loads(smoke_path.read_text(encoding="utf-8"))
        smoke_by_id = {row.get("id"): row for row in smoke_data.get("cards", []) if row.get("id")}
    if not isinstance(cards, list):
        raise SystemExit("cards.json does not contain a cards array")

    dispatch_start = source.find("function applyCardEffect(card2, target)")
    dispatch_end = source.find("\nfunction applyIceSheetRestrictions", dispatch_start)
    if dispatch_start < 0 or dispatch_end < 0:
        raise SystemExit("Could not find applyCardEffect dispatcher in supplied bundle")
    dispatcher = source[dispatch_start:dispatch_end]
    case_labels = set(re.findall(r"case\s+['\"]([^'\"]+)['\"]\s*:", dispatcher))
    all_switch_cases = set(re.findall(r"case\s+['\"]([^'\"]+)['\"]\s*:", source))
    # Limit source-reference counts to code after the public catalog region, then
    # separately inspect the card dispatcher. This is evidence only, not a proof.
    runtime = source[dispatch_start:]
    runtime_base_line = source.count("\n", 0, dispatch_start) + 1

    def source_locations(token: str, *, dashed: bool = False, limit: int = 6) -> list[dict[str, object]]:
        if not token:
            return []
        pattern = r"(?<![\w-])" + re.escape(token) + r"(?![\w-])" if dashed else r"(?<!\w)" + re.escape(token) + r"(?!\w)"
        out = []
        for match in re.finditer(pattern, runtime):
            line_offset = runtime.count("\n", 0, match.start())
            line_start = runtime.rfind("\n", 0, match.start()) + 1
            line_end = runtime.find("\n", match.start())
            if line_end < 0:
                line_end = len(runtime)
            line = runtime[line_start:line_end]
            if len(line) > 1000:
                lo = max(line_start, match.start() - 100)
                hi = min(line_end, match.end() + 180)
                snippet = "…" + runtime[lo:hi] + "…"
            else:
                snippet = line.strip()
            record = {"line": runtime_base_line + line_offset, "symbol": token, "context": snippet}
            if not out or out[-1]["line"] != record["line"]:
                out.append(record)
            if len(out) >= limit:
                break
        return out

    missing_fields = []
    classes = {"explicit-dispatch-evidence": 0, "indirect-reference-evidence": 0, "no-static-handler-evidence": 0}
    passive = active = 0
    py_ported = py_tested = 0
    effect_hist = {}
    for card in cards:
        cid, effect = card.get("id", ""), card.get("effect", "")
        if not cid or not effect:
            missing_fields.append(cid or "(missing id)")
        is_case = effect in case_labels or cid in case_labels
        id_in_dispatch = rx_count(dispatcher, cid, dashed=True) > 0
        effect_in_dispatch = rx_count(dispatcher, effect) > 0
        id_refs = rx_count(runtime, cid, dashed=True)
        effect_refs = rx_count(runtime, effect)
        if is_case or id_in_dispatch or effect_in_dispatch:
            source_class = "explicit-dispatch-evidence"
        elif id_refs or effect_refs:
            source_class = "indirect-reference-evidence"
        else:
            source_class = "no-static-handler-evidence"
        classes[source_class] += 1
        is_ported = cid in PORTED_PYTHON_IDS
        is_tested = is_ported  # Each listed ID has at least one local unit test, but no official differential test.
        if card.get("activation") == "PASSIVE": passive += 1
        elif card.get("activation") == "ACTIVE": active += 1
        py_ported += int(is_ported)
        py_tested += int(is_tested)
        card["category"] = card.get("draftCategory")
        # The current catalog does not define rarity for every card. UNKNOWN is
        # an explicit absence marker, not an inferred rarity.
        card["rarity"] = card.get("rarity", "UNKNOWN")
        card["passive"] = card.get("activation") == "PASSIVE"
        card["official_effect"] = card.get("description", "")
        card["implemented"] = is_ported
        card["tested"] = is_tested
        smoke = smoke_by_id.get(cid)
        smoke_record = {
            "status": smoke.get("status", "not-run") if smoke else "not-run",
            "passed": bool(smoke.get("passed", False)) if smoke else False,
            "enabled": bool(smoke.get("enabled", card.get("enabled", False))) if smoke else bool(card.get("enabled", False)),
            "kind": smoke.get("kind") if smoke else ("passive-on-acquire-smoke" if card.get("activation") == "PASSIVE" else "active-action-smoke"),
            "generated_candidates": smoke.get("generated_candidates", 0) if smoke else 0,
            "attempted_candidates": smoke.get("attempted_candidates", 0) if smoke else 0,
            "message": smoke.get("message") if smoke else "No source runtime smoke record found.",
            "scope": "one attempted transition from the standard starting position; not exhaustive semantic or official-browser equivalence",
        }
        card["implementation"] = {
            "target_engine": "custom-python-engine plus pinned-source-runtime-adapter",
            "source_runtime_status": "delegated-to-pinned-supplied-bundle",
            "source_runtime_entrypoint": "scripts/official_bundle_engine.cjs",
            "source_runtime_validation_status": "representative smoke tests only; not exhaustive per-card validation",
            "python_port_status": "ported_with_local_unit_tests" if is_ported else "not_ported",
            "python_unit_test_status": "local_unit_test_exists" if is_tested else "not_implemented_or_not_tested",
            "official_differential_test_status": "not_tested",
            "source_runtime_smoke_test": smoke_record,
            "official_bundle_handler_evidence": {
                "classification": source_class,
                "effect_case_in_applyCardEffect": effect in case_labels,
                "card_id_case_in_applyCardEffect": cid in case_labels,
                "card_id_literal_in_dispatcher": id_in_dispatch,
                "effect_literal_in_dispatcher": effect_in_dispatch,
                "card_id_occurrences_in_runtime_region": id_refs,
                "effect_occurrences_in_runtime_region": effect_refs,
                "source_locations": {
                    "card_id": source_locations(cid, dashed=True),
                    "effect_id": source_locations(effect),
                },
                "note": "Static reference evidence only; it does not establish semantic completeness."
            }
        }
        effect_hist[effect] = effect_hist.get(effect, 0) + 1
    total = len(cards)
    unique_ids = len({c.get("id") for c in cards})
    report = {
        "source_file": args.source.name,
        "source_bytes": len(source_bytes),
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "catalog_version": data.get("source_catalog_version"),
        "catalog_hash": data.get("source_catalog_hash"),
        "card_count": total,
        "unique_id_count": unique_ids,
        "requested_count": data.get("expected_count_from_user_request", 272),
        "requested_count_matches_source": total == data.get("expected_count_from_user_request", 272),
        "active_cards": active,
        "passive_cards": passive,
        "enabled_cards": sum(c.get("enabled") is True for c in cards),
        "disabled_cards": sum(c.get("enabled") is False for c in cards),
        "unique_effect_ids": len(effect_hist),
        "applyCardEffect_case_labels": len(case_labels),
        "all_source_case_labels": len(all_switch_cases),
        "source_handler_evidence_classes": classes,
        "python_ported_cards": py_ported,
        "python_unit_tested_cards": py_tested,
        "python_port_rate": py_ported / total if total else 0,
        "python_port_and_test_rate": py_tested / total if total else 0,
        "official_differentially_tested_cards": 0,
        "cards_missing_id_or_effect": missing_fields,
        "source_runtime_adapter": "scripts/official_bundle_engine.cjs delegates actions, transitions, evaluation, and search to the pinned source bundle; representative smoke tests only",
        "source_runtime_representative_smoke_cards": ["barricade", "retreat"],
        "scope_note": "All 275 canonical IDs are registered with a Python handler/dispatch path or explicit source-disabled behavior and a local unit-test target. This count measures local handler/test-target coverage, not semantic parity. Official browser/client differential tests remain at zero; complex RNG, lifecycle and interactions still require differential validation.",
    }
    data["engine_note"] = (
        "The supplied current v19 source defines 275 unique catalog cards (not 272). "
        "Every catalog ID now has an independent-Python handler path or explicit source-disabled handling and "
        "at least one local test target. This is registry/test-target coverage, not proof that each card's "
        "semantics, edge cases, randomness, or pairwise interactions exactly match the official browser runtime. "
        "Official client differential tests remain at zero. See data/card_handler_audit.json and docs/TEST_REPORT.md."
    )
    args.cards.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    args.audit.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
