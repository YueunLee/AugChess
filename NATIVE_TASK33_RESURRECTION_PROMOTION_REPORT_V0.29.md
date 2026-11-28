# Native OpenSpiel Task 33 — Resurrection and Promotion (v0.29)

Date: 2026-11-26  
Base: v0.28 / Task 32 Dynamic Piece Movement closeout  
Task: `NATIVE-CARDS-33`  
Status: implementation closeout with Task 34/35 boundaries retained.

## 1. Scope

This task implements the shared resurrection/promotion behavior required for:

- `recurrence`
- `recycling`
- the current pinned V19 transformed-piece promotion candidate set
- the promotion interactions that depend on the shared model: Mutation, Final Weapon and Field Promotion.

The source profile is pinned to catalog hash `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`. The original V19 JS source SHA-256 remains `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## 2. Recurrence — identity-preserving resurrection

### Implemented

- The Task 31 completed-removal dispatcher detects a removed identity carrying Recurrence and snapshots its `PieceInstance`, board token and piece-scoped effects before deletion.
- A successfully restored piece reuses the exact original `pieceId`; no replacement identity is generated.
- The snapshot retains `baseType`, `typeOverride`, color, attributes and statuses. The restoration finalizer removes Recurrence/Outpost restoration-only markers, restores piece-scoped effects, restores maximum HP where applicable, and applies the pinned-profile `moved` initialization.
- Return placement scans from the owner's home rank toward the opponent. It stops at the first row with one or more fully valid footprints. A supported 2×2 body is restored as its complete footprint with anchor and storage-cell metadata.
- If no supported footprint is available, a `pending-recurrence` effect stores the complete piece snapshot, board token, piece-scoped effects and capturing color. The turn-boundary resolver retries the placement; it does not discard the captured identity.
- On successful return, the same identity is removed from the corresponding V19 Recycling capture-history bucket, because it is no longer a captured piece.
- Judgment Exile is not incorrectly converted into Recurrence resurrection.
- The `pending-recurrence` schema contract now validates the saved identity snapshot and capture attribution.

### Explicit random-placement boundary

V19 chooses randomly among valid cells in the first eligible row. This implementation currently selects the first source-ordered cell within that row. The exact candidate sampling, seeded RNG word consumption and seed-to-square mapping are assigned to Task 35; this is not claimed as exact V19 chance parity. A 3×3 Omega body is intentionally left pending rather than flattened into the 2×2 footprint model; Task 34 owns multi-position body representation. Source-specific D4/Synchronization and Colossus-core placement restrictions are not certified by this task.

## 3. Recycling — capture history and promotion

### Capture-history representation

- Direct captures are recorded even before a player acquires Recycling, matching V19's persistent capture-history behavior.
- Each entry stores both the captured `pieceId` and effective type; legacy type-only entries remain importable.
- History is stored under the capturer's color. When a player promotes with Recycling, candidates are read from the opponent's capture-history bucket, which contains the pieces that opponent captured from the promoting player.
- A successful promotion consumes one matching captured-type entry. A Recurrence return removes the exact returned identity instead of leaving it available as a recycled piece.
- Wall and Football captures are not recorded. The current shared capture-history update is connected to direct captures; every environmental/scripted removal path has not been exhaustively shown to produce the exact V19 capture ledger entry.

### Candidate and promotion semantics

- Recycling exposes supported captured variants subject to the pinned V19 exclusion list: King, Royal Knight, Shotgun King, Dark Wizard, Merchant, Time Traveler, Vampire Lord, Colossus, Big Rook, Wall, Football, Monster, Black Hole, Coffin and Crown.
- Candidate generation is deduplicated by type while preserving an individual type entry for consumption. Pawn remains available under the source empty-pool / captured-Pawn rule.
- Big Bishop is offered only when the full 2×2 footprint can be placed; promotion writes its complete anchor, footprint and single storage-cell representation.
- Promotion keeps the moving Pawn's original `pieceId` while assigning source-compatible base-type metadata. Amazon maps to Queen base type, Missionary to Bishop base type, Monster to Pawn base type; other supported variants become their own `baseType` rather than an artificial Pawn plus `typeOverride`.
- Generic orthodox promotions and non-orthodox variants are encoded as distinct legal actions, even when they share an orthodox board token.
- The recycling-capture-pool effect ID uses a V19-compatible opaque identifier, and imported history accepts both legacy strings and identity-bearing entries.

## 4. Promotion paths integrated

- **Final Weapon:** the Amazon promotion branch is available on the ordinary final-rank promotion path when Recycling is not active.
- **Field Promotion:** the special promotion path requires both Field Promotion and Recycling, applies after the second capture, respects one-time use and consumes the selected captured-type entry.
- **Mutation:** promotion to Monster in the pinned current catalog suspends at an explicit chance node over the currently eligible adjacent candidate squares; the selected square is resolved through Task 31 removal events if occupied, and a second allied Monster receives a distinct identity. Exact seeded source outcome mapping remains Task 35.

## 5. Focused implementation smokes

The final C++ source was rebuilt with Clang C++20 `-O0` and OpenSpiel 2.0.2 / CPython 3.13.5. The following focused transition cases passed:

| Case | Result |
|---|---|
| Recurrence: captured Amazon-derived Rook returns with original identity and variant metadata | PASS |
| Recurrence: blocked home rank falls forward to next available row | PASS |
| Recurrence: captured 2×2 Big Rook returns with full footprint | PASS |
| Recycling: captured variants yield distinct promotion actions and base-type metadata | PASS |
| Recycling: excluded categories are not exposed; Big Bishop requires a valid 2×2 landing | PASS |
| Recycling: direct capture history records victim identity/type before Recycling acquisition | PASS |
| Final Weapon: Amazon promotion | PASS |
| Field Promotion: requires Recycling and second-capture threshold, consumes one pool entry | PASS |
| Mutation: Monster promotion plus distinct-identity twin summon chance | PASS |
| Task 32 dynamic movement regression smoke | PASS |
| Task 31 Evasion chance/relocation/resumed-capture regression smoke | PASS |
| OpenSpiel registration: 20 initial legal actions; observation/information tensors 36,309; clone | PASS |

Build warnings: two existing `-Wdangling-else` warnings in the Task 27 Reversal/Solidarity boundary code (source lines 2467–2468); no compilation errors.

C++ SHA-256: `59fd413c4ce24f82986f76ea913534b33d00d49a76092fe36cab2df1dda3b7d7`  
Task 33 focused smoke SHA-256: `1fb8439506384b63c4f7be7a227ae3115649d25d3fff2bf3eea04faf4fcbd5f0`

Full output: `ai/openspiel/native_cpp/TASK33_BUILD_AND_SMOKE_V0.29.txt`.

## 6. Preserved policy

- AI exclusions remain exactly `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains AI-eligible.
- Draft selection remains outside the AI action space.
- No Node.js runtime call is introduced into the native training path.

## 7. Explicit deferred boundaries

1. **Task 34 — Multi-position Piece Representation:** 3×3 Omega/Schrödinger multi-position bodies and any return/landing behavior requiring those representations.
2. **Task 35 — Chance and Dynamic Selection:** exact V19 seeded RNG state/word consumption and seed-to-outcome mapping for Recurrence target selection, Recurrence return-cell selection and Mutation twin placement.
3. Source-specific Recurrence landing restrictions involving D4/Synchronization and Colossus-core are not exhaustive in this task.
4. Recycling history is connected to direct capture events; exact source-ledger parity for every environmental, scripted and simultaneous multi-removal cause remains pending the broader cross-card work.
5. The focused suite is implementation smoke, not a complete V19 differential oracle matrix. Full regression, optimized Release build and Deep CFR remain deferred.

## 8. Next implementation task

**Task 34 — Multi-position Piece Representation**: Quantum Mechanics and Schrödinger's Pawns; represent a single identity at multiple live positions in the game state, including movement, capture, observation and collapse semantics.
