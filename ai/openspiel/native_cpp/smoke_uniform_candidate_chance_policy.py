#!/usr/bin/env python3
"""Static contract guard for uniform candidate-selection chance nodes.

This check complements runtime transition smokes. It ensures that the Native
candidate-selection paths no longer turn fixed-width raw random words into a
candidate through modulo reduction. Explicitly weighted rule events remain
represented with explicit probabilities.
"""
from __future__ import annotations

from pathlib import Path

SOURCE = Path(__file__).with_name("augment_chess_v19_native_pieces.cc")
text = SOURCE.read_text(encoding="utf-8")

required = {
    "Mutation": "chance.outcomes = candidates;",
    "Eagle": "chance.outcomes = candidates;",
    "Black Magic allied Monster": "chance.outcomes = candidates;",
    "neutral Monster installation": "chance.outcomes = candidates;",
    "Panic": "chance.outcomes = destinations;",
}
for label, snippet in required.items():
    if snippet not in text:
        raise AssertionError(f"{label}: missing direct candidate-support chance assignment")

for forbidden in (
    "candidates[static_cast<std::size_t>(raw) % candidates.size()]",
    "candidates[static_cast<std::size_t>(raw_outcome) % candidates.size()]",
    "destinations[static_cast<std::size_t>(raw_outcome)%destinations.size()]",
):
    if forbidden in text:
        raise AssertionError(f"raw-word modulo candidate bias remains: {forbidden}")

# These are deliberate rule-defined non-uniform probabilities, not candidate
# index artifacts, and therefore must remain explicit.
if "observation.outcome_probabilities = {0.7,0.3};" not in text:
    raise AssertionError("Quantum observation's explicit 70/30 odds were removed")
if 'chance.kind="parry-response"' not in text or 'outcome<10' not in text:
    raise AssertionError("Parry's explicit 4/10 vs 6/10 partition was removed")

print("Uniform candidate chance policy static audit: PASS")
print("Checked: Mutation, Eagle, Black Magic allied Monster, neutral Monster, Panic")
print("Preserved weighted events: Quantum observation 70/30; Parry 4/10 vs 6/10")
