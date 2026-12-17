#!/usr/bin/env bash
# Package reproducibility logs and packed data without multi-GB checkpoints/networks.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STAMP=$1
if [[ -z "$STAMP" ]]; then
  echo "Usage: bash scripts/package_m1_retrain_diagnostics.sh <pipeline-stamp>" >&2
  exit 2
fi
[[ "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Invalid pipeline stamp: $STAMP" >&2; exit 2; }

LAYOUT_DIR="${M1_LAYOUT_BOOK_DIR:-training_data/m1/layout_books/$STAMP}"
BOOTSTRAP_DIR="training_data/m1/retrain_$STAMP-bootstrap"
OUTCOME_DIR="training_data/m1/retrain_$STAMP-outcome"
PIPELINE_LOG="training_data/m1/pipeline_$STAMP.log"
MANIFEST="$OUTCOME_DIR/pipeline_manifest.txt"

[[ -s "$ROOT/$MANIFEST" ]] || { echo "Pipeline manifest missing: $MANIFEST" >&2; exit 1; }
[[ -s "$ROOT/$PIPELINE_LOG" ]] || { echo "Pipeline log missing: $PIPELINE_LOG" >&2; exit 1; }
[[ -d "$ROOT/$LAYOUT_DIR" && -d "$ROOT/$BOOTSTRAP_DIR" && -d "$ROOT/$OUTCOME_DIR" ]] || {
  echo "A layout/bootstrap/outcome directory is missing for stamp $STAMP." >&2
  exit 1
}

OOD_DIR="$(awk -F= '$1 == "ood_data_dir" { print substr($0, index($0, "=") + 1); exit }' "$ROOT/$MANIFEST")"
[[ -n "$OOD_DIR" && -d "$ROOT/$OOD_DIR" ]] || {
  echo "OOD data directory missing or not recorded in $MANIFEST." >&2
  exit 1
}

ARCHIVE="m1_retrain_$STAMP-diagnostics.tar.gz"
[[ ! -e "$ROOT/$ARCHIVE" ]] || { echo "Refusing to overwrite $ARCHIVE" >&2; exit 1; }

tar -czf "$ROOT/$ARCHIVE" \
  --exclude='*.ckpt' \
  --exclude='*.nnue' \
  --exclude='*.pt' \
  --exclude='roundtrip.*' \
  -C "$ROOT" \
  "$LAYOUT_DIR" \
  "$BOOTSTRAP_DIR" \
  "$OUTCOME_DIR" \
  "$OOD_DIR" \
  "$PIPELINE_LOG"

echo "[package] created $ARCHIVE"
du -h "$ROOT/$ARCHIVE"
echo "[package] includes layout books, manifests, generator/training logs, metrics, TensorBoard events and packed .bin data."
echo "[package] excludes checkpoint/network/intermediate serialization binaries."
