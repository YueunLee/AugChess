# AugmentChess Native OpenSpiel — Current Status v0.37

Date: 2026-11-27  
Latest task: **Task39 — second enabled PASSIVE batch, including Native-owned acquisition and Clone virtual grants.**

## Priority policy

Implement all **95 enabled PASSIVE cards** before returning to ACTIVE cards or another development track. Keep sequential 10-card batches. Native must implement ON_ACQUIRE effects from pre-acquisition board state plus APPLIED inventory; it must not rely on a post-acquisition V19 snapshot to supply transformed identities or selected outcomes. Draft selection remains outside the AI action space. ACTIVE development is paused.

## Task39 / second PASSIVE batch

Cards: `calling-card, chameleon-mutation, checker, citadel, clone, conversion, corner-kick, coronation, d4, dutch`.

All ten cards now have source-derived Native implementations for their ON_ACQUIRE and subsequent gameplay paths. Clone-mediated eligible virtual grants are routed through the same Native acquisition queue used by direct APPLIED inventory. Native persists one-shot acquisition-resolution markers to avoid replaying completed acquisition effects on repeated state imports.

| Evidence | Result |
|---|---:|
| Clang C++20 `-O0` Native build | PASS; zero errors; 2 pre-existing Task27 dangling-else warnings |
| Task39 new acquisition/gameplay suite | **16/16 PASS** |
| Task38 Native acquisition regression | 12/12 PASS |
| Task38 PASSIVE behavior regression | 13/13 groups PASS |
| Task38 PASSIVE compatibility regression | 7/7 groups PASS |
| Task36 ACTIVE transformation regression | 11/11 groups PASS |
| Task37 ACTIVE batch regression | 12/12 groups PASS |
| Grouped-piece / Knight-transform regression | PASS |

Report: `native_cpp/NATIVE_TASK39_PASSIVE_BATCH02_REPORT_V0.37.md`.  
Focused results: `native_cpp/native_passive_acquisition_batch02_results_v0.37.json`.  
Build/regression log: `native_cpp/TASK39_NATIVE_PASSIVE_BATCH02_BUILD_AND_SMOKE_V0.37.txt`.

## Task38 carry-forward closure

Clone now enumerates already-APPLIED opponent PASSIVE entries in the pinned catalog and routes supported copied cards through the Native acquisition queue. Successful grants and source identities are paired in the Clone ledger; failed attempts are recorded as skipped rather than fabricated as successful inventory entries. The Task38 ten-card direct acquisition path remains regression-tested from pre-acquisition board state.

## PASSIVE catalog progress

- Enabled PASSIVE total: **95**.
- Task38 Batch 01 implemented: 10.
- Task39 Batch 02 implemented: 10.
- **Remaining: 75**.
- The remaining 75 comprise 20 previously hooked PASSIVE cards that still need full source-path completeness review, plus 55 previously hookless cards still awaiting implementation.
- A handler/hook whitelist entry alone is not completion.

## Catalog and AI policy

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- Six AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE handler registry remains 171/171 registrations; this is not a full-behavior completion claim.
- Draft selection remains outside the AI action space.
- Uniform chance candidate selection uses exact Native `1/n` probabilities; V19 PRNG seed/word-stream reproduction is not required.
- Full V19-vs-Native differential validation remains deferred by user scope; no full-card parity certification is claimed.

## Next task — Task40 / PASSIVE Batch 03

`elephant-escape, encouragement, exhaustion, false-start, fianchetto, file-surge, frontline-response, ghost, grudge, guard`.

Do not resume ACTIVE implementation until all 95 enabled PASSIVE cards have received source-path completeness implementation.
