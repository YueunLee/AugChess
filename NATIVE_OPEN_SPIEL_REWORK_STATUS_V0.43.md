# Native OpenSpiel Rework Status — v0.43

**Current checkpoint:** Task45 / v0.43, based on v0.42.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: 95 cards.
- Fully implemented Native source-path cards: **79/95 (83.2%)**.
- Remaining: **16** (`white-box` plus 14 unsupported White Box candidates and `omega-chesstron`).
- Legacy Hook completeness reviews: 20/20 closed.
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are complete.

`white-box` is not counted as complete. Its fixed V19 candidate universe has 90 cards; Native currently supports 76. The implementation fails closed on the first unsupported candidate rather than sampling a reduced/renormalized pool. The unsupported candidates are `princess`, `resolve`, `vanguard`, `thief`, `proficiency`, `long-en-passant`, `wanted`, `synchronization`, `vigilance`, `offering`, `wanderer`, `pawn-chain`, `penta-check`, and `killer`.

## Task45 closeout

Task45 implemented the Native source-path behavior for Queen Cavalry, Queen's Gambit, Radical Charge, Rook Lift, Underpromotion, King of the Hill, Siren, Undead, and Killer King. White Box was integrated with an explicit fail-closed candidate completeness guard but remains incomplete until its full V19 candidate set is supported.

- Clang 17 C++20 `-O0` build: PASS, zero errors, two existing Task27 dangling-else warnings.
- Task45 focused tests: 18/18 PASS.
- Task38–Task45 acquisition suites (batches 01–06): 98/98 PASS.
- PASSIVE 95 compatibility: 13/13 groups PASS.
- Knight-transform, grouped-piece, Task36 transformation, Task37 ACTIVE and Task31–34 smoke regressions: PASS.
- Pinned V19 engine/catalog hashes unchanged.

## Next task

Task46: `princess`, `resolve`, `vanguard`, `thief`, `proficiency`, `long-en-passant`, `wanted`, `synchronization`, `vigilance`, `offering`.
