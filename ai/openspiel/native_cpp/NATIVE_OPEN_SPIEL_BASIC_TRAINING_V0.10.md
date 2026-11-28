# Native OpenSpiel v0.10 — Basic Training ACTIVE Card

## Result

The `basic-training` ACTIVE card is registered in the Native OpenSpiel card executor. The plugin compiled with the supplied OpenSpiel 2.0.2 wheel and the full v0.10 targeted suite passed all 14 components. This is a **restricted, source-verified vertical slice**, not complete implementation of every V19-eligible Basic Training target.

## Pinned V19 contract

Source: `src/engine-v19-source.js`  
SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

V19 selects one friendly piece, appends the `basic-training` status, consumes the card, and preserves the turn. Its added movement is a one-square forward quiet move and one-square forward diagonal capture. It does not grant a pawn's initial two-square move or en-passant. A backward counterpart is conditional on Retreat; Missionary gets the quiet forward step but not the diagonal capture. Captures continue through V19's shared capture-eligibility and movement-lock checks.

## Native support boundary

This revision implements and differentially verifies the **Rook, Bishop, and Knight** target types. Candidate enumeration scans source board order. If the card is available and any source-eligible target has another type, the Native state is rejected; it does not omit an otherwise legal card target. Examples explicitly tested as unsupported are Recruiter and Paladin. Large pieces, Missionary/Retreat interactions, and other special movement/capture types remain unported.

For supported trained pieces, Native adds the forward quiet/capture moves, blocks all captures under the source fresh-capture lock (including the piece's pre-existing capture moves), and blocks captures of guard-like targets. The exact target-capture fixture was compared to V19. Unsupported catalog hashes and the six AI-excluded cards continue to fail closed.

## Source and Native differential verification

`generate_v19_basic_training_oracle.mjs` creates clean V19 editor fixtures. `test_native_basic_training.py` compares action candidates, card transitions, turn preservation, piece status/identity, inventory and candidate features, and complete piece-origin move sets. Six movement-set fixtures compare **55 source legal moves**: 9 white Rook, 11 white Knight, 7 white Bishop, 10 black Knight, 10 Knight moves with a Guard target, and 8 Knight moves with a fresh-capture lock. All 55 matched exactly.

Additional checks cover:

- White candidate order: `a3`, `c3`, `f3`; black candidate: `c6`.
- Black's forward quiet step `c5` and forward diagonal capture `d5`.
- Guard target capture prohibition; the `d4` capture is absent in both V19 and Native.
- Fresh-capture lock removes every capture from the trained Knight's legal move set.
- Two independent Basic Training card instances produce six distinct card actions with correct inventory slots.
- Recruiter and Paladin as otherwise-eligible target types fail closed; no candidate is silently omitted.
- The six user-excluded cards remain blocked.

## Model input changes

| Field | Value |
|---|---:|
| Board feature stride | 65 |
| Metadata feature size | 218 |
| Candidate row features | 12 |
| Candidate row offset | 4,379 |
| Action cap | 2,000 |
| Information-state tensor | 28,379 float32 values |

Basic Training uses piece status channel 31, a five-feature per-player inventory summary, and action token 13.

## Runtime validation

Run from `ai/openspiel/native_cpp/`:

```bash
./run_native_targeted_suite_v10.sh
```

Result: `NATIVE_OPEN_SPIEL_V0.10_TARGETED_SUITE: PASS`. The 14 components include source oracle generation, C++ plugin build, transition/lifecycle/board/variant/base regressions, all previous 12 card handlers, and Basic Training. Logs are in `verification_logs/native_v10/`.

The installed environment remains Python 3.13.5, OpenSpiel 2.0.2, `ml-collections` 1.1.0, `dm-tree` 0.1.10, and g++ 14.2.0. No additional packages were needed.

## Remaining limitations

- Full V19 Basic Training eligibility for all piece types is not implemented; only Rook/Bishop/Knight target contexts are enabled.
- Retreat reverse movement, Missionary, large bodies, Recruiter/Paladin and other special movement/capture interactions are not ported.
- The tests use clean editor fixtures and do not establish cross-card/effect/trigger/response/chance/private-information parity.
- Other eligible cards remain without Native handlers; 253 of 266 eligible catalogue IDs still lack a registered handler.
- The original JavaScript full test suite was not run. Full restricted-profile parity and full-game Deep CFR training remain blocked.
