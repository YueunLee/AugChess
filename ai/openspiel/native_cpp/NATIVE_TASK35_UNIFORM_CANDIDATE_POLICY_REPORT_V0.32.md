# Task 35 — Uniform Candidate-Selection Chance Policy (v0.32)

Date: 2026-11-26  
Status: PARTIAL IMPLEMENTATION; Task35 remains open.  
Base: v0.31 Task35 Chance Support / Probability Semantics.  
Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## 1. User policy

For a source-derived candidate set `C` with `n = |C| > 0`, Native exposes the candidates themselves as the chance outcomes and assigns each candidate the exact probability `1/n`.

Native does **not** preserve tiny non-uniformities introduced only by converting a fixed-width random integer with modulo or floor-bucket arithmetic. In particular, do not implement candidate chance as `raw % n` and do not compute bucket masses for `floor(raw*n/2^32)`.

Identical V19 production seeds, internal PRNG state, random-word consumption, and seed-to-identical-outcome replay remain unnecessary. Correct candidate support, conditional occurrence/order, uniform candidate probabilities, intentionally weighted event probabilities, and final transition semantics remain required.

## 2. Chance engine semantics

`PendingChance::outcome_probabilities` remains optional. For a candidate-choice node that has no explicit rule weights, the vector is left empty and `NativeState::ChanceOutcomes()` computes:

`probability = 1.0 / chance.outcomes.size()`

for every action. This is the default for the candidate-choice paths.

Explicit outcome probabilities are only retained where the game rule itself calls for a weighted event rather than an equiprobable candidate selection:

- Quantum observation: first observation remains forced illusion; when both later outcomes remain available, actual/illusion are 7/10 and 3/10.
- Parry: ten atomic outcomes are equiprobable; four resolve to success and six to failure, giving 4/10 versus 6/10 at the event level.

## 3. Candidate paths changed in v0.32

| Path | Previous representation | v0.32 representation |
|---|---|---|
| Mutation twin summon | V19 `floor(raw*n/2^32)` bucket masses | Direct adjacent candidate squares, each `1/n` |
| Eagle spawn | 64 raw outcomes mapped modulo nearest-safe candidate count | Direct nearest-safe candidate squares, each `1/n` |
| Black Magic allied Monster movement | 8 raw directions mapped modulo legal destination count | Direct legal destination squares, each `1/n` |
| Neutral Monster installation movement | 8 raw directions mapped modulo legal destination count | Direct legal destination squares, each `1/n` |
| Panic | 64 raw outcomes mapped modulo destination count | Direct valid destination squares, each `1/n` |

Other candidate pools already represented as direct outcome indices or candidate squares continue to use uniform `1/n` by default, including Recurrence return-cell, Evasion relocation, Quantum-position, Schrodinger Pawn sequential selection, Trickster ability/reroll, and Don Quixote no-Windmill destination chance. Their candidate-set implementations are still subject to the source-parity limits below.

Neutral Monster processing was changed from recursion to an iterative loop when a due Monster has no valid destination. Such installations are marked as handled for that due ply and the engine proceeds to the next due installation, avoiding recursive stack growth with multiple blocked installations.

## 4. Validation actually performed

- Clang C++20 `-O0` shared-library build against OpenSpiel 2.0.2 / CPython 3.13: PASS.
- Uniform candidate chance static audit: PASS.
- Task31 Evasion focused Smoke: PASS.
- Task32 Dynamic Movement focused Smoke: PASS.
- Task33 Resurrection / Promotion focused Smoke: PASS; Mutation three-candidate fixture verifies all three probabilities are 1/3.
- Task34 Multi-position focused Smoke: 8/8 PASS.
- Task35 Chance semantics focused Smoke: PASS.
- The build emits two pre-existing Task27 dangling-else warnings (Reversal and Solidarity); no compiler errors.

The changed Eagle, Black Magic allied Monster, neutral Monster installation, and Panic candidate paths have source/static checks and compile coverage, but no dedicated runtime fixture was added for each of these four paths in v0.32. That is an explicit remaining test item, not a runtime PASS claim.

## 5. Remaining Task35 boundaries

1. Fully port V19 `v11QuantumCandidateDestinations`, `v11QuantumBranchFits`, and `v11QuantumCandidateImmediatelyAttacked`.
2. Complete the V19 conditional chance-callsite inventory, including every event condition and the ordering in which pending chance requests are raised.
3. Add dedicated runtime fixtures for the four candidate paths changed in v0.32 (Eagle, Black Magic allied Monster, neutral Monster installation, Panic).
4. Reconcile Don Quixote's entire state-dependent destination support and alternate Recurrence internal-balance profiles if they are ever enabled.
5. Continue after this task with environmental/scripted cross-card removals, Reaper/Democracy/terminal priority, Information State and Perfect Recall, and full V19 differential tests.

## 6. Training readiness note

The catalog-derived audit is in `ai/openspiel/NATIVE_CARD_IMPLEMENTATION_AUDIT_V0.32.md`. There are 171 AI-eligible ACTIVE cards with registered action handlers, but the 95 enabled PASSIVE cards have only 20 allowlisted Native passive hooks; 75 have no Native passive behavior hook. Only 19 ACTIVE cards were included in the recent Task31–34 focused runtime suites and only three PASSIVE paths have focused smoke coverage. No card has full-card V19 differential certification. The current 266-card AI pool must therefore not be described as training-ready.

The isolated training dependency plan is in `ai/openspiel/NATIVE_TRAINING_ENVIRONMENT_V0.32.md`. A working CPU environment on this host imports OpenSpiel's PyTorch Deep CFR module, but no project-specific Deep CFR training run has been performed.
