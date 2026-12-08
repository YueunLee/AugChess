#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RELEASE="$ROOT/release"
PAYLOAD="$RELEASE/g0_g4_payload.tar.xz"
PART_PREFIX="$RELEASE/g0_g4_payload.tar.xz.b64.part"
EXPECTED_SHA256="5e5c7ee9093e99ca9ba2d6852bc1f04988f8b23867d19886cadcaeef0dc67bce"

mkdir -p "$RELEASE"
if [[ ! -f "$PAYLOAD" ]]; then
  command -v base64 >/dev/null 2>&1 || { echo "base64 is required." >&2; exit 1; }
  command -v xz >/dev/null 2>&1 || { echo "xz-utils is required." >&2; exit 1; }
  TMP_PAYLOAD="$PAYLOAD.tmp"
  cat "${PART_PREFIX}"* | base64 -d > "$TMP_PAYLOAD"
  mv "$TMP_PAYLOAD" "$PAYLOAD"
fi

command -v sha256sum >/dev/null 2>&1 || { echo "sha256sum is required." >&2; exit 1; }
echo "$EXPECTED_SHA256  $PAYLOAD" | sha256sum -c -
command -v tar >/dev/null 2>&1 || { echo "tar is required." >&2; exit 1; }

if [[ ! -f "$ROOT/engine/src/Makefile" ]]; then
  git -C "$ROOT" submodule update --init --recursive
fi

tar -xJf "$PAYLOAD" -C "$ROOT"
exec bash "$ROOT/tools/build_and_test.sh" "$@"
