# AugmentChess Native OpenSpiel — Current Status v0.32

Date: 2026-11-26  
Latest task: Task35 — uniform candidate-selection chance policy; Task35 remains partial.

## Catalog coverage

- 281 catalog cards total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- 6 explicit AI ACTIVE exclusions remain: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE: 171; Native action handler registry: 171/171. This is dispatch registration, not full behavior certification. `replay` remains registered but fail-closed/inert because full reversible action/history snapshots are not implemented.
- Enabled PASSIVE: 95; Native passive behavior hooks: 20; enabled PASSIVE without a behavior hook: 75.
- AI-eligible catalog pool: 266. The pool is not training-ready while 75 PASSIVE cards have no Native behavior hooks.
- Recent Task31–34 focused runtime suites include 19 ACTIVE cards. The other 152 ACTIVE cards are not in those latest shared-engine suites; some have historical batch-level unit/oracle/native-smoke evidence, but not full-card parity certification. Three PASSIVE paths (`mutation`, `final-weapon`, `field-promotion`) have focused Smoke coverage. Strict full-card V19 behavioral parity certification: 0/266.

See `NATIVE_CARD_IMPLEMENTATION_AUDIT_V0.32.md` for all IDs by implementation batch, the 20-passive hook list, the 75-passive no-hook list and the documented per-batch boundaries.

## Task31–34 shared engine status

- Task31 capture/removal pipeline: implementation closed with environmental/cross-card and full source differential boundaries.
- Task32 dynamic movement: implementation closed with all-profile and nested response/cross-card parity boundaries.
- Task33 resurrection/promotion: implementation closed for current pinned profile and focused paths; environmental capture history and Colossus-core restrictions remain.
- Task34 multi-position representation: shared identity/alternate branch representation and 3x3 Omega physical piece footprint are closed at focused runtime level; Quantum source-specific candidate support and Omega passive card behavior remain incomplete.

## Task35 chance policy (v0.32)

- All candidate-choice chance nodes use exact uniform `1/n` over their current valid candidate set.
- Do not reproduce tiny raw-word modulo/floor-bucket artifacts. Same production seed, PRNG state and random-word stream remain unnecessary.
- Candidate paths changed: Mutation twin, Eagle spawn, Black Magic allied Monster movement, neutral Monster installation movement, Panic.
- Explicit rule-weighted outcomes remain unchanged: Quantum observation 7/10 vs 3/10 after forced first illusion; Parry ten equiprobable atomic outcomes with four success and six failure.
- Recurrence current pinned-profile target is a player-selected action; return-cell choice is uniform over complete valid footprints in the first eligible row.
- Full Quantum candidate helpers and the full V19 conditional chance inventory remain incomplete.

## Runtime evidence

- CPython 3.13 / OpenSpiel 2.0.2 Clang C++20 `-O0` development build: PASS.
- Uniform candidate static audit: PASS.
- Task31, Task32, Task33, Task34 (8/8), Task35 focused Smoke: PASS.
- Two pre-existing Task27 dangling-else compiler warnings remain.
- Four changed candidate paths (Eagle, Black Magic allied Monster, neutral Monster, Panic) have compile/static evidence but no dedicated runtime fixtures yet.
- Full JavaScript regression, full V19 differential, optimized Release/performance acceptance and actual Deep CFR training are not claimed.

## Python training environment

The user-supplied OpenSpiel 2.0.2, ml_collections 1.1.0 and dm-tree 0.1.10 wheels are bundled and sufficient for the Native build/smokes. A separate CPython 3.13.5 CPU environment imports `open_spiel.python.pytorch.deep_cfr` with Torch 2.10.0+cpu. The project now includes pinned CPU/CUDA 12.8 requirements and scripts that download a complete transitive wheelhouse. See `NATIVE_TRAINING_ENVIRONMENT_V0.32.md`. The CPU import check is not a training run; the CUDA wheelhouse has not yet been supplied or installed.

## Next work

Continue Task35 with exact Quantum alternate candidate support, dedicated runtime tests for the four newly uniformized candidate paths, and the remaining V19 conditional chance inventory. Then complete cross-card/environmental removal, information-state/perfect-recall, full differential, Release/performance acceptance, and only afterward Deep CFR training.
