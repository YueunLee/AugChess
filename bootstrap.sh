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

# Prefer the newest combined runtime payload. Older checkouts can still
# select a previous overlay; their runner is preserved for that package.
if [[ -s "$RELEASE/g0_g5c_payload.tar.xz.b64" ]]; then
  PAYLOAD_B64="$RELEASE/g0_g5c_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="ba9d5979f3e14ac85aa9511ec0fc815dedaecc787159b2830d72ee3bd4f06ecc"
  EXPECTED_PAYLOAD_SHA256="5f081fdd831eee4bba622e99c5d2bdb61f79128145309c84d6567922c698396b"
elif [[ -s "$RELEASE/g0_g5b_payload.tar.xz.b64" ]]; then
  PAYLOAD_B64="$RELEASE/g0_g5b_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="ed2f88f03e862086222ac3c912d9f8e9c0cc177b527f6e8d2df38dc335f1c775"
  EXPECTED_PAYLOAD_SHA256="fab16d651af4bb761ca138fba5020de56dd6cc7cd81c64ea01eb6a268649296f"
elif [[ -s "$RELEASE/g0_g5a_payload.tar.xz.b64" ]]; then
  PAYLOAD_B64="$RELEASE/g0_g5a_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="8c63f9b42a6839b1528a048947dfbd5030761f926b7cfd6d4eead0a6650da8d4"
  EXPECTED_PAYLOAD_SHA256="f65a33c2f925eea6aa93ca6eeac8d147fb752fc293a9afe00bfb3165d17af592"
else
  PAYLOAD_B64="$RELEASE/g0_g4_payload.tar.xz.b64"
  EXPECTED_B64_SHA256="e28d32336871c5dd3628ab0e8e5d25998493ba74c6467d9c8a615c4e7a65af9b"
  EXPECTED_PAYLOAD_SHA256="ca4fdaac76311ac01251176a6aed04a6c4d2c044f1401dd920479186801cefeb"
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

# Older bootstrap overlays may contain an older VERSION or build_and_test.sh.
# Restore the current release identity and make the default wrapper route to G5c.
printf '0.6.0-g5c-merchant\n' > "$ROOT/VERSION"
cat > "$ROOT/tools/build_and_test.sh" <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec bash "$ROOT/tools/build_and_test_g5c.sh" "$@"
WRAPPER
chmod +x "$ROOT/tools/build_and_test.sh"

exec bash "$ROOT/tools/build_and_test_g5c.sh" "$@"
