# Augment Chess × Fairy-Stockfish — Stage 0–4

This repository uses the five-stage implementation plan for AugChess variant pieces. The older G0–G9 and M1–M3 groupings are not the implementation basis for this work and are not applied by the Stage 0/1 build path.

## Stage 0 — static movement

The Stage 0 training variant contains the six orthodox chess pieces plus ten static-movement pieces: **Fanatic, Alfil, Alibaba, Camel, Grasshopper, Man, Archbishop, Chancellor, Amazon, and Lobster**. Alibaba is the same movement identity previously called Eagle; the canonical name is Alibaba.

The shared configuration is `variants/augmentchess_stage0_nnue.ini`. The Stage 0 data-generation and iterative NNUE procedures are documented in [`docs/stage0_nnue_training_ko.md`](docs/stage0_nnue_training_ko.md). The full training pipeline runs Gen0 through Gen5, with lambda fixed at 0.5 for every generation:

```bash
bash scripts/setup_stage0_nnue.sh
bash scripts/setup_stage0_nnue_python.sh
bash scripts/run_stage0_training_pipeline.sh full
```

## Stage 1 — special movement generators

Stage 1 adds **Berolina Pawn, Monsignor, Cannon, Unicorn, Herald, Cardinal, Prime Minister, and Hook**. Together with Stage 0 and orthodox chess, the Stage 1 engine variant exposes 24 piece identities.

Unlike a static Betza overlay, these eight pieces are implemented in the Fairy-Stockfish C++ move generation, attack detection, reversible state, FEN/hash handling, and search paths. Prime Minister's two King-step actions retain the same player between actions; Herald's adjacent-to-King landing is an immediate terminal win; Berolina en-passant stores the actual diagonal destination pawn as its capture victim.

The Stage 1 source patch is based directly on the pinned Fairy-Stockfish submodule commit `4779441312a5ddfbee5e340ce46a6b95d23cd421`. It is applied to an isolated build copy; the `engine` submodule working tree is not modified. No prior G0–G4 or G5 patch is applied.

```bash
git submodule update --init -- engine
bash scripts/build_stage1_engine.sh
```

The output executable is:

```text
build/fairy-stockfish-stage0-stage1/engine/src/stockfish
```

The build runs the Stage 1 UCI/perft/search regression tests and the original Stage 0 geometry tests. See [`docs/stage1_engine_ko.md`](docs/stage1_engine_ko.md) for exact movement semantics, state fields, and build options.

## Stage 2–4

Stage 2–4 remain later implementation phases. Their piece rosters and behavior are not silently folded into Stage 1, and this Stage 0+1 patch does not claim their abilities are implemented. Stateful card effects, event/Chance transitions, special action APIs, multi-cell bodies, HP, and additional royal/terminal policies must be added in their designated later stage.

## Scope and training compatibility

The Stage 1 engine variant is a movement/rules implementation milestone, not a trained 24-piece NNUE model. The existing Stage 0 network and 16-type trainer schema must not be loaded as if they were Stage 1-compatible. A separate Stage 1 NNUE feature/type schema, data generator validation, and training run are required before claiming a Stage 1 network is ready.

No GitHub Actions build is required. Builds and tests run locally using the user's compiler and CPU environment.
