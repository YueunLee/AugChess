# Upstream provenance

- Upstream engine: https://github.com/fairy-stockfish/Fairy-Stockfish
- Current engine submodule path: engine
- Current pinned submodule commit: 4779441312a5ddfbee5e340ce46a6b95d23cd421
- License: GPL-3.0 (see engine/Copying.txt when the submodule is initialized)

The engine is tracked as a Git submodule. The commit recorded in the parent repository is the version used by that checkout. Update it deliberately and test the resulting engine before changing the pin.

The former V19 G0–G4 and G5a/G5b/G5c patch chain is historical material. It is not the active Stage 0 implementation or the current source of truth. The old patch files, bootstrap payload, G5-specific tests and reports are retained under archive/legacy_v19/ for historical reference only.

The current Stage 0 NNUE toolchain has its own dependency preparation logic in tools/patch_stage0_dependencies.py and tools/extend_nnue_piece_types.py. Those scripts concern the pinned NNUE data/training toolchain and must not be confused with the retired V19 engine patch chain.

Rule semantics are defined only by the repository-root README.md. Upstream Fairy-Stockfish behavior is an implementation reference, not a substitute for the AugChess specification.
