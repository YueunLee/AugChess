# AugmentChess Native OpenSpiel — Current Status v0.38

Date: 2026-11-27  
Latest task: **Task40 — third enabled PASSIVE implementation batch, Native-owned acquisition and gameplay.**

## Priority policy

Implement and source-path complete all **95 enabled PASSIVE cards** before returning to ACTIVE cards or another development track. Continue sequential batches of ten. Native implements ON_ACQUIRE effects from the pre-acquisition board plus APPLIED inventory; it must not rely on post-acquisition V19 snapshots for transformed identities or resolved random outcomes. Draft selection stays outside the AI action space. ACTIVE implementation remains paused.

## Task40 / third PASSIVE batch

Cards: `elephant-escape, encouragement, exhaustion, false-start, fianchetto, file-surge, frontline-response, ghost, grudge, guard`.

Native now owns the direct acquisition and subsequent gameplay semantics for all ten cards. This includes Elephant Escape Alfil creation and opening-placement rules; Encouragement King-neighbor protection; Exhaustion same-identity move streak/exemption/reset; False Start atomic column displacement including large-piece footprint; Fianchetto pawn-family diagonal restriction; File Surge edge-file Knight continuation across pending chance chains; Frontline Response Rook capture protection; Ghost transparency under dynamic ranged classification; Grudge movement-component transfer; and Guard transformation on allied King-role files.

| Evidence | Result |
|---|---:|
| Clang C++20 `-O0` Native build | PASS; zero errors; 2 pre-existing Task27 dangling-else warnings |
| Task40 new focused suite | **19/19 PASS** |
| Task38–40 combined acquisition suites | **47/47 PASS** |
| Task38 PASSIVE compatibility | 13/13 groups PASS |
| Knight-transform regression | PASS |
| Grouped-piece regression | PASS |
| Task36 transformation regression | PASS |
| Task37 ACTIVE batch regression | PASS |

Report: `native_cpp/NATIVE_TASK40_PASSIVE_BATCH03_REPORT_V0.38.md`.  
Focused results: `native_cpp/native_passive_acquisition_batch03_results_v0.38.json`.  
Build/regression log: `native_cpp/TASK40_NATIVE_PASSIVE_BATCH03_BUILD_AND_SMOKE_V0.38.txt`.

## PASSIVE catalog progress

- Enabled PASSIVE total: **95**.
- Task38 Batch 01: 10 implemented.
- Task39 Batch 02: 10 implemented.
- Task40 Batch 03: 10 implemented.
- New source-path implementation batches: **30/95**.
- Remaining: **65** = 20 previously hooked cards still requiring full source-path completeness review + 45 formerly hookless cards still to implement.
- A hook/allowlist entry alone is not completion.

## Catalog and AI policy

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- Six AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE handler registry remains 171/171 registrations; this is not a full-behavior completion claim.
- Draft selection remains outside the AI action space.
- Random candidate selection uses uniform Native chance `1/n`; exact V19 PRNG seed/word-stream reproduction is not required.
- Full V19-vs-Native differential validation remains deferred; no full-card parity certification is claimed.

## Next task — Task41 / PASSIVE Batch 04

`hedgehog, herald, holdout, hook, horde, imperial-studies, infiltration, initiative, injury, iqp`.

Do not resume ACTIVE implementation until all 95 enabled PASSIVE cards have source-path implementations completed and the 20 older hooks have received their full completeness review.
