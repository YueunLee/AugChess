#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RELEASE="$ROOT/release"
PAYLOAD_B64="$RELEASE/g0_g4_payload.tar.xz.b64"
PAYLOAD_XZ="$RELEASE/g0_g4_payload.tar.xz"
EXPECTED_B64_SHA256="e28d32336871c5dd3628ab0e8e5d25998493ba74c6467d9c8a615c4e7a65af9b"
EXPECTED_PAYLOAD_SHA256="ca4fdaac76311ac01251176a6aed04a6c4d2c044f1401dd920479186801cefeb"

command -v sha256sum >/dev/null 2>&1 || { echo "sha256sum is required." >&2; exit 1; }
command -v base64 >/dev/null 2>&1 || { echo "base64 is required." >&2; exit 1; }
command -v xz >/dev/null 2>&1 || { echo "xz-utils is required." >&2; exit 1; }
command -v tar >/dev/null 2>&1 || { echo "tar is required." >&2; exit 1; }

if [[ ! -s "$PAYLOAD_B64" ]]; then
  echo "Missing release/g0_g4_payload.tar.xz.b64." >&2
  exit 1
fi

echo "$EXPECTED_B64_SHA256  $PAYLOAD_B64" | sha256sum -c -
TMP_PAYLOAD="$PAYLOAD_XZ.tmp"
base64 -d "$PAYLOAD_B64" > "$TMP_PAYLOAD"
echo "$EXPECTED_PAYLOAD_SHA256  $TMP_PAYLOAD" | sha256sum -c -
mv "$TMP_PAYLOAD" "$PAYLOAD_XZ"

if [[ ! -f "$ROOT/engine/src/Makefile" ]]; then
  git -C "$ROOT" submodule update --init --recursive
fi

tar -xJf "$PAYLOAD_XZ" -C "$ROOT"
exec bash "$ROOT/tools/build_and_test.sh" "$@"
