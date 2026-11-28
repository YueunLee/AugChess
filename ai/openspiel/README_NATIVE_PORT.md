# Native OpenSpiel Port — Implementation Notes

## Current source state (v0.13; implementation closeout only)

The Native registry contains 73 ACTIVE-card handler IDs: 13 from the v0.10 baseline, 30 added in v0.11, and 30 added in v0.12. The v0.13 closeout records 54 of the 60 newer source paths as implementation-task complete and moves six known gaps into `NATIVE-CARDS-20`: `alekhine-machine-gun`, `baby-bear`, `feudal-contract`, `eagle`, `stake`, and `reaper`.

“Implementation-task complete” is source-path bookkeeping only. It does not establish legal-action parity, complete V19 edge-case coverage, runtime correctness, or training readiness. Exile/Judgment delayed-return and occupied-origin retry semantics remain on the consolidated validation backlog. There are still 193 eligible catalog IDs without registered Native handlers.

**Verification remains intentionally deferred.** No v0.11/v0.12/v0.13 build, Native tests, V19 oracle generation, differential comparison, or full regression was run. The v0.10 suite result is historical and applies only to v0.10. The v0.12 source-derived tensor size of 32,075 has not been runtime-confirmed. Full restricted-profile parity and Deep CFR training remain blocked.

Closeout details: `native_cpp/NATIVE_OPEN_SPIEL_CARD_IMPLEMENTATION_CLOSEOUT_V0.13.md`. Structured task order: `NATIVE_PORT_TASKS.json`.

---

## Historical source state (v0.11; verification deferred)

The Native source registry contains 43 ACTIVE-card handler IDs: the 13-card v0.10 baseline and 30 additional ACTIVE cards. This v0.11 batch includes selection enumeration, C++ effect branches, movement restrictions/grants, state attributes, observation metadata, and selected turn-boundary lifecycle behavior. The exact list and known gaps are documented in `native_cpp/NATIVE_OPEN_SPIEL_THIRTY_ACTIVE_CARDS_V0.11.md`.

Do not interpret this as a verified build. Per user request, no build, test, oracle generation, or differential comparison was performed after the v0.11 edits. The prior v0.10 suite pass is historical and applies only to v0.10. Known v0.11 gaps include Eagle RNG, Stake Evasion RNG, and non-move Reaper death events. Full parity and Deep CFR training remain blocked.

Implementation-time layout constants are board stride 111, metadata 818, candidate offset 7923, tensor length 31923. They require confirmation during the deferred verification pass.

---

# Augment Chess Native OpenSpiel Port

This project tree contains the original local Augment Chess files plus additive OpenSpiel native development plugins.

Historical v0.10 baseline: thirteen ACTIVE-card handlers were registered; its Native C++ build and fourteen targeted test components passed with OpenSpiel 2.0.2 / Python 3.13.5. This historical result does not verify v0.11.

- Source baseline: `src/engine-v19-source.js` (SHA-256 pinned in `NATIVE_OPEN_SPIEL_PORT_STATUS.md`).
- Native source: `ai/openspiel/native_cpp/`.
- Structured progress ledger: `ai/openspiel/NATIVE_PORT_TASKS.json`.
- Current status: `ai/openspiel/NATIVE_OPEN_SPIEL_PORT_STATUS.md`.
- v0.8 Knight-transform cards: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_KNIGHT_TRANSFORM_CARDS_V0.8.md`.
- v0.9 seven piece-transform cards: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_GROUPED_PIECE_CARDS_V0.9.md`.
- v0.9.1 runtime revalidation: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_V0.9.1_RUNTIME_REVALIDATION.md`.
- v0.10 Basic Training: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_BASIC_TRAINING_V0.10.md`.
- v0.11 30-card implementation-only batch: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_THIRTY_ACTIVE_CARDS_V0.11.md`.
- v0.12 30-card implementation-only batch: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_THIRTY_ACTIVE_CARDS_V0.12.md`.
- v0.13 card implementation closeout and next-task split: `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_CARD_IMPLEMENTATION_CLOSEOUT_V0.13.md`.
- Common effect/trigger/response primitives: `ai/openspiel/native_cpp/native_lifecycle_v1.h`.
- Last verified targeted suite (v0.10 baseline; v0.11 has not been run): `ai/openspiel/native_cpp/run_native_targeted_suite_v10.sh`.

The Native runtime does not call Node/V19. The original V19 source is retained as an offline targeted differential-test oracle. Unsupported state contexts fail closed. The project JavaScript full test suite is not part of the Native targeted-test command sequence.

The thirteen handlers registered in the v0.10 baseline were `death-squad`, `amazon`, `assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, `archbishop`, and `basic-training`. Basic Training is currently exact only for Rook/Bishop/Knight target contexts; other V19-eligible target types cause a state-level fail-closed result. The six AI exclusions remain blocked, and draft selection is outside the AI action space. The action cap is 2,000 with overflow rejection; Deep CFR memory capacity is 10,000 per buffer.

## v0.10 Native runtime verification

The supplied wheels resolved the environment blocker. With Python 3.13.5, OpenSpiel 2.0.2, `ml-collections` 1.1.0, `dm-tree` 0.1.10, packaged OpenSpiel C++ headers, and g++ 14.2.0, the Native plugin compiled and all fourteen targeted suite components passed. Basic Training's six source/native fixture move sets compare 55 exact legal moves.

```bash
cd ai/openspiel/native_cpp
./run_native_targeted_suite_v10.sh
```

Other eligible ACTIVE/PASSIVE cards, complete trigger/response consequences, exact chance and player-specific perfect recall, unported Basic Training target types, and full restricted-profile parity remain incomplete. **Full-game Deep CFR training remains disabled.**
