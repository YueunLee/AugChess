# Augment Chess — Local

An offline, local hot-seat implementation of the Augment Chess game. It has no online accounts, matchmaking, remote game server, or AI opponent.

## Run the Native GUI

1. Extract this folder.
2. Use Linux x86_64, CPython 3.13 with NumPy available, and a C++20 compiler.
3. Run `npm run serve` and open `http://127.0.0.1:8000` in a browser.

The first launch bootstraps `.venv-native` from the selected CPython 3.13 base interpreter using the included OpenSpiel 2.0.2 / `dm-tree` / `ml_collections` wheels, then builds the Native C++ plugin if needed. NumPy and a C++20 compiler are external prerequisites; NumPy is not included in the bundled wheelhouse. Set `PYTHON_BASE=/path/to/python3.13-with-numpy` when the base interpreter is not available as `python3.13`. No npm package install is required.

## Windows portable desktop build

The Windows portable executable is built **locally in PowerShell**; GitHub Actions packaging has been withdrawn. On a Windows 10/11 x64 build machine, install Visual Studio 2022 with the x64 C++ build tools, Git, CMake, CPython 3.13 x64, Node.js 22 and npm. From the repository root, run:

```powershell
.\windows\build_windows_portable.ps1 -Clean
```

The equivalent npm entry point is `npm run build:windows:portable`. The first build downloads pinned OpenSpiel/dependency sources and installs pinned packaging dependencies, so the build machine needs internet access. The output is `release\AugmentChess-Native-Portable.exe`; the end-user machine needs only Windows 10/11 x64. See [`windows/PORTABLE_WINDOWS.md`](windows/PORTABLE_WINDOWS.md) for the build contract.

Run the Native GUI adapter checks with `npm run test:native-gui`; run the maintained Node suite with `npm test`. See [`NATIVE_GUI_GUIDE.md`](NATIVE_GUI_GUIDE.md) for the editor workflow, supported initial-state scope and limitations.

## Updating from augmentchess.org

Read [`AUGMENTCHESS_UPDATE_GUIDE.md`](AUGMENTCHESS_UPDATE_GUIDE.md) before changing rules, card data, piece artwork, or UI behavior. The live site is the authority; this replica's existing code and the update request are not substitutes for checking the deployed implementation.

## Native OpenSpiel implementation status (v0.59)

The Native C++ OpenSpiel port now has complete source-path implementation for all **95/95 enabled PASSIVE cards** in the pinned V19 catalog, including the White Box resolver's complete 90-card candidate support. This is an implementation-status statement, not an assertion of exhaustive differential certification for every card combination and game profile. The six AI-excluded cards remain exactly Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible; Draft selection remains outside the AI action space.

**Task 46 — Passive batch 03 — implementation closed.** Princess, Resolve, Vanguard, Thief, Proficiency, Long En Passant, Wanted, Synchronization, Vigilance and Offering are connected to Native-owned state, movement, capture/removal and turn-lifecycle paths. See [`TASK46_NATIVE_PASSIVE_IMPLEMENTATION_BATCH03_REPORT_V0.44.md`](TASK46_NATIVE_PASSIVE_IMPLEMENTATION_BATCH03_REPORT_V0.44.md).

**Task 47 — Passive batch 04 — implementation closed.** Wanderer, Pawn Chain, Penta-Check, Killer and Omega Chesstron are connected to Native transitions. White Box now exposes all 90 V19-defined eligible outcomes with uniform `1/90` probabilities when all are available. See [`TASK47_NATIVE_PASSIVE_IMPLEMENTATION_BATCH04_REPORT_V0.45.md`](TASK47_NATIVE_PASSIVE_IMPLEMENTATION_BATCH04_REPORT_V0.45.md).

**Task 55 — ACTIVE batch 08 — implementation closed.** Football, Freeze, Hallucination, Horse Riding, ICBM, Idol, Insight, Joker, Macho Chess and Missionary now have Native action-generation/state-transition paths and focused runtime regressions. The concentrated ACTIVE batches Task48–Task55 cover 80/80 cards; 52 cards remain on the same focused-implementation queue. See [`NATIVE_TASK55_ACTIVE_IMPLEMENTATION_BATCH08_REPORT_V0.53.md`](NATIVE_TASK55_ACTIVE_IMPLEMENTATION_BATCH08_REPORT_V0.53.md).

**Task 56 — ACTIVE batch 09 — implementation closed (v0.54).** Mistake Card, Monster, Necromancy, Othello, Palace, Panic, Portal, Random Roulette, Reposition and Revelation now have Native action-generation/state-transition paths and focused runtime regressions. The concentrated ACTIVE batches Task48–Task56 cover 90/90 cards; 42 cards remain on the same focused-implementation queue. Task56 verifies the due-ply one-shot Mistake Card lifecycle, Colossus-core Necromancy links, Quantum-aware Othello brackets, turn-start Panic chance timing, Portal landing/traversal, conditional Random Roulette outcomes, forced Reposition movement and Revelation's 60-turn material adjudication. See [`NATIVE_TASK56_ACTIVE_IMPLEMENTATION_BATCH09_REPORT_V0.54.md`](NATIVE_TASK56_ACTIVE_IMPLEMENTATION_BATCH09_REPORT_V0.54.md).

### Reproducible Native environment

The uploaded OpenSpiel 2.0.2, `dm-tree` 0.1.10 and `ml_collections` 1.1.0 wheels are included under `wheelhouse/cp313-linux-x86_64/`, with SHA-256 pins. The offline setup, dependency preflight and unified build/regression runner are documented in [`ENVIRONMENT_BUNDLE.md`](ENVIRONMENT_BUNDLE.md). From Linux x86_64 with CPython 3.13, a C++20 compiler and a CPython 3.13 interpreter with both pytest and NumPy available, run:

```bash
TEST_PYTHON=/path/to/python3.13-with-pytest-and-numpy \
PYTHON_BASE=/path/to/python3.13-with-pytest-and-numpy \
tools/run_native_tests.sh
```

The test runner fails early and reports missing prerequisites rather than silently skipping Native build/tests. The three supplied wheels do not include NumPy, pytest or a C++ compiler; NumPy and pytest must be available in the selected CPython 3.13 base/test interpreter, and all external prerequisites are checked before build/test.

**Verification at v0.45:** Clang 17 / C++20 / `-O0` build PASS (two pre-existing Task27 dangling-else warnings); 160 passive regression tests PASS; 12 Task37 ACTIVE tests PASS; Knight-transform, grouped-piece and ACTIVE-transformation aggregate runners PASS; Task31–Task35 transition smoke runners PASS. The V19 engine and catalog SHA-256 values remain pinned and unchanged. Exact V19 PRNG seed/state/word-stream parity and exhaustive V19-vs-Native differential certification remain out of scope.

For the historical implementation sequence and earlier work, consult the versioned Task reports and [`ai/openspiel/NATIVE_PORT_TASKS.json`](ai/openspiel/NATIVE_PORT_TASKS.json).

**Task 48 — ACTIVE batch 01 — implementation closed (v0.46).** Disarm, Last Resistance, Outpost, Inertia, Stake, Homecoming, Chain, Nullification, Extinction and Greek Gift are connected to Native-owned state, movement, capture/removal and turn-lifecycle behavior. Task48 runtime tests pass 13/13; the combined regression pytest set passes 185/185. Eight legacy aggregate runners also pass when invoked individually. See [`NATIVE_TASK48_ACTIVE_IMPLEMENTATION_BATCH01_REPORT_V0.46.md`](NATIVE_TASK48_ACTIVE_IMPLEMENTATION_BATCH01_REPORT_V0.46.md). The remaining ACTIVE catalog continues in subsequent 10-card batches; this closeout does not claim all ACTIVE cards complete.


**Task 49 — ACTIVE batch 02 — implementation closed (v0.47).** Armistice, Canceling, Castling, Charge, Collapse, Conscription, Constitutional Monarchy, Desperado, Dragon and Eastern Policy are connected to Native-owned legal-action, state-transition, movement, capture/removal and turn-lifecycle paths. Task49 focused runtime tests pass 13/13; the combined passive/acquisition/completeness and ACTIVE pytest set (including Tasks48 and 49) passes 198/198. Eight dedicated aggregate runners also pass when invoked individually. The default `tools/run_native_tests.sh` suite now includes `test_native_active_cards_task49.py`. See [`NATIVE_TASK49_ACTIVE_IMPLEMENTATION_BATCH02_REPORT_V0.47.md`](NATIVE_TASK49_ACTIVE_IMPLEMENTATION_BATCH02_REPORT_V0.47.md). The remaining ACTIVE catalog continues in later 10-card batches; this closeout does not claim all ACTIVE cards complete.


**Task 50 — ACTIVE batch 03 — implementation closed (v0.48).** En Passant Bang, Bombardment, Blockade, Metal, Bishop Infiltration, Snipe, Overtake, Symmetry, Relay and Switcheroo are connected to Native-owned action/state paths. Important source-alignment corrections cover Bombardment's common non-direct removal dispatch, Switcheroo's pinned-catalog Pawn-consumption contract, Metal candidate support and Blockade's V19 placement predicate. Task50 focused tests pass 12/12; combined pytest regression passes 210/210; eight dedicated aggregate runners pass when invoked individually. The default runner now includes `test_native_active_cards_task50.py`. See [`NATIVE_TASK50_ACTIVE_IMPLEMENTATION_BATCH03_REPORT_V0.48.md`](NATIVE_TASK50_ACTIVE_IMPLEMENTATION_BATCH03_REPORT_V0.48.md). Remaining ACTIVE cards are not claimed complete.


**Task 54 — ACTIVE batch 07 — implementation closed (v0.52).** Ascension, Black Magic, Brainwash, Campfire, Capture the Flag, Clockwork, Diagonal Chess, Dice, Disassembly and Fanatical Ritual are connected to the Native action-generation and state-transition paths. Task54 focused tests pass 11/11; the full 20-module pytest regression passes 258/258 in three groups; eight dedicated direct runners pass individually. The combined runner exceeds the current command wall-clock limit when build and all tests are invoked together, so the component checks are run independently. See [`NATIVE_TASK54_ACTIVE_IMPLEMENTATION_BATCH07_REPORT_V0.52.md`](NATIVE_TASK54_ACTIVE_IMPLEMENTATION_BATCH07_REPORT_V0.52.md). On the existing focused-implementation accounting basis, 62 ACTIVE cards remain; this is not a claim of exhaustive differential certification.


**Task 57 — ACTIVE batch 10 — implementation closed (v0.55).** Rule Bombs, Rule Ticket, Sacrifice, Scarecrow, Schrödinger Pawns, Socialism, Spy, Stealth, Submerge and Substitution now have Native action-generation/state-transition paths and focused runtime regressions. Task57 focused tests pass 13/13; full pytest regression passes 296/296 across three isolated groups (98 + 62 + 136); eight dedicated direct Native runners pass individually. The Task48–Task57 concentrated ACTIVE batches cover 100/100 cards; 32 cards remain on the same focused implementation queue. Rule Ticket resolves its chosen RULE through the actual Native handler at the ticket owner's next applicable turn boundary; Scarecrow is a real piece identity; Schrödinger Pawns uses sequential chance transitions over the shared Quantum identity path. See [`NATIVE_TASK57_ACTIVE_IMPLEMENTATION_BATCH10_REPORT_V0.55.md`](NATIVE_TASK57_ACTIVE_IMPLEMENTATION_BATCH10_REPORT_V0.55.md).

**Task 58 — ACTIVE batch 11 — implementation closed (v0.56).** Suicide Bomber, Traitor, Transcendence, Trojan Horse, Trolley, Twins, Ultimatum, Vanish, Vortex and Winter Kingdom now have Native action-generation/state-transition paths and focused runtime regressions. Task58 focused tests pass 12/12; the completed pytest suites/chunks pass 308/308 (98 PASSIVE acquisition + 62 PASSIVE source/completeness + 148 ACTIVE). Eight dedicated direct Native runners pass individually. The Task48–Task58 concentrated ACTIVE batches cover 110/110 cards; 22 remain on the same focused implementation queue. Trolley's conditional chance stages expose V19's balanced score/bundle/orientation choices; an explicit five-way fixture verifies uniform 0.2 outcomes. Transcendence retains capturer ownership through the post-capture upgrade chance, and Winter Kingdom's freeze applies to large-piece movement. See [`NATIVE_TASK58_ACTIVE_IMPLEMENTATION_BATCH11_REPORT_V0.56.md`](NATIVE_TASK58_ACTIVE_IMPLEMENTATION_BATCH11_REPORT_V0.56.md). The all-in-one runner exceeds the current combined command limit; regression groups/chunks are completed separately rather than claiming an end-to-end wrapper pass.


**Task 59 — ACTIVE batch 12 — implementation closed (v0.57).** Witch Trial, Zugzwang, Loyalist, Parry, Fleeting Dream, Empty Lunchbox, Platform, Siege Ram, Suspicious Potion and Magic Girl now have focused Native action-generation/state-transition paths and runtime regressions. Task59 focused tests pass 13/13; full pytest regression passes 321/321 across independently completed groups (98 PASSIVE acquisition + 62 PASSIVE source/completeness + 161 ACTIVE); eight dedicated direct Native runners pass individually. The Task48–Task59 concentrated ACTIVE batches cover 120/120 cards; 12 remain on the same focused implementation queue. The Platform chance action label now maps a chance-array index to the actual candidate board square; Suspicious Potion exposes profile-filtered chance support; Loyalist's one-shot relocation is represented by an explicit special action. See `NATIVE_TASK59_ACTIVE_IMPLEMENTATION_BATCH12_REPORT_V0.57.md`. Exact V19 PRNG stream parity, exhaustive V19-vs-Native differential certification and Perfect Recall validation remain separate.


**Task 60 — ACTIVE batch 13 — implementation closed (v0.58).** E4, File Conveyor, Ice King, Medium, Miracle, Replay, Reversal, Revolving Door, Roller and Royal Command now have completed Native source-path behavior for this batch and focused runtime regressions. Task60 focused tests pass 11/11; all standard pytest groups pass 332/332 (160 PASSIVE + 172 ACTIVE); nine dedicated direct Native runners pass individually; the Clang 17/C++20 build and offline wheelhouse integrity checks pass. The batch fixes large-footprint barriers for File Conveyor and Revolving Door, Native import of Medium's shared capture memory, Miracle's large-footprint target/identity conversion, Reversal's minor taxonomy and Bishop Snipe interaction, and Roller path recording after castling relocation. See [`NATIVE_TASK60_ACTIVE_IMPLEMENTATION_BATCH13_REPORT_V0.58.md`](NATIVE_TASK60_ACTIVE_IMPLEMENTATION_BATCH13_REPORT_V0.58.md) and [`NATIVE_OPEN_SPIEL_REWORK_STATUS_V0.58.md`](NATIVE_OPEN_SPIEL_REWORK_STATUS_V0.58.md).

**ACTIVE queue accounting correction:** the Task59 report's stated 12 remaining entries counted nominal batch sizes without removing five duplicate card IDs across historical batches. The deduplicated source-completeness backlog after Task59 was 17; Task60 closes ten, leaving seven behavior gaps: Saturation, Seal, Severance, Slime, Solidarity, Taboo and Transmission Tower. All 171 enabled, AI-eligible ACTIVE handlers remain registered; these seven are source-behavior completeness targets, not missing registrations.


**Task 61 — ACTIVE batch 14 — implementation closed (v0.59).** Saturation, Seal, Severance, Slime, Solidarity, Taboo and Transmission Tower now have focused Native source-path implementations and runtime regressions. Saturation's capture cap applies to both sides; Seal and Severance use explicit owner-turn lifecycle state; Slime creates a fresh departure-square identity; Solidarity uses the V19 minor taxonomy; Taboo spawns neutral Monster piece identities with chained chance movement; Transmission Tower only transforms an eligible allied Rook and checks full landing footprints. Task61 focused tests pass 9/9; standard pytest regression passes 341/341 across six isolated groups (PASSIVE 160/160, ACTIVE 181/181); nine dedicated Native runners pass individually; Clang 17/C++20 build and wheelhouse hashes pass. The deduplicated seven-card source-completeness queue is now closed. See [`NATIVE_TASK61_ACTIVE_IMPLEMENTATION_BATCH14_REPORT_V0.59.md`](NATIVE_TASK61_ACTIVE_IMPLEMENTATION_BATCH14_REPORT_V0.59.md) and [`NATIVE_OPEN_SPIEL_REWORK_STATUS_V0.59.md`](NATIVE_OPEN_SPIEL_REWORK_STATUS_V0.59.md).

**Implementation boundary:** closing the deduplicated source-completeness queue does not constitute exhaustive semantic certification of all 171 ACTIVE cards. Full V19-vs-Native differential coverage, event-order/combination coverage, Perfect Recall validation and exact V19 PRNG stream parity remain separate.


## Native OpenSpiel GUI integration (v0.60)

The default `index.html` page now provides a local hot-seat GUI backed by the Native C++ OpenSpiel `Game` / `State`. The board editor is adapted from the supplied `AugmentChess_Local` project and exposes only piece types, effects, cards and initial-state structures that the Native adapter can represent. The original V19 JavaScript GUI is retained as `v19-reference.html` for reference; the default page does not use it to execute moves or card effects.

The editor setup is converted to FEN plus a Native authority-state schema. Legal actions, action transitions, chance outcomes and undo are handled by Native `Game` / `State`. The in-game board uses the current player's information-state projection. Large 2x2 / 3x3 pieces are displayed over their full footprint, while clicks on any occupied footprint cell select the single Native piece identity.

The editor currently exposes 241 enabled non-RULE AI-eligible cards (146 ACTIVE + 95 PASSIVE). This is the GUI-selectable inventory count, not the 171-card ACTIVE handler registry count. NORMAL 8x8 is supported; global RULE cards, unsupported RULE objects, unsupported piece/effect mappings and multiple en-passant targets are rejected rather than silently dropped. See [`NATIVE_GUI_INTEGRATION_STATUS_V0.60.md`](NATIVE_GUI_INTEGRATION_STATUS_V0.60.md) and [`NATIVE_GUI_GUIDE.md`](NATIVE_GUI_GUIDE.md).
