# Task42 — PASSIVE Legacy Hook Completeness Review, Batch 01

Revision: **v0.40**  
Base revision: **v0.39 / Task41**  
Task ID: **NATIVE-PASSIVE-LEGACY-REVIEW-01**  
Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog file SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## Scope and acceptance

Task42 audits the first ten of the twenty PASSIVE cards that had Native hooks before the PASSIVE acquisition batches. The criterion is V19 source-path completeness, not handler presence: the implementation must affect Native legal-action generation, state transitions, capture/promotion resolution, or chance transitions at the point specified by V19. The test fixtures provide pre-acquisition board state and APPLIED inventory; they do not use post-acquisition V19 snapshots or pre-resolved outcomes.

Cards reviewed: `geneva-convention`, `majesty`, `retreat`, `sprint`, `leap`, `early-promotion`, `fast-growth`, `final-weapon`, `field-promotion`, and `mutation`.

## Per-card source-path review and closeout

| Card | V19 behavior checked | Native closeout / regression |
|---|---|---|
| Geneva Convention | A Queen cannot directly capture an eligible V19 Pawn-family target under the current native-classification profile. | The legality path uses the pinned V19 Pawn-family set rather than the broader legacy Task27 helper. Regression confirms Pawn-family capture is rejected while a non-family Rook remains capturable. |
| Majesty | Opposing major-piece destinations adjacent to the protected King-role identity are rejected; a `regencyHeir` mover is exempt. The major set follows the exact current November V19 profile (including Grappler; excluding Big Bishop, Crown, Recruiter, Wizard, Clockwork, Parrot, and Trickster). | Updated the exact major-type set (including Grappler and Revolving Door; excluding Big Bishop, Crown, Recruiter, Wizard, Clockwork, Parrot, and Trickster) and the Regency Heir exception in common geometric legality. Regression covers both blocked and exempt movement. |
| Retreat | Pawn-family movement can use the V19 reverse-direction allowance; the current V19 balance extends the rule to Berolina and Fanatic geometries. | Connected reverse movement in the ordinary Pawn, Berolina, and Fanatic branches. Focused tests cover Fanatic reverse rays, Berolina reverse diagonal steps, and backward vertical capture. |
| Sprint | A first-move Pawn on its home rank can advance three squares; the move creates both the standard En Passant target and the Sprint-specific extra target. The opponent may consume the extra target on its next reply; the capturing player need not own Sprint. | Added per-piece primary/extra target metadata after the standard En Passant field is set, and a source-derived extended-En-Passant legality/capture path. The victim square is propagated through action generation and actual capture resolution. Regression executes the full triple-step and opponent capture. |
| Leap | Under the pinned September-26 balance, an ordinary Pawn may jump one opposing piece without capturing it; the Berolina family has the corresponding two-file/two-rank diagonal jump over an opposing blocker. | Updated the shared Pawn-family movement branch for the opposing-piece blocker and added the Berolina diagonal leap path. Both are tested through actual legal actions. |
| Early Promotion | Early Promotion extends promotion eligibility by two ranks, subject to the active V19 promotion profile. | The existing promotion-rank/action path is reviewed and tested with a second-rank-advance promotion candidate. |
| Fast Growth | Fast Growth adds three ranks of promotion reach; before the final rank, the available promotion choices are restricted to Bishop and Knight. | The existing promotion contract and action enumerator retain the restricted choice set. Regression verifies Bishop/Knight candidates and excludes Queen/Rook at the tested advance rank. |
| Final Weapon | Final Weapon suppresses the early/advanced promotion extensions while retaining final-rank special promotion, including Amazon. | Verified the promotion-rank gate and final-rank choice generation together with Early Promotion. Regression checks the suppressed intermediate promotion and Amazon at the final rank. |
| Field Promotion | Field Promotion becomes available after the Pawn's second capture, including En Passant; Recycling is not a prerequisite for the Field Promotion rule itself. | Removed the erroneous Recycling-only gate in both move legality and action enumeration. The second-capture promotion test runs with Recycling disabled and observes the same Pawn identity promoted to Queen. |
| Mutation | A Pawn reaching promotion with Mutation becomes a Monster, then Native resolves the associated twin-summon random transition. | Verified the existing promotion and Native chance-request paths end to end. Regression applies the Monster promotion, enters a Native chance node, resolves an outcome, and confirms two Monster identities. |

## Common-engine changes

- Added a pinned-profile Geneva Pawn-family predicate separate from the broader Task27 family predicate.
- Updated Majesty's major-piece classification for the current V19 November profile and applied the `regencyHeir` movement exception.
- Completed Retreat reverse-direction support for the Pawn, Berolina-Pawn, and Fanatic movement branches.
- Added Sprint's primary/extra En Passant metadata and source-derived opponent capture path. The right is tied to the previously moved Sprint Pawn, not to the current capturer's inventory.
- Completed Leap blocker handling for ordinary Pawn and Berolina diagonal movement under the pinned balance profile.
- Removed the incorrect Recycling precondition from Field Promotion in both legality and candidate generation.
- Kept Early Promotion, Fast Growth, Final Weapon, and Mutation connected to the shared promotion/chance transition contract; their focused tests cover their interactions and restrictions.

## Tests and build

New suite: `ai/openspiel/native_cpp/test_native_passive_completeness_batch01.py` — **12/12 PASS**.

Focused scenarios:

1. Sprint triple-step creates primary and extra En Passant rights; opponent consumes extra right and captures the Sprint Pawn.
2. Field Promotion triggers on the second capture without Recycling.
3. Geneva Convention blocks Queen capture of a V19 Pawn-family identity while allowing a non-family Rook capture.
4. Majesty blocks a major-piece destination next to the opponent King-role identity and exempts a Regency Heir.
5. The November major-type boundary includes Grappler and excludes Crown.
6. Retreat covers Fanatic reverse movement and Berolina reverse-diagonal movement.
7. Retreat allows Berolina backward vertical capture.
8. Leap allows ordinary Pawn jump over an opposing non-Pawn blocker.
9. Leap allows the Berolina diagonal jump over an opposing blocker.
10. Early Promotion and Fast Growth rank extensions and non-final promotion-choice restrictions.
11. Final Weapon suppresses an intermediate Early Promotion and permits Amazon at the final rank.
12. Mutation promotes to Monster and resolves the Native twin-summon chance transition.

Regression results:

- Task38–Task42 acquisition/completeness suites: **75/75 PASS**.
- Existing enabled PASSIVE-95 compatibility runner: **13 groups PASS**.
- Knight-transform regression: **PASS**.
- Grouped-piece regression: **PASS**.
- Task36 transformation regression: **PASS**.
- Task37 ACTIVE batch regression: **PASS**.
- Clang C++20 `-O0` Native shared-library build: **PASS**, zero errors.
- Two existing Task27 `-Wdangling-else` warnings remain in Reversal/Solidarity expiry code; no new warning was introduced by Task42.

Exact commands and output are in `TASK42_NATIVE_PASSIVE_LEGACY_REVIEW_BUILD_AND_REGRESSION_V0.40.txt`.

## Acceptance boundary

Task42 closes the source-path completeness review for these ten pre-existing hooks at the tested Native subgame boundary. The tests are focused regressions, not an exhaustive enumeration of every board topology, rules profile, cross-card composition, and environmental event order. No full V19-vs-Native differential campaign was run. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; Native stochastic candidate sets use the established OpenSpiel uniform `1/n` policy.

## PASSIVE progress and next task

- Enabled PASSIVE catalog: 95 cards.
- New implementation batches Task38–Task41: 40 cards closed (four ten-card batches).
- Pre-existing hook completeness reviews: 10 of 20 closed by Task42; 10 remain.
- Formerly hookless PASSIVE implementations remaining: 35.
- Total PASSIVE work still open: **45 cards** (10 legacy-hook reviews + 35 implementations).
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards have source-path implementations completed.

Next: **Task43 / NATIVE-PASSIVE-LEGACY-REVIEW-02** — `racing-king`, `religious-victory`, `gomoku`, `highlander`, `hope`, `moving`, `mad-horse`, `rocket`, `locust-swarm`, and `summon-colossus`.

## Changed implementation artifacts

- Native implementation: `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`
- Task42 tests: `ai/openspiel/native_cpp/test_native_passive_completeness_batch01.py`
- Test results: `ai/openspiel/native_cpp/native_passive_legacy_review_batch01_results_v0.40.json`
- Built Native shared library: `ai/openspiel/native_cpp/libaugment_chess_v19_native_large_effects_dev.so`
- Pinned V19 source and catalog are unchanged.
