#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="\${1:-}"
OUTPUT_REL="\${2:-training_data/m1/augmentchess-m1.nnue}"
TRAINER_DIR="\${NNUE_TRAINER_DIR:-$ROOT/build/variant-nnue-pytorch}"
PYTHON="\${PYTHON:-$TRAINER_DIR/env/bin/python}"

[[ -n "$RUN_DIR" ]] || {
  echo "Usage: $0 <training-run-directory> [output-network-relative-path]" >&2
  exit 2
}
[[ "$OUTPUT_REL" != /* && "$OUTPUT_REL" != *[[:space:]]* ]] || {
  echo "Output path must be repository-relative and contain no whitespace: $OUTPUT_REL" >&2
  exit 2
}
[[ "$RUN_DIR" == /* ]] || RUN_DIR="$ROOT/$RUN_DIR"
RUN_DIR="$(cd "$RUN_DIR" && pwd)"
[[ -d "$TRAINER_DIR" ]] || { echo "Trainer directory missing: $TRAINER_DIR" >&2; exit 1; }
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }

CKPT="$("$PYTHON" "$ROOT/scripts/select_m1_best_checkpoint.py" "$RUN_DIR")"
[[ -s "$CKPT" ]] || { echo "Selected checkpoint is missing: $CKPT" >&2; exit 1; }

OUTPUT="$ROOT/$OUTPUT_REL"
OUTPUT_DIR="$(dirname "$OUTPUT")"
mkdir -p "$OUTPUT_DIR"
TMP_DIR="$(mktemp -d "$OUTPUT_DIR/.m1-net-restore.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT
TMP_NET="$TMP_DIR/augmentchess-m1.nnue"

echo "[restore] run=$RUN_DIR"
echo "[restore] checkpoint=$CKPT"
echo "[restore] output=$OUTPUT_REL"

(
  cd "$TRAINER_DIR"
  "$PYTHON" serialize.py "$CKPT" "$TMP_NET"
  "$PYTHON" serialize.py "$TMP_NET" "$TMP_DIR/roundtrip.pt" --features=HalfKAv2
  "$PYTHON" serialize.py "$TMP_DIR/roundtrip.pt" "$TMP_DIR/roundtrip.nnue" --features=HalfKAv2
)
cmp "$TMP_NET" "$TMP_DIR/roundtrip.nnue"
install -m 0644 "$TMP_NET" "$OUTPUT"

echo "[restore] PASS: rebuilt .nnue from validation-best checkpoint"
echo "[restore] sha256=$(sha256sum "$OUTPUT" | awk '{print $1}')"
