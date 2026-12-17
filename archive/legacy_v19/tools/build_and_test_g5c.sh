#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/engine"
PATCH_G0_G4="$ROOT/patches/augmentchess_v19_g0_g4.patch"
PATCH_G5A_GZ="$ROOT/patches/augmentchess_v19_g5a_grappler.patch.gz"
PATCH_G5A="$ROOT/patches/.g5a_grappler.patch"
PATCH_G5B_GZ="$ROOT/patches/augmentchess_v19_g5b_log.patch.gz"
PATCH_G5B="$ROOT/patches/.g5b_log.patch"
PATCH_G5C_GZ="$ROOT/patches/augmentchess_v19_g5c_merchant.patch.gz"
PATCH_G5C="$ROOT/patches/.g5c_merchant.patch"
JOBS="${JOBS:-4}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
OPTIMIZE="${OPTIMIZE:-no}"
DEBUG="${DEBUG:-no}"

[[ -f "$ENGINE/src/Makefile" ]] || {
  echo "Missing engine/src/Makefile. Initialize the Fairy-Stockfish submodule first." >&2
  exit 1
}
[[ -s "$PATCH_G0_G4" && -s "$PATCH_G5A_GZ" && -s "$PATCH_G5B_GZ" && -s "$PATCH_G5C_GZ" ]] || {
  echo "Missing one or more versioned G0-G5c engine patches." >&2
  exit 1
}
gzip -dc "$PATCH_G5A_GZ" > "$PATCH_G5A"
gzip -dc "$PATCH_G5B_GZ" > "$PATCH_G5B"
gzip -dc "$PATCH_G5C_GZ" > "$PATCH_G5C"
cleanup() { rm -f "$PATCH_G5A" "$PATCH_G5B" "$PATCH_G5C"; }
trap cleanup EXIT

# Git submodule: pinned upstream -> G0-G4 -> G5a -> G5b -> G5c.
# Full-source packages carry all four source layers already applied.
if git -C "$ENGINE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if git -C "$ENGINE" apply --reverse --check "$PATCH_G5C" >/dev/null 2>&1; then
    echo "[patch] G5c Merchant patch already applied."
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G5B" >/dev/null 2>&1; then
    echo "[patch] G5b already applied; applying G5c Merchant patch."
    git -C "$ENGINE" apply --check "$PATCH_G5C"
    git -C "$ENGINE" apply "$PATCH_G5C"
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G5A" >/dev/null 2>&1; then
    echo "[patch] G5a already applied; applying G5b then G5c."
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
    git -C "$ENGINE" apply --check "$PATCH_G5C"
    git -C "$ENGINE" apply "$PATCH_G5C"
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] G0-G4 already applied; applying G5a, G5b, then G5c."
    git -C "$ENGINE" apply --check "$PATCH_G5A"
    git -C "$ENGINE" apply "$PATCH_G5A"
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
    git -C "$ENGINE" apply --check "$PATCH_G5C"
    git -C "$ENGINE" apply "$PATCH_G5C"
  elif git -C "$ENGINE" apply --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] Applying G0-G4, G5a Grappler, G5b Log, then G5c Merchant."
    git -C "$ENGINE" apply "$PATCH_G0_G4"
    git -C "$ENGINE" apply --check "$PATCH_G5A"
    git -C "$ENGINE" apply "$PATCH_G5A"
    git -C "$ENGINE" apply --check "$PATCH_G5B"
    git -C "$ENGINE" apply "$PATCH_G5B"
    git -C "$ENGINE" apply --check "$PATCH_G5C"
    git -C "$ENGINE" apply "$PATCH_G5C"
  else
    echo "Engine source is neither the pinned upstream base nor a recognized G0-G5c tree." >&2
    echo "Expected Fairy-Stockfish commit 4779441312a5ddfbee5e340ce46a6b95d23cd421." >&2
    exit 1
  fi
else
  grep -q "V19_LOG_DIRECTION" "$ENGINE/src/types.h" \
    && grep -q "v19_advance_logs" "$ENGINE/src/position.cpp" \
    && grep -q "V19_GRAPPLER_BOUND" "$ENGINE/src/position.h" \
    && grep -q "V19_MERCHANT_PURCHASE" "$ENGINE/src/types.h" \
    && grep -q "v19_merchant_purchase_legal" "$ENGINE/src/position.h" || {
      echo "Non-Git engine source is missing G0-G5c patch markers." >&2
      exit 1
    }
  echo "[patch] Full-source G0-G5c snapshot detected."
fi

# Temporary patches are not required by the compiler or regression tests.
cleanup
trap - EXIT

if [[ "${CLEAN_BUILD:-no}" == "yes" ]]; then
  make -C "$ENGINE/src" clean
fi
make -C "$ENGINE/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" \
  debug="$DEBUG" optimize="$OPTIMIZE" build

# Keep action suites separate so stateful regressions have isolated UCI runs.
python3 -u "$ROOT/tests/augmentchess/test_g5_merchant.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_g5_log.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_g5_grappler.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_v19_catalogue.py" \
  --engine "$ENGINE/src/stockfish" \
  --config "$ROOT/variants/augmentchess_v19.ini"
echo "All G0-G5c regression suites passed."
