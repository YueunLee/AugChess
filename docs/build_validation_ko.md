# G5a build and regression validation

Date: 2026-12-08. Upstream: Fairy-Stockfish `4779441312a5ddfbee5e340ce46a6b95d23cd421`.

## Build configuration

- Linux x86-64, GCC 14.2.0, GNU Make, `optimize=no`
- NNUE embedding disabled; named-piece variant uses classical evaluation
- G0–G4 patch followed by G5a incremental patch
- G5a patch SHA-256: `07544442f98ad15b01a6de17c6aff202add3c8905eec0d484717ac8f79c739dc`
- G0–G5a payload XZ SHA-256: `f65a33c2f925eea6aa93ca6eeac8d147fb752fc293a9afe00bfb3165d17af592`
- G0–G5a payload Base64 SHA-256: `8c63f9b42a6839b1528a048947dfbd5030761f926b7cfd6d4eead0a6650da8d4`

## Results

- `tests/augmentchess/test_v19_catalogue.py`: **48 PASS, 0 FAIL**
- `tests/augmentchess/test_g5_grappler.py`: **10 PASS, 0 FAIL**
- G5a-only debug build/test: **10 PASS**
- `bash bootstrap.sh`: payload SHA checks, XZ validation, full-source detection, build entry point, both test suites: exit code 0
- Full-source ZIP extracted to a clean directory; source compile and both test suites passed separately.

The pre-existing G0–G4 full debug suite has a Standard Bearer `pseudo_legal` assertion, also reproduced on the original v0.3.0 G0–G4 checkpoint. The G5a-specific debug suite passes. The release G0–G4 suite passes.

These results validate only the scoped behavior above. They do not establish full V19 parity, self-play strength, or optimized performance. Fresh network `git clone` was not part of this local validation.
