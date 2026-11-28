# Task43 — PASSIVE Legacy Review Batch 02 (v0.41)

## Scope and source pinning

Base checkpoint: **v0.40 / Task42**.

Cards reviewed and closed:

1. Racing King (`racing-king`)
2. Religious Victory (`religious-victory`)
3. Gomoku (`gomoku`)
4. Highlander (`highlander`)
5. Hope (`hope`)
6. Moving (`moving`)
7. Mad Horse (`mad-horse`)
8. Rocket (`rocket`)
9. Locust Swarm (`locust-swarm`)
10. Summon Colossus (`summon-colossus`)

Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned V19 catalog SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

Both pinned files are unchanged from the prior checkpoint. All ten entries are `activation=PASSIVE` and `playTiming=ON_ACQUIRE` in the fixed catalog.

## Implementation closeout

- **Racing King:** terminal check is connected to the Native victory-resolution path, including the Macho Chess racing-king role case. The goal-rank transition is tested.
- **Religious Victory:** bishop counts are based on unique Native piece identities rather than occupied board cells; victory requires the source-defined three-bishop differential.
- **Gomoku:** contiguous vertical five-in-a-column victory is resolved after the relevant game transition.
- **Highlander:** the pinned November profile requires at least four distinct allied piece types including a King-role identity, with no repeated type.
- **Hope:** the owner's turn-start transition checks the surviving allied-piece threshold (King included).
- **Moving:** five consecutive moves by one identity grant Evasion. Direct acquisition and Clone/White Box-granted Moving both resolve to the canonical source card instance. The progress effect ID avoids collision with the Clone ledger effect.
- **Mad Horse:** the friendly-Knight capture continuation keeps the same actor and constrains the follow-up move to the same Knight identity.
- **Rocket:** each allied Rook receives the source-defined Knight movement component on its first move only.
- **Locust Swarm:** acquisition records the origin of eligible unmoved non-Pawn identities; the Grasshopper move is exposed through Native legal-action generation and the first use is consumed after movement.
- **Summon Colossus:** the pinned catalog classifies this card as PASSIVE / ON_ACQUIRE, although an older base definition in the engine source still contains an ACTIVE draft representation. Native follows the fixed catalog and the matching core-linked V19 profile: remove allied Pawns and identities occupying the body/core placement cells, create the 2×2 Colossus identity, and link four fixed Colossus cores. The Native acquisition completion marker prevents replay on re-import.

The acquisition queue now includes Locust Swarm and Summon Colossus. The Colossus core-cell candidate filter follows V19's pending-spawn, installation, collapsed-cell, large-body, and Quantum occupancy checks. It does not add an extra portal-installation reservation absent from the pinned V19 candidate predicate.

Victory-resolution ordering was also preserved: special victory conditions are not evaluated unconditionally on initial state import. They are evaluated on the corresponding Native transition path, avoiding a premature Bina-Mate terminal state before the first move.

## Build and tests

- Clang C++20 `-O0` Native shared-library build: **PASS**, zero errors.
- Task43 focused tests: **12/12 PASS**.
- Task42 + Task43 legacy-review suites: **24/24 PASS**.
- Task38–Task43 combined suite: **87/87 PASS**.
- Existing PASSIVE compatibility runner: **13 groups PASS**.
- Knight-transform, grouped-piece, Task36 ACTIVE transformation, and Task37 ACTIVE-card standalone regressions: **all PASS**.

Two pre-existing Task27 `-Wdangling-else` warnings remain in Reversal/Solidarity expiry handling. Task43 introduced no compiler errors.

## PASSIVE implementation status

- Enabled PASSIVE catalog: **95**.
- Implemented PASSIVE cards: **60/95 (63.2%)**.
- Earlier Task38–Task41 new-implementation batches: 40.
- Legacy Hook completeness reviews: **20/20 closed** (Task42 + Task43).
- Remaining formerly hookless PASSIVE cards: **35**.
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are implemented.

## Next task — Task44

The next ten formerly hookless cards, in pinned catalog order, are:

`iron-monarch`, `knightmate`, `last-stand`, `london-system`, `merchant-guild`, `mongolian-gambit`, `otherworld`, `overwhelm`, `pawn-conversion`, `queen-afterimage`.

Continue with Native-owned source-path implementation; do not treat registrations or metadata flags as implementation.

## Explicit validation boundaries

No exhaustive V19-vs-Native differential run was performed. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope. Focused tests do not exhaust every supported board topology, card combination, profile branch, or environmental-event ordering.
