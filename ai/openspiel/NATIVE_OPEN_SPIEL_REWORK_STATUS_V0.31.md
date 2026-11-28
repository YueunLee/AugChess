# AugmentChess Native OpenSpiel — Current Status (v0.31 / Task 35 partial closeout)

Date: 2026-11-26  
Base: v0.30 / Task 34 multi-position checkpoint  
Latest implementation task: `NATIVE-CARDS-35` (source-derived chance support and probabilities; partial)

## Scope and preserved policy

- Eligible AI catalogue: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations; registration coverage is not evidence of complete card functionality.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains AI-eligible; Draft selection remains outside the AI action space.
- Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.
- Native training transitions do not call the Node/V19 runtime.
- **Same-seed parity is not required.** Chance parity means correct supports, conditional event order, raw-to-outcome mapping/probabilities and resulting state transitions.

## Implementation status

| Task | Status |
|---|---|
| Task 31 — Capture / Removal | Implementation closed; environmental and cross-card parity remains |
| Task 32 — Dynamic Movement | Implementation closed; broader source chance / multi-target parity remains |
| Task 33 — Resurrection / Promotion | Implementation closed; environmental capture-history parity remains |
| Task 34 — Multi-position Representation | Implementation closed for canonical identity, branch projection/movement/collapse, Schrödinger selection and 3×3 Omega representation; Quantum special-support and Omega cross-card restrictions remain explicit parity boundaries |
| Task 35 — Chance Support / Probability Semantics | Partial; tested current-profile event supports/probabilities; full Quantum and global chance inventory remain open |

## Task 34 runtime qualification

- User-supplied OpenSpiel 2.0.2, ml_collections 1.1.0 and dm-tree 0.1.10 wheels are included in `wheelhouse/cp313-linux-x86_64/`.
- Offline bootstrap creates a CPython 3.13 environment and verifies `pyspiel.so`, `spiel.h`, Abseil and JSON headers.
- C++20 `-O0` native shared-library build: PASS.
- Task 34 focused transitions: 8/8 PASS.
- Task 31/32/33 focused regressions: PASS.
- OpenSpiel initial state: 20 legal actions; observation/information tensors 36,501; Clone PASS.

Task 34 is closed at the shared identity/position representation layer. Full source-specific Quantum movement candidate parity, Omega swept-path restriction/installation consequences and Colossus-core placement remain documented limitations, not completed claims.

## Task 35 — Chance Support and Probability Semantics

Implemented and smoke-tested:

- Recurrence in the pinned `Zjr12q...` catalog: player-selected target square, not a random-target chance node. The previously unconditional `recurrence-roll` was removed from this profile. Unsupported alternate catalog profiles fail closed.
- Recurrence return: uniform chance over valid complete footprints in the first eligible home-outward row, conditional on completed identity removal. D4 placement filtering is included; Synchronization is ignored in placement mode as in the pinned V19 call.
- Mutation twin: exact aggregate probabilities for V19's `floor(raw*n/2^32)` mapping, not an assumed uniform distribution. Candidate priority/support follows the pinned source.
- Quantum: first observation forced illusion; subsequent 7/10 actual and 3/10 illusion when both outcomes survive. Candidate support remains partial.
- Schrödinger's Pawns: up to four sequential without-replacement selections; no extra Pawn Storm lock exclusion.
- Trickster: 59-outcome initial ability choice in the tested profile.
- Don Quixote: explicit no-Windmill destination chance; representative Windmill routes pass.
- Parry: 4/10 success and 6/10 failure.
- Evasion: seven-outcome uniform relocation fixture.

Task 35 is **not closed**. `v11QuantumCandidateDestinations`, `v11QuantumBranchFits` and `v11QuantumCandidateImmediatelyAttacked` are not yet fully ported. Full V19 chance-callsite coverage and all conditional event paths remain open.

## Wheelhouse dependency boundary

The bundle contains the three user-supplied wheels. Their metadata declares additional Python dependencies including `absl-py`, `attrs`, `scipy`, `PyYAML`, `numpy` and `wrapt`; those transitive wheels were not supplied. The bootstrap uses system-site packages and `--no-deps`, reports missing dependencies and verifies the narrower Native build/smoke prerequisites. It does not claim a complete standalone Python training environment.

## Remaining milestones

1. Continue Task 35: source-exact Quantum candidate support and the remaining enabled chance paths.
2. Cross-card environmental/scripted/simultaneous removal, Recycling ledger, Reaper/Democracy and Trigger/Response parity.
3. Exact player-specific Information State, Perfect Recall and hidden-information noninterference.
4. Consolidated V19 differential matrices, complete regression, optimized Release build and native performance acceptance.
5. Only after full restricted-profile parity, enable full-game Deep CFR training and evaluate it independently.

Full V19 differential, full repository regression, optimized Release and Deep CFR remain deferred. No full-game training-readiness claim is made.
