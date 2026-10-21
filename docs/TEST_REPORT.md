# Test and verification report

Date: 2026-10-20  
Scope: one resolved board + card state → available actions and searched best action. Game modes and draft/session flows are excluded.

## Reproduction

```bash
python -m py_compile augment_chess/*.py scripts/*.py tests/*.py
python -m unittest discover -s tests -v
node --check scripts/official_bundle_engine.cjs
node --check scripts/validate_v19_card_selection_contracts.cjs
```

## Final local run

- Unit/integration tests: **339 passed, 0 failed**.
- Sixth/final batch: **42 tests** in `tests/test_sixth_batch_cards.py` (40 card-specific behavior tests, source-disabled handling, registry/dispatch coverage).
- Python handler/test-target registry: **275/275 canonical catalog IDs (100%)**.
- Catalog source facts: 275 unique IDs; 272 `authoritative` tier and 3 `pilot`; 271 enabled and 4 disabled.
- Disabled source IDs in the final batch are represented as explicit disabled behavior and are not offered as actions.
- V19 selection/action-shape contracts: 275/275 structurally checked against the pinned source.
- Source-runtime standard-start smoke: 248/271 enabled transitions passed; 23 were unresolved in that single opening-position fixture.
- Official browser/client card-effect differential tests: **0**.

## Interpretation

The 275/275 figure means every canonical catalog ID has a Python handler/dispatch path or explicit source-disabled handling and at least one local test target. It does **not** establish exact official-game semantic equivalence for every state. The suite contains local behavior tests, but complex random outcomes, unusual prerequisite states, all effect lifecycle boundaries, pairwise card interactions, and official outcome parity have not been exhaustively verified. The source-runtime smoke is one attempt from a standard initial position, not a substitute for prerequisite-complete tests.
