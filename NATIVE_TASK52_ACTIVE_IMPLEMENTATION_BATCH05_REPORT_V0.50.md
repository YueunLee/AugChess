# Task52 — Native ACTIVE batch 05 implementation report (v0.50)

## Scope and source pin

Task52 implements the next ten enabled ACTIVE cards in the fixed V19 catalog:

1. Jester
2. Judgment
3. Lobster
4. Log
5. Ordination
6. Pegasus
7. Standard Bearer
8. Taunt
9. Ice Sheet
10. Reverse Pawns

The source pin is `src/engine-v19-source.js` SHA-256 `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`; the catalog SHA-256 is `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f` and catalog hash is `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`. All ten are `activation=ACTIVE` and `enabled=true`. The six established AI exclusions remain unchanged.

## Implementation details

- **Jester:** selection and application now share the V19 `cardIdentityType` predicate, including the Regency-heir identity exception. It changes the selected Queen identity to Jester without replacing that identity.
- **Judgment:** target generation and action application use the V19 November-expansion predicate: opposing non-King-Augment targets with at least three `capturesMade`, excluding Wall, Football and Black Hole. The prior implementation incorrectly used `CardIsRoyal`/large-body exclusions. The target identity is removed from all footprint cells, retains its metadata off-board, and is scheduled for return after 17 half-turns. On return, occupied destination cells are removed through the shared removal-event path before the exiled identity is restored. A regression case now exercises this collision.
- **Lobster:** placement follows the common V19 piece-placement constraints and rejects duplicate pending reservations. It schedules a summon for `currentPly + 2`; at resolution it spawns a Pawn-based identity with `typeOverride=lobster`, preserving the source identity model and fresh-capture timing. A blocked due square cancels the summon rather than spawning immediately elsewhere.
- **Log:** the card transforms the selected Pawn identity into a Log and initializes structured `logDir`. An adjacent direction action records `{dr, dc}` without moving the piece. At the owning side's next turn start, it rolls one square; capture uses the common removal-event pipeline. Direction data is retained in the accepted state schema.
- **Ordination:** selecting one friendly Bishop promotes it to Cardinal and sacrifices the first other friendly Bishop in row-major board iteration, matching V19 rather than the former evaluation-based choice.
- **Pegasus / Standard Bearer:** selected friendly Rook/Pawn identities are transformed using the shared V19 selected-transform predicate, without an extra King-Augment-role exclusion absent from that contract.
- **Taunt:** the no-target action is offered only when an eligible opposing piece exists. It blocks backward movement for the opposing side's next turn and expires at that turn's end.
- **Ice Sheet:** targeting matches V19's production-ranged predicate plus the unconditional Magic Girl, Berserker and Trickster exceptions. Target pieces receive a three-turn status; movement validation restricts them to one-square moves and the countdown is advanced on the affected side's turns.
- **Reverse Pawns:** requires an opposing Pawn, rejects an already active reverse-pawn effect, and enforces V19's conflict with Rule Ticket / Macho Chess by scanning both inventories, active global rule effects, and pending Rule Ticket payloads. It reverses the opposing Pawn direction for three opposing turns.

## Shared engine changes

The card-specific predicates are centralized for candidate generation and state application to avoid action-generation/application disagreement. The Log turn-start roll is routed through shared capture/removal events. Judgment's timed return is resolved from a snapshot so removal observers cannot invalidate the active global-effect iterator. The Native test runner now includes the Task52 suite.

## Verification

- Environment preflight: PASS.
- Clang 17 / C++20 `-O0` Native build: PASS, zero compile errors. Two pre-existing dangling-else warnings remain at the Task27 Reversal/Solidarity cleanup code.
- Task52 focused tests: **14/14 PASS**.
- Existing plus Task52 pytest regression: **235/235 PASS**, executed in three groups (98 + 62 + 75) because running the full suite in one command is subject to the command time limit.
- Independent Native regression runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256 checks: **3/3 PASS**.
- Legacy pytest functions still emit 32 `PytestReturnNotNoneWarning` warnings; they are pre-existing test-style warnings, not failing tests.
- ZIP CRC, SHA-256, file count and core-file hashes checked after packaging.

## Completion boundary

Task52's ten cards have Native candidate-generation and state-transition paths plus focused regression coverage. This does not claim exhaustive V19-vs-Native equivalence over every board topology, every simultaneous card combination, every hidden-information projection or every event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; stochastic behavior is evaluated by support, probability distribution, request ordering and resulting state semantics.
