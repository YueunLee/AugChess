# Native OpenSpiel Task 34 — Multi-position Piece Representation (v0.30 partial checkpoint)

Date: 2026-11-26  
Base: v0.29 / Task 33 Resurrection and Promotion closeout  
Task: `NATIVE-CARDS-34`  
Status: **PARTIAL IMPLEMENTATION — RUNTIME BLOCKED; NOT CLOSED**

## 1. Scope and source pins

This checkpoint starts the shared state-model work for:

- Quantum Mechanics (`quantum-mechanics`)
- Schrödinger's Pawns (`schrodinger-pawns`)
- 3×3 Omega / Omega-Chesstron footprint and movement
- Recurrence placement/restoration for a 3×3 Omega body

The authoritative source remains `src/engine-v19-source.js`, SHA-256:

`a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`

The supported catalogue profile remains `beta-public-cards-v19`, hash:

`Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

The source file was not modified.

## 2. Identity and board model

### Implemented in this checkpoint

- A multi-position piece has one canonical `PieceInstance` and one `pieceId`. Its original board anchor remains the physical storage location; alternate Quantum position(s) are represented in identity metadata.
- `Task34MultiPositionSquares` normalizes the pinned profile's `multiPositionSquares` representation and the existing V19-compatible `quantumSquare` field through one occupancy accessor.
- `PieceIdAt` and `PieceCharAt` resolve the alternate cell to the same identity. The alias is not inserted as a second `PieceInstance`.
- Movement generation uses an ephemeral board projection. The owner sees and may move from each supported branch; an opponent sees only the one V19-selected projected branch.
- When the owner moves from an alternate branch, the same identity is materialized at that square, the Quantum alias is collapsed, and the ordinary shared transition pipeline executes the move.
- Information-state strings and tensors encode the owner-side anchor/alias distinction. Opponent projections omit the hidden alternate and Quantum-only metadata.
- The board stride is now 174, the board feature block 11,136, metadata block 1,364, and source-derived information-state tensor size 36,501. These are source constants only until the native runtime is rebuilt.

### Visibility projection

`Task34QuantumSwapBit` mirrors the V19 `quantumSwapBit(visibilitySalt, pieceId)` mapping. It uses the already imported `visibilitySalt` to produce the opponent's deterministic single-branch view.

This is not a requirement to reproduce the production RNG seed, PRNG state, or random-word stream. The hidden branch pair itself is never exposed to the opponent's information tensor/string.

### Current schema boundary

The pinned V19 Quantum state uses one alternate branch per identity. The importer and validator currently enforce this source-profile shape; a generalized arbitrary-size set of alternate branches is not claimed.

## 3. Quantum Mechanics

### Implemented in this checkpoint

- A pending `quantum-pending` card effect is resolved after an eligible owner move.
- Alternate destinations are drawn from the same identity's currently generated Native non-capturing ordinary move destinations, rather than from arbitrary empty board cells.
- The current candidate list filters the actual destination, captures, En passant, castling, health-hit/special moves, Merchant purchase, Portal entry/exit, large-piece movement, promotion, occupied/reserved cells, blocking installations and collapsed cells.
- Candidates are ordered by square name and the chance node is uniform over the supported Native candidate set.
- The selected alternate is stored on the original identity, with the first-observation illusion flag set.
- Both Quantum Mechanics and Schrödinger's Pawns use the V19 first-observation-forced-illusion contract.
- Subsequent observation uses an explicit 70% illusion / 30% actual chance when the alternate branch can survive; if it cannot survive, only the actual outcome remains.

### Known source-coverage gap

The current destination support is not yet a full port of `v11QuantumCandidateDestinations`, `v11QuantumBranchFits`, and `v11QuantumCandidateImmediatelyAttacked`. In particular, complete Portal, Siege Ram, synthetic capability movement, large-footprint geometry, pending-spawn restrictions and source-equivalent attacked-square probes are not all represented. The Native `SquareAttacked` check is an approximation and may not match every V19 non-orthodox attack overlay.

Therefore the current chance support is an implementation step, not a V19 differential PASS.

## 4. Schrödinger's Pawns

### Implemented in this checkpoint

- Candidate generation excludes Pawns already marked Quantum.
- Up to four eligible allied Pawns are selected sequentially without replacement.
- After each selection, the remaining candidate set is refreshed against the current board and previously reserved alternate cells.
- Every selected Pawn keeps its original identity and receives one alternate position, `quantumFirstObservationFails`, `quantumSource=schrodinger-pawns`, and the temporary capture lock.
- The capture lock is cleared after that owner's next completed piece move, not merely at a generic turn boundary.
- The lock is retained when a Quantum observation collapses the identity.
- The special vacated-square illusion continuation is restricted to Pawn movers. A failed non-Pawn illusion capture returns to the same actor without forcing the non-Pawn capture through the board geometry.

The chance node represents the current candidate pool with explicit OpenSpiel outcomes; identical V19 random seeds and random-word consumption are not required.

## 5. 3×3 Omega / Omega-Chesstron

### Implemented in this checkpoint

- Omega identity is distinguished from an ordinary 2×2 Colossus through the `omegaChesstron` marker / normalized Omega type.
- Authority-state import and validation accept a 3×3 anchor/footprint with one canonical identity and a single storage cell.
- `LargeFootprint` resolves all nine occupied cells while retaining one `pieceId`.
- Recurrence's home-row candidate search and restoration can select and restore a full 3×3 footprint rather than flattening it to 2×2.
- Omega movement has a separate cardinal 3×3 dash path. The move stores cumulative `swept_cells` for every intermediate body placement. Identities encountered along the swept path are deduplicated and removed once through the existing removal path.
- Omega attack geometry uses the swept path, and High Ground capture checks include swept cells.

### Known source-coverage gap

The current Omega movement implementation conservatively fails closed when the swept route intersects unsupported installations, another Omega identity, or Colossus-core. It does not yet port the full `moveRestrictionCode`, all source-authorized neutral installation captures, all installation destruction consequences, or every cross-card capture reaction. Reaper, Counterattack, Parry, protection and terrain interactions require further source reconciliation and differential coverage.

Recurrence's D4/Synchronization/Colossus-core placement restrictions also remain incomplete. Task 34 is not closed on the basis of 3×3 footprint representation alone.

## 6. Focused smoke added, but not executed

Added:

`ai/openspiel/native_cpp/smoke_task34_multiposition.py`

It contains six focused scenarios:

1. Quantum Mechanics uses a move-derived alternate candidate support, exposes a normalized chance node, and redacts the hidden branch from the opponent.
2. Schrödinger's Pawns performs sequential without-replacement selection and preserves one identity per Pawn.
3. Moving from an alias materializes the original identity at that position.
4. A first-observation Pawn illusion uses the vacated-square move while preserving the Schrödinger capture lock.
5. A first-observation non-Pawn illusion capture is rejected without forcing the capture or consuming the actor's turn.
6. Omega imports as one 3×3 identity and exposes a cardinal dash with updated nine-cell footprint.

The script passes Python syntax compilation. It was **not executed** because `pyspiel` is unavailable in this environment.

## 7. Build and verification record

- Original v0.29 ZIP SHA-256 was verified before modification:
  `17898e6052fc51f0ecc02e4deeda2171245006f320a4092ae7fda700f6299f5f`
- The original v0.29 archive passed ZIP CRC validation before modification.
- V19 source SHA-256: unchanged / PASS.
- Ledger JSON parse: PASS.
- Task 34 smoke Python syntax: PASS.
- C++ lexical delimiter check: PASS.
- Native C++ build: **BLOCKED_ENVIRONMENT**.
- Build script stopped before compiler invocation with:
  `ModuleNotFoundError: No module named 'pyspiel'`.
- `spiel.h` and `pyspiel.so` were not found in the provided working project or environment.
- Consequently, no v0.30 C++ compilation, OpenSpiel runtime, Task 34 smoke, differential test, or tensor runtime verification is claimed.

Native C++ source SHA-256:

`023f9a1629e63bd2d0917fffa75b610379bbfb2b1397b47ff1912fb9eba3ebe5`

Task 34 smoke source SHA-256:

`037d3813e37a3ba8e6df0585c5834fa06de374238831470c01bb3a60066be776`

## 8. RNG / chance policy clarified by the user

The project does **not** need to reproduce the same V19 production random seed, internal PRNG state, random-word stream, or seed-to-identical-outcome sequence.

The stochastic-transition acceptance target is instead:

- correct source-derived, state-dependent candidate support;
- correct conditional chance-request occurrence and ordering;
- correct raw-to-final outcome mapping and probability distribution;
- correct resulting game-state transition.

Task 35 is therefore redefined as **Chance Support and Probability Semantics**, not exact seeded RNG replay.

## 9. Closeout decision and next steps

Task 34 remains **IN PROGRESS / PARTIAL**. It is not marked implementation-closed because the modified native source could not be compiled or executed here, and the source-derived Quantum/Omega edge cases listed above remain incomplete.

Continue Task 34 in this order:

1. Rebuild against the pinned OpenSpiel 2.0.2 / CPython `pyspiel` environment and run the six focused smokes.
2. Resolve any compile/runtime defects exposed by those smokes.
3. Complete the Quantum branch-fit, special-movement candidate support and attack-safety contracts against V19.
4. Complete Omega swept-cell movement restrictions, installation capture/destruction and cross-card removal effects.
5. Complete D4/Synchronization/Colossus-core Recurrence landing semantics.
6. Run the Task 31–33 regression smokes after Task 34 changes, then close Task 34 only when implementation and focused runtime evidence pass.

After Task 34 closeout, Task 35 should compare the state-dependent chance supports, conditional request order, outcome mapping and probabilities for the previously deferred chance paths. Exact seed replay is explicitly out of scope.

Full V19 differential matrices, full project regression, optimized Release build, native performance acceptance and Deep CFR remain deferred.
