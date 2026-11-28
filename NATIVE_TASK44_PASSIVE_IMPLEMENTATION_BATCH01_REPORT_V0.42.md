# Task44 — PASSIVE Implementation Batch 01 (v0.42)

## Scope

Base checkpoint: **v0.41 / Task43**. This batch implements the next ten enabled PASSIVE cards that previously had no complete Native-owned implementation: `Iron Monarch`, `Knightmate`, `Last Stand`, `London System`, `Merchant Guild`, `Mongolian Gambit`, `Otherworld`, `Overwhelm`, `Pawn Conversion`, and `Queen Afterimage`. The fixed V19 source and catalog were verified unchanged.

## Completed Native behavior

| Card | Native source-path behavior closed |
|---|---|
| Iron Monarch | A King-role piece that directly captures a Pawn-family enemy receives the forced follow-up move; the continuation is preserved through deferred chance resolution and forced-action locking. |
| Knightmate | ON_ACQUIRE transforms the King-role identity into the Knight-royal movement identity and allied Knights into Men. Existing Horse Riding `king-knight` capability is carried into the permanent Knightmate royal movement capability. |
| Last Stand | Converts every eligible allied Pawn to Fanatic while preserving identity, square, and prior moved state. |
| London System | Reconstructs the source-defined London opening formation and associated moved-state metadata. |
| Merchant Guild | Converts the owner King to Merchant and initializes Native economy state; income advances at the correct turn boundary and enables merchant purchase actions. |
| Mongolian Gambit | Applies V19 `v8Royal` exemptions (including the Regency Heir attribute), converts eligible allies, preserves Colossus identity while clearing large-body state, and handles full/fractured Big Rook/Bishop footprints through the source-specific Knight conversion path. |
| Otherworld | Generates a uniform Native chance node over eligible allied Pawn victims; stores a 28-ply delayed return; restores the same original piece identity as Wizard at its original location. |
| Overwhelm | Enforces the source-profile restriction on enemy minor-piece captures in Native move legality while permitting the source-allowed major capture path. |
| Pawn Conversion | Applies Berolina Pawn movement geometry using Native movement overrides. |
| Queen Afterimage | When a Queen captures an enemy Queen, creates the afterimage Queen on the moving Queen's pre-capture square with a Native-derived identity. |

No draft action was added. Acquisition and stochastic outcomes are handled in Native-owned state/action transitions; exact V19 PRNG word-stream replay is not required.

## Build and regression evidence

- Clang C++20 `-O0` Native shared-library build: **PASS**, zero errors. Two pre-existing Task27 `-Wdangling-else` warnings remain in Reversal/Solidarity lifecycle code; Task44 introduced no new compiler errors.
- Task44 focused suite: **17/17 PASS**.
- Task38–Task44 combined acquisition/completeness suite: **104/104 PASS**.
- Existing PASSIVE 95 compatibility runner: **13/13 groups PASS**.
- Knight transformation, grouped-piece, Task36 ACTIVE transformation, and Task37 ACTIVE-card standalone regression runners: **PASS**.

The focused tests include direct checks for the Knightmate/Horse Riding interaction, Otherworld uniform candidate support and same-identity return after 28 plies, Merchant Guild income-to-purchase action generation, Mongolian Gambit Colossus identity handling, Big Rook footprint normalization, and the V19 Regency Heir royal exception.

## PASSIVE program status

The fixed enabled PASSIVE catalog contains 95 cards. After Task44, **70/95 (73.7%)** have Native source-path implementations and **25 remain**. The 20 pre-existing Hook completeness reviews are all closed (20/20); all 25 remaining cards are from the formerly-hookless implementation set. ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are complete.

Next batch: **Task45 / NATIVE-PASSIVE-IMPLEMENTATION-02** — `queen-cavalry`, `queens-gambit`, `radical-charge`, `rook-lift`, `underpromotion`, `white-box`, `king-of-the-hill`, `siren`, `undead`, `killer-king`.

## Explicit validation boundaries

No exhaustive V19-vs-Native differential comparison was run. Exact V19 seed/state/word-stream replay was not attempted. Focused tests are targeted evidence and do not exhaust every profile, topology, ruleset, cross-card combination, or environmental-event ordering.
