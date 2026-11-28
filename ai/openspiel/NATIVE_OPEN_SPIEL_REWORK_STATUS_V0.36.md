# AugmentChess Native OpenSpiel — Current Status v0.36

Date: 2026-11-26  
Latest task: **Task38 rework — Native-owned direct acquisition for the first ten enabled PASSIVE cards.**

## Priority policy

Implement and complete all **95 enabled PASSIVE cards** before returning to ACTIVE cards or other development tracks. Keep the 10-card sequential batch discipline. The 20 PASSIVE cards that had hooks before v0.35 still require full source-path completeness review; hook registration is not completion. ACTIVE development remains paused.

## Task38 / first PASSIVE batch

Cards: `antichess`, `apprentice-knights`, `assembly`, `backward-knight`, `barrier`, `berserker`, `big-bishop`, `big-rook`, `bina-mate`, `brutus`.

The v0.35 implementation depended on post-acquisition V19 `authority_state_json` for several acquisition outcomes. v0.36 replaces that direct-path dependency: Native now takes the pre-acquisition board plus APPLIED inventory and applies the source-defined direct acquisition effect itself. Random Rook targets are resolved through uniform Native OpenSpiel chance transitions. Draft selection is not added to the AI action space.

- New Native direct-acquisition suite: **12/12 PASS**.
- Existing Task38 PASSIVE behavior suite: **13/13 groups PASS**.
- Existing PASSIVE compatibility suite: **7/7 groups PASS**.
- Task37 ACTIVE regression: **12/12 groups PASS**.
- Task36 ACTIVE transformation regression: **11/11 groups PASS**.
- Clang C++20 `-O0` build: **PASS**, zero errors; two pre-existing Task27 dangling-`else` warnings remain.

**Known carry-forward:** Clone/White-Box virtual passive grants are not yet routed through the new Native direct-acquisition queue. This cross-card interaction is assigned to Task39, which includes Clone. No full V19-vs-Native differential comparison was run. RNG seed/word-stream parity is not a project requirement.

Report: `native_cpp/NATIVE_TASK38_PASSIVE_BATCH01_NATIVE_ACQUISITION_REPORT_V0.36.md`.  
Test results: `native_cpp/native_passive_acquisition_batch01_results_v0.36.json`.  
Build/smoke log: `native_cpp/TASK38_NATIVE_ACQUISITION_BUILD_AND_SMOKE_V0.36.txt`.

## PASSIVE catalog status

- Enabled PASSIVE total: **95**.
- First ten: direct Native acquisition implementation and focused behavior suites completed; Clone-mediated virtual grant interaction is carried forward.
- Remaining: **85** enabled PASSIVE cards for implementation/completeness review.
- The 20 previously hooked PASSIVE cards are not automatically treated as complete.
- ACTIVE work must not resume until all 95 enabled PASSIVE cards are fully implemented/reviewed.

## Catalog and AI policy

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- Six AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE handler registry is 171/171 registrations; this is not a claim of full behavior completion.
- Draft selection remains outside the AI action space.

## Next task — Task39 / NATIVE-PASSIVE-02

Proceed with: `calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, `dutch`. During the Clone implementation, connect copied/virtual passive grants to the Native acquisition-effect mechanism and revisit the ten Task38 cards for this cross-card route. Do not return to ACTIVE implementation until all enabled PASSIVE work is complete.
