#!/usr/bin/env python3
"""Environment-independent validation of the checked-in V19 source oracle."""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "v19_grouped_piece_card_action_oracles.json"
EXPECTED = {
    "local-conscription": [["d4"]],
    "wizard": [["d4"]],
    "octopus": [["b1"], ["c1"]],
    "reformation": [[]],
    "windmill": [["c1", "h1"], ["h1", "c1"]],
    "chancellor": [["b1", "h1"]],
    "archbishop": [["b1", "c1"]],
}
CATALOG_HASH = "Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY"
SOURCE_SHA256 = "a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61"


def main() -> None:
    data = json.loads(ORACLE.read_text())
    assert data["sourceSha256"] == SOURCE_SHA256
    assert set(data["cards"]) == set(EXPECTED)
    transitions = 0
    candidates = 0
    cursor_checks = []
    for card_id, expected in EXPECTED.items():
        fixture = data["cards"][card_id]
        assert fixture["catalogHash"] == CATALOG_HASH
        assert fixture["candidates"] == expected, (card_id, fixture["candidates"])
        assert len(fixture["sourceResults"]) == len(expected)
        for squares, result in zip(expected, fixture["sourceResults"]):
            assert result["ok"] is True
            assert result["squares"] == squares
            assert result["fen"]
            assert result["turn"] == "white"
            assert result["inventory"]["cardId"] == card_id
            assert result["inventory"]["status"] == "CONSUMED"
            assert result["inventory"]["usesRemaining"] == 0
            assert result["inventory"]["attributes"]["usedAtPly"] == 0
            assert result["inventory"]["attributes"]["draftNextUseRulesVersion"] == 1
            assert result["rngCursorBefore"] == result["rngCursorAfter"]
            assert result["unusedMediumRandomWords"] in (None, 0)
            assert any(e["kind"] == "CARD_PLAYED" for e in result["cardEvents"])
            assert any(e["kind"] == "CARD_CONSUMED" for e in result["cardEvents"])
            if card_id in ("chancellor", "archbishop"):
                assert len(result["removedPieces"]) == 1
                assert any(x["after"] is None for x in result["changedPieces"])
            else:
                assert result["removedPieces"] == []
            candidates += 1
            transitions += 1
            cursor_checks.append({"card": card_id, "selection": squares,
                                  "before": result["rngCursorBefore"],
                                  "after": result["rngCursorAfter"]})
    assert candidates == 9
    summary = {
        "source_oracle": "PASS",
        "source_sha256": SOURCE_SHA256,
        "catalog_hash": CATALOG_HASH,
        "cards": len(EXPECTED),
        "candidate_transitions": transitions,
        "rng_cursor_checks": cursor_checks,
        "native_runtime": "NOT_CHECKED_BY_SOURCE_ORACLE",
    }
    out = HERE / "native_grouped_piece_cards_source_oracle_results.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
