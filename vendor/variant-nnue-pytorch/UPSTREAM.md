# Vendored variant-nnue-pytorch source

- Upstream: https://github.com/fairy-stockfish/variant-nnue-pytorch
- Vendored source revision: `bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6`
- Vendored location: AugChess `vendor/variant-nnue-pytorch/`
- License notices: upstream file-level copyright and license notices are
  retained. The pinned upstream tree does not include a root-level LICENSE file.

AugChess integrates the final-epoch checkpoint, configurable validation
cadence, FP32 matmul precision, and variable-width packed-SFEN DataLoader
decoder directly in the vendored sources. Build outputs and generated
`variant.h` / `variant.py` files are created in
`build/vendor/variant-nnue-pytorch/`, not in this tracked source directory.
