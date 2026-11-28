# AugmentChess Native OpenSpiel — Current Status (v0.28 / Task 32 closeout)

Date: 2026-11-25  
Base: v0.27 Task 31 capture/removal closeout  
Latest implementation task: `NATIVE-CARDS-32` (dynamic piece movement; seeded chance parity retained for Task 35)

## Scope and preserved policy

- Eligible AI catalogue: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations; registration coverage is not complete-functionality evidence.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains eligible; Draft selection remains excluded.
- Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## Task 31 — Capture / Removal Pipeline

Task 31 remains implementation-closed. `NativeRemovalEvent` distinguishes complete identity removal from large-body fracture and routes ordinary capture, En passant, Checker Jump, Portal, multiple-target contact, large-piece hits, explosion chains, Gale, Periodic Collapse and Black Hole automatic removal. Evasion uses a capture-contact/chance/relocation/resumed-move contract. Generic removal reactions include Vigilance, Wizard mana, Magic Girl Surge/refresh and Resolve Pawn-capture readiness.

## Task 32 — Dynamic Piece Movement: implementation closed

Five targets are connected: Trickster, Parrot, Don Quixote, Grappler and Parry.

- Trickster uses an explicit 59-outcome initial ability chance for the pinned V19 pool, applies supported type-specific defaults, and participates in special movement paths via a shared ability-type resolver. Trickster-as-Grappler uses a non-capturing pull; Trickster-as-Don-Quixote uses turn-start movement and re-rolls its ability after each Rampage step.
- Parrot uses side-level `internal-last-movement` memory; no memory means no fabricated Knight fallback. Movement recording normalizes Don Quixote to Knight and Grappler to Queen geometry.
- Don Quixote creates a chance-selected legal Knight move when no Windmills exist. With Windmills, it follows a source-ordered shortest/fast route over remaining targets, preferring routes avoiding royal identities and dispatching intermediate removals through Task 31.
- Grappler pulls distant enemy identities to the adjacent square without moving itself or recording a capture; supported large footprints are shifted together. Both identities become bound until the relevant side makes another move.
- Parry intercepts capture before the ordinary transition, presents ten equiprobable outcomes (4/10 success), removes the attacker on success and places the defender on the attacker's landing square. Failure resumes the original capture exactly once. En passant's distinct contact and landing squares are handled separately.

## Build and smoke

- C++20 `-O0` shared-library build against OpenSpiel 2.0.2 / CPython 3.13.5: PASS.
- Task 32 focused transitions: PASS, including Trickster-as-Grappler/Don Quixote, one-/two-Windmill routes, Parry success/failure, and En passant.
- OpenSpiel initial-state smoke: PASS; 20 legal initial actions; observation/information tensor sizes 36,309; clone PASS.
- Task 31 Evasion continuation regression smoke: PASS.
- The environment-specific shared library is excluded from the ZIP; rebuild with the included build script in the target OpenSpiel environment.

## Explicit deferred boundaries

- Task 35: exact V19 seeded RNG word consumption and seed-to-outcome mapping for Trickster, Don Quixote and Parry chance events.
- Simultaneous multi-target Parry and all combinations with Counterattack/Reaper remain unverified.
- Large-footprint Grappler/Parry interactions with every installation/Portal combination are implemented where supported but not exhaustively exercised.
- Alternate/legacy Trickster pools and every non-movement special effect across all possible Trickster abilities are not claimed as exhaustively equivalent here.
- Full per-card differential matrices, complete project regression, optimized Release build and Deep CFR remain deferred.

See `NATIVE_TASK32_DYNAMIC_MOVEMENT_REPORT_V0.28.md` and `native_cpp/TASK32_BUILD_AND_SMOKE_V0.28.txt`.

## Next task

**Task 33 — Resurrection and Promotion**: Recurrence, Recycling and transformed-piece promotion candidates, preserving identity, base type, attributes, statuses and return position.
