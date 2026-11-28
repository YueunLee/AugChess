# AugmentChess Native OpenSpiel — Current Status (v0.30 / Task 34 partial checkpoint)

Date: 2026-11-26  
Base: v0.29 Task 33 Resurrection and Promotion closeout  
Latest implementation task: `NATIVE-CARDS-34` (multi-position representation; partial, runtime blocked)

## Scope and preserved policy

- Eligible AI catalogue: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations; registration coverage is not complete-functionality evidence.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains AI-eligible; Draft selection remains excluded.
- Pinned V19 source SHA-256 remains `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.
- Native training transitions do not call the Node/V19 runtime.

## Closed implementation tasks

- **Task 31 — Capture / Removal Pipeline:** implementation closed; complete environmental/scripted/simultaneous removal parity and cross-card consequences remain deferred.
- **Task 32 — Dynamic Piece Movement:** implementation closed; source-derived chance support and multi-target/cross-card parity remain deferred.
- **Task 33 — Resurrection and Promotion:** implementation closed; 3×3 Omega integration was carried into Task 34, and chance support / Recycling environmental ledger parity remain deferred.

## Task 34 — Multi-position Piece Representation

**Status: `PARTIAL_IMPLEMENTATION_RUNTIME_BLOCKED` — NOT CLOSED.**

Changes in v0.30:

- One canonical piece identity can expose a physical anchor and a Quantum alternate position without creating another `PieceInstance`.
- Board identity/character lookup and movement geometry resolve the alternate branch to the same identity.
- The owner gets branch-aware movement; an opponent gets only the V19-selected projection derived from imported `visibilitySalt`.
- Quantum Mechanics uses move-derived, non-capture candidate support as an explicit chance node; source special movement and full branch-fit/safety parity remain incomplete.
- Schrödinger's Pawns use sequential without-replacement candidate selection, one alias per selected Pawn, forced first-observation illusion and owner-next-piece-move capture-lock expiry.
- Quantum observation has explicit 70/30 later outcomes; first observation is forced illusion. The vacated-square continuation is limited to Pawn movers; non-Pawn failed illusion captures return to the same actor.
- Omega is represented as one identity with a validated 3×3 footprint, separate cardinal dash movement and cumulative swept cells. Recurrence placement/restoration accepts 3×3 Omega footprints.
- The source-derived tensor layout is expanded to 36,501 features (board stride 174, board block 11,136, metadata 1,364). Runtime confirmation remains pending.

### Runtime blocker

`build_native_large_effects_dev.sh` stopped before compiler invocation because this environment has no Python `pyspiel` module:

`ModuleNotFoundError: No module named 'pyspiel'`

No v0.30 C++ build, native runtime smoke, or differential validation is claimed. Python smoke syntax, Ledger JSON parsing and C++ lexical delimiter checks passed. See `native_cpp/NATIVE_TASK34_MULTIPOSITION_REPORT_V0.30.md` and `native_cpp/TASK34_BUILD_AND_SMOKE_V0.30.txt`.

### Task 34 remaining work

- Full `v11QuantumCandidateDestinations` / `v11QuantumBranchFits` / `v11QuantumCandidateImmediatelyAttacked` semantics, including special movement and attack overlays.
- Omega `moveRestrictionCode`, neutral installation captures/destruction and full swept-path cross-card consequences.
- Omega interactions with Reaper, Counterattack, Parry, protection, High Ground and other effects.
- D4/Synchronization/Colossus-core Recurrence placement restrictions.
- Native build, six Task 34 focused smokes, Task 31–33 regression smokes and source differential checks.

## Task 35 — Chance Support and Probability Semantics

The user's clarified policy explicitly removes the requirement to reproduce the same V19 random seed, internal PRNG state, random-word stream or seed-to-identical-outcome sequence.

Task 35 must instead complete:

- state-dependent candidate support;
- conditional chance-request occurrence and order;
- raw-to-final outcome mapping and probability distribution;
- resulting game-state transition semantics.

This applies to Recurrence, Mutation, Quantum Mechanics, Schrödinger's Pawns, Trickster, Don Quixote, Parry, Evasion and other deferred stochastic paths.

## Remaining project milestones

1. Finish Task 34 and qualify its runtime behavior.
2. Complete Task 35 chance support / probability semantics.
3. Complete cross-card environmental/scripted removal, Recycling history, Trigger/Response and terminal-priority parity.
4. Finish exact player-specific Information State, Perfect Recall and hidden-information noninterference.
5. Run consolidated V19 differential matrices, complete regression, optimized Release build and native performance acceptance.
6. Only after full restricted-profile parity, enable full-game Deep CFR training and evaluate convergence / playing strength separately.

Full V19 differential matrices, full project regression, optimized Release build and Deep CFR remain deferred; no training-readiness claim is made.
