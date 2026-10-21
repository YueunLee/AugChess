#!/usr/bin/env python3
"""Compare one no-card initial-position move set to the supplied bundle's worker.

This is a deliberately narrow smoke comparison; it is not a card-effect test.
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
probe = subprocess.run(
    ["node", str(ROOT / "scripts" / "probe_bundle_worker.cjs"), str(ROOT / "data" / "official_bundle_snapshot" / "main-LYmsSOQ5.js")],
    check=True, capture_output=True, text=True,
)
reference = json.loads(probe.stdout)
if reference["catalog_count"] != 275:
    raise SystemExit(f"Unexpected catalog count from source worker: {reference['catalog_count']}")
sys.path.insert(0, str(ROOT))
from augment_chess.engine import initial_state, generate_actions  # noqa: E402
custom = generate_actions(initial_state())
move_pairs = {(m["from"], m["to"]) for m in custom if m.get("type") == "move"}
source_pairs = {(m["from"], m["to"]) for m in reference["moves"]}
result = {
    "source_sha256": reference["source_sha256"],
    "fixture": "standard_initial_position_no_cards_white_to_move",
    "source_worker_move_count": len(source_pairs),
    "custom_python_move_count": len(move_pairs),
    "intersection_count": len(source_pairs & move_pairs),
    "source_only": sorted({"from": a, "to": b} for a, b in source_pairs - move_pairs),
    "custom_only": sorted({"from": a, "to": b} for a, b in move_pairs - source_pairs),
    "exact_move_set_match": source_pairs == move_pairs,
    "limitation": "The source bundle is evaluated with missing imports stubbed and browser/network APIs mocked. This one standard no-card fixture does not validate card effects or establish official-client equivalence.",
}
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["exact_move_set_match"]:
    raise SystemExit(1)
