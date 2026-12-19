# Vendored dependency provenance

All three native dependencies used by AugChess are vendored as ordinary tracked
files; no Git submodules or source clones are required for the engine, data
generator, or trainer.

| Component | Vendored directory | Upstream | Revision |
|---|---|---|---|
| Fairy-Stockfish engine | `engine/` | https://github.com/fairy-stockfish/Fairy-Stockfish | `4779441312a5ddfbee5e340ce46a6b95d23cd421` |
| NNUE data generator | `vendor/variant-nnue-tools/` | https://github.com/fairy-stockfish/variant-nnue-tools | `071ccdc15e046fee93b4baea1aef4525b624d221` |
| NNUE trainer | `vendor/variant-nnue-pytorch/` | https://github.com/fairy-stockfish/variant-nnue-pytorch | `bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6` |

Each component directory contains its own `UPSTREAM.md` with provenance and
license information. The generator and trainer source trees are staged into
`build/vendor/` before compilation because generated variant schemas and
native build outputs must not modify the tracked vendor sources.

To update a dependency, review the upstream revision, synchronize the complete
tracked source tree, update its local `UPSTREAM.md`, and run the Stage 0
verification suite before committing. Do not reintroduce Git submodules or
build-time source patching.

The former V19 G0–G4 and G5a/G5b/G5c patch chain is historical material. The
old patch files, bootstrap payload, G5-specific tests and reports are retained
under `archive/legacy_v19/` for historical reference only.

Rule semantics are defined only by the repository-root README.md. Upstream
behavior is an implementation reference, not a substitute for the AugChess
specification.
