# Upstream provenance

- Upstream: https://github.com/fairy-stockfish/Fairy-Stockfish
- Pinned commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- License: GPL-3.0 (`engine/Copying.txt`)

The `engine` Git submodule remains pinned to the unmodified upstream commit. The fork-specific changes are maintained as ordered patches:

1. `patches/augmentchess_v19_g0_g4.patch`
2. `patches/augmentchess_v19_g5a_grappler.patch.gz`
3. `patches/augmentchess_v19_g5b_log.patch.gz`

The G5b patch adds Log direction selection and deterministic one-square auto-rolling. It is applied only after the G0–G4 and G5a patches. The build runner recognizes a pinned upstream tree, intermediate patch states, and a full-source patched snapshot.
