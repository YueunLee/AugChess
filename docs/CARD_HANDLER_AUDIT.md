# Card handler audit from the supplied main bundle

Audited on 2026-10-20 against `data/official_bundle_snapshot/main-LYmsSOQ5.js`.

## Catalog facts

The supplied source catalog is `beta-public-cards-v19`, hash `i6t9UEbZXEOqgN8Tlj1dVKw_NccyKIvHZsGfInK5T_E`, and explicitly asserts 275 unique IDs. The authority manifest has 272 `authoritative` entries and 3 `pilot` entries. The full embedded catalog must therefore remain 275 records.

| Measurement | Result |
|---|---:|
| Catalog records / unique IDs | 275 / 275 |
| Enabled / disabled | 271 / 4 |
| ACTIVE / PASSIVE | 189 / 86 |
| Unique effect identifiers | 275 |
| String-labeled cases in `applyCardEffect` | 227 |
| Other string-labeled switch cases in bundle | 478 |
| Resource keys | 325 (146 SVG, 179 WEBP) |
| Card-to-resource candidate mappings | 262 / 275 |
| V19 action/selection contract records checked | 275 / 275 |
| Independent Python handlers with local tests | 275 / 275 (100%) |
| Official-client card-effect differentials | 0 |

## Static source evidence

`scripts/audit_card_handlers.py` classifies source references into `explicit-dispatch-evidence` (227), `indirect-reference-evidence` (24), and `no-static-handler-evidence` (24). These are source-navigation heuristics, not proof of reachability or semantic correctness. Generic movement helpers, lifecycle hooks and imported chunks may carry behavior not represented as a direct switch case.

## V19 state and action contract

The V19 authoritative model is separate from the older worker adapter. It consists of the root state keys `schemaVersion`, `rulesetVersion`, `position`, `pieceIdentity`, and `cardState`. Normal player actions use `piece_move` or `card_action`; a `card_response` may only resolve a matching pending response window. Each card has a source-derived V19 selection contract and must not use a legacy metadata field as an approximation. See [`V19_AUTHORITY_CONTRACT.md`](V19_AUTHORITY_CONTRACT.md) and [`data/v19_selection_contract_validation.json`](../data/v19_selection_contract_validation.json).

## Runtime and Python coverage

The source-backed runtime adapter invokes internal `generateActions`, `applyAction`, `evaluateState`, and `searchBestAction` from the supplied bundle. Imported chunks and web/auth APIs are stubbed in the restricted VM; the adapter's source worker shape is not the same as the authoritative V19 state/action contract. Its per-card standard-start smoke audit has 248 successful transitions out of 271 enabled cards, 13 with no candidate in the opening position and 10 whose candidates are rejected there. This does not replace prerequisite-valid semantic tests.

The independent Python handlers with local unit tests comprise 24 base cards plus 251 extension IDs. The final 40-card sixth batch is covered by `tests/test_sixth_batch_cards.py`.

Legacy fixture aliases `blizzard` and `transfer_tower` are not counted as canonical v19 IDs. Unknown card IDs still fail closed; source-disabled catalog cards are represented explicitly and are never offered as activations.

## Test evidence and gaps

- 275/275 card selection/action-shape contracts were validated against the pinned source validators. Acquisition-only passives are separated from player actions.
- 248/271 enabled cards passed one standard-start source transition smoke; 23 need prerequisite fixtures or deeper investigation.
- Six passive movement destination fixtures are checked against the source worker path.
- Four special-victory effects and `penta-check` have local Python-focused tests; this is not exhaustive source parity.
- No official-browser/client card-effect differential tests have been run. Pairwise interactions and a full per-card state-transition/legal-move/win-loss matrix remain incomplete.

The flat status file `data/card_implementation_status.csv` and prerequisite matrix `data/card_prerequisite_validation.json` record status card by card. The registry now has local handler/test-target coverage for every catalog ID, but a passing local test does not establish official semantic parity.
