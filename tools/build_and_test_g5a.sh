#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/engine"
PATCH_G0_G4="$ROOT/patches/augmentchess_v19_g0_g4.patch"
PATCH_G5_GZ="$ROOT/patches/augmentchess_v19_g5a_grappler.patch.gz"
PATCH_G5="$ROOT/patches/.g5a_grappler.patch"
JOBS="${JOBS:-4}"
ARCH="${ARCH:-x86-64}"
COMP="${COMP:-gcc}"
OPTIMIZE="${OPTIMIZE:-no}"
DEBUG="${DEBUG:-no}"

[[ -f "$ENGINE/src/Makefile" ]] || { echo "Missing engine/src/Makefile. Initialize the Fairy-Stockfish submodule first." >&2; exit 1; }
[[ -s "$PATCH_G0_G4" && -s "$PATCH_G5_GZ" ]] || { echo "Missing one or more versioned engine patches." >&2; exit 1; }
gzip -dc "$PATCH_G5_GZ" > "$PATCH_G5"
trap 'rm -f "$PATCH_G5"' EXIT

# Git submodules start at pinned upstream; full-source ZIPs already contain G0-G5a.
if git -C "$ENGINE" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if git -C "$ENGINE" apply --reverse --check "$PATCH_G5" >/dev/null 2>&1; then
    echo "[patch] G5a Grappler patch already applied."
  elif git -C "$ENGINE" apply --reverse --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] G0-G4 already applied; applying G5a."
    git -C "$ENGINE" apply "$PATCH_G5"
  elif git -C "$ENGINE" apply --check "$PATCH_G0_G4" >/dev/null 2>&1; then
    echo "[patch] Applying G0-G4 then G5a."
    git -C "$ENGINE" apply "$PATCH_G0_G4"
    git -C "$ENGINE" apply --check "$PATCH_G5"
    git -C "$ENGINE" apply "$PATCH_G5"
  else
    echo "Engine source is neither the pinned upstream base nor a recognized G0-G5a tree." >&2
    echo "Expected Fairy-Stockfish commit 4779441312a5ddfbee5e340ce46a6b95d23cd421." >&2
    exit 1
  fi
else
  grep -q "v19ThiefContinuationId" "$ENGINE/src/position.h" &&
    grep -q "V19_GRAPPLER_BOUND" "$ENGINE/src/position.h" || {
      echo "Non-Git engine source is missing the G0-G5a patch markers." >&2; exit 1;
    }
  echo "[patch] Full-source G0-G5a snapshot detected."
fi

if [[ "${CLEAN_BUILD:-no}" == "yes" ]]; then make -C "$ENGINE/src" clean; fi
make -C "$ENGINE/src" -j"$JOBS" ARCH="$ARCH" COMP="$COMP" debug="$DEBUG" optimize="$OPTIMIZE" build
python3 -u "$ROOT/tests/augmentchess/test_v19_catalogue.py" --engine "$ENGINE/src/stockfish" --config "$ROOT/variants/augmentchess_v19.ini"
python3 -u "$ROOT/tests/augmentchess/test_g5_grappler.py" --engine "$ENGINE/src/stockfish" --config "$ROOT/variants/augmentchess_v19.ini"
