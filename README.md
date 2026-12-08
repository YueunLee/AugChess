# Augment Chess V19 × Fairy-Stockfish

Fairy-Stockfish fork for V19's 75 variant-piece identities. This checkpoint contains G0–G4 and two **partial G5 action slices**: G5a single-square Grappler pull and G5b single-square Log direction/rolling. It is not the complete G5 Action API or a full V19 port.

## Implemented

- G0: 75 independent identities, 7-bit PieceType, 2×64-bit PieceSet, named FEN tokens.
- G1: baseline Betza profiles for all 75 pieces.
- G2: selected state-dependent movement and memory rules.
- G3: selected path-based movement and attack detection.
- G4: Thief history and forced same-piece continuation.
- G5a: Grappler pull as a distinct UCI action, reversible target relocation, bound lifecycle, FEN/hash, check evasion.
- G5b: Log direction selection as a stationary `l` action, turn countdown, automatic one-square rolling/capture, FEN/hash, reversible event journal and perft/search integration.

Log King-capture terminal handling, high-ground/collapsed terrain, multi-cell/HP targets, exact V19 identity-sorted simultaneous Log processing, Log capture-triggered follow-up events and other actions remain unimplemented. Missionary conversion, Merchant buy, Dragon swap, Wizard spells and the general Action API are not yet implemented.

## Build

Linux/WSL2, GCC or Clang, GNU Make, Python 3, `git`, `gzip`, `xz`, and `sha256sum` are required.

```bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
bash bootstrap.sh
```

The GitHub-clone bootstrap initializes the pinned Fairy-Stockfish submodule, restores the repository's checksum-verified G0–G4 base payload, applies the ordered G5a and G5b patches, builds, and runs all three regression suites. The full-source ZIP instead carries a checksum-verified combined G0–G5b payload and an already-patched source snapshot. Both paths use the same G5b build runner and regression files.

To run the engine: `bash tools/run_engine.sh`. The executable is `engine/src/stockfish`.

## Tests and limits

Latest GCC 14.2.0 release build: G0–G4 **48 PASS**, G5a **10 PASS**, G5b **10 PASS**. G5b's focused suite also passes in a debug build. These are scoped regressions, not full V19 parity or playing-strength evidence. Named-piece evaluation uses classical evaluation; no NNUE was trained.

See `docs/implementation_status_ko.md`, `docs/g5_grappler_slice_ko.md`, `docs/g5_log_slice_ko.md`, and `docs/build_validation_ko.md` for exact scope and limitations. Fairy-Stockfish is GPL-3.0; preserve `engine/Copying.txt` and comply with the license.
