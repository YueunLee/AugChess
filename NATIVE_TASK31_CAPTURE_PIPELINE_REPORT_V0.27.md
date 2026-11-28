# Native OpenSpiel Task 31 — Capture / Removal Pipeline (v0.27 closeout)

## Result

`NATIVE-CARDS-31` implementation is closed for the assigned ten-card batch. The Native engine now uses a shared identity-removal event model across the capture/removal routes listed below, and the ten assigned cards are connected to those common events. This is an **implementation closeout**, not a claim of complete V19 behavioral equivalence: source-seeded chance parity and cross-task mechanics remain explicitly deferred.

## Shared removal model

`NativeRemovalEvent` snapshots the removed piece identity, owner, effective movement type, capturer attribution, removal cause, contact square, pre-removal footprint, and whether the identity was actually removed. Event capture and board mutation are separate. In particular, damage to one cell of a large piece is not misreported as a completed capture when the piece identity survives.

The processing order is:

1. Collect ordered identity/contact candidates from the movement or automatic-effect path.
2. Apply the actual board/identity mutation, including full removal versus large-body fracture.
3. Dispatch common removal reactions from immutable pre-removal snapshots.
4. Dispatch direct-capture-only aftermath, then chained explosions / retaliation / delayed chance effects in source order.

## Connected routes

The common event model is wired into:

- ordinary direct capture;
- En passant and Checker Jump auxiliary capture;
- Portal entry and exit capture targets;
- multi-target captures and Mistake's ordered candidate identities;
- large-piece footprint contact, health hits, and complete identity removal;
- explosion-chain removals;
- Gale isolation removals;
- Periodic Collapse removals and partial large-body fractures;
- Black Hole automatic occupant removal and other Native automatic-removal call sites routed through the dispatcher.

Automatic removals carry a cause and explicit capturer attribution; they are not silently treated as ordinary direct captures. Partial large-body damage records the contact but does not dispatch completed-identity aftermath unless the identity is actually removed.

## Ten-card implementation closeout

| Card | Integrated behavior |
|---|---|
| Mistake | Retains ordered victim identity and exact contact square across normal, En passant, Jump, Portal-entry and large-piece candidate paths; reversal consumes the selected identity/contact rather than inferring from the landing square. |
| Poisoned Pawn | Applies the marked Pawn's poison-stun lifecycle to the surviving attacker after a completed direct capture. |
| Suicide Bomber | Starts explosion resolution from the captured identity's contact cell; secondary chain removals use separate automatic-removal events. |
| Transcendence | Queues the upgrade chance for a surviving capturing mover after immediate capture/retaliation effects. |
| Trojan Horse | Applies the stored-Pawn retaliation at the actual captured contact square and removes the qualifying attacker; Colossus and Shotgun King remain excluded. |
| High Ground | Evaluates the actual contacted victim cell, including En passant, Jump, Portal entry/exit and large-body footprint contacts. |
| Evasion | Uses a shared ordered capture-contact list for ordinary, En passant, Jump, Portal, multiple-target and large-footprint move records. Opens an explicit `capture-evasion` chance node, relocates the existing piece identity (including the large footprint), consumes Evasion and resumes the original attack. Active-card selection includes large pieces. |
| Counterattack | Applies retaliation to the actual attacker across ordinary and large-piece capture paths; removes the attacker identity and restores the charged Pawn at the attacker's origin. |
| Gale | Removes isolated pieces through automatic-removal events, preserving the source-specific capturer-side attribution and royal termination handling present in the Native path. |
| Periodic Collapse | Resolves exact collapsed-cell contacts. A partial large-body hit fractures the footprint while preserving identity; complete removal is dispatched only when the body-damage rule removes the identity. Collapsed-cell installations and cell-bound pending triggers are cleared. |

## Shared V19 capture reactions added

The common removal dispatcher additionally records these generic reactions for completed identity removals:

- Vigilance protection and its owner-turn duration;
- Wizard mana restoration;
- Magic Girl Surge activation/refresh and turn-boundary expiry;
- Resolve's Pawn-capture readiness marker.

Recycling/Medium capture-memory changes remain limited to direct captures. Recurrence and Undead resurrection are not folded into Task 31; their restoration/identity lifecycle remains Task 33 work.

## Evasion implementation details

The former ordinary-capture prehook was replaced by a move-level capture contract. It gathers contacts from the move's actual capture metadata, checks protection suppression across the attack, finds the first eligible Evasion identity with a legal destination, and stores the original move for continuation. The chance continuation validates the source identity, resume action, Evasion state, and unique destination set before applying the escape and resuming the attack. Observation metadata now distinguishes `capture-evasion` from the existing Stake Evasion chance.

A basic runtime scenario was exercised: Black Pawn `c5` attacks White Bishop `b4` carrying Evasion. The Native transition opens seven equally weighted escape outcomes; selecting the first moves the *same Bishop identity* to `a3`, consumes its Evasion status, and resumes the Pawn capture onto `b4`. This is a focused transition smoke check, not a V19 differential oracle for every capture combination.

## Code and ledger changes

Primary source: `native_cpp/augment_chess_v19_native_pieces.cc`.

Important shared functions and structures:

- `NativeRemovalCause`, `NativeRemovalEvent`
- `Task31SnapshotRemoval`, `Task31RemoveWithEvent`
- `Task31DispatchRemovalEvents`, `Task31DispatchCaptureEvents`
- `Task31CaptureContacts`, `Task31ResolveEvasionContract`
- `Task31EvasionDestinations`, `Task31ApplyEvasionRelocation`
- `Task31RecordNewCardCaptureReactions`, `Task31AdvanceTurnBoundary`

`NATIVE_PORT_TASKS.json` records the closeout, runtime smoke and remaining boundaries. The V19 oracle source remains pinned and unchanged at SHA-256:

`a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`

## Build and basic runtime checks

Environment: CPython 3.13.5, OpenSpiel 2.0.2, Clang C++20.

- Clang C++20 `-O0` shared-library build: **PASS**.
- OpenSpiel game registration and initial state: **PASS**.
- Initial legal actions: **20**.
- Observation tensor: **36,309**.
- Information-state tensor: **36,309**.
- State clone: **PASS**.
- Focused Evasion chance/relocation/resumed-capture smoke: **PASS** (seven equally weighted destinations; identity preserved; Evasion consumed).
- Three existing compiler warnings remain: one string-plus-integer expression and two dangling-else warnings. No compile errors.
- The environment-specific shared library is intentionally excluded from the distributable ZIP; rebuild it with the included development build script in the target OpenSpiel environment.

## Explicit deferred boundaries

1. **Chance/RNG parity (Task 35):** Mistake, Evasion, Transcendence and other stochastic effects use explicit OpenSpiel chance outcomes. They do not yet reproduce the V19 seeded RNG stream, exact word consumption or seeded outcome order.
2. **Quantum pre-collapse processing (Task 34):** Quantum branch resolution that the V19 source performs before collapse is not part of this task.
3. **Resurrection (Task 33):** Recurrence/Undead restoration, including identity/base-type/state/return-position preservation, remains Task 33.
4. **Cross-card death consequences:** Reaper, Democracy, terminal priority and every environmental-removal consequence are connected only where listed in current Native paths; complete equivalence for every automatic-removal cause has not been established.
5. **Differential validation:** Per-card V19 oracle matrices, all capture-route combinations, complete Native regression, optimized/release build, and Deep CFR were intentionally not run. The current build and focused smoke establish compile/runtime viability only, not exhaustive V19 parity.

## Policy preservation and next task

The AI-excluded cards remain exactly `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, and `premove`. Death Squad remains eligible. Draft selection remains excluded from the AI action space. No excluded card definition or normal gameplay path was removed.

Task 31 implementation is closed with the above explicit deferred boundaries. The next implementation task is **Task 32 — Dynamic Piece Movement**: Trickster, Parrot, Don Quixote, Grappler and Parry. Full validation remains consolidated/deferred as requested.
