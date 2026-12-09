#!/usr/bin/env bash
# Evaluate the current M1 outcome candidate on fresh games from the deployment
# start-layout family. This is an audit only: it does not train or promote a net.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

STAMP="${1:-${M1_PIPELINE_STAMP:-}}"
[[ -n "$STAMP" && "$STAMP" =~ ^[A-Za-z0-9._-]+$ ]] || {
  echo "Usage: $0 <pipeline-stamp> (or set M1_PIPELINE_STAMP)" >&2
  exit 2
}

PIPELINE_MANIFEST="${PIPELINE_MANIFEST:-training_data/m1/retrain_${STAMP}_outcome/pipeline_manifest.txt}"
[[ -s "$ROOT/$PIPELINE_MANIFEST" ]] || {
  echo "Pipeline manifest not found: $PIPELINE_MANIFEST" >&2
  exit 1
}

manifest_value() {
  local file="$1" key="$2"
  awk -F= -v key="$key" '
    $1 == key {
      sub(/^[^=]*=/, "")
      print
      found = 1
      exit
    }
    END { if (!found) exit 1 }
  ' "$ROOT/$file"
}

required_value() {
  local file="$1" key="$2" value
  value="$(manifest_value "$file" "$key")" || {
    echo "Missing '$key' in $file" >&2
    exit 1
  }
  [[ -n "$value" ]] || {
    echo "Empty '$key' in $file" >&2
    exit 1
  }
  printf '%s' "$value"
}

repo_path() {
  case "$1" in
    /*) printf '%s' "$1" ;;
    *)  printf '%s/%s' "$ROOT" "$1" ;;
  esac
}

BOOTSTRAP_NET="$(required_value "$PIPELINE_MANIFEST" bootstrap_network)"
BOOTSTRAP_SHA_EXPECTED="$(required_value "$PIPELINE_MANIFEST" bootstrap_network_sha256)"
OUTCOME_DATA_DIR="$(required_value "$PIPELINE_MANIFEST" outcome_data_dir)"
OUTCOME_TRAIN_COUNT="$(required_value "$PIPELINE_MANIFEST" outcome_train_count)"
OUTCOME_VAL_COUNT="$(required_value "$PIPELINE_MANIFEST" outcome_validation_count)"
OUTCOME_NET="$(required_value "$PIPELINE_MANIFEST" outcome_network)"
OUTCOME_SHA_EXPECTED="$(required_value "$PIPELINE_MANIFEST" outcome_network_sha256)"
OUTCOME_RUN="$(required_value "$PIPELINE_MANIFEST" outcome_run_dir)"
TRAIN_BOOK="$(required_value "$PIPELINE_MANIFEST" train_book)"
OOD_BOOK="$(required_value "$PIPELINE_MANIFEST" validation_book)"
BATCH_SIZE="$(required_value "$PIPELINE_MANIFEST" batch_size)"

GENERATION_MANIFEST="$OUTCOME_DATA_DIR/manifest.txt"
RUN_MANIFEST="$OUTCOME_RUN/run_manifest.txt"
for file in "$GENERATION_MANIFEST" "$RUN_MANIFEST"; do
  [[ -s "$ROOT/$file" ]] || { echo "Required manifest missing: $file" >&2; exit 1; }
done

DEPTH="$(required_value "$GENERATION_MANIFEST" depth)"
THREADS="$(required_value "$GENERATION_MANIFEST" threads)"
SEARCH_POLICY_USE_NNUE="$(required_value "$GENERATION_MANIFEST" search_policy_use_nnue)"
SEARCH_EVAL_SHA="$(required_value "$GENERATION_MANIFEST" search_eval_sha256)"
[[ "$SEARCH_POLICY_USE_NNUE" == true ]] || {
  echo "Outcome dataset was not generated with NNUE-driven self-play." >&2
  exit 1
}

BOOTSTRAP_NET_ABS="$(repo_path "$BOOTSTRAP_NET")"
OUTCOME_NET_ABS="$(repo_path "$OUTCOME_NET")"
OUTCOME_TRAIN_BIN="$OUTCOME_DATA_DIR/train.bin"
OUTCOME_TRAIN_BIN_ABS="$(repo_path "$OUTCOME_TRAIN_BIN")"
OUTCOME_RUN_ABS="$(repo_path "$OUTCOME_RUN")"

[[ -s "$BOOTSTRAP_NET_ABS" && -s "$OUTCOME_NET_ABS" && -s "$OUTCOME_TRAIN_BIN_ABS" ]] || {
  echo "Bootstrap net, outcome net, or outcome train.bin is missing." >&2
  exit 1
}
[[ -d "$OUTCOME_RUN_ABS" ]] || { echo "Outcome run directory missing: $OUTCOME_RUN" >&2; exit 1; }

BOOTSTRAP_SHA_ACTUAL="$(sha256sum "$BOOTSTRAP_NET_ABS" | awk '{print $1}')"
OUTCOME_SHA_ACTUAL="$(sha256sum "$OUTCOME_NET_ABS" | awk '{print $1}')"
TRAIN_BIN_SHA_ACTUAL="$(sha256sum "$OUTCOME_TRAIN_BIN_ABS" | awk '{print $1}')"
RUN_TRAIN_BIN_SHA="$(required_value "$RUN_MANIFEST" train_bin_sha256)"
[[ "$BOOTSTRAP_SHA_ACTUAL" == "$BOOTSTRAP_SHA_EXPECTED" ]] || {
  echo "Bootstrap network SHA-256 does not match pipeline_manifest.txt." >&2
  exit 1
}
[[ "$OUTCOME_SHA_ACTUAL" == "$OUTCOME_SHA_EXPECTED" ]] || {
  echo "Outcome network SHA-256 does not match pipeline_manifest.txt." >&2
  exit 1
}
[[ "$SEARCH_EVAL_SHA" == "$BOOTSTRAP_SHA_ACTUAL" ]] || {
  echo "Outcome dataset was not generated with the recorded frozen bootstrap network." >&2
  exit 1
}
[[ "$TRAIN_BIN_SHA_ACTUAL" == "$RUN_TRAIN_BIN_SHA" ]] || {
  echo "Outcome run train.bin hash does not match the dataset." >&2
  exit 1
}

OOD_VALIDATION_BIN="$OUTCOME_DATA_DIR/validation.bin"
[[ -s "$ROOT/$OOD_VALIDATION_BIN" ]] || {
  echo "Original held-out validation.bin is missing: $OOD_VALIDATION_BIN" >&2
  exit 1
}

AUDIT_TRAIN_COUNT="${AUDIT_TRAIN_COUNT:-$OUTCOME_VAL_COUNT}"
AUDIT_VAL_COUNT="${AUDIT_VAL_COUNT:-$OUTCOME_VAL_COUNT}"
AUDIT_DATA_DIR="${M1_AUDIT_DATA_DIR:-training_data/m1/retrain_${STAMP}_in_domain_audit}"
[[ "$AUDIT_DATA_DIR" != /* && "$AUDIT_DATA_DIR" != *[[:space:]]* ]] || {
  echo "M1_AUDIT_DATA_DIR must be repository-relative and contain no whitespace." >&2
  exit 2
}
[[ ! -e "$ROOT/$AUDIT_DATA_DIR" ]] || {
  echo "Refusing to overwrite existing audit directory: $AUDIT_DATA_DIR" >&2
  exit 1
}
for value in "$OUTCOME_TRAIN_COUNT" "$OUTCOME_VAL_COUNT" "$AUDIT_TRAIN_COUNT" "$AUDIT_VAL_COUNT" "$BATCH_SIZE" "$DEPTH" "$THREADS"; do
  [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo "Invalid positive integer in manifests: $value" >&2; exit 1; }
done

PYTHON="${PYTHON:-$ROOT/build/variant-nnue-pytorch/env/bin/python}"
[[ -x "$PYTHON" ]] || { echo "Trainer Python missing: $PYTHON" >&2; exit 1; }
mkdir -p "$ROOT/$AUDIT_DATA_DIR"

# Preserve the original OOD evaluation outputs for a direct side-by-side audit.
for file in bootstrap_outcome_metrics.log outcome_model_metrics.log; do
  [[ ! -s "$ROOT/$OUTCOME_DATA_DIR/$file" ]] || cp "$ROOT/$OUTCOME_DATA_DIR/$file" "$ROOT/$AUDIT_DATA_DIR/ood_$file"
done
cp "$ROOT/$PIPELINE_MANIFEST" "$ROOT/$AUDIT_DATA_DIR/original_pipeline_manifest.txt"
cp "$ROOT/$GENERATION_MANIFEST" "$ROOT/$AUDIT_DATA_DIR/original_outcome_generation_manifest.txt"
cp "$ROOT/$RUN_MANIFEST" "$ROOT/$AUDIT_DATA_DIR/original_outcome_run_manifest.txt"
cp "$ROOT/$OOD_VALIDATION_BIN" "$ROOT/$AUDIT_DATA_DIR/ood_validation.bin"

if [[ "$OOD_BOOK" != "$TRAIN_BOOK" ]]; then
  python3 scripts/check_m1_epd_split.py "$ROOT/$TRAIN_BOOK" "$ROOT/$OOD_BOOK"
fi

echo "========== GENERATE SAME-LAYOUT IN-DOMAIN AUDIT DATA =========="
M1_DATA_DIR="$AUDIT_DATA_DIR" \
TRAIN_BOOK="$TRAIN_BOOK" VALIDATION_BOOK="$TRAIN_BOOK" LAYOUT_SPLIT_MODE=same_family_internal \
TRAIN_COUNT="$AUDIT_TRAIN_COUNT" VAL_COUNT="$AUDIT_VAL_COUNT" \
DEPTH="$DEPTH" THREADS="$THREADS" \
DATASET_SEED_TAG="${STAMP}-in-domain-audit" SEARCH_USE_NNUE=true \
SEARCH_EVAL_FILE="$BOOTSTRAP_NET" \
bash scripts/generate_m1_nnue_data.sh

AUDIT_TRAIN_BIN="$AUDIT_DATA_DIR/train.bin"
AUDIT_VAL_BIN="$AUDIT_DATA_DIR/validation.bin"
AUDIT_TRAIN_SHA="$(sha256sum "$ROOT/$AUDIT_TRAIN_BIN" | awk '{print $1}')"
AUDIT_VAL_SHA="$(sha256sum "$ROOT/$AUDIT_VAL_BIN" | awk '{print $1}')"
cat > "$ROOT/$AUDIT_DATA_DIR/audit_manifest.txt" <<EOF
pipeline_stamp=$STAMP
original_outcome_data_dir=$OUTCOME_DATA_DIR
original_train_book=$TRAIN_BOOK
original_ood_book=$OOD_BOOK
audit_train_book=$TRAIN_BOOK
audit_validation_book=$TRAIN_BOOK
audit_layout_split_mode=same_family_internal
search_policy_use_nnue=true
search_eval_file=$BOOTSTRAP_NET
search_eval_sha256=$BOOTSTRAP_SHA_ACTUAL
audit_train_count=$AUDIT_TRAIN_COUNT
audit_validation_count=$AUDIT_VAL_COUNT
audit_depth=$DEPTH
audit_threads=$THREADS
audit_train_sha256=$AUDIT_TRAIN_SHA
audit_validation_sha256=$AUDIT_VAL_SHA
outcome_candidate_network=$OUTCOME_NET
outcome_candidate_sha256=$OUTCOME_SHA_ACTUAL
EOF

echo "========== EVALUATE FROZEN BOOTSTRAP ON SAME-LAYOUT DATA =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --model serialized --network "$BOOTSTRAP_NET" \
  --train-bin "$AUDIT_TRAIN_BIN" --validation-bin "$AUDIT_VAL_BIN" \
  --train-limit "$AUDIT_TRAIN_COUNT" --validation-limit "$AUDIT_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  | tee "$ROOT/$AUDIT_DATA_DIR/bootstrap_in_domain_metrics.log"

echo "========== EVALUATE OUTCOME CANDIDATE ON SAME-LAYOUT DATA =========="
"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
  --model both --run-dir "$OUTCOME_RUN" --network "$OUTCOME_NET" \
  --train-bin "$AUDIT_TRAIN_BIN" --validation-bin "$AUDIT_VAL_BIN" \
  --train-limit "$AUDIT_TRAIN_COUNT" --validation-limit "$AUDIT_VAL_COUNT" \
  --batch-size "$BATCH_SIZE" --random-fen-skipping 0 \
  | tee "$ROOT/$AUDIT_DATA_DIR/outcome_in_domain_metrics.log"

ARCHIVE="$ROOT/m1_outcome_in_domain_audit_${STAMP}.tar.gz"
[[ ! -e "$ARCHIVE" ]] || { echo "Refusing to overwrite existing archive: $ARCHIVE" >&2; exit 1; }
tar -czf "$ARCHIVE" -C "$ROOT" "$AUDIT_DATA_DIR"

echo
echo "M1 same-layout outcome audit complete."
echo "Audit directory: $AUDIT_DATA_DIR"
echo "Bootstrap metrics: $AUDIT_DATA_DIR/bootstrap_in_domain_metrics.log"
echo "Outcome metrics: $AUDIT_DATA_DIR/outcome_in_domain_metrics.log"
echo "OOD metrics are preserved with ood_ prefixes in the audit directory."
echo "Diagnostic archive: ${ARCHIVE#"$ROOT/"}"
echo "This audit does not train, select, or promote a network."
