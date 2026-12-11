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

## Orthodox chess NNUE baseline

Before continuing M1 training, establish a standard-chess control experiment using Fairy-Stockfish's unmodified six-piece-type schema and search-score training objective:

~~~bash
git pull --ff-only origin main
bash scripts/setup_orthodox_nnue.sh
bash scripts/run_orthodox_nnue_baseline.sh
~~~

This uses isolated upstream checkouts under **build/orthodox-nnue-tools** and **build/orthodox-nnue-pytorch**, reuses the installed CUDA Python environment, and does not modify the M1 trainer schema or data. The default run first executes Fairy-Stockfish's upstream CPU end-to-end smoke test, then generates 100M train / 5M validation positions from standard chess start positions and trains from scratch with **lambda=1.0**, depth 4 and HalfKAv2^. It verifies schema, both packed datasets through the separate six-type C++ DataLoader, validation-best checkpoint selection, serialization round-trip, target-fit metrics, and NNUE loading in standard chess.

See [docs/nnue_orthodox_baseline_ko.md](docs/nnue_orthodox_baseline_ko.md) for details. This validates search-score fitting and engine integration; playing strength still requires a separate engine match.

## M1 18-type NNUE training

The M1 learning Variant contains standard chess 6 + M1 12 piece types. Generator and inference engine load the shared `variants/augmentchess_m1_nnue.ini`; the pinned trainer schema is verified at 18 types / 36 pieces / 512 packed bits. The serialized network is specific to `augmentchess-m1`, not the full 75-piece V19 Variant.

Prepare the local CPU generator/runtime and CUDA trainer:

```bash
bash scripts/setup_m1_nnue.sh
bash scripts/setup_m1_nnue_python.sh
```

For a smoke test, use the small legacy EPD fixtures:

```bash
TRAIN_COUNT=20000 VAL_COUNT=5000 DEPTH=4 bash scripts/generate_m1_nnue_data.sh
bash scripts/train_m1_nnue.sh smoke
```

For full M1 retraining, use the diverse-layout pipeline:

```bash
git pull --ff-only origin main
bash scripts/run_m1_retrain_diverse.sh
```

By default it generates 256 legal train/in-domain-validation layout families and 64 disjoint OOD families. Train and in-domain validation share the same layout pool but use independent game-generation seeds; OOD is evaluated only after training. Candidate layouts are validated by both generator and runtime engines. The pipeline retrains a clean classical-search bootstrap, performs NNUE-driven outcome-only fine-tuning, evaluates in-domain and OOD result prediction, and packages logs plus packed data into one diagnostic archive. It uses the user's local CPU/GPU; no GitHub Actions are used.

See [docs/nnue_m1_training_ko.md](docs/nnue_m1_training_ko.md), [docs/nnue_m1_outcome_training_ko.md](docs/nnue_m1_outcome_training_ko.md), and [docs/nnue_m1_training_lifecycle_ko.md](docs/nnue_m1_training_lifecycle_ko.md) for the full procedure and promotion criteria.

## Human vs M1 Gen20 through Fairyground

Fairyground runs inside the AugChess Docker container and can be reached through the existing SSH tunnel. The setup pins Fairyground, loads the M1 variant definition into both the browser's built-in Fairy-Stockfish and the external M1 engine, and enables all M1 piece identities in the board editor. The M1-only artwork archive is versioned in this repository at `assets/augmentchess_m1_piece_assets.zip`; `git pull` fetches it automatically, so no manual ZIP copy is needed. The setup installs the twelve supplied black/white image pairs and generates one complete M1 CSS theme: it copies Fairyground's Merida rules under the M1 theme class for the six orthodox pieces, then appends the supplied artwork rules for all twelve M1 pieces. Fairyground selects this single theme for the variant; it does not attempt to combine two piece-theme classes. Eagle uses the supplied Alibaba image because its M1 movement is AD (Alfil + Dabbaba), while the UI label remains Eagle. An alternate archive can still be supplied with `FAIRYGROUND_M1_PIECE_ASSETS_ZIP`.

Inside the container, run:

```bash
git pull --ff-only origin main
bash scripts/stop_fairyground_m1.sh
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/setup_fairyground_m1.sh
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_m1.sh
```

Open `http://localhost:5015` in the browser and hard-refresh once (`Ctrl+Shift+R`). The UI now waits for both the `ffish.js` WebAssembly module and Fairyground's variant metadata, loads the M1 config into the browser-side rules library and UCI engine, verifies that `augmentchess-m1` exists in both, and selects **AugChess M1** automatically. The Setup / Board Setup editor can then place the twelve additional M1 piece identities, with names available as piece tooltips. If this initialization fails, the page shows an alert and logs the reason to the browser console instead of silently leaving standard Chess active. To play against Gen20, add the generated `build/fairyground/augmentchess-m1-gen20` wrapper as a UCI engine, set `EvalFile` to the Gen20 network, then choose **External engine** for one side in **New game**. For a custom edited position, enable **Continue from the current position** before starting.

See [docs/fairyground_m1_gui_ko.md](docs/fairyground_m1_gui_ko.md) for the complete piece mapping, engine options, and game setup steps. Fairyground's external-engine WebSocket backend has no authentication; keep both ports reachable only through the SSH tunnel and do not expose them publicly.
