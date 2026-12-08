#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RELEASE="$ROOT/release"

for tool in sha256sum base64 xz tar gzip; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "$tool is required." >&2
    exit 1
  }
done

if [[ ! -f "$ROOT/engine/src/Makefile" ]]; then
  git -C "$ROOT" submodule update --init --recursive
fi

# Full-source packages carry one G0-G5a overlay. The GitHub repository can
# reuse its already-published G0-G4 payload and then apply the G5a increment.
if [[ -s "$RELEASE/g0_g5a_payload.tar.xz.b64" ]]; then
  PAYLOAD_B64="$RELEASE/g0_g5a_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="8c63f9b42a6839b1528a048947dfbd5030761f926b7cfd6d4eead0a6650da8d4"
  EXPECTED_PAYLOAD_SHA256="f65a33c2f925eea6aa93ca6eeac8d147fb752fc293a9afe00bfb3165d17af592"
  BUILD_SCRIPT="$ROOT/tools/build_and_test.sh"
else
  PAYLOAD_B64="$RELEASE/g0_g4_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="e28d32336871c5dd3628ab0e8e5d25998493ba74c6467d9c8a615c4e7a65af9b"
  EXPECTED_PAYLOAD_SHA256="ca4fdaac76311ac01251176a6aed04a6c4d2c044f1401dd920479186801cefeb"
  BUILD_SCRIPT="$ROOT/tools/build_and_test_g5a.sh"
fi

[[ -s "$PAYLOAD_B64" ]] || {
  echo "Missing bootstrap payload: $PAYLOAD_B64" >&2
  exit 1
}

echo "$EXPECTED_B64_SHA256  $PAYLOAD_B64" | sha256sum -c -
TMP_PAYLOAD="$RELEASE/.bootstrap_payload.tar.xz"
trap 'rm -f "$TMP_PAYLOAD"' EXIT
base64 -d "$PAYLOAD_B64" > "$TMP_PAYLOAD"
echo "$EXPECTED_PAYLOAD_SHA256  $TMP_PAYLOAD" | sha256sum -c -
xz -t "$TMP_PAYLOAD"
tar -xJf "$TMP_PAYLOAD" -C "$ROOT"
rm -f "$TMP_PAYLOAD"
trap - EXIT

exec bash "$BUILD_SCRIPT" "$@"
