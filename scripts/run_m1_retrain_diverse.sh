#!/usr/bin/env bash
# One-command M1 diverse-layout bootstrap, outcome retraining and validation.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STAMP=${M1_PIPELINE_STAMP:-}
if [[ -z "$STAMP" ]]; then STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$BASHPID"; fi
[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid M1_PIPELINE_STAMP: $STAMP" >&2; exit 2; }

TRAIN_LAYOUTS=${TRAIN_LAYOUTS:-256}
OOD_LAYOUTS=${OOD_LAYOUTS:-64}
LAYOUT_SEED=${LAYOUT_SEED:-}
if [[ -z "$LAYOUT_SEED" ]]; then
  LAYOUT_SEED="$(python3 - "$STAMP" <<'PY'
import hashlib
import sys
print(int.from_bytes(hashlib.sha256(sys.argv[1].encode("utf-8")).digest()[:8], "big"))
PY
)"
fi
MAX_CANDIDATES_PER_LAYOUT=${MAX_CANDIDATES_PER_LAYOUT:-100}
LAYOUT_DIR=${M1_LAYOUT_BOOK_DIR:-training_data/m1/layout_books/$STAMP}
GENERATOR_BIN=${NNUE_TOOLS_BIN:-$ROOT/build/variant-nnue-tools/src/stockfish}
RUNTIME_BIN=${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}
VARIANT_CONFIG=variants/augmentchess_m1_nnue.ini

for value in "$TRAIN_LAYOUTS" "$OOD_LAYOUTS" "$LAYOUT_SEED" "$MAX_CANDIDATES_PER_LAYOUT"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Expected positive integer, got: $value" >&2; exit 2; }
done
[[ "$TRAIN_LAYOUTS" -ge 64 ]] || {
  echo "TRAIN_LAYOUTS must be at least 64 for this retraining run." >&2; exit 2;
}
[[ "$OOD_LAYOUTS" -ge 32 ]] || {
  echo "OOD_LAYOUTS must be at least 32 for held-out layout validation." >&2; exit 2;
}
[[ "$LAYOUT_DIR" != /* && "$LAYOUT_DIR" != *[[:space:]]* ]] || {
  echo "M1_LAYOUT_BOOK_DIR must be repository-relative and contain no whitespace." >&2; exit 2;
}
[[ ! -e "$ROOT/$LAYOUT_DIR" ]] || {
  echo "Refusing to overwrite layout-book directory: $LAYOUT_DIR" >&2; exit 1;
}
[[ -x "$GENERATOR_BIN" && -x "$RUNTIME_BIN" ]] || {
  echo "Both NNUE-tools generator and AugChess runtime engine must be built before layout generation." >&2
  exit 1
}

echo "========== VERIFY PINNED M1 GENERATOR/RUNTIME =========="
bash scripts/verify_m1_runtime.sh

echo "========== GENERATE DIVERSE, ENGINE-VALIDATED M1 LAYOUT BOOKS =========="
python3 scripts/generate_m1_layout_books.py \
  --output-dir "$LAYOUT_DIR" \
  --train-layouts "$TRAIN_LAYOUTS" \
  --ood-layouts "$OOD_LAYOUTS" \
  --seed "$LAYOUT_SEED" \
  --max-candidates-per-layout "$MAX_CANDIDATES_PER_LAYOUT" \
  --engine "$GENERATOR_BIN" \
  --engine "$RUNTIME_BIN" \
  --variant-config "$VARIANT_CONFIG"

echo "========== RUN FULL DIVERSE M1 RETRAINING =========="
M1_PIPELINE_STAMP="$STAMP" \
TRAIN_BOOK="$LAYOUT_DIR/train.epd" \
VALIDATION_BOOK="$LAYOUT_DIR/train.epd" \
OOD_TEST_BOOK="$LAYOUT_DIR/ood.epd" \
LAYOUT_BOOK_MANIFEST="$LAYOUT_DIR/layout_books.json" \
MIN_TRAIN_LAYOUTS="$TRAIN_LAYOUTS" \
MIN_OOD_LAYOUTS="$OOD_LAYOUTS" \
bash scripts/run_m1_retrain_pipeline.sh

echo "========== PACKAGE M1 RETRAIN DIAGNOSTICS =========="
M1_LAYOUT_BOOK_DIR="$LAYOUT_DIR" bash scripts/package_m1_retrain_diagnostics.sh "$STAMP"

echo
echo "M1 diverse-layout retraining and validation pipeline completed."
echo "Pipeline stamp: $STAMP"
echo "Diagnostic archive: m1_retrain_$STAMP-diagnostics.tar.gz"
