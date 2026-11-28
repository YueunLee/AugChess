# Native OpenSpiel rework status — v0.58 / Task60

## Current checkpoint

- Base: v0.57 / Task59.
- Task60: ACTIVE batch 13, ten source-completeness items closed.
- Pinned V19 engine SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.
- Pinned V19 catalog SHA-256: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`.
- Pinned catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`.

## Card implementation status

- Enabled PASSIVE source paths: 95/95.
- White Box candidate support: 90/90.
- Enabled, AI-eligible ACTIVE handler registry: 171/171.
- Task60 source-completeness batch: 10/10.
- Remaining focused ACTIVE behavior gaps: `saturation`, `seal`, `severance`, `slime`, `solidarity`, `taboo`, `transmission-tower` (7).

The Task59 report's nominal residual count of 12 was undercounted because five historical card IDs were repeated across batches. The post-Task59 deduplicated queue contained 17 unique source-completeness targets; Task60 closes ten and leaves the seven listed above. This does not mean any of the 171 eligible ACTIVE cards lacks a registered handler.

## Task60 implementation changes

The Native C++ source now:

- treats the whole large-piece footprint as a File Conveyor and Revolving Door barrier;
- imports the pinned-catalog `medium-last-capture` memory when missing;
- extends Miracle's target geometry and preserves converted identities, including King-role terminal handling;
- applies Reversal's V19 minor taxonomy and its Bishop Snipe orthogonal one-pawn-hurdle interaction;
- records the auxiliary Rook path after castling relocation for Roller;
- retains the already implemented E4, Ice King, Replay and Royal Command behavior with focused lifecycle tests.

## Verification

| Check | Result |
|---|---:|
| Task60 focused tests | 11/11 PASS |
| PASSIVE acquisition | 98/98 PASS |
| PASSIVE source/completeness | 62/62 PASS |
| ACTIVE batch37 | 12/12 PASS |
| ACTIVE Task48–52 | 63/63 PASS |
| ACTIVE Task53–56 | 48/48 PASS |
| ACTIVE Task57–60 | 49/49 PASS |
| **All standard pytest groups** | **332/332 PASS** |
| Task56 + Task59 + Task60 combined | 37/37 PASS |
| Dedicated direct Native runners | 9/9 PASS individually |
| Clang 17 / C++20 build | PASS; one pre-existing warning |
| Native environment preflight | PASS |
| Offline wheelhouse integrity | 3/3 PASS |

The complete default runner was not claimed as a single uninterrupted shell invocation. Standard pytest groups and direct runners completed independently. An extra standalone `test_native_large_effects.py` probe was 31/36; its five failures are described in the Task60 report and are excluded from the standard 332-test regression set.

## Next task

Task61 should complete the remaining seven ACTIVE source-completeness targets: Saturation, Seal, Severance, Slime, Solidarity, Taboo and Transmission Tower. Preserve the current V19 source/catalog pins, Native-owned state semantics and existing offline build environment.

## Explicitly separate work

Exhaustive V19-vs-Native differential certification, complete hidden-information/perfect-recall validation, exact PRNG stream parity and full Deep CFR readiness are not claimed by this checkpoint.
