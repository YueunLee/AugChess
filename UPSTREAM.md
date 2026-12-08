# Upstream provenance

- Project: https://github.com/fairy-stockfish/Fairy-Stockfish
- Pinned upstream commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- Upstream commit date: 2026-12-04
- Upstream commit message: `Apply clang-format (#1109)`
- License: GPL-3.0; see `engine/Copying.txt`

The base blob IDs for all 16 source files modified by the aggregate patch were checked against the pinned upstream Git tree and matched.

`patches/augmentchess_v19_g0_g4.patch.gz` contains the full Augment Chess C++ changes through G0–G4: named-piece identities/FEN, dynamic movement state, special path generation, Thief per-piece history, forced same-player continuation and search perspective handling. The GitHub repository keeps the upstream source as an unmodified submodule and applies this patch during bootstrap/build.

The repository's compact `release/` payload contains the patch, tests, variants and build scripts. `bootstrap.sh` reconstructs the payload before building the pinned submodule. The full-source ZIP separately contains a patched Fairy-Stockfish snapshot and a Linux x86-64 binary.
