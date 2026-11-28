# Native OpenSpiel v0.9.1 — Runtime Revalidation

## Result

<code>run_native_targeted_suite_v09.sh</code> was executed after installing the three user-supplied wheels into the active Python 3.13.5 environment. The complete suite finished with:

`NATIVE_OPEN_SPIEL_V0.9_TARGETED_SUITE: PASS`

This closes the earlier environment blocker for the current development runtime. It does **not** establish full-game V19 parity or Deep CFR training readiness.

## Environment used

| Component | Verified value |
|---|---|
| Python | 3.13.5 |
| OpenSpiel | 2.0.2 |
| `pyspiel` import | PASS |
| Registered OpenSpiel games | 126 |
| OpenSpiel C++ header | `site-packages/open_spiel/spiel.h` |
| Compiler | g++ 14.2.0 |
| `ml-collections` | 1.1.0 |
| `dm-tree` | 0.1.10 |
| Additional system packages | None required |

The uploaded wheels were sufficient. Two uploaded wheel filenames had a trailing `(1)` suffix, which `pip` does not accept as part of a wheel filename. Their bytes were copied unchanged to canonical wheel filenames under `/tmp/augchess-wheels/` and installed offline with `--no-deps`. The remaining Python dependencies were already present in this runtime. Exact paths and versions are recorded in `native_open_spiel_environment_v0.9.1.json`.

## Full targeted suite

All twelve steps passed:

1. V19 grouped-piece source oracle
2. Native C++ plugin build
3. C++ action-transition pipeline
4. State-transition integration
5. Lifecycle core
6. Large-piece and board effects
7. Variant-piece and authority-schema tests
8. Base-board oracle
9. Death Squad card tests
10. Amazon card tests
11. Assassin / Knightmaster / Paladin tests
12. Local Conscription / Wizard / Octopus / Reformation / Windmill / Chancellor / Archbishop tests

Logs are under `verification_logs/native_v09/`. The new seven-card C++ test reports `overall: PASS`; it validates 9 canonical card-action candidates/transitions, inventory and tensor channels, mixed card instances, clone mapping, and fail-closed behavior for the six excluded cards and unsupported contracts.

## Test correction discovered by runtime execution

The first actual runtime run exposed an obsolete fixed expectation in `test_native_grouped_piece_cards.py`: it expected 11 ordinary legal board moves for the shared fixture. The pinned V19 fixture actually yields 52 ordinary legal moves. The assertion was corrected to `52 + len(expected_card_candidates)`. The C++ implementation was not changed by this correction. After the correction, the new test passed, and the entire suite was rerun from the beginning and passed.

The source oracle separately confirms 9 V19 candidate transitions across the seven cards. For those exact fixtures the V19 RNG word cursor remained `3 -> 3`; this does not imply that other card effects are deterministic or already supported.

## What this verifies—and what it does not

Verified: the Native plugin compiles and loads with OpenSpiel 2.0.2 in this runtime; all twelve listed targeted test groups pass; the seven v0.9 card handlers pass the targeted Native transition tests.

Not verified: the original JavaScript full test suite (not run by user request), all 266 eligible card definitions, unported card/effect interactions, every transformed-piece follow-up ability, automatic triggers and response consequences, exact chance transitions, player-specific hidden information/perfect recall, full restricted-profile legal-action and transition parity, or full-game Deep CFR training.

The six AI-excluded cards remain excluded: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`. The 12 registered handlers cover 12 of 266 eligible catalogue card IDs; 254 still have no Native handler. Full-game Deep CFR remains disabled.

## Reproduction

```bash
cd ai/openspiel/native_cpp
python verify_grouped_piece_card_oracles.py
./run_native_targeted_suite_v09.sh
```

The first command validates only the source-side oracle. The second command performs the Native C++ build and all twelve Native targeted test groups and requires a compatible Python 3.13 OpenSpiel wheel, its packaged C++ headers, and a C++ compiler. The supplied `open_spiel` wheel contains both the `pyspiel` module and the C++ header used by this build.

## Status

`PARTIAL_TWELVE_ACTIVE_CARD_HANDLERS_NATIVE_TARGETED_SUITE_PASS_FULL_GAME_NOT_READY`
