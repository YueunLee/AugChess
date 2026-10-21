# Full-card implementation and test traceability

## Catalog and contract coverage

The supplied bundle has catalog version `beta-public-cards-v19` and asserts **275 unique card IDs**. The V19 authority manifest classifies 272 as `authoritative` and 3 as `pilot`; the full catalog is therefore 275, not 272. The pinned source is recorded by SHA-256 in the JSON reports.

| Measurement | Result | Meaning |
|---|---:|---|
| Source catalog metadata | 275/275 | Extracted IDs are unique and the bundle's catalog assertion agrees. |
| V19 selection/action-shape contract | 275/275 | Each card has a source-derived contract or an acquisition-only classification; valid/invalid action shapes were checked against source validators. |
| Enabled / disabled | 271 / 4 | Source catalog flags, not Python implementation status. |
| Python canonical handlers with local unit tests | 275/275 (100%) | Exact canonical IDs registered as implemented in the independent Python backend. |
| Successful source runtime smoke | 248/271 enabled | One successful transition in at least one standard-start fixture; not exhaustive behavior correctness. |
| Other enabled cards unresolved in standard-start smoke | 23/271 | 13 have no target candidate in the opening setup; 10 generated candidates were rejected. |
| Source-worker baseline no-card comparison | 20/20 legal actions | One initial position with external imports stubbed. |
| Official browser/client card-effect differential tests | 0 | No live official-client state-transition corpus has been compared against Python. |

The independent Python engine includes 24 base handlers plus 211 IDs in the extension registry. The latest 40-card final batch has targeted tests in `tests/test_fifth_batch_cards.py`. Legacy aliases are excluded from the canonical count.

## Per-card records and matrices

- [`data/cards.json`](../data/cards.json): complete catalog metadata, resource candidates, V19 authority/selection metadata, Python status, source smoke outcome, and static evidence.
- [`data/v19_selection_contract_validation.json`](../data/v19_selection_contract_validation.json): source-validated action/selection contracts for all 275 IDs.
- [`data/card_prerequisite_validation.json`](../data/card_prerequisite_validation.json) and [CSV](../data/card_prerequisite_validation.csv): a proposed prerequisite fixture per card, source-smoke classification, and test-matrix status.
- [`data/source_runtime_card_smoke_audit.json`](../data/source_runtime_card_smoke_audit.json) and [CSV](../data/source_runtime_card_smoke_audit.csv): one-transition audit starting from the ordinary initial board.
- [`data/card_implementation_status.csv`](../data/card_implementation_status.csv): flat per-card join of source contract, smoke, custom-Python and test status.
- [`data/card_handler_audit.json`](../data/card_handler_audit.json): static source navigation evidence and aggregate Python port rate.

## What phases 2–3 establish—and do not

All 275 cards have a prerequisite profile derived from the `drawRequirement` and V19 selection contract. The current standard-start smoke only confirms one possible transition where available. Target-conditioned cards that cannot act in the standard starting position are labelled as requiring prerequisite-specific fixtures; cards disabled by the source are separately marked.

The tests include an exhaustive *selection/action-shape* check against the supplied V19 source, six passive move-destination comparisons on purpose-built fixtures, local victory-condition tests for `racing-king`, `religious-victory`, `gomoku`, and `highlander`, and local `penta-check` counter coverage. They do **not** yet include an isolated semantic transition suite for every card, systematic pairwise card interaction tests, all-card legal-move differentials, or official browser/client victory-condition differentials. The associated CSV explicitly marks such items `not-run` where appropriate.

The static source handler evidence (`explicit-dispatch-evidence`, `indirect-reference-evidence`, `no-static-handler-evidence`) is only an index to help navigate the bundle. Text occurrences are not proof of reachable or complete semantics. Resource path matches also do not guarantee that remote image bytes or deployment URLs are present.

## Completion criterion

Do not mark full support until each enabled card has: (i) a prerequisite-valid state fixture, (ii) an accepted and rejected action test where applicable, (iii) a post-state assertion including effects and lifecycle, (iv) move-generation and terminal outcome tests where applicable, (v) interaction coverage for cards that share or modify the same state, and (vi) comparison against source-authoritative outcomes. All 275 catalog IDs have local handler/test-target coverage, but official semantic equivalence is not proven.
