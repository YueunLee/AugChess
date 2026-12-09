# G5c build and regression validation

검증일: 2026-12-09. Upstream: Fairy-Stockfish `4779441312a5ddfbee5e340ce46a6b95d23cd421`.

## Build configuration

- Linux x86-64, GCC 14.2.0, GNU Make, `optimize=no`
- NNUE embedding disabled; named-piece variant uses classical evaluation
- G0–G4 patch → G5a Grappler patch → G5b Log patch → G5c Merchant patch
- G5c patch SHA-256: `a1f5e5f7d5d1d5bc3a770a1cf8085233e23000ec83c4347e5a8727d69026f41d`
- G5c compressed patch SHA-256: `11361c774a1197cfc48b5283aa89a4406ff7a54dc1957086b7d5f9e4d359ca2d`

## Release regression results

- `tests/augmentchess/test_v19_catalogue.py`: **48 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_grappler.py`: **10 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_log.py`: **10 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_merchant.py`: **15 PASS, 0 FAIL**

All four Release suites were rerun independently against the same freshly built G5c binary and completed with the counts above.

## Debug regression results

- G5a Grappler-specific suite: **10 PASS**
- G5b Log-specific suite: **10 PASS**
- G5c Merchant-specific suite: **15 PASS**

Each focused suite completed independently against the Debug binary. A combined command that chained multiple Debug suites reached this container's execution time limit before returning; the Log suite was rerun independently and completed. The pre-existing G0–G4 full Debug suite can reproduce the Standard Bearer `pseudo_legal` assertion observed on the earlier baseline, so no full Debug suite pass is claimed.

## Patch application validation

The G5c incremental patch was applied to a clean archive of the G5b baseline. In addition, the complete ordered chain (pinned Fairy-Stockfish → G0–G4 → G5a → G5b → G5c) was applied to a clean archive of the pinned upstream. All five modified engine source files (`types.h`, `position.h`, `position.cpp`, `movegen.cpp`, `uci.cpp`) were byte-identical to the working G5c source after application. `git diff --check` and shell/Python syntax checks passed.

## Scope and limitations

These tests validate only the stated action slices. They do not establish full V19 parity, self-play strength or optimized performance. G5c does not implement card-derived purchase protection/discounts, Colossus/core purchase conversion, metadata-only Royal attributes or Merchant-remake periodic income. G5b Log still omits King-capture terminal handling, high-ground/collapsed terrain, multi-cell/HP targets and exact identity-sorted simultaneous processing. The G5c runner restores all ordered patches from a pinned upstream checkout or recognizes a full-source snapshot. A fresh network `git clone` from this session was not part of validation, and this session does not claim a single clean aggregate bootstrap exit code.
