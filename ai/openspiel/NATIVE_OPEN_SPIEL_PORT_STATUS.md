# Augment Chess Native OpenSpiel — Current Status (v0.45 / Task47)

Date: 2026-11-27  
Latest checkpoint: `v0.45 / Task47`  
Base: `v0.44 / Task46`

## Scope and preserved policy

- AI-eligible catalogue: 266 cards = 171 ACTIVE + 95 PASSIVE.
- Enabled PASSIVE implementation: **95/95 complete**.
- White Box candidate universe: **90/90 supported**; all-available chance outcomes are equiprobable at `1/90` each.
- ACTIVE implementation may resume now that the PASSIVE completion gate is closed.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains eligible; Draft selection remains outside the AI action space.
- Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.
- Pinned V19 catalog SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`.

## Task46 and Task47 closeout

Task46 implemented Princess, Resolve, Vanguard, Thief, Proficiency, Long En Passant, Wanted, Synchronization, Vigilance and Offering. Task47 implemented Wanderer, Pawn Chain, Penta-Check, Killer and Omega Chesstron, then completed the full White Box 90-candidate resolver. See the root reports `TASK46_NATIVE_PASSIVE_IMPLEMENTATION_BATCH03_REPORT_V0.44.md` and `TASK47_NATIVE_PASSIVE_IMPLEMENTATION_BATCH04_REPORT_V0.45.md`.

## Native build and regression evidence

- Clang 17 / C++20 / `-O0` shared-library build: PASS; two pre-existing Task27 dangling-else warnings remain.
- Passive acquisition/completeness: 160/160 PASS.
- Task37 ACTIVE regression: 12/12 PASS.
- Combined pytest: 172/172 PASS, with legacy `PytestReturnNotNoneWarning` warnings.
- Knight-transform, grouped-piece, ACTIVE transformation aggregate runners: PASS.
- Task31–Task35 transition/chance smoke runners: PASS.
- Full V19 enabled-PASSIVE catalogue vs Native implementation registry: exact 95-card set equality.

## Reproducible environment

User-supplied OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels are bundled in `wheelhouse/cp313-linux-x86_64/` with SHA-256 pins. Use `tools/bootstrap_native_env.sh` for offline setup, `tools/check_native_environment.py` for preflight, and `tools/run_native_tests.sh` for Native build and regression execution. See root `ENVIRONMENT_BUNDLE.md`.

The three supplied wheels do not include pytest, a C++ compiler or the complete optional training dependency stack. The preflight reports missing prerequisites before running tests; those external requirements are not silently skipped.

## Deferred validation boundaries

No exhaustive V19-vs-Native differential certification was performed across every topology, ruleset profile, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. These boundaries do not change the completed implementation count but must be respected when describing validation status.

## Next phase

Resume ACTIVE-card implementation. PASSIVE implementation is complete at 95/95.
