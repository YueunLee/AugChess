# Native OpenSpiel Rework Status — v0.42

**Current checkpoint:** Task44 / v0.42, based on v0.41.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: 95 cards.
- Native source-path implementations completed: **70/95 (73.7%)**.
- Legacy Hook completeness reviews: **20/20 closed**.
- Formerly hookless PASSIVE implementations remaining: **25**.
- ACTIVE implementation remains paused until all 95 PASSIVE cards are complete.

## Task44 closeout

Task44 implemented Iron Monarch, Knightmate, Last Stand, London System, Merchant Guild, Mongolian Gambit, Otherworld, Overwhelm, Pawn Conversion, and Queen Afterimage. Clang C++20 build passed with zero errors and two pre-existing Task27 warnings. Task44 focused suite passed 17/17; Task38–Task44 combined suite passed 104/104; PASSIVE 95 compatibility (13 groups), Knight-transform, grouped-piece, Task36 transformation, and Task37 ACTIVE standalone regressions all passed.

Fixed V19 source and catalog hashes remain unchanged. Full V19-vs-Native differential validation and exact V19 RNG word-stream replay were not performed.

## Next task

Task45 / NATIVE-PASSIVE-IMPLEMENTATION-02: `queen-cavalry, queens-gambit, radical-charge, rook-lift, underpromotion, white-box, king-of-the-hill, siren, undead, killer-king`.
