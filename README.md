# Augment Chess V19 × Fairy-Stockfish

Fairy-Stockfish fork for V19's 75 variant-piece identities. This checkpoint contains G0–G4 and **G5a (single-square Grappler pull only)**. It is not the complete G5 Action API or a full V19 port.

## Implemented

- G0: 75 independent identities, 7-bit PieceType, 2×64-bit PieceSet, named FEN tokens.
- G1: baseline Betza profiles for all 75 pieces.
- G2: selected state-dependent movement and memory rules.
- G3: selected path-based movement and attack detection.
- G4: Thief history and forced same-piece continuation.
- G5a: Grappler pull as a distinct UCI action, reversible target relocation, bound lifecycle, FEN/hash, check evasion.

Log, Merchant, Wizard spells, Dragon swap, Missionary conversion, general Action API, Chance/events, multi-cell/HP and full V19 terminal/search semantics remain unimplemented.

## Build

Linux/WSL2, GCC or Clang, GNU Make, Python 3, `git`, `gzip`, `xz`, and `sha256sum` are required.

```bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
bash bootstrap.sh
```

The GitHub bootstrap initializes the pinned Fairy-Stockfish submodule, restores the published G0–G4 payload, applies the committed G5a incremental patch, builds, and runs both regression suites. A full-source ZIP contains a patched source snapshot and a single checksum-verified G0–G5a payload.

To run the engine: `bash tools/run_engine.sh`. The executable is `engine/src/stockfish`.

## Tests and limits

Latest GCC 14.2.0 release build: G0–G4 **48 PASS**, G5a **10 PASS**. The G5a-specific suite also passes in a debug build. These are scoped regressions, not full V19 parity or playing-strength evidence. Named-piece evaluation uses classical evaluation; no NNUE was trained.

See `docs/implementation_status_ko.md`, `docs/g5_grappler_slice_ko.md`, and `docs/build_validation_ko.md` for exact scope and limitations. Fairy-Stockfish is GPL-3.0; preserve `engine/Copying.txt` and comply with the license.
