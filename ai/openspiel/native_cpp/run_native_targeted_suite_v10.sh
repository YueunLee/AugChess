#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
LOG_DIR="$ROOT/verification_logs/native_v10"
mkdir -p "$LOG_DIR"

run() {
  local name="$1"; shift
  echo "[RUN] $name"
  "$@" 2>&1 | tee "$LOG_DIR/$name.log"
  echo "[PASS] $name"
}

run basic_training_source_oracle node generate_v19_basic_training_oracle.mjs
run v19_grouped_piece_source_oracle python verify_grouped_piece_card_oracles.py
run native_plugin_build ./build_native_large_effects_dev.sh
run cpp_transition_pipeline ./run_native_action_transition_pipeline_v1_test.sh
run state_transition_integration python test_native_state_action_transition_v1.py
run lifecycle_core ./run_native_lifecycle_v1_test.sh
run large_piece_and_board_effects python test_native_large_effects.py
run variant_piece_and_authority_schema python test_native_variant_pieces.py
run base_board_oracle python test_native_v19_base.py
run death_squad_card python test_native_card_actions.py
run amazon_card python test_native_amazon_card.py
run knight_transform_cards python test_native_knight_transform_cards.py
run grouped_piece_cards python test_native_grouped_piece_cards.py
run basic_training_card python test_native_basic_training.py

echo "NATIVE_OPEN_SPIEL_V0.10_TARGETED_SUITE: PASS"
