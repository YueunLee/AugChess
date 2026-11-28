# Task38 — Enabled PASSIVE Batch 01 Implementation Report (v0.35)

Date: 2026-11-26  
Base checkpoint: v0.34 Task37  
Pinned V19 source: `src/engine-v19-source.js`  
Source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## 1. Scope and policy

This task changes the priority from ACTIVE cards to the **95 enabled PASSIVE cards**. No ACTIVE implementation batch is scheduled until the PASSIVE program is complete. The 10 cards in this batch are the first ten entries in v0.34's enabled-PASSIVE no-hook list:

`antichess`, `apprentice-knights`, `assembly`, `backward-knight`, `barrier`, `berserker`, `big-bishop`, `big-rook`, `bina-mate`, `brutus`.

The task is implementation-focused. A full V19-vs-Native differential comparison, broad source-oracle matrix, and RNG stream reproduction are not acceptance requirements here. The goal is to carry the source-defined effect paths and required shared-engine semantics into Native, not to certify behavioral equivalence through comparison.

## 2. Implemented behavior

| Passive | Native behavior implemented / completed in this batch |
|---|---|
| Antichess | Initialize a missing progress color-effect from APPLIED inventory; count consecutive enemy direct-capture turns; reset after an intervening quiet enemy turn; preserve the progress before Reaper resolution; resolve simultaneous Antichess/Reaper special victories as a draw without the outer move reducer overwriting the result. |
| Apprentice Knights | Import and preserve the post-acquisition Squire identities from the authoritative V19 state; Squire movement is supported by Native geometry. |
| Assembly | Activate from APPLIED passive inventory (not only a manually injected color effect); Rook-vs-Bishop and Bishop-vs-Rook direct capture convert the capturing identity to Queen through the shared capture event. Non-matching capture pairs do not convert. |
| Backward Knight | A Knight that captures while moving backward retains the current player's turn and may continue. |
| Barrier | An imported living allied Barrier identity protects allied King-role identities from capture at any distance; the Barrier source itself is not treated as a protected target in the pinned balance profile. |
| Berserker | Berserker movement tier is selected dynamically from the number of unique living allied piece identities: full Queen-ray + Knight leap, then Rook/King-step, then King-step only. |
| Big Bishop | Import and move the authoritative 2×2 large-piece identity, preserving its anchor, footprint, storage identity, and damage metadata. |
| Big Rook | Import and move the authoritative 2×2 large-piece identity, preserving its anchor, footprint, storage identity, and damage metadata. |
| Bina-Mate | Two distinct allied piece identities attacking an opponent King-role identity trigger the passive special victory. The attack probe ignores temporary forced-continuation markers so the check is not limited to the piece currently forced to move. |
| Brutus | At the owner's turn start, Brutus can betray and capture an allied royal identity along its source-derived Hook-like path; the path helper also handles the pinned c3/f6 Portal pair. Existing frozen/stun/stake/disarm and other turn-start restrictions are preserved. |

## 3. Shared-engine corrections

- `IsNativeImplementedPassive` includes the first ten PASSIVE IDs above.
- `ApplyAuthorityState` synthesizes Antichess's initial progress effect when the APPLIED inventory is present but the progress effect is absent; imported progress is preserved.
- Assembly resolves from APPLIED inventory and the common capture-event path.
- Antichess capture progress is recorded before Reaper's third-soul execution is resolved.
- The general move reducer no longer overwrites `simultaneous_special_victory` after a Reaper execution has already been combined with Antichess.
- Brutus path matching includes the active pinned Portal route rather than requiring only the ordinary non-Portal Hook path.

## 4. Authority-state boundary for ON_ACQUIRE effects

The Native OpenSpiel game intentionally does not expose card-draft selection as an AI action. `authority_state_json` is a post-authority snapshot. Therefore the source's ON_ACQUIRE random/board setup outcomes are represented in the imported state and are not re-rolled by Native:

- Apprentice Knights arrives with its Pawn-to-Squire identity changes already present.
- Barrier, Berserker, and Brutus arrive with the selected Rook's corresponding `typeOverride`/identity already present.
- Big Rook and Big Bishop arrive as 2×2 identities with their complete footprint/anchor metadata and companion opening placements already present.

Native then preserves and executes those identities, geometry, protection, movement and lifecycle. Repeating those acquisition transformations in Native would double-apply effects to a valid post-acquisition snapshot and would violate the no-draft-action design. This is an explicit interface contract, not a claim that Native independently implements the external draft-selection process.

## 5. Build and focused runtime evidence

- Clang C++20 `-O0` Native shared-library build: **PASS**.
- New `test_native_passive_95_batch01.py`: **13/13 focused groups PASS**.
- Existing `test_native_passive_batch01.py`: **7/7 groups PASS**.
- Existing Task36/37 ACTIVE regression suites: Knight transformation, grouped pieces, Task36 transformation completion (**11 groups**), and Task37 ACTIVE batch (**12 groups**) all PASS after the final build.
- Two pre-existing Task27 `dangling-else` warnings remain; no compiler errors.

The new 13 groups cover Antichess threshold/reset/simultaneous Reaper outcome, Assembly positive and negative capture pairs, Barrier aura, all three Berserker tiers, Brutus turn-start and Portal paths, Big Rook/Big Bishop large-body movement, Apprentice Squire movement, Backward Knight turn retention, and Bina-Mate victory.

A legacy `test_native_large_effects.py` invocation was not accepted as a Task38 check. It stopped at an outdated assertion that expected a captured piece ID to disappear from the entire information-state string; the current schema legitimately keeps that ID in the Recycling capture-history pool. That suite also contains stored source-oracle checks, which are outside this task's requested implementation-only scope.

## 6. Explicit boundaries (not differential-validation tasks)

- Draft acquisition itself remains in the V19 authority layer; Native consumes the resulting post-acquisition snapshot as described above.
- The 13 focused groups exercise representative trigger/geometry/lifecycle paths. They do not exhaust every cross-card interaction, custom board topology, all possible royal-role identities, or every non-orthodox attack overlay.
- The historical 20 PASSIVE hooks are not thereby declared complete; they still require source-path completeness review as part of the user's 95-card PASSIVE-first program.
- The remaining 65 cards from the previously hookless list and the prior 20 hook-bearing cards remain in scope. Thus **85 of the 95 enabled PASSIVE cards remain to be completed or comprehensively reviewed** after this first batch.
- No full V19 differential comparison, full catalog certification, information-state/perfect-recall audit, optimized Release/performance acceptance, or project-specific Deep CFR training was performed.

## 7. Next task

Continue with the next ten previously hookless enabled PASSIVE cards in catalog/audit order:

`calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, `dutch`.

Do not return to ACTIVE work until all 95 enabled PASSIVE cards have been implemented and the previously hook-bearing 20 have also received a completeness pass.
