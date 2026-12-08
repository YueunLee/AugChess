# G5b build and regression validation

검증일: 2026-12-08. Upstream: Fairy-Stockfish `4779441312a5ddfbee5e340ce46a6b95d23cd421`.

## Build configuration

- Linux x86-64, GCC 14.2.0, GNU Make, `optimize=no`
- NNUE embedding disabled; named-piece variant uses classical evaluation
- G0–G4 patch → G5a Grappler patch → G5b Log patch
- G5b patch SHA-256: `8e5143f21500ac33921143295e4462030d40e5dc6059a5352453794b53246c78`
- G5b compressed patch SHA-256: `1dfdb58f9553602a1e07caa33fe1ee530934b9e746d1cd813a4358f9b57c939c`
- G0–G5b payload XZ SHA-256: `fab16d651af4bb761ca138fba5020de56dd6cc7cd81c64ea01eb6a268649296f`
- G0–G5b payload Base64 SHA-256: `ed2f88f03e862086222ac3c912d9f8e9c0cc177b527f6e8d2df38dc335f1c775`

## Regression results

- `tests/augmentchess/test_v19_catalogue.py`: **48 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_grappler.py`: **10 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_log.py`: **10 PASS, 0 FAIL**
- G5b Log-specific debug build/test: **10 PASS**

The three release test files were run separately against the same freshly built binary; each completed with the PASS totals above. In this container, a single long-lived build-runner invocation did not reliably return after chaining the three suites (the process orchestration reached the command time limit), while the individual test commands completed. Therefore the PASS totals are based on separate completed invocations; this session does not claim a clean aggregate bootstrap exit code.

The G5b patch was applied to the distributed G5a source snapshot in a clean staging copy. All five changed engine files (`types.h`, `position.h`, `position.cpp`, `movegen.cpp`, `uci.cpp`) were byte-identical to the working G5b source after application.

## Scope and limitations

These tests validate scoped movement/action behavior only. They do not establish full V19 parity, self-play strength or optimized performance. Log king-capture terminal handling, high-ground/collapsed terrain, multi-cell/HP targets, capture-triggered follow-up events, and exact V19 identity-sorted ordering remain unimplemented. The GitHub bootstrap applies the existing G0–G4 payload followed by G5a and G5b incremental patches. A fresh network `git clone` from this session was not part of validation.
