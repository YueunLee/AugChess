# Native OpenSpiel — Task61 ACTIVE Implementation Batch 14

**Checkpoint:** v0.59  
**Base:** v0.58 / Task60  
**Date:** 2026-11-28  
**Status:** 7/7 source-path implementation targets closed; focused tests and standard regression passed.

## Scope

Task61 closes the seven remaining entries in the deduplicated ACTIVE source-completeness queue:

- `saturation`
- `seal`
- `severance`
- `slime`
- `solidarity`
- `taboo`
- `transmission-tower`

This queue is distinct from the complete 171-card ACTIVE handler registry. A registered handler was not treated as evidence of complete V19 behavior.

## Implementation changes

### Saturation

- Capture blocking is global rather than restricted to the card owner's pieces: both colors obey the pinned three-capture cap.
- The capture predicate checks the moving identity's `capturesMade` counter, so allied swaps and non-capture card relocations do not accidentally consume the capture allowance.

### Seal

- Candidate generation selects eligible enemy non-King-role pieces and excludes already bound or already sealed targets.
- The selected identity receives a caster-linked due-ply marker. At the caster's next turn boundary it becomes grappler-bound; the subsequent allied movement path releases the binding under the source lifecycle.
- The lifecycle is stored on the piece identity rather than inferred from a post-transition snapshot.

### Severance

- The target's restricted movement window is tracked over exactly two turns of the target's owner.
- The movement filter applies the V19 distance/trajectory contract to the target identity and accounts for the Hook/Brutus movement-distance interaction, including movement through the Portal entry path.
- Expiry is evaluated at the owner-turn boundary rather than at a generic global ply count.

### Slime

- A successful move by a Slime identity can leave a newly allocated Slime piece on the mover's vacated square.
- The new identity retains source/origin metadata and is not confused with the piece that just moved.
- Placement follows the V19 placement restrictions (including the enemy D4 restriction and collapsed-cell rejection), rather than reusing generic movement or installation-blocking predicates.

### Solidarity

- Allied exchange candidate and move semantics use the V19 minor-piece taxonomy, not a hand-picked short list of orthodox minor pieces.
- The two identities exchange squares as a non-capture special move and preserve their individual piece identities.

### Taboo

- Selection requires an eligible allied Queen and a source-valid open destination.
- At the owner's turn boundary, the Queen identity is sacrificed and neutral Monster `PieceInstance`s are created at the Queen's original square and the selected square. Occupied destinations are force-cleared by identity, including complete large-piece footprints, through the shared removal-event path.
- The monsters are actual neutral piece identities, not board-installation stand-ins.
- The neutral-monster chance resolver now handles both the legacy Monster-rule installation representation and Taboo's neutral `PieceInstance` representation. It validates the full 0–63 destination square, removes victims by identity, preserves the monster identity while moving it, and records `neutralMonsterLastMovedPly`.
- The common chance transition re-prepares subsequent due monster requests. A dedicated regression confirms that both Taboo monsters receive consecutive chance requests in the same three-half-move due cycle.

### Transmission Tower

- Transformation selection is limited to the acting side's eligible Rook; minor pieces are not accepted by the shared transformation branch.
- The transformed tower's transport actions evaluate the destination and complete footprint for large pieces, preserving identity and rejecting blocked or invalid landings.

## Focused tests

`ai/openspiel/native_cpp/test_native_active_cards_task61.py` contains 9 tests:

1. V19 source pin and exact Task61 batch contract.
2. Saturation capture cap for both sides.
3. Seal activation and release lifecycle.
4. Severance exact two-owner-turn restriction.
5. Slime fresh identity on departure square.
6. Solidarity same-side minor exchange.
7. Taboo Queen sacrifice and two-monster spawn.
8. Transmission Tower Rook-only transformation and transport.
9. Consecutive identity-preserving neutral-monster chance events for both Taboo monsters.

**Focused result: 9/9 PASS.**

## Regression and build evidence

- Clang 17 / C++20 / `-O0 -g0` Native build: PASS; one dangling-else warning remains in the earlier Solidarity expiry expression, with no build errors.
- Standard pytest regression: **341/341 PASS** in six independently executed groups:
  - PASSIVE acquisition 98/98
  - PASSIVE source/completeness 62/62
  - ACTIVE baseline 12/12
  - ACTIVE Task48–52 63/63
  - ACTIVE Task53–56 48/48
  - ACTIVE Task57–61 58/58
- Correct subtotals: PASSIVE 160/160; ACTIVE 181/181.
- Dedicated direct Native runners: 9/9 PASS individually.
- Offline wheelhouse SHA-256 checks: 3/3 PASS.
- CPython 3.13.5 / pytest 9.0.2 / OpenSpiel 2.0.2 environment preflight: PASS.

The test groups and direct runners were executed separately. The all-in-one wrapper is not claimed to have completed as one uninterrupted command.

## Non-standard probe and limitations

A separate `test_native_large_effects.py` probe in the current tree returned **5 passed / 5 failed**. It is not part of the standard runner and is not counted in the 341 passing tests. Four failures assert omission of captured identities from the information-state projection even though those identities remain present in the capture-event ledger; one fixture exercises a legacy unsupported context and fails closed. The baseline of this non-standard probe against v0.58 was not independently re-established during Task61, so no claim is made that these failures are pre-existing.

Task61 closes the seven-item deduplicated source-completeness queue, but it does **not** certify exhaustive parity across all 171 eligible ACTIVE cards, all board profiles, hidden-information projections, event orders, cross-card combinations, or all chance branches. Exact V19 PRNG seed/state/word-stream parity and Perfect Recall validation remain separate.

## Files

- `TASK61_NATIVE_SOURCE.patch`
- `TASK61_ACTIVE_TEST.patch`
- `TASK61_TEST_RUNNER.patch`
- `TASK61_NATIVE_BUILD_AND_REGRESSION_V0.59.txt`
- `TASK61_DIRECT_RUNNERS.log`
- `NATIVE_OPEN_SPIEL_REWORK_STATUS_V0.59.md`
- `NATIVE_TASK61_V0.59_ARCHIVE_MANIFEST.json`
