# Engine source provenance

Fairy-Stockfish is vendored directly in this repository under `engine/`.
AugChess builds and tests that tracked source tree; no Fairy-Stockfish Git
submodule or separate engine checkout is required.

- Upstream repository: https://github.com/fairy-stockfish/Fairy-Stockfish
- Vendored source revision: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- Vendored source snapshot: the complete tracked tree at that revision
- License: GPL-3.0; see [engine/Copying.txt](engine/Copying.txt).

To update the engine, review an upstream revision, synchronize the required
source files into `engine/`, update the revision recorded in
`engine/UPSTREAM.md`, and test the resulting AugChess engine before committing.
Do not restore the engine as a Git submodule.

The former V19 G0–G4 and G5a/G5b/G5c patch chain is historical material. The
old patch files, bootstrap payload, G5-specific tests and reports are retained
under `archive/legacy_v19/` for historical reference only.

The current Stage 0 NNUE toolchain still prepares its separately pinned
`variant-nnue-tools` and `variant-nnue-pytorch` dependencies. Those are
distinct from the Fairy-Stockfish source vendored here.

Rule semantics are defined only by the repository-root README.md. Upstream
Fairy-Stockfish behavior is an implementation reference, not a substitute for
the AugChess specification.
