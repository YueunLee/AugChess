# Task48 — ACTIVE Implementation Batch 01 (v0.46)

**Base checkpoint:** v0.45 / Task47  
**Pinned V19 engine:** `src/engine-v19-source.js`  
**Pinned V19 catalog:** `src/data/card-catalog-v19.json`  
**Engine SHA-256:** `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
**Catalog SHA-256:** `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## Outcome

Task48 completed the first 10-card ACTIVE implementation batch in Native-owned state-transition, legal-action, capture/removal, and lifecycle paths. The previous v0.11-era handler/state scaffolding was not treated as sufficient: behavior was connected to real game transitions and regression-tested through `pyspiel` states.

### Cards completed

| Card | Native behavior connected |
|---|---|
| Disarm | Applies a bounded disarm state to an eligible opposing non-royal target and blocks its source-defined capture behavior until expiry. |
| Last Resistance | Applies the source-defined temporary protection to an eligible KingAugment-role identity, with protection removed at the correct lifecycle boundary. |
| Outpost | Applies outpost protection to an eligible allied target; movement removes the protection through the common move path. Candidate eligibility excludes the source-defined protected/duplicate/royal cases. |
| Inertia | Enforces the one-square movement restriction after geometric move generation while preserving V19 special-path exceptions (including Hook/Brutus paths and inherited Trickster movement). |
| Stake | Applies the movement restriction and owner-turn countdown; after the fourth qualifying owner-turn boundary it expires and grants the source-defined Evasion response. |
| Homecoming | Relocates the selected identity to its recorded origin while preserving identity and supporting 1×1, 2×2, and 3×3 footprints. Large-piece anchor/footprint metadata is updated, and the source-defined transient movement/quantum locks are cleared. |
| Chain | Generates the complete eligible pair support without the former 24-action truncation, enforces the source-defined distance relation after movement, prevents duplicate links, and breaks links when identities move too far apart. Royal and Nullified identities remain eligible where V19 permits them. |
| Nullification | Blocks attacks from the matching opposing identity type rather than making the target generically invulnerable; special KingAugment-role equivalence and Scarecrow immunity are handled. |
| Extinction | Removes all pieces matching the selected effective type across both sides through the common removal/event path. The effect is not treated as a direct capture and does not incorrectly add Necromancy capture history; Authority/Vigilance rewards and monster-installation cleanup are dispatched. |
| Greek Gift | Immediately sacrifices the selected allied Bishop when the card action resolves, then schedules the V19-defined adjacent-Pawn removals around opposing KingAugment roles for the owner's turn end. Automatic removals use the common event pipeline and grant the correct Vigilance protection to surviving eligible royal identities. |

### Cross-cutting implementation corrections

- Separated `KingAugmentRole` from the broader `RoyalIdentity` predicate so each card uses the exact V19 role class required by its eligibility and resolution rules.
- Routed Nullification through normal, En Passant, Checker-jump, and Portal capture paths.
- Extended common removal handling so automatic removals can trigger relevant passive reactions without being mislabeled as direct captures or polluting Necromancy history.
- Added the required Native state attributes/status validation and information-state observability for Vigilance protection.
- Corrected Homecoming's quantum/capture-lock cleanup and large-footprint relocation metadata.
- Corrected Extinction and Greek Gift Vigilance rewards to require both the active color effect and an APPLIED Vigilance card instance.
- Kept the pinned V19 engine and catalog files unchanged.

## Verification

- Clang 17 / C++20 / `-O0` shared-library build: **PASS**, zero errors.
- Compiler diagnostics: two pre-existing Task27 `-Wdangling-else` warnings; no Task48 compile errors.
- Task48 focused runtime tests: **13/13 PASS**.
- Existing passive/acquisition/completeness and Task37 ACTIVE regression modules plus Task48: **185/185 pytest PASS** (32 legacy return-value warnings).
- Dedicated aggregate runners, each invoked directly: **8/8 PASS** — Knight-transform, grouped-piece, ACTIVE transformation completion, and Task31–Task35 smoke runners.
- Environment: the supplied OpenSpiel 2.0.2 / dm-tree 0.1.10 / ml_collections 1.1.0 wheelhouse from v0.45 was reused; no external snapshot runtime is used for card effect execution.

The unified `tools/run_native_tests.sh` invocation completed its pytest phase (185/185) but exceeded the execution wrapper's 300-second limit during the legacy direct-runner phase. The eight direct runners were then invoked individually and all passed. Therefore the test suites are verified, but a single uninterrupted invocation of the entire wrapper is not claimed as completed in this environment.

## Implementation status

- Enabled V19 PASSIVE: **95/95 implemented** (unchanged from v0.45).
- Task48 ACTIVE batch: **10/10 completed**.
- This closes the first 10-card ACTIVE batch only; the remaining ACTIVE catalog is not claimed complete.

## Validation boundaries

This is source-path implementation with focused/runtime regression evidence, not exhaustive V19-vs-Native differential certification over every board topology, ruleset profile, card combination, or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. Random/chance behavior continues to prioritize source-defined support and probability semantics rather than seed-to-identical-outcome parity.
