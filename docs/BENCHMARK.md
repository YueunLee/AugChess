# Search benchmark and limitations

Date: 2026-10-20. Detailed machine-readable run data is in `data/benchmark_reference.json`.

## Reproduction

Run from the repository root using the same Python runtime and machine:

```bash
python -m augment_chess.cli analyze \
  --fen 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1' \
  --depth 4 --time-limit 2 --top-k 5 > /tmp/augment-standard.json

python -m augment_chess.cli analyze \
  --state tests/positions/rocket_start.json \
  --depth 4 --time-limit 2 --top-k 5 > /tmp/augment-rocket.json

python -m augment_chess.cli analyze \
  --fen 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1' \
  --depth 5 --time-limit 5 --nodes 100 --top-k 3 > /tmp/augment-node-limit.json
```

The 2026-10-20 snapshot used Python 3.13.5. With Top-K set to 5 and a two-second limit, the engine completed depth 3 (of requested depth 4) on both the standard initial FEN and the `rocket_start.json` fixture. The standard position generated 20 root actions; the fixture generated 22. The node-limited test returned exactly 100 combined main-search and quiescence nodes. Full observed values, PV and top candidates are recorded in `data/benchmark_reference.json`.

These are single-run microbenchmarks from an environment whose CPU/memory details were not captured. The `best_action` from the initial standard chess position is not a measure of quality: the baseline heuristic is untuned and its recommendation may be arbitrary among equal-scoring opening actions. No claims of playing strength or globally optimal play follow from these measurements.

## Search implementation

- Iterative-deepening alpha-beta with root and internal principal variation search (PVS).
- Root fail-low results are upper bounds; Top-K certification re-searches contenders to return exact scores for the completed horizon.
- Transposition-table move ordering and score reuse guarded by an order-sensitive repetition-history digest; half-move clock is part of the TT key.
- Mate-distance score normalization, tactical move ordering and bounded quiescence.
- Wall-clock and total-node limits, returning the best result from the last fully completed iteration (or a legal fallback if no iteration completed).
- Same-player card activations do not reduce nominal depth; depth decreases on a turn change.

## Current performance bottlenecks

- Every child creates a cloned board/state; this is safer but slower than make/unmake.
- The transposition key uses canonical JSON + BLAKE2 rather than incrementally maintained Zobrist values.
- Variant/card action branching can grow rapidly; no trained ordering heuristic, late-move reductions, aspiration windows or selective extensions beyond bounded quiescence.
- The evaluator is a material/positional/card heuristic, not learned or tuned against self-play.

## Accuracy limitations

The local unit suite checks 44 internal tests, but there are no official-client differential positions. The full active card encyclopedia is not verified, six cards in the 19-card update index are unsupported, and card interaction ordering remains provisional. Performance numbers say nothing about official-rule equivalence.
