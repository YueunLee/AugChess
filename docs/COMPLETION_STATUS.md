# Completion status (final batch, 2026-10-20)

## Current coverage

| Component | Status | Evidence / limitation |
|---|---|---|
| Single resolved-state engine and CLI/API | Implemented baseline | Extended JSON/FEN input, legal actions, search, Top-K, PV, scores and limits. |
| Game modes and draft stages | Excluded | No mode, draft, session, or client-synchronization logic. |
| Local position editor | Implemented baseline | Edit board/cards/statuses, analyze, play/undo and JSON import/export; full browser E2E is not established. |
| Source card catalog | Extracted | 275 unique IDs; 272 V19 authoritative + 3 pilot; 271 enabled and 4 disabled. |
| V19 input/action-shape contracts | Validated | 275/275 contract shapes checked; this is not a semantic behavior proof. |
| Independent Python handler/test-target registry | **275/275 (100%)** | Every canonical ID has an explicit handler/dispatch path or source-disabled handling and a local test target. |
| Unimplemented card IDs | **0** | `data/unimplemented_card_ids.json` is the exact empty complement of the local registry. |
| Local unit/integration suite | **339 passed, 0 failed** | Reproduced with `python -m unittest discover -s tests -v`. |
| Source-runtime initial-position smoke | 248/271 enabled passed | 23 were unresolved in the one standard-start fixture; prerequisite-valid fixtures are required. |
| Official-client/browser card-effect differential | Not complete | 0 official-client differential tests. |

## Final batch

- Added `augment_chess/card_ports_batch6.py` and integrated its move generation, card actions, passive initialization, post-move effects, turn-start/end lifecycle, and explicit disabled-card handling into `augment_chess/engine.py`.
- Added `tests/test_sixth_batch_cards.py` with 40 card-focused tests plus source-disabled and registry coverage checks (42 tests total).
- Updated the handler registry, card JSON metadata, coverage reports, CSV traceability and `unimplemented_card_ids.json`.
- Fixed the recurrence resurrection path's `_move_distance` import and refreshed stale tests that previously assumed only 235 cards were handled.

## Important limitation

The 275/275 metric measures local handler/test-target coverage, **not a proof of exact official-game equivalence**. Official browser/client differential testing remains at zero. Several complicated or stochastic effects use deterministic local rules for reproducible search; lifecycle corner cases, random-distribution parity and multi-card interactions remain unverified. The project should be described as having full catalog-ID coverage, not as formally proven behaviorally identical to the official game.
