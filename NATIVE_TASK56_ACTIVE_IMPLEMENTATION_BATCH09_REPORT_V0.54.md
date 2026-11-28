# Task56 — Native ACTIVE batch 09 implementation report (v0.54)

## Scope and pinned V19 source

Task56 implements the next ten enabled V19 ACTIVE cards after Task55:

1. **Mistake Card** (`mistake-card`)
2. **Monster** (`monster`)
3. **Necromancy** (`necromancy`)
4. **Othello** (`othello`)
5. **Palace** (`palace`)
6. **Panic** (`panic`)
7. **Portal** (`portal`)
8. **Random Roulette** (`random-roulette`)
9. **Reposition** (`reposition`)
10. **Revelation** (`revelation`)

The source contract remains pinned to `src/engine-v19-source.js` SHA-256 `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61` and `src/data/card-catalog-v19.json` SHA-256 `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f` (catalog hash `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`). The six AI exclusions remain unchanged.

## Implementation

- **Mistake Card:** installs a one-shot effect on the opponent's next turn. An eligible ordinary capture enters the two-outcome reversal/normal chance node; the effect is consumed after the chance is resolved, and it expires at the protected side's turn boundary if no eligible capture occurs. The effect uses a due-ply contract rather than the prior applied-ply timestamp, so the owner's card action does not consume the response window.
- **Monster:** uses V19 open-center spawn candidates and a chance-resolved installation. The spawned neutral Monster participates in its subsequent neutral move cycle, including capture/removal semantics.
- **Necromancy:** preserves the association between a `colossus-core` type in the resurrection pool and its Colossus body identity across the chance node. A revived core is linked through `colossusCoreFor` and the body's `colossusCoreIds`; removal cleans up the reciprocal link.
- **Othello:** checks all eight directions and treats a friendly Quantum alternate square as occupied when evaluating brackets. Conversion changes the enemy identity's side while retaining its identity metadata.
- **Palace:** installs a nine-cell King region restriction and applies that region to the opponent's King movement rather than relying on action filtering alone.
- **Panic:** marks two distinct enemy identities and schedules their random displacement at the affected owner's turn start. The chance node is prepared only after the post-move turn ownership is committed.
- **Portal:** supports both ordinary movement landing on one endpoint and paired-endpoint redirection, plus sliding-ray traversal beyond the exit. The resolved entry/exit geometry is carried through capture checks.
- **Random Roulette:** uses the pinned V19 catalog-profile target and outcome pools, excluding the current type and unsupported candidate classes. Big Rook and Trickster outcomes use conditional follow-up chance nodes for large-body anchor selection and Trickster movement-profile selection. Big Rook receives its V19 2-HP initial state. A provenance marker scopes this extra HP schema to Roulette-generated Big Rooks; ordinary pre-existing Big Rooks retain their legacy schema.
- **Reposition:** forces the first moved non-King identity through its second quiet move, blocks King substitution during the continuation, and prevents captures during the forced continuation.
- **Revelation:** applies the V19 60-full-turn material adjudication and records a terminal Revelation result and winner.

## Regression coverage

`test_native_active_cards_task56.py` contains 13 focused source-contract/runtime tests covering all ten cards, including conditional chance transitions, identity and metadata preservation, movement restrictions, turn timing and terminal adjudication. The Task56 test is included in `tools/run_native_tests.sh`.

A Task56 regression initially exposed an over-broad validator rule: requiring 2 HP for every `big-rook` also rejected ordinary Big Rooks created by earlier cards/fixtures. The final implementation marks only Roulette-generated Big Rooks and gates the 2-HP invariant on that marker. The previously failing Infiltration/ordinary-Big-Rook passive regression then passed.

## Verification

- CPython 3.13.5 / pytest 9.0.2 / OpenSpiel 2.0.2 environment preflight: **PASS**.
- Clang 17 / C++20 / `-O0` Native build: **PASS**; two pre-existing Task27 dangling-else warnings remain.
- Task56 focused pytest: **13/13 PASS**.
- PASSIVE acquisition regression: **98/98 PASS**.
- PASSIVE source/completeness regression: **62/62 PASS** (20 existing `PytestReturnNotNoneWarning` warnings).
- ACTIVE regression including Task48–Task56 and batch37: **123/123 PASS** (12 existing `PytestReturnNotNoneWarning` warnings).
- Total pytest regression: **283/283 PASS** across 22 modules in three isolated groups (98 + 62 + 123).
- Dedicated direct Native runners: **8/8 PASS** individually.
- Offline wheelhouse SHA-256: **3/3 PASS**.

The all-in-one `tools/run_native_tests.sh` invocation repeatedly stalled while entering the ACTIVE group under the combined tool invocation, despite the same ACTIVE module set completing independently in 6.5 seconds. Therefore the verified full-suite result above is based on each of the three complete pytest groups run to completion in separate commands, followed by the eight direct runners; the combined wrapper is not reported as passing end-to-end.

## Status accounting

Task55 left 52 cards on the same focused ACTIVE implementation queue. Task56 implements ten more, leaving **42**. The concentrated ACTIVE batches Task48–Task56 now cover **90/90** cards in that work queue. The enabled PASSIVE implementation remains **95/95**, and White Box source-defined candidate support remains **90/90**.

## Completion boundary

Task56 completes the Native action-generation/state-transition paths and focused regressions for these ten cards. It is not exhaustive V19-vs-Native differential certification across all board profiles, hidden-information projections, event combinations and transition orders. Perfect Recall validation remains separate. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; stochastic compatibility is assessed through candidate support, conditional chance-request order, outcome distribution and resulting state semantics.
