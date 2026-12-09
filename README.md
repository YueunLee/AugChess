# Augment Chess V19 × Fairy-Stockfish

Fairy-Stockfish fork for V19's 75 variant-piece identities. This checkpoint contains G0–G4 and three **partial G5 action slices**: G5a Grappler pull, G5b Log direction/rolling, and G5c Merchant purchase. It is not the complete G5 Action API or a full V19 port.

## Implemented

- G0: 75 independent identities, 7-bit PieceType, 2×64-bit PieceSet, named FEN tokens.
- G1: baseline Betza profiles for all 75 pieces.
- G2: selected state-dependent movement and memory rules.
- G3: selected path-based movement and attack detection.
- G4: Thief history and forced same-piece continuation.
- G5a: Grappler pull as a distinct UCI action, reversible target relocation, bound lifecycle, FEN/hash, check evasion.
- G5b: Log direction selection as a stationary `l` action, turn countdown, automatic one-square rolling/capture, FEN/hash, reversible event journal and perft/search integration.
- G5c: Merchant purchase as a stationary `m` action, V19 encyclopedia cost table, per-Merchant gold, owner-turn income, in-place color conversion, royal purchase terminal, FEN/hash and reversible make/undo/search integration.

## Known limits

This is not complete V19 parity. Log King-capture terminal handling, high-ground/collapsed terrain, multi-cell/HP targets, exact identity-sorted simultaneous Log processing and capture-triggered Log events remain unimplemented. Merchant card effects (including Three Card Buffs, armistice, quantum/submerged, shield/frozen/colossus-core interactions), Colossus purchase and conversion, metadata-only `crownRoyal`/`editorRoyal` attributes, and Merchant-remake periodic income are not implemented. Missionary always uses the current default three-gold exception in this slice. Dragon swap, Wizard spells, full Missionary conversion, Chance/events and the general Action API remain unimplemented.

## Build

Linux/WSL2, GCC or Clang, GNU Make, Python 3, `git`, `gzip`, `xz`, and `sha256sum` are required.

```bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
bash bootstrap.sh
```

The GitHub-clone bootstrap initializes the pinned Fairy-Stockfish submodule, restores the checksum-verified G0–G4 base payload, applies G5a, G5b and G5c patches in order, builds, and runs four regression suites. A full-source ZIP carries a checksum-verified combined G0–G5c payload and an already-patched source snapshot. Both routes use the same G5c build runner and tests.

To run the engine: `bash tools/run_engine.sh`. The executable is `engine/src/stockfish`.

## Tests and limits

Latest GCC 14.2.0 Release results: G0–G4 **48 PASS**, G5a **10 PASS**, G5b **10 PASS**, G5c **15 PASS**. G5a, G5b and G5c focused suites also pass in Debug builds. These are scoped regressions, not full V19 parity, playing-strength evidence or optimized-performance measurements. Named-piece evaluation uses classical evaluation; no NNUE was trained.

See `docs/implementation_status_ko.md`, `docs/g5_grappler_slice_ko.md`, `docs/g5_log_slice_ko.md`, `docs/g5_merchant_slice_ko.md` and `docs/build_validation_ko.md` for exact scope and limitations. Fairy-Stockfish is GPL-3.0; preserve `engine/Copying.txt` and comply with the license.

## Staged movement-only AI / NNUE work

The first learning scope is intentionally smaller than all 75 V19 pieces: M1 12, M2 2, M3 7, with the other 54 excluded until their abilities/state systems are implemented. Don Quixote and Campfire are excluded from M1 because of their turn-start random move and protection aura; Checker promotes to Checker King on the final rank. See docs/movement_only_piece_groups_ko.md.

The NNUE training-data type-code extension script targets pinned upstream revisions of variant-nnue-tools and variant-nnue-pytorch. It has Python codec/group regression tests and exact-match source guards, but has not yet been applied to a local upstream checkout, compiled, or used to train a network. See docs/nnue_piece_type_extension_ko.md and tools/extend_nnue_piece_types.py. The GPU training setup, current readiness blockers, and the implementation path for non-M1/M2/M3 abilities are documented in docs/nnue_training_readiness_and_special_pieces_ko.md.

## M1 18-type NNUE training

A local training pipeline for standard chess 6 + M1 12 piece types is now staged. It uses one shared Variant INI for both the CPU data generator and the 8x8 AugChess inference engine, verifies the generated 18-type trainer schema, and provides data-generation, GPU-training, serialization and inference-test scripts.

Start with:

```bash
bash scripts/setup_m1_nnue.sh
bash scripts/setup_m1_nnue_python.sh
TRAIN_COUNT=20000 VAL_COUNT=5000 DEPTH=4 bash scripts/generate_m1_nnue_data.sh
bash scripts/train_m1_nnue.sh smoke
```

See docs/nnue_m1_training_ko.md for the full workflow and the transition to 100M/5M positions. The scripts and schema checks are committed, but upstream C++ build, actual .bin generation, CUDA training and large-board network loading still need to be run in the user's local environment; this tool environment could not resolve github.com or access the user's GPU. The resulting network is tied to the dedicated `augmentchess-m1` Variant and is not a drop-in network for the full 75-piece V19 Variant.
