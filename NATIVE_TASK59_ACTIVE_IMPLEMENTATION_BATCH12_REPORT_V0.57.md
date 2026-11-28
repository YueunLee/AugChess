# Task59 — ACTIVE batch 12 implementation report (v0.57)

## Scope

Base checkpoint: v0.56 / Task58. This batch closes the next ten focused ACTIVE implementation items from the pinned V19 catalog queue:

1. Witch Trial (`witch-trial`)
2. Zugzwang (`zugzwang`)
3. Loyalist (`loyalist`)
4. Parry (`parry`)
5. Fleeting Dream (`fleeting-dream`)
6. Empty Lunchbox (`empty-lunchbox`)
7. Platform (`platform`)
8. Siege Ram (`siege-ram`)
9. Suspicious Potion (`suspicious-potion`)
10. Magic Girl (`magic-girl`)

The pinned V19 engine source and card catalog hashes are unchanged. A registered Native handler alone is not treated as implementation completion; the focused tests exercise the source-defined candidate predicates, action labels, chance support, state changes, identity and turn lifecycle.

## Source alignment and corrections

- **Witch Trial:** target-owner-turn countdown is processed at the correct turn boundary. A successful capture clears the penalty and grants the source-defined temporary protection; a target that fails to remove the mark is removed through the common removal-event path when its countdown expires.
- **Zugzwang:** activation requires that the constrained opponent has at least one legal King-role move. While active, only legal King-role moves are exposed for the constrained player; the obligation expires after that player's move.
- **Loyalist:** selection excludes the V19-ineligible Royal/King-role, large, board-object and otherwise excluded identities. The selected piece receives its one-shot Loyalist relocation to an empty square adjacent to its friendly King. The special action is represented with the explicit `:loyalist` action suffix and consumes the permission after use. The Native schema validator now accepts the Loyalist status.
- **Parry:** the response is represented as ten equiprobable chance outcomes: four counter-response outcomes (40%) and six failed-response outcomes (60%). The chance labels preserve the two semantic branches without collapsing their probabilities.
- **Fleeting Dream:** every eligible enemy identity marked as promoted from Pawn is reverted to Pawn movement/type while retaining its original piece identity and source/base metadata. The focused state assertion checks the native `baseType:typeOverride` representation rather than assuming the base identity itself is overwritten.
- **Empty Lunchbox:** the three-turn owner-side countdown checks adjacency against the whole footprint of a large piece and its same-color King. Escape clears the timer/status; expiry removes the identity through the shared automatic-removal event pipeline.
- **Platform:** the current pinned profile uses a ten-ply cadence. A platform square is selected through a chance node, and a piece landing there receives a forced same-piece continuation. A real action-label defect was fixed: chance outcomes are indices into a filtered candidate-square array, so `ActionToString` now maps the index through that array and displays the actual selected board square. Previously, the visible square could differ from the square applied to the state.
- **Siege Ram:** eligible owned minor-piece identities are transformed while retaining identity and source metadata; its dedicated orthogonal two-square movement is exercised after transformation.
- **Suspicious Potion:** the chance pool is generated dynamically from target type, Royal/King-role, Pawn, ranged, large-piece, Barrier-immunity and pinned-profile/version rules. Results are explicit Native chance outcomes and are applied to the selected identity. King-specific exclusions and target-specific outcomes are separately tested. The schema validator now accepts the `chimera` status that a valid potion result can create.
- **Magic Girl:** the V19 Rook transformation preserves the source identity and uses the Magic Girl movement rule; the focused test checks the source-type override and one-step movement. The existing Surge attribute path remains available for its extended movement behavior.

## Task59 focused tests

`test_native_active_cards_task59.py` contains 13 tests covering the pinned source/catalog, Witch Trial expiry and capture protection, Zugzwang King-only action generation, Loyalist special move/consumption, Parry distribution, Fleeting Dream identity preservation, Empty Lunchbox lifecycle, Platform chance-square mapping and forced follow-up, Siege Ram transformation/movement, dynamic Suspicious Potion pool and King exclusions, and Magic Girl transformation/movement.

Result: **13/13 PASS**.

## Full verification

| Check | Result |
|---|---:|
| Task59 focused pytest | 13/13 PASS |
| PASSIVE acquisition | 98/98 PASS |
| PASSIVE source/completeness | 62/62 PASS |
| ACTIVE baseline batch37 | 12/12 PASS |
| ACTIVE Task48–Task50 | 38/38 PASS |
| ACTIVE Task51–Task53 | 37/37 PASS |
| ACTIVE Task54–Task56 | 36/36 PASS |
| ACTIVE Task57–Task59 | 38/38 PASS |
| ACTIVE total | 161/161 PASS |
| **Overall pytest** | **321/321 PASS** |
| Dedicated direct Native runners | 8/8 PASS individually |
| Clang 17 / C++20 build | PASS |
| CPython 3.13.5 / pytest 9.0.2 / OpenSpiel 2.0.2 preflight | PASS |
| Offline wheelhouse SHA-256 | 3/3 PASS |

The ACTIVE total is 12 + 38 + 37 + 36 + 38 = 161. The overall total is 98 + 62 + 161 = 321. Each group was completed in a separate pytest process. The all-in-one wrapper did not complete in the available execution window while running the ACTIVE portion; this report does not claim a successful end-to-end wrapper invocation. The test runner was updated to include Task59 and split ACTIVE modules into smaller groups to reduce process-state accumulation.

Two pre-existing Task27 dangling-else compiler warnings remain. The legacy pytest return-value warnings remain (20 in the PASSIVE source/completeness group and 12 in the ACTIVE baseline batch37 module, 32 overall); they are warnings, not test failures.

## Checkpoint accounting

- Enabled PASSIVE implementation: 95/95.
- White Box source-defined candidate support: 90/90.
- Concentrated ACTIVE batches Task48–Task59: **120/120**.
- Remaining cards on the same focused ACTIVE implementation queue: **12**.
- The six AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Boundaries

Task59 closes the focused Native paths exercised for these ten cards. It does not constitute exhaustive V19-vs-Native differential certification across all board profiles, hidden-information projections, card combinations or event orderings. Exact V19 PRNG seed/state/word-stream parity and Perfect Recall validation remain separate.
