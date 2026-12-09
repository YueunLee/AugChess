# Upstream provenance

- Upstream: https://github.com/fairy-stockfish/Fairy-Stockfish
- Pinned commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- License: GPL-3.0 (`engine/Copying.txt`)

The `engine` source is based on the pinned Fairy-Stockfish tree. Fork-specific changes are maintained as ordered patches:

1. `patches/augmentchess_v19_g0_g4.patch`
2. `patches/augmentchess_v19_g5a_grappler.patch.gz`
3. `patches/augmentchess_v19_g5b_log.patch.gz`
4. `patches/augmentchess_v19_g5c_merchant.patch.gz`

G5a, G5b and G5c are separate partial action slices. The G5c patch adds Merchant purchase, account state, turn-start gold income and terminal handling for royal purchases. It is applied only after G0–G4, G5a and G5b. The build runner recognizes pinned upstream, intermediate patch states and full-source patched snapshots.

The GitHub checkout restores its checksum-verified G0–G4 base overlay, then applies the G5a, G5b and G5c incremental patches in order through `tools/build_and_test_g5c.sh`. A full-source release ZIP instead contains an already-patched source snapshot and one checksum-verified combined G0–G5c overlay.
