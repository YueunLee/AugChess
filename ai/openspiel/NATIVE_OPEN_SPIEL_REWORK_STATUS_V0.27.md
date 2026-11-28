# AugmentChess Native OpenSpiel — Current Status (v0.27 / Task 31 closeout)

Date: 2026-11-25  
Base: v0.25 current rework snapshot + Task 31 implementation updates  
Latest implementation task: `NATIVE-CARDS-31` (implementation closeout; behavioral parity boundaries retained)

## Scope and policy

- Eligible AI catalog: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations; registration coverage is not complete-functionality evidence.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains eligible; Draft selection remains excluded.
- Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## Task 31 — implementation closed

A shared `NativeRemovalEvent` pipeline now distinguishes complete identity removal from partial large-body fracture and records owner, effective type, capturer attribution, removal cause, actual contact square, and pre-removal footprint.

Connected capture/removal routes: ordinary capture, En passant, Checker Jump, Portal entry/exit, multi-target/Mistake candidate lists, large-piece footprint/health hits, explosion chains, Gale, Periodic Collapse, and Black Hole automatic occupant removal.

All ten assigned cards are connected: Mistake, Poisoned Pawn, Suicide Bomber, Transcendence, Trojan Horse, High Ground, Evasion, Counterattack, Gale and Periodic Collapse. Evasion now uses a shared capture-contact contract and explicit chance continuation for ordinary, En passant, Jump, Portal, multiple-target and large-footprint move records; the piece identity is relocated and the original capture resumes. Generic removal reactions now include Vigilance protection, Wizard mana restoration, Magic Girl Surge/refresh, and Resolve Pawn-capture readiness.

Periodic Collapse preserves a large-piece identity on partial body contact and dispatches completed removal only when the body-damage rule destroys the identity. Cell installations and cell-bound pending triggers are cleared for collapsed cells.

## Deferred parity boundaries (not Task 31 implementation blockers)

- Task 35: seeded V19 RNG replay and exact chance outcome/word-consumption parity for stochastic effects.
- Task 34: Quantum branch processing before Periodic Collapse.
- Task 33: Recurrence/Undead resurrection and restoration of original identity/base type/state/return position.
- Cross-card death consequences: full Reaper/Democracy/terminal-priority parity for every environmental removal source remains unproven.
- Full card-specific differential matrices, every cross-route scenario, full regression, optimized/release build and Deep CFR remain deferred. The focused Evasion smoke is not a substitute for exhaustive V19 parity validation.

See `NATIVE_TASK31_CAPTURE_PIPELINE_REPORT_V0.27.md` for the detailed implementation and runtime record.

## Basic build/runtime check

- Clang C++20 `-O0` shared-library build: PASS.
- OpenSpiel 2.0.2 registration and initial-state smoke: PASS.
- Initial legal actions: 20; observation/information tensor: 36,309 each; clone: PASS.
- Evasion focused smoke: seven equiprobable destinations; existing Bishop identity escaped to `a3`, Evasion consumed, and Pawn capture resumed: PASS.
- Three pre-existing compiler warnings remain; no compile errors.

## Next task

**Task 32 — Dynamic Piece Movement**: Trickster, Parrot, Don Quixote, Grappler, Parry. Keep the implementation order sequential; do not run card-by-card verification as a prerequisite. Full verification remains consolidated/deferred.
