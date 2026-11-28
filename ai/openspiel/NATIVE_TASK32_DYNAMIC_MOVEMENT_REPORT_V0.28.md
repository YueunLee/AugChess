# Native OpenSpiel Task 32 — Dynamic Piece Movement (v0.28)

Date: 2026-11-25  
Base: v0.27 / Task 31 Capture-Removal Pipeline closeout  
Task: `NATIVE-CARDS-32`  
Status: implementation closeout; seeded RNG parity remains assigned to Task 35.

## 1. Scope

This task extends shared movement/ability resolution and connects the following five cards/piece abilities:

- Trickster
- Parrot
- Don Quixote
- Grappler
- Parry

The implementation is in `native_cpp/augment_chess_v19_native_pieces.cc`. It preserves the existing 266-card AI-eligible catalogue and the existing six AI exclusions (`cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`). Death Squad remains eligible; Draft selection remains outside the AI action space.

## 2. Shared movement/ability changes

### Trickster

- Replaced the implicit Queen/Knight fallback with an explicit `trickster-initial` chance continuation after the Rook-to-Trickster transformation.
- The current pinned V19 movement pool yields 59 supported Native type outcomes. The selected type is committed to `tricksterMoveType`, then type-specific initialization is applied where required: Colossus HP, Big Rook HP, Wizard mana, Windmill mode, Bear/Hedgehog retaliation counters, Reaper count, and the current Thief submerged/wanted state.
- Added a shared `Task32PieceAbilityType` resolver so Trickster abilities that have special turn behavior are not treated as geometry-only aliases.
- Trickster-as-Grappler generates the actual `grappler-pull` special action, not a normal Queen capture.
- Trickster-as-Don-Quixote participates in the automatic turn-start movement. During its Windmill Rampage, the ability is re-rolled after every automatic step through a real chance node; selecting Don Quixote again resumes the remaining Rampage from the new square.

### Parrot

- Parrot movement uses the side's stored `internal-last-movement` profile, including supported movement metadata such as Windmill mode.
- Its copied profile is updated through the shared movement-memory recording path. Don Quixote is normalized to Knight movement and Grappler to Queen geometry when recorded.
- With no stored movement profile, Parrot has no generated moves. The previous arbitrary Knight fallback was removed.

### Don Quixote

- At the owner's turn start, every active Don Quixote ability is processed in board order.
- With no Windmill target, legal Knight destinations are exposed as an explicit `don-quixote-choice` chance node; the chosen relocation is free and preserves the active player's turn.
- With Windmills present, the shared route planner visits all remaining Windmills. For the pinned current profile it uses the V19 fast-route threshold where applicable, and otherwise uses an A* search over `(square, visited-target-mask)` with the same Knight-neighbor ordering, shortest-route objective, and MST lower bound as the source planner.
- The planner first seeks a route avoiding royal identities; only when no such route exists does it use the royal-inclusive fallback. Intermediate occupied cells are processed through the Task 31 removal-event pipeline. Identity and movement history are retained as the Don Quixote advances.
- A `donQuixoteLastActedPly` guard prevents duplicate automatic actions in the same ply.

### Grappler

- The card still transforms an allied Queen and sacrifices a distinct allied Native minor piece.
- Grappler movement is no longer modeled as Queen capture. A distant enemy on an unobstructed orthogonal/diagonal ray produces a `grappler-pull` move.
- The target's complete supported footprint is shifted so that it occupies the square immediately adjacent to the Grappler; the Grappler itself does not move and no capture event is emitted.
- Both identities receive the `grapplerBound` state. The existing shared move executor releases each bound identity when another piece of its own color makes a move.
- The target-selection pool uses the Native minor-piece classifier rather than only orthodox Knight/Bishop types.

### Parry

- A Parry-marked target intercepts an incoming capture before the ordinary move transition is committed.
- The continuation has ten equiprobable outcomes: four success outcomes (40%) and six failure outcomes (60%).
- On success, the attacker is removed through the Task 31 removal-event dispatcher; the Parry defender occupies the attacker's landing square. This distinction also handles En passant, where the contacted victim square and attacker landing square differ.
- On failure, the pending move is resumed exactly once with the current defender excluded from re-interception. The original capture is then applied normally.
- The large-footprint relocation path updates the identity's anchor, footprint, and single storage cell together.

## 3. Focused smoke results

The following implementation-level scenarios were run. These are focused transition smokes, not exhaustive V19 differential tests.

| Scenario | Result |
|---|---|
| Grappler Queen/minor transformation, non-capturing pull, adjacent relocation and binding | PASS |
| Trickster initial ability chance (59 outcomes), selected Queen geometry | PASS |
| Parrot reads side's stored Rook movement; allied Bishop move updates memory to Bishop; no-memory move set remains empty | PASS |
| Trickster selecting Grappler uses pull action | PASS |
| Trickster selecting Don Quixote invokes turn-start Knight action | PASS |
| Trickster-Don-Quixote rerolls after a Rampage step and stops when Queen is selected | PASS |
| Don Quixote no-Windmill choice and one-/two-Windmill Rampage | PASS |
| Parry 4/10 success and 6/10 failure outcomes | PASS |
| Parry direct-capture landing square and En passant contact/landing relocation | PASS |
| OpenSpiel initial-state registration, 20 legal initial actions, 36,309 observation/information tensor sizes, clone | PASS |
| Task 31 Evasion continuation regression smoke | PASS |

Build: C++20 `-O0` shared-library build against OpenSpiel 2.0.2 / CPython 3.13.5. Environment-specific `.so` output is intentionally excluded from the release ZIP.

Focused smoke source: `native_cpp/smoke_task32_dynamic_movement.py`  
C++ SHA-256: `a314aa7cc810fc2c2d31d58cf4c53bb8b473963ca5a27dbccdfd700eae18dfdc`  
Focused smoke SHA-256: `81b17a0349ddf7adf2f178528fefce50eafb9136b5c851a5e25db56cbbbf4e4b`

## 4. Explicit remaining boundaries

1. **Task 35 — seeded V19 chance/RNG parity:** Native exposes explicit OpenSpiel chance outcomes for Trickster's initial type choice and Rampage re-rolls, Don Quixote's no-Windmill move, and Parry's 40/60 response. The source-compatible seeded outcome order, PRNG word consumption, and exact seed-to-outcome mapping remain for Task 35. The probability spaces are represented; seeded replay equivalence is not claimed.
2. Multi-target actions that contact several Parry-marked identities simultaneously, and their combined interaction with Counterattack/Reaper/other capture reactions, are not exhaustively represented or differentially certified in this task.
3. The focused suite covers single-cell Grappler and Parry examples plus Don Quixote one-/two-Windmill routes. The large-footprint relocation code is implemented, but every possible large-body/installation/Portal combination is not exhaustively exercised here.
4. The current pinned V19 Trickster pool and defaults are represented. Legacy/alternate catalog pools and every non-movement special effect of all possible Trickster abilities are not asserted as exhaustively equivalent by this movement task.
5. Full card-specific V19 oracle matrices, all cross-card combinations, full regression, optimized Release build, and Deep CFR remain deferred under the project-wide verification plan.

These boundaries do not reopen the completed implementation paths above; they remain explicit follow-on parity/validation work. In particular, Task 35 owns seeded chance parity, while the later large-piece/cross-card stage owns broader multi-effect interactions.

## 5. Next implementation task

**Task 33 — Resurrection and Promotion**: Recurrence, Recycling, and transformed-piece promotion candidates, preserving the original identity, base type, attributes, status and return position.
