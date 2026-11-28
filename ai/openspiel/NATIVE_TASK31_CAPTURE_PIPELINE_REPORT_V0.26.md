# Native OpenSpiel Task 31 — Capture / Removal Pipeline (v0.26)

## Result

Task `NATIVE-CARDS-31` introduces a shared event-based capture/removal path and connects the ten requested cards/effects. This is an **implementation checkpoint with explicit V19 parity boundaries**, not a declaration that every combination has been proven equivalent.

## Core model

The Native transition now records each removal through `NativeRemovalEvent`. The event snapshots the pre-removal identity, owner, effective movement type, capturer attribution, removal cause, contact square, and footprint. It also records whether the identity was actually removed. This distinction is essential for large pieces: a hit to one body cell may fracture the body while leaving the piece identity alive; that event must not be treated as a complete capture.

The shared dispatch path is separated into:

1. **Capture/removal collection** — movement, portal contact, health, explosion, and automatic-effect paths collect identity/contact information.
2. **State mutation** — the transition performs full identity removal or large-body cell damage.
3. **Aftermath dispatch** — effects that depend on a completed direct capture (Poisoned Pawn, Trojan Horse, Suicide Bomber, Transcendence, Recycling) are applied after the mutation; automatic removals use their own cause and capturer attribution.

## Integrated card/effect paths

| Card / effect | Current Native path |
|---|---|
| Mistake | Retains the selected victim identity and exact hit square for normal, En passant, Checker Jump, large-piece and Portal-entry candidate paths; reversal removes the attacker and restores the victim at the attacker's former square. |
| Poisoned Pawn | Applies the poison-stun lifecycle to the surviving attacker after a completed direct capture of the marked Pawn. |
| Suicide Bomber | Starts explosion resolution from the recorded contact cell; chain removals are represented as separate automatic-removal events. |
| Transcendence | Queues the upgrade chance for a surviving capturing mover after immediate capture reactions. |
| Trojan Horse | Removes a qualifying capturing attacker and restores the stored Pawn identity at the captured target's contact square; Colossus and Shotgun King remain excluded. |
| High Ground | Checks the actual victim contact cell, including Portal entry/exit and large-body footprint cells, rather than only the final landing square. |
| Evasion | Active-card selection now includes large pieces and the current large-body escape reducer preserves the footprint. Generalized interception across all V19 capture contracts remains open (see below). |
| Counterattack | Ordinary and large-piece capture paths restore the charged Pawn at the attacker's origin and remove the attacker through the same removal-event model. |
| Gale | Delayed isolated-piece removals now generate automatic-removal events and preserve V19 capturer-side attribution. |
| Periodic Collapse | Uses exact ring-cell contacts; a large body fractures on partial contact and is removed only when its body-damage rule removes the identity. Installations and cell-bound pending triggers on collapsed cells are cleared. |

The same event model is also connected to relevant automatic removal paths already present in Native, including Black Hole occupant removal and explosion-chain removal.

## Main code changes

- `native_cpp/augment_chess_v19_native_pieces.cc`
  - `NativeRemovalCause` and `NativeRemovalEvent`
  - `Task31SnapshotRemoval`
  - `Task31RemoveWithEvent`
  - `Task31DispatchRemovalEvents`
  - `Task31DispatchCaptureEvents`
  - Portal entry/exit contact metadata and capture target collection
  - High Ground contact-cell predicate
  - Periodic Collapse per-cell large-body damage and cell cleanup
- `NATIVE_PORT_TASKS_v0.25.json` / `NATIVE_PORT_TASKS.json`
  - appended `NATIVE-CARDS-31`, schema version 17, exact known boundaries, verification record, and preserved policy fields.

## Explicit remaining boundaries

1. **Evasion:** the current prehook is not yet a generalized interceptor over every V19 capture record. En passant, Portal-entry, Checker Jump, multiple-target, and some large-body combinations still need a common candidate/escape contract.
2. **Chance parity:** Mistake, Evasion, and Transcendence are represented with chance nodes, but seeded V19 RNG word consumption and outcome parity are not certified. This belongs to the later chance/selection task.
3. **Generic capture reactions:** V19's complete generic reaction routine is broader than the ten requested effects. Vigilance protection, Wizard mana, Magic Girl surge/refresh, and Pawn-capture note updates are not all reproduced. Recurrence and Undead resurrection are deliberately left to Task 33.
4. **Periodic Collapse cross-card state:** the exact cell/large-body removal behavior and cell cleanup are implemented, but the pre-collapse Quantum branch resolution is deferred to Task 34. Terminal/Reaper/Democracy effects for every automatic-removal cause have not been differentially proven.
5. No individual card oracle, differential test matrix, all-card regression, or Deep CFR run was performed, matching the request to defer validation. The ten cards must not be reported as fully V19-equivalent until those implementation boundaries are closed and the later consolidated validation is run.

## Build and basic runtime smoke

Environment: CPython 3.13.5, OpenSpiel 2.0.2, Clang C++20.

- Clang `-O0 -g0 -fPIC -shared` build: **PASS**.
- OpenSpiel registration smoke: **PASS**.
- Initial legal actions: **20**.
- Observation tensor: **36,309**.
- Information-state tensor: **36,309**.
- State clone: **PASS**.
- Three pre-existing compiler warnings remain (string-plus-int and two dangling-else warnings); no compile errors.
- The standard optimized build script exceeded the command time limit; the successful developer build used Clang `-O0`.

V19 source pin is unchanged:

`a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`

## Policy preservation

The AI exclusions remain exactly `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, and `premove`. Death Squad remains AI-eligible. Draft selection remains excluded from the AI action space.

## Next implementation task

Do **not** start Task 32 yet. Close the remaining Task31 Evasion and generic removal/reaction boundaries first; then proceed to Dynamic Piece Movement (Task 32). Full card-specific verification remains deferred as requested.
