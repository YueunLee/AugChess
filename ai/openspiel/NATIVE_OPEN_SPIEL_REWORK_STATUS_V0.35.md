# AugmentChess Native OpenSpiel — Current Status v0.35

Date: 2026-11-26  
Latest task: **Task38 — first enabled PASSIVE implementation batch.**

## Priority policy

The project priority is now to implement and complete all **95 enabled PASSIVE cards** before returning to ACTIVE cards or any other development track. The previous 10-card batch discipline remains. The first 10 PASSIVE cards are closed at focused implementation level in Task38; the remaining 85 enabled PASSIVE cards must still receive implementation or completeness review. The 20 PASSIVE cards that had hooks before v0.35 are not automatically considered complete.

## Task38 status

Task38 covers `antichess`, `apprentice-knights`, `assembly`, `backward-knight`, `barrier`, `berserker`, `big-bishop`, `big-rook`, `bina-mate`, and `brutus`. Source-derived behavior added includes Antichess progress initialization, enemy-capture streak/reset and Reaper simultaneous-win ordering; Assembly APPLIED-inventory activation and capture conversion; Backward Knight turn retention; Barrier royal protection; Berserker's three live-identity-count movement tiers; Squire movement and complete imported 2×2 Big Rook/Bishop movement; Bina-Mate's distinct-attacker victory; and Brutus's turn-start betrayal including Portal path traversal.

ON_ACQUIRE selections and initial board transformations are carried in the authoritative post-acquisition V19 snapshot. This is intentional: Native has no AI draft action. Native consumes the imported piece identities/overrides/large footprints and executes their subsequent gameplay semantics without re-running random acquisition or double-applying the transformations.

Report: `native_cpp/NATIVE_TASK38_PASSIVE_BATCH01_REPORT_V0.35.md`.
Focused results: `native_cpp/native_passive_95_batch01_results_v0.35.json`.

## Build and regression evidence

- Clang C++20 `-O0` Native build: PASS.
- Task38 PASSIVE suite: 13/13 focused groups PASS.
- Existing PASSIVE compatibility suite: 7/7 groups PASS.
- Task36 Knight/grouped/transformation completion and Task37 ACTIVE batch regression suites: PASS (Task36 completion has 11 groups; Task37 batch has 12 groups).
- Two pre-existing Task27 dangling-`else` warnings remain; zero compiler errors.
- No full V19-vs-Native differential comparison, source-wide oracle matrix, or RNG stream reproduction was performed.

A legacy `test_native_large_effects.py` check was not counted: it stopped at a stale information-state assertion because the captured piece identity is retained in Recycling history, and the suite includes stored source-oracle checks outside this task's requested scope.

## Catalog status

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- AI exclusions remain exactly `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, and `premove`.
- AI-eligible ACTIVE handler registry remains 171/171; this is registration count, not full behavior completion. ACTIVE work is paused until all enabled PASSIVE cards are complete.
- Enabled PASSIVE: 95. Task38 completed first 10; 85 remain for implementation/completeness review.
- The 20 previously hooked PASSIVE cards still require full source-path completeness review.
- Strict full-card V19 parity certification remains 0/266.

## Next task — Task39 / PASSIVE Batch 02

Continue in the previous hookless PASSIVE catalog order with: `calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, and `dutch`. Do not return to ACTIVE implementation until the entire 95-card PASSIVE program is complete.
