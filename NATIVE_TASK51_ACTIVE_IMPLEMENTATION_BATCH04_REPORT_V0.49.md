# Native OpenSpiel ACTIVE implementation report — Task51 / v0.49

**Base checkpoint:** v0.48 / Task50  
**Source profile:** pinned V19 catalog `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`  
**Scope:** next ten eligible ACTIVE cards; source-defined selection, Native state transition, movement generation and lifecycle semantics.

## 1. Target batch and disposition

| # | ACTIVE card | Task51 disposition |
|---:|---|---|
| 1 | Alekhine Machine Gun | Completed; one-hit shield semantics aligned to pinned V19 profile |
| 2 | Baby Bear | Completed; identity replacement, non-capture semantics, Vigilance and growth lifecycle |
| 3 | Black Hole | Completed; deterministic central-cell processing and shared automatic-removal dispatch |
| 4 | Cool Guy | Existing Native handler reviewed; capture streak lock and quiet-move reset covered by regression |
| 5 | Prophecy | Completed; playable-candidate selector and removal-triggered cancellation aligned |
| 6 | Exile | Completed; King-Augment-role/Slime exclusions and deferred return reservations aligned |
| 7 | Feudal Contract | Completed; overlapping pawn/guardian contract replacement aligned |
| 8 | Frenzy | Existing Native handler reviewed; forced capture continuation and quiet-move completion covered by regression |
| 9 | Grasshopper | Completed; V19 minor-piece selector no longer rejects a nullification-attributed candidate |
| 10 | Highway | Existing Native handler reviewed; long rook rays on both designated files covered by regression |

All ten cards have a Native action/state path and focused regression coverage. Cards 4, 8 and 10 did not require a new handler in this task: their existing native paths were retained after source-contract review and tested in the Task51 suite.

## 2. Source-alignment changes

- **Alekhine Machine Gun:** the pinned V19 catalog uses a `shielded` status, not permanent `protected` metadata. Native status validation accepts it; ordinary movement may attack the shielded piece; the first eligible attack consumes only the shield and does not capture or displace either piece. Special capture bypasses remain explicit. The blocked-attack path now records Ultimatum movement and clears V19 extra-move flags using the source cleanup condition rather than deleting unrelated flags unconditionally.
- **Baby Bear:** Queen replacement uses a non-capture identity removal, so capture observers such as Recurrence are not fired. The removed Queen metadata is supplied to the V19 Vigilance-grant path; the new Baby Bear starts its seven-owner-turn growth lifecycle.
- **Black Hole:** occupants of the central four cells are enumerated and dispatched in board scan order. Removal goes through the common automatic-removal event pipeline, allowing dependent effects such as Recurrence and Prophecy cancellation to observe the event. Large-piece footprints and royal-removal termination are preserved.
- **Prophecy:** the no-selection action is available only when the acting side has a V19 King-Augment-role identity and no active Prophecy. The common removal dispatcher cancels active/pending Prophecy effects when the relevant identity-removal event is resolved.
- **Exile:** selection now excludes V19 King-Augment-role identities (including Merchant) and Slime. Deferred return rejects occupied cells, large-body footprints, Quantum reservations, Portal reservations and pending-spawn reservations; blocked return attempts expire rather than leaving a stale pending effect.
- **Feudal Contract:** a new contract first removes any existing contract sharing either the selected pawn identity or guardian identity, clearing displaced pawn metadata before installing the replacement.
- **Grasshopper:** candidate support follows the V19 minor-piece type predicate; a `nullification` attribute alone does not remove an otherwise eligible minor from the selection set.
- **Cool Guy, Frenzy, Highway:** source-path review and transition tests confirm consecutive-capture blocking/reset, Frenzy capture continuation/quiet-move consumption, and Highway long-range rook movement on both designated files.

## 3. Verification

| Verification | Result |
|---|---:|
| Clang 17 / C++20 / `-O0` build | PASS; zero errors |
| Task51 focused pytest | 11/11 PASS |
| Existing + Task51 pytest regression | 221/221 PASS across 17 modules, executed in three groups |
| Dedicated direct regression runners | 8/8 PASS, each invoked individually |
| Native environment preflight | PASS |
| Bundled wheelhouse SHA-256 | 3/3 PASS |
| Archive CRC and manifest hashes | Verified after packaging |

The one-shot `tools/run_native_tests.sh` invocation completed environment preflight and compilation but reached the 120-second command limit while running the combined pytest list (about 32% displayed, no assertion failure reported). The same 17-module set was then split into three independent pytest invocations; their outcomes were 47/47, 69/69 and 105/105, for **221/221** overall. The eight direct runners also passed individually.

The build retains two pre-existing `-Wdangling-else` warnings in Task27 Reversal/Solidarity code. The existing pytest set emits 32 legacy `PytestReturnNotNoneWarning` warnings. No new test failure or new compiler warning was observed.

## 4. Implementation boundaries

This checkpoint closes the ten-card Native source-path implementation batch and records targeted transition evidence. It is not an exhaustive V19-vs-Native differential certification across all board topologies, catalog profiles, effect orderings or cross-card combinations. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope; stochastic support and state semantics remain the relevant contract.

## 5. Files

- `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`
- `ai/openspiel/native_cpp/test_native_active_cards_task51.py`
- `tools/run_native_tests.sh`
- `TASK51_NATIVE_SOURCE.patch`
- `TASK51_NATIVE_BUILD_AND_REGRESSION_V0.49.txt`
- `NATIVE_TASK51_V0.49_ARCHIVE_MANIFEST.json`
