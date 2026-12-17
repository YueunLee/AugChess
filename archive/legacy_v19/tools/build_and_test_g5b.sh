#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/engine"
PATCH_G0_G4="$ROOT/patches/augmentchess_v19_g0_g4.patch"
PATCH_G5A_GZ="$ROOT/patches/augmentchess_v19_g5a_grappler.patch.gz"
PATCH_G5A="$ROOT/patches/.g5a_grappler.patch"
PATCH_G5B_GZ="$ROOT/patches/augmentchess_v19_g5b_log.patch.gz"
PATCH_G5B="$ROOT/patches/.g5b_log.patch"
JOBS="${JOBS:-4}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
OPTIMIZE="${OPTIMIZE:-no}"
DEBUG="${DEBUG:-no}"

[[ -f "$ENGINE/src/Makefile" ]] || {
  echo "Missing engine/src/Makefile. Initialize the Fairy-Stockfish submodule first." >&2
  exit 1
}
[[ -s "$PATCH_G0_G4" && -s "$PATCH_G5A_GZ" && -s "$PATCH_G5B_GZ" ]] || {
  echo "Missing one or more versioned G0-G5b engine patches." >&2
  exit 1
}
gzip -dc "$PATCH_G5A_GZ" > "$PATCH_G5A"
gzip -dc "$PATCH_G5B_GZ" > "$PATCH_G5B"
cleanup() { rm -f "$PATCH_G5A" "$PATCH_G5B"; }
trap cleanup EXIT

# Git submodule: pinned upstream -> G0-G4 -> G5a -> G5b.
# Full-source archive: engine source already contains all three layers.
if git -C "$ENGINE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if git -C "$ENGINE" apply --reverse --check "$PATCH_G5B" >/dev/null 2>&1; then
    echo "[patch] G5b Log patch already applied."
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G5A" >/dev/null 2>&1; then
    echo "[patch] G5a already applied; applying G5b Log patch."
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] G0-G4 already applied; applying G5a then G5b."
    git -C "$ENGINE" apply --check "$PATCH_G5A"
    git -C "$ENGINE" apply "$PATCH_G5A"
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
  elif git -C "$ENGINE" apply --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] Applying G0-G4, G5a Grappler, then G5b Log."
    git -C "$ENGINE" apply "$PATCH_G0_G4"
    git -C "$ENGINE" apply --check "$PATCH_G5A"
    git -C "$ENGINE" apply "$PATCH_G5A"
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
  else
    echo "Engine source is neither the pinned upstream base nor a recognized G0-G5b tree." >&2
    echo "Expected Fairy-Stockfish commit 4779441312a5ddfbee5e340ce46a6b95d23cd421." >&2
    exit 1
  fi
else
  grep -q "V19_LOG_DIRECTION" "$ENGINE/src/types.h" \
    && grep -q "v19_advance_logs" "$ENGINE/src/position.cpp" \
    && grep -q "V19_GRAPPLER_BOUND" "$ENGINE/src/position.h" || {
      echo "Non-Git engine source is missing G0-G5b patch markers." >&2
      exit 1
    }
  echo "[patch] Full-source G0-G5b snapshot detected."
fi

# The temporary decompressed patch files are no longer needed once source
# detection/application is complete. Remove them before compilation/tests.
cleanup
trap - EXIT

if [[ "${CLEAN_BUILD:-no}" == "yes" ]]; then
  make -C "$ENGINE/src" clean
fi
make -C "$ENGINE/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" \
  debug="$DEBUG" optimize="$OPTIMIZE" build

# Run the newest G5b action suite first. Each suite launches independent UCI
# processes; keeping the stateful action regressions isolated also makes a
# failure easier to localize.
python3 -u "$ROOT/tests/augmentchess/test_g5_log.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_v19_catalogue.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_g5_grappler.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
echo "All G0-G5b regression suites passed."
