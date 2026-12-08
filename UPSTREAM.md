# Upstream provenance

- Project: https://github.com/fairy-stockfish/Fairy-Stockfish
- Pinned upstream commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- Upstream commit date: 2026-12-04
- Commit message: `Apply clang-format (#1109)`
- License: GPL-3.0; see `engine/Copying.txt`

`patches/augmentchess_v19_g0_g4.patch.gz` contains the source changes through G0–G4. The repository stores Fairy-Stockfish as an unmodified submodule and applies the patch from the versioned release payload during bootstrap/build.

The payload is transported as Base64 text at `release/g0_g4_payload.tar.xz.b64`. `bootstrap.sh` verifies both the Base64 file SHA-256 and the decoded XZ archive SHA-256 before extraction. Its decoded contents include the patch, test suite, variant configuration, build/run scripts and version metadata.

The bootstrap extraction + patch + GCC build + 48-case regression path was reproduced in a clean workspace using the pinned upstream source archive. A live network `git clone` could not be run from the validation environment because GitHub DNS resolution was unavailable; this is documented separately in `docs/build_validation_ko.md`.
