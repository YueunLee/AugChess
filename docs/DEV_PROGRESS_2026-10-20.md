# Development progress: V19 contract → card audit → Python port

Date: 2026-10-20

## Summary

| Requested phase | Outcome | Validation status |
|---|---|---|
| 1. Extract V19 authoritative state/action contract | Exact root state keys, position/piece/card schemas, action envelopes, per-card selection contracts and source entrypoints documented. | 275/275 card selection/action-shape contracts validated against the pinned bundle. |
| 2. Build card prerequisites and classify results | Prerequisite profiles and status records written for each catalog ID. | 275/275 rows classified; only 248 enabled cards passed a single transition in the standard start position, so 23 remain unresolved in that fixture. |
| 3. Card transition/legal-move/win-loss/interaction tests | Contract tests and selected effect-specific tests added. | Broad semantic testing is partial: six passive move-destination fixtures, four local victory cards, one local penta-check test. All-card and interaction matrix is not complete. |
| 4. Connect to independent Python engine | Historical: 14 → 115; current third batch adds 40 tested card IDs. | Current: 275/275 = 100% catalog-ID handler/test-target coverage; 0 are left unregistered, but official semantic parity is unverified. |

## 1. Contract extracted from source

Source file: `main-LYmsSOQ5(1).js` (23,537,302 bytes)  
SHA-256: `ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d`  
Catalog: `beta-public-cards-v19`  
Catalog hash: `i6t9UEbZXEOqgN8Tlj1dVKw_NccyKIvHZsGfInK5T_E`

The bundle contains 275 unique card records. The authority manifest's 272 `authoritative` + 3 `pilot` classification explains the 272 figure but does not change the total record count. The source contract reports:

- Root state exact keys: `schemaVersion`, `rulesetVersion`, `position`, `pieceIdentity`, `cardState`.
- `position`: board, turn, castling, en-passant, move counters, status, winner, termination and schema/version information.
- `pieceIdentity`: game identity, instance ordinal and per-square piece instance IDs/moved flags.
- `cardState`: profile binding, board piece IDs/installations/terrain, piece metadata, card inventories, effects, pending state, RNG and salts.
- Player actions: `piece_move`, `card_action`, and pending-window-only `card_response`.
- Per-card action selection: `none`, `squares`, `choice`, `squares_and_choice`, or `on_acquire` for acquisition-time effects. The last form is not a player action.

Exact fields, validation boundaries, source functions and the important distinction from the legacy worker interface are documented in [`V19_AUTHORITY_CONTRACT.md`](V19_AUTHORITY_CONTRACT.md).

## 2. Per-card prerequisite and source runtime status

Current one-action smoke results from the standard initial board:

| Classification | Cards | Meaning |
|---|---:|---|
| Transition succeeded | 248 | At least one generated candidate produced a transition in this fixture. |
| No candidate in standard position | 13 | The default board did not expose a target/action candidate; prerequisite fixture needed. |
| All generated candidates rejected | 10 | Default-fixture candidates did not pass the source transition validation; investigate target/context/setup. |
| Disabled by source catalog | 4 | Marked disabled in the provided source. |

The audit is not a proof of card behavior completeness. The 248 successes are not 248 exhaustive test suites; one card can have many branches and interactions. The 23 enabled unresolved cards should receive tailored fixtures that satisfy each card's target predicates and any required history/effects.

## 3. Card-level tests created

- `scripts/validate_v19_card_selection_contracts.cjs` checks every card's source V19 selection contract with valid and invalid structures where appropriate: 275/275 records were found. Statuses: 189 enabled active action contracts, 1 disabled action contract, 82 enabled acquisition-only records, 3 disabled acquisition-only records.
- `tests/test_v19_selection_contracts.py` keeps the all-card shape-contract check in the regression suite.
- Six passive cards (`early-promotion`, `fast-growth`, `leap`, `retreat`, `sprint`, `geneva-convention`) have targeted Python/source move-destination comparisons.
- `racing-king`, `religious-victory`, `gomoku`, `highlander` have local Python special-victory tests; `penta-check` has a local check-counter test.
- Standard-source integration tests cover source catalog identity and representative action/transition/search paths.

Still missing: isolated semantic state-transition tests for all enabled cards; card-specific legal move comparisons for all movement rules; expiry/cooldown/timing branches; random-effect resolution; exhaustive victory/loss precedence; systematic pairwise stateful interaction tests; official browser/client outcome differentials.

The current card-by-card truth table is in [`data/card_prerequisite_validation.json`](../data/card_prerequisite_validation.json), `data/card_prerequisite_validation.csv`, `data/card_implementation_status.csv`, and `data/source_runtime_card_smoke_audit.json`.

## 4. Independent Python engine growth

The initial implementation started with 24 explicitly ported card IDs. Subsequent batches connected the remaining catalog IDs through `card_ports_batch2.py` through `card_ports_batch6.py`, with state/move hooks in `engine.py` and local tests per batch.

Current metric: **275/275 canonical IDs (100%) have handler/dispatch paths or explicit source-disabled handling and local test targets**. This is the exact catalog-ID coverage metric; it does not prove complete semantic equivalence. Unknown IDs fail closed. No official browser/client card-effect differential has yet passed.

## Reproduction

From the project root:

```bash
node scripts/validate_v19_card_selection_contracts.cjs
node scripts/audit_source_runtime_cards.cjs
python scripts/audit_card_handlers.py --source data/official_bundle_snapshot/main-LYmsSOQ5.js --cards data/cards.json --audit data/card_handler_audit.json
python scripts/build_card_prerequisite_validation.py --cards data/cards.json --smoke data/source_runtime_card_smoke_audit.json --output data/card_prerequisite_validation.json --csv data/card_prerequisite_validation.csv
python scripts/sync_current_coverage.py
python -m py_compile augment_chess/*.py scripts/*.py
python -m unittest discover -s tests -v
```

**Overall status:** all 275 catalog IDs have Python handler/dispatch paths or explicit source-disabled handling with local test targets. This is 100% registry/test-target coverage, not a proof of semantic parity; prerequisite-specific fixtures and official per-card differential tests remain incomplete.


## Sixth/final Python-port batch (current)

- Added the final 40 canonical card handlers in `augment_chess/card_ports_batch6.py`, dispatched through the engine state/action path.
- Added `tests/test_sixth_batch_cards.py` with 40 card-focused tests plus source-disabled and registry checks (42 total).
- Updated source audit, `cards.json`, `card_implementation_status.csv`, and `unimplemented_card_ids.json` from the runtime registry.
- Current count: **275/275 (100%)** with local tests; **0 card IDs remain unregistered**.
- Full regression suite: **339 passed, 0 failed**. Official-client differential verification remains incomplete.
