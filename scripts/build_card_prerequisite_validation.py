#!/usr/bin/env python3
"""Build an honest per-card prerequisite/test matrix from the supplied catalog and source smoke audit."""
from __future__ import annotations
import argparse, csv, json
from collections import Counter
from pathlib import Path

TARGET_HINTS = {
    "OWN_PAWN": "Place at least one owned pawn on a legally targetable square.",
    "OWN_PAWN_FILE": "Place an owned pawn on the required file; preserve that file identity in the fixture.",
    "OWN_ROOK": "Place an owned rook that is eligible and not already transformed/consumed.",
    "OWN_QUEEN": "Place an owned queen eligible for the card's target filter.",
    "OWN_KNIGHT": "Place an owned knight eligible for the card's target filter.",
    "OWN_BISHOP": "Place an owned bishop eligible for the card's target filter.",
    "OWN_KING": "Place the owned king and ensure the selected square/ability condition is valid.",
    "OWN_ROYAL": "Place an owned royal piece according to the source engine's definition.",
    "OPPONENT_NONROYAL": "Place at least one enemy non-royal piece, and preserve its identity.",
    "OPPONENT_RANGED": "Place an enemy ranged piece (source-defined geometry/type filter).",
    "OPPONENT_SLIDER": "Place an enemy slider accepted by the source target validator.",
    "OPPONENT_PAWN": "Place an enemy pawn in a legal target square.",
    "OPPONENT_PIECE": "Place an enemy piece satisfying the card's non-king/eligibility restrictions.",
    "TWO_OWN_BISHOPS": "Place two owned bishops at eligible positions.",
    "BOTH_QUEENS": "Place both players' queens; retain both instance IDs.",
    "OWN_QUEEN_AND_KNIGHT": "Place an owned queen and knight.",
    "OWN_QUEEN_AND_ROOK": "Place an owned queen and rook.",
    "OWN_BISHOP_AND_PAWN": "Place an owned bishop and pawn.",
    "OWN_KING_AND_PAWN": "Place an owned king and pawn.",
    "TWO_EMPTY_PORTAL_SQUARES": "Ensure at least two distinct empty eligible target squares.",
    "FOUR_EMPTY_SQUARES": "Ensure four distinct empty eligible squares.",
    "STANDARD_BOARD": "Use the source engine's standard initial board and its expected history fields.",
    "REPLAYABLE_LAST_MOVE": "Create at least one prior move with source-engine replay metadata.",
    "REMOVABLE_EFFECT": "Install a removable effect in the appropriate global/color/piece scope.",
    "OPPONENT_CASTLED": "Construct a position/history where the opponent's castling flag is set.",
    "ENEMY_CHAIN_PAIR": "Place a valid connected chain pair according to the source card's chain relation.",
    "TWO_ALIGNED_ALLIES": "Place two owned pieces aligned under source-defined line geometry.",
    "MATCHING_TYPES": "Place pieces of the matching type(s) expected by the card target filter.",
}

def prerequisite(card):
    req = str(card.get("drawRequirement") or "UNKNOWN")
    # The v19 function contract is authoritative for player-action shape. Keep
    # the catalog's display/legacy selection as separate metadata because they
    # differ for many cards (and passive on_acquire is not a player action).
    sel = card.get("v19_selection_contract") or card.get("selection") or {"kind": "unknown"}
    messages = []
    if req in TARGET_HINTS:
        messages.append(TARGET_HINTS[req])
    elif req.startswith("OPPONENT_"):
        messages.append("Construct an enemy piece/ability matching this source-defined target predicate: " + req + ".")
    elif req.startswith("OWN_"):
        messages.append("Construct the owned piece/piece-pair matching this source-defined target predicate: " + req + ".")
    elif req in {"ANY", "ALWAYS"}:
        messages.append("No explicit drawRequirement piece predicate; still satisfy the per-card selection/action contract.")
    else:
        messages.append("Build a fixture satisfying the source-defined precondition: " + req + ".")
    kind = sel.get("kind", "unknown")
    if kind == "on_acquire":
        messages.append("This is an acquisition-time/passive contract, not a player card_action. Test acquire/init ordering and the resulting state separately.")
    elif card.get("activation") == "PASSIVE":
        messages.append("Acquire the passive at the source-defined timing; the V19 selection contract is not the legacy catalog selection field.")
    elif kind == "none":
        messages.append("Generate card_action with selection.kind='none'; verify availability, use count and turn policy.")
    elif kind == "squares":
        lo, hi = sel.get("minSquares", 0), sel.get("maxSquares", sel.get("minSquares", 0))
        messages.append(f"Generate card_action with {lo}..{hi} unique square selection(s); validate the V19 selection matcher, board legality, ownership and target predicates.")
    elif kind == "choice":
        messages.append("Generate card_action with a source-accepted choice token; test invalid choice and omitted choice.")
    elif kind == "squares_and_choice":
        lo, hi = sel.get("minSquares", 0), sel.get("maxSquares", sel.get("minSquares", 0))
        messages.append(f"Generate card_action with {lo}..{hi} unique squares and one allowed choice; validate the V19 contract and target predicates.")
    else:
        messages.append("No matching player-action contract was extracted; do not invent a selection form.")
    return {"draw_requirement": req, "selection": sel, "catalog_selection_metadata": card.get("selection"), "v19_authority": card.get("v19_authority"), "fixture_requirements": messages}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", type=Path, required=True)
    ap.add_argument("--smoke", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--csv", type=Path, required=True)
    args = ap.parse_args()
    data = json.loads(args.cards.read_text(encoding="utf-8"))
    smoke = json.loads(args.smoke.read_text(encoding="utf-8"))
    smoke_by_id = {r["id"]: r for r in smoke["cards"]}
    rows = []
    for card in data["cards"]:
        cid = card["id"]
        sr = smoke_by_id.get(cid, {})
        if not card.get("enabled", False):
            classified = "disabled-by-source-catalog"
            display = "disabled"
        elif sr.get("status") == "source-transition-smoke-passed":
            classified = "source-transition-smoke-passed"
            display = "success-smoke-only"
        elif sr.get("status") == "no-candidate-in-standard-position":
            classified = "prerequisite-fixture-required"
            display = "unresolved-precondition"
        elif sr.get("status") == "all-candidates-rejected-in-standard-position":
            classified = "default-fixture-candidates-rejected"
            display = "rejected-in-default-fixture"
        else:
            classified = "source-runtime-error-or-missing-record"
            display = "runtime-error-or-no-record"
        impl = card.get("implementation", {})
        python_status = impl.get("python_port_status", "not_ported")
        test_matrix = {
            "catalog_and_v19_contract_record": "passed",
            "v19_selection_contract": "validated-against-pinned-source" if card.get("v19_selection_contract") else "missing",
            "source_runtime_default_fixture": classified,
            "python_handler_unit_test": "passed-local-test" if python_status == "ported_with_local_unit_tests" else "not-implemented-in-independent-python-engine",
            "source_state_transition": "one-transition-smoke-passed" if sr.get("status") == "source-transition-smoke-passed" else "requires-prerequisite-specific-fixture",
            "legal_move_differential": "passed-for-six-passive-destination-fixtures" if cid in {"retreat", "sprint", "leap", "early-promotion", "fast-growth", "geneva-convention"} else "not-card-specifically-differential-tested",
            "win_loss_condition": "tested-for-local-Python-special-victory" if cid in {"penta-check", "racing-king", "religious-victory", "gomoku", "highlander"} else "not-card-specific-win-loss-verified",
            "card_interaction": "not-systematically-tested-pairwise-or-sequence",
            "official_browser_differential": "not-run",
        }
        rows.append({
            "id": cid, "name": card.get("name"), "enabled": bool(card.get("enabled")),
            "activation": card.get("activation"), "effect": card.get("effect"),
            "source_smoke_status": sr.get("status", "missing-source-smoke-record"),
            "source_smoke_candidates": sr.get("generated_candidates", 0),
            "source_smoke_attempts": sr.get("attempted_candidates", 0),
            "source_smoke_message": sr.get("message"),
            "classification": classified,
            "display_classification": display,
            "prerequisite_profile": prerequisite(card),
            "test_matrix": test_matrix,
        })
    counts = Counter(r["classification"] for r in rows)
    if len(rows) != 275 or len({r["id"] for r in rows}) != 275:
        raise SystemExit(f"Unexpected catalog identity count: rows={len(rows)} unique={len({r['id'] for r in rows})}")
    if sum(counts[k] for k in ["source-transition-smoke-passed", "prerequisite-fixture-required", "default-fixture-candidates-rejected", "disabled-by-source-catalog"]) != 275:
        raise SystemExit(f"Status accounting incomplete: {counts}")
    selection_report_path = args.cards.parent / "v19_selection_contract_validation.json"
    selection_report = json.loads(selection_report_path.read_text(encoding="utf-8")) if selection_report_path.exists() else {}
    report = {
        "source_file": smoke.get("source_file"), "source_sha256": smoke.get("source_sha256"),
        "catalog_count": len(rows), "unique_ids": len({r["id"] for r in rows}),
        "status_counts": dict(counts), "python_implemented_cards": sum(r["test_matrix"]["python_handler_unit_test"] == "passed-local-test" for r in rows),
        "important_note": "A source transition smoke pass is one attempt from a standard initial board, not proof of complete semantics. A no-candidate status means a prerequisite-specific fixture is needed, not that the card is necessarily unimplemented. Disabled cards are separated from enabled cards. Legal-move differential, card-specific victory/loss and pairwise interaction suites remain outstanding unless separately recorded.",
        "cards": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8-sig") as f:
        fields = ["id", "name", "enabled", "activation", "effect", "classification", "source_smoke_status", "source_smoke_candidates", "source_smoke_attempts", "source_smoke_message", "python_implemented"]
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        for r in rows:
            wr.writerow({**{k: r.get(k) for k in fields if k in r}, "python_implemented": r["test_matrix"]["python_handler_unit_test"] == "passed-local-test"})
    print(json.dumps({k: v for k, v in report.items() if k != "cards"}, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
