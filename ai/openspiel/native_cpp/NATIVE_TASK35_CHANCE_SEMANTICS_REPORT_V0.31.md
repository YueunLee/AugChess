# Native OpenSpiel Task 35 — Chance Support and Probability Semantics (v0.31)

Date: 2026-11-26  
Base: v0.30 / Task 34 Multi-position checkpoint  
Task: `NATIVE-CARDS-35`  
Status: **PARTIAL IMPLEMENTATION — tested current-profile chance paths; full chance-support parity remains open**

## 1. Acceptance policy

The user explicitly does **not** require reproducing the V19 production random seed, hidden PRNG state, random-word stream, word-consumption count, or seed-to-identical-outcome sequence.

Task 35 instead targets:

1. source-derived state-dependent candidate support;
2. correct conditional chance-request occurrence and ordering;
3. correct raw-to-final outcome mapping and resulting marginal probabilities;
4. correct state transition after a selected outcome.

The authoritative source remains `src/engine-v19-source.js`, SHA-256:

`a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`

The supported Native card profile remains `beta-public-cards-v19`, catalog hash:

`Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## 2. Recurrence — correct distinction between player choice and chance

### Target selection at card activation

A source mismatch was found and corrected. In the pinned `Zjr12q...` profile, V19 `usesInternalBalance(state)` is false. The player selects a target square; card activation does **not** create a random-target chance node. Random target acquisition is specific to a separate internal-balance catalog allowlist and is not enabled by the current Native catalog contract.

Native now:

- exposes one-square Recurrence card actions for source-eligible identities;
- validates the selected target using the pinned-profile `v19RecurrenceTarget` contract;
- excludes King Augment Role identities and the source-excluded types `wall`, `football`, `black-hole`, `monster`, `coffin`, and `colossus-core`;
- does not incorrectly exclude `vip` or `merchant` solely through the broader royal predicate;
- rejects unsupported catalog profiles instead of silently selecting a different contract.

The earlier unconditional `recurrence-roll` chance node was removed from the supported `Zjr12q...` path.

### Return-cell selection after completed removal

When the marked identity is completely removed, the pending Recurrence resolver scans outward from the owner's home rank and stops at the first row with one or more fully valid footprints. It exposes a chance node over those anchors, with probability `1/n` for each of the `n` candidates. The chance node is conditional on an actual completed identity removal; a partial large-body fracture does not trigger it.

The candidate predicate uses physical board occupancy and large-body footprints, blocking/collapsed installations, and the source's D4 placement restriction. The pinned V19 placement call passes `synchronization=null`, so Synchronization does not further filter placement candidates. A focused fixture verifies the D4-forbidden `d5` cell is omitted and the other six valid first-row cells remain.

**Not complete:** alternate internal-balance profiles with random Recurrence target acquisition are not enabled by the current Native catalog contract. Colossus-core placement restrictions remain unresolved.

## 3. Mutation — exact raw-to-outcome probability mapping

The pinned V19 transition draws a uniform 32-bit raw value `u` and selects candidate index

\[
  i = \left\lfloor \frac{u n}{2^{32}} \right\rfloor,
  \qquad u\in\{0,\ldots,2^{32}-1\},
\]

where `n` is the current candidate count. If `n` does not divide `2^32`, the final outcomes are not exactly equiprobable.

Native now computes the exact aggregate count for candidate `i`:

\[
  c_i = \left\lceil\frac{(i+1)2^{32}}{n}\right\rceil
        -\left\lceil\frac{i2^{32}}{n}\right\rceil,
  \qquad p_i=\frac{c_i}{2^{32}}.
\]

These probabilities are passed through `PendingChance::outcome_probabilities`; `ChanceOutcomes()` uses the explicit vector instead of assuming a uniform distribution. The three-candidate focused case checks the precise probabilities to numerical tolerance and confirms the small one-raw-value mass difference.

Candidate support follows the source's eight-neighbor search and priority order: prefer empty eligible cells; if none exist, prefer enemy-occupied eligible cells; otherwise use the remaining eligible neighbors. Black Hole installations and occupants are excluded.

## 4. Existing chance paths reconciled / smoke-tested

| Event | Candidate support / condition | Distribution or transition | Evidence |
|---|---|---|---|
| Evasion | Valid safe relocation destinations for the evading identity and intercepted move | Uniform over the current support; seven candidates in the fixture | PASS |
| Recurrence target | Source-selected target square in the pinned catalog | Player action; no target chance node | PASS |
| Recurrence return cell | First home-outward row with a complete valid footprint, after completed identity removal | Uniform over valid anchors | PASS |
| Mutation twin | Eligible adjacent cells with source priority among empty/enemy/all candidates | Exact `floor(u*n/2^32)` aggregate probabilities | PASS |
| Quantum alternate destination | Non-capturing destinations from currently supported Native movement generation | Uniform over Native support; source candidate support remains incomplete | PARTIAL |
| Quantum observation | Only after an eligible observation event; first observation is forced illusion | Later observation: 7/10 actual, 3/10 illusion when both outcomes survive; otherwise only viable outcome | PASS in focused fixtures |
| Schrödinger's Pawns | Up to four eligible allied Pawns; candidate pool is recomputed and shrinks after every selection | Sequential, without replacement; each draw is over the current candidate pool | PASS |
| Trickster | Pinned V19 ability pool | 59 outcomes in the tested profile, uniform | PASS |
| Don Quixote | No-Windmill automatic move with legal Knight destinations | Explicit chance over unique legal destinations; Windmill routes remain deterministic | PASS in covered paths |
| Parry | Capture interception response | 10 outcomes: 4 success and 6 failure (40% / 60%) | PASS |

Schrödinger candidate generation does not introduce a `pawn-storm-no-capture` exclusion that is absent from V19's candidate predicate. The first observation remains a forced illusion; visibility salt is a deterministic player-specific projection, not an additional game chance event.

## 5. Source-conditioned transition order

The supported paths preserve the conditions that cause chance nodes to exist:

- Mutation twin placement is offered only after a qualifying Pawn promotion to Monster and only if the post-move candidate support is non-empty.
- Recurrence return-cell chance occurs only after the marked piece identity is fully removed. Partial large-body damage does not trigger a return.
- Quantum alternate placement is deferred until an eligible later owner relocation; observation chance is separate and occurs only when the branch observation path is reached.
- Schrödinger's Pawn selections are sequential. Later candidate pools are recomputed after each earlier selection and exclude already-selected identities / reserved alternate squares.
- Don Quixote's random destination branch is conditional on having no Windmills; supported Windmill routes use the source-ordered deterministic route path.
- Parry chance is attached to an intercepted capture, not exposed as an independent unconditional event.

## 6. Task 34 runtime closeout carried into this revision

The supplied CPython 3.13 OpenSpiel wheel enabled a real C++20 `-O0` build. A fresh environment was created using `tools/bootstrap_native_env.sh`; the same Python interpreter was used for both compilation and runtime to avoid duplicate OpenSpiel registration.

- Native C++ shared-library build: **PASS**.
- Task 34 focused transitions: **8/8 PASS**.
- Task 31 Evasion regression: **PASS**.
- Task 32 Dynamic Movement regression: **PASS**.
- Task 33 Resurrection / Promotion regression: **PASS**.
- Task 35 chance semantics smoke: **PASS**.
- OpenSpiel initial state: **20 legal actions**, observation tensor **36,501**, information-state tensor **36,501**, Clone **PASS**.
- Two existing `-Wdangling-else` warnings in Task 27 Reversal/Solidarity code remain; no new compiler warning category or error was introduced.

The build is the development `-O0` build. Optimized Release compilation and full-project regression remain deferred.

## 7. Wheelhouse and environment boundary

The project now includes the three user-supplied wheels and an offline bootstrap script. The wheelhouse checksum manifest is `wheelhouse/WHEELHOUSE_SHA256SUMS`.

The three wheels provide `pyspiel.so`, `spiel.h`, Abseil headers and JSON headers. They do not constitute a complete transitive Python dependency closure: wheel metadata also requires `absl-py`, `attrs`, `scipy`, `PyYAML`, `numpy` and `wrapt`. The bootstrap reuses system-site packages and reports any absent optional Python dependencies. The verified Native C++ build and focused Native smoke suite pass in the created environment; a complete isolated OpenSpiel Python/training stack is **not** claimed.

## 8. Explicit remaining boundaries

1. **Quantum candidate support:** Native currently derives alternate destinations from supported non-capturing movement generation, but does not fully implement `v11QuantumCandidateDestinations`, `v11QuantumBranchFits`, and `v11QuantumCandidateImmediatelyAttacked`. Portal, Siege Ram, synthetic capabilities, large footprints, pending-spawn restrictions and all attack overlays need further source porting.
2. **Don Quixote:** one-/two-Windmill and no-Windmill representative paths pass, but full state-dependent destination support has not been exhaustively reconciled.
3. **Other V19 stochastic callsites:** Task 35 covers the current Native chance paths listed above, not the complete V19 chance-request inventory.
4. **Recurrence profiles:** current Zjr target selection is source-correct and player-selected; alternate internal-balance target-randomization profiles remain unsupported and fail closed.
5. **Recurrence placement:** D4 is implemented for the current profile; Colossus-core placement restrictions remain open. Synchronization is not applied in placement mode per the pinned V19 call.
6. **Cross-card parity:** environmental/scripted/simultaneous removal history, Reaper/Democracy terminal priority, and all Trigger/Response consequences remain follow-on work.
7. **Full validation:** no exhaustive V19 differential matrix, full repository regression, optimized Release build, native performance acceptance, or Deep CFR training result is claimed.

## 9. Closeout decision / next work

Task 35 remains **IN PROGRESS / PARTIAL**. The pinned-profile Recurrence target-choice correction, Recurrence return distribution, Mutation exact outcome probabilities and the listed existing chance smokes are implemented and pass. The full Task 35 is not closed because Quantum candidate support and other V19 chance paths remain incomplete.

Next implementation work should continue with the source-exact Quantum alternate candidate contract and remaining conditional chance paths. Cross-card environmental removal / lifecycle parity follows after chance support is complete.
