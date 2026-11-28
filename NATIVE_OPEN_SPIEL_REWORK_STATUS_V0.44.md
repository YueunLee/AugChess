# Native OpenSpiel Rework Status — v0.44

**Current checkpoint:** Task46 / v0.44, based on v0.43 / Task45.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: 95 cards.
- Fully implemented cards: **89/95 (93.7%)**.
- Remaining: `white-box`, `omega-chesstron`, `wanderer`, `pawn-chain`, `penta-check`, `killer`.
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are complete.

White Box remains fail-closed. Its V19 candidate universe is fixed at 90; Native supports 86 and refuses an eligible unsupported candidate rather than reducing support or renormalizing probabilities. Four candidates remain: `wanderer`, `pawn-chain`, `penta-check`, and `killer`.

## Task46 closeout

Task46 added native source-path logic for Princess, Resolve, Vanguard, Thief, Proficiency, Long En Passant, Wanted, Synchronization, Vigilance, and Offering. Offering's automatic target removal now dispatches through the common Native removal-event path. No external V19 state snapshot is used to perform these effects.

- Static source-contract suite: **8/8 PASS**.
- C++ build: **BLOCKED before compilation** because the current environment has no importable `pyspiel` module; no `pyspiel.so` or `open_spiel/spiel.h` was found.
- Native runtime transition tests: **NOT RUN**; no claim of runtime verification is made.
- V19 engine/catalog SHA-256 hashes remain unchanged.

## Next task

Task47 should implement `wanderer`, `pawn-chain`, `penta-check`, `killer`, and `omega-chesstron`, then wire White Box only when all 90 V19 candidates are supported natively. ACTIVE implementation remains paused until PASSIVE 95/95.
