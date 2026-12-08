# Upstream provenance

- Upstream: https://github.com/fairy-stockfish/Fairy-Stockfish
- Pinned commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- License: GPL-3.0 (`engine/Copying.txt`)

The `engine` Git submodule remains pinned to the unmodified upstream. `patches/augmentchess_v19_g0_g4.patch` is restored from the published G0–G4 bootstrap payload. `patches/augmentchess_v19_g5a_grappler.patch.gz` is the incremental G5a patch and applies after G0–G4. It adds only the single-square Grappler pull action; it does not implement a general V19 Action API.

`bootstrap.sh` supports both the GitHub checkout path (G0–G4 payload plus G5a incremental patch) and full-source ZIP packages (one integrity-checked G0–G5a payload with patched source snapshot).
