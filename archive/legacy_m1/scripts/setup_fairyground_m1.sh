#!/usr/bin/env bash
# Install pinned Fairyground and configure its unauthenticated engine server bind addresses safely.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_COMMIT="dee73aeb6b5d7ad84894e0eb19996b05a135ecb9"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
VARIANT_CONFIG="$ROOT/variants/augmentchess_m1_nnue.ini"
PIECE_ASSET_ZIP="${FAIRYGROUND_M1_PIECE_ASSETS_ZIP:-}"
# The canonical archive is versioned in this repository. Keep the former
# filename as a fallback for existing local checkouts or user-supplied copies.
if [[ -z "$PIECE_ASSET_ZIP" ]]; then
  for candidate in \
    "$ROOT/assets/augmentchess_m1_piece_assets.zip" \
    "$ROOT/assets/fairyground_m1_piece_assets.zip"; do
    if [[ -s "$candidate" ]]; then
      PIECE_ASSET_ZIP="$candidate"
      break
    fi
  done
fi
PIECE_ASSET_ZIP="${PIECE_ASSET_ZIP:-$ROOT/assets/augmentchess_m1_piece_assets.zip}"
FAIRYGROUND_BIND_HOST="${FAIRYGROUND_BIND_HOST:-127.0.0.1}"
case "$FAIRYGROUND_BIND_HOST" in
  127.0.0.1|0.0.0.0) ;;
  *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2 ;;
esac

[[ "$FAIRYGROUND_DIR" == /* ]] || FAIRYGROUND_DIR="$ROOT/$FAIRYGROUND_DIR"

for tool in git node npm python3; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "[fairyground] Missing required command: $tool" >&2
    exit 1
  }
done
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
[[ "$NODE_MAJOR" =~ ^[0-9]+$ && "$NODE_MAJOR" -ge 18 ]] || {
  echo "[fairyground] Node.js 18 or newer is required (found major version: $NODE_MAJOR)." >&2
  exit 1
}
[[ -x "$ENGINE_BIN" ]] || {
  echo "[fairyground] M1 engine not found or not executable: $ENGINE_BIN" >&2
  echo "Build it first with the existing M1 setup." >&2
  exit 1
}
[[ -s "$VARIANT_CONFIG" ]] || {
  echo "[fairyground] M1 variant config missing: $VARIANT_CONFIG" >&2
  exit 1
}
[[ -s "$PIECE_ASSET_ZIP" ]] || {
  echo "[fairyground] Repository M1 piece artwork archive is missing." >&2
  echo "Expected: $ROOT/assets/augmentchess_m1_piece_assets.zip" >&2
  echo "Run git pull --ff-only origin main, or set FAIRYGROUND_M1_PIECE_ASSETS_ZIP to another archive." >&2
  exit 1
}

mkdir -p "$(dirname "$FAIRYGROUND_DIR")"
if [[ ! -d "$FAIRYGROUND_DIR/.git" ]]; then
  if [[ -e "$FAIRYGROUND_DIR" ]]; then
    echo "[fairyground] Refusing to use a non-Git directory: $FAIRYGROUND_DIR" >&2
    exit 1
  fi
  git clone https://github.com/fairy-stockfish/fairyground.git "$FAIRYGROUND_DIR"
fi

echo "[fairyground] Pinning Fairyground to $FAIRYGROUND_COMMIT"
git -C "$FAIRYGROUND_DIR" fetch --quiet origin "$FAIRYGROUND_COMMIT"
git -C "$FAIRYGROUND_DIR" reset --hard "$FAIRYGROUND_COMMIT"
git -C "$FAIRYGROUND_DIR" checkout --detach "$FAIRYGROUND_COMMIT"
ACTUAL_COMMIT="$(git -C "$FAIRYGROUND_DIR" rev-parse HEAD)"
[[ "$ACTUAL_COMMIT" == "$FAIRYGROUND_COMMIT" ]] || {
  echo "[fairyground] Commit mismatch: $ACTUAL_COMMIT" >&2
  exit 1
}

# Fairyground's binary-engine WebSocket backend has no authentication and accepts
# client-supplied engine commands. The default is loopback-only. For Docker
# bridge case B, bind to 0.0.0.0 inside the container so the SSH tunnel can
# target the container bridge IP. Do not publish these ports publicly.
SERVER_SOURCE="$FAIRYGROUND_DIR/src/js/server.js"
python3 - "$SERVER_SOURCE" "$FAIRYGROUND_BIND_HOST" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
bind_host = sys.argv[2]
source = path.read_text(encoding="utf-8-sig")
patches = (
    (
        'const httpserver = app.listen(port, function () {',
        'const httpserver = app.listen(port, "' + bind_host + '", function () {',
    ),
    (
        'const wss = new WebSocketServer({ port: port + 1 }, () => {',
        'const wss = new WebSocketServer({ port: port + 1, host: "' + bind_host + '" }, () => {',
    ),
)
for old, new in patches:
    if new in source:
        continue
    if source.count(old) != 1:
        raise SystemExit(f"Expected exactly one patch anchor in {path}: {old!r}")
    source = source.replace(old, new, 1)

if 'app.listen(port, "' + bind_host + '"' not in source:
    raise SystemExit("HTTP server bind host does not match FAIRYGROUND_BIND_HOST.")
if 'new WebSocketServer({ port: port + 1, host: "' + bind_host + '" }' not in source:
    raise SystemExit("WebSocket server bind host does not match FAIRYGROUND_BIND_HOST.")
path.write_text(source, encoding="utf-8")
PY
echo "[fairyground] Applying AugChess M1 browser UI integration"
python3 "$ROOT/scripts/patch_fairyground_m1_ui.py" \
  --fairyground-dir "$FAIRYGROUND_DIR" \
  --variant-config "$VARIANT_CONFIG" \
  --stage source

echo "[fairyground] Installing pinned npm dependencies"
(
  cd "$FAIRYGROUND_DIR"
  npm ci --no-audit --no-fund
  npm run build
)

python3 "$ROOT/scripts/patch_fairyground_m1_ui.py" \
  --fairyground-dir "$FAIRYGROUND_DIR" \
  --variant-config "$VARIANT_CONFIG" \
  --piece-assets-zip "$PIECE_ASSET_ZIP" \
  --stage public

# The build copies the patched src/js/server.js into the repository root.
SERVER_BUILT="$FAIRYGROUND_DIR/server.js"
[[ -s "$SERVER_BUILT" ]] || {
  echo "[fairyground] Build did not produce server.js." >&2
  exit 1
}
grep -Fq "app.listen(port, \"$FAIRYGROUND_BIND_HOST\"" "$SERVER_BUILT" || {
  echo "[fairyground] Built HTTP server bind host does not match FAIRYGROUND_BIND_HOST." >&2
  exit 1
}
grep -Fq "new WebSocketServer({ port: port + 1, host: \"$FAIRYGROUND_BIND_HOST\" }" "$SERVER_BUILT" || {
  echo "[fairyground] Built WebSocket server bind host does not match FAIRYGROUND_BIND_HOST." >&2
  exit 1
}
[[ -s "$FAIRYGROUND_DIR/public/index.html" ]] || {
  echo "[fairyground] Built Fairyground UI is missing." >&2
  exit 1
}
grep -Fq "m1PieceNames" "$FAIRYGROUND_DIR/public/index.html" || {
  echo "[fairyground] M1 board-editor labels are missing from the built UI." >&2
  exit 1
}
grep -Fq "fairyground-variant-system-ready" "$FAIRYGROUND_DIR/public/index.html" || {
  echo "[fairyground] Variant-system readiness signal is missing from the built UI." >&2
  exit 1
}
grep -Fq "fairyground-ffish-ready" "$FAIRYGROUND_DIR/public/bundle.js" || {
  echo "[fairyground] ffish.js readiness signal is missing from the built UI." >&2
  exit 1
}
[[ -s "$FAIRYGROUND_DIR/public/augmentchess_m1_nnue.ini" ]] || {
  echo "[fairyground] M1 browser variant config was not installed." >&2
  exit 1
}
[[ -s "$FAIRYGROUND_DIR/public/assets/theme-piece-augmentchessm1.css" ]] || {
  echo "[fairyground] M1 artwork CSS theme is missing." >&2
  exit 1
}
grep -Fq "augmentchess-m1|augmentchessm1|" "$FAIRYGROUND_DIR/public/themes.txt" || {
  echo "[fairyground] M1 artwork theme mapping is missing." >&2
  exit 1
}
for standard_piece in k q r b n p; do
  for piece_color in white black; do
    grep -Fq "piece.${standard_piece}-piece.${piece_color}" "$FAIRYGROUND_DIR/public/assets/theme-piece-augmentchessm1.css" || {
      echo "[fairyground] Merged M1 theme is missing orthodox ${standard_piece}/${piece_color} artwork rules." >&2
      exit 1
    }
  done
done
[[ "$(find "$FAIRYGROUND_DIR/public/assets/images/pieces/augmentchessm1" -maxdepth 1 -type f | wc -l)" -eq 24 ]] || {
  echo "[fairyground] Expected 24 black/white M1 piece images in the built UI." >&2
  exit 1
}
grep -Fq "w_chancellor.svg" "$FAIRYGROUND_DIR/public/assets/theme-piece-augmentchessm1.css" || {
  echo "[fairyground] M1 artwork CSS does not reference the supplied piece images." >&2
  exit 1
}

echo "[fairyground] Validating the M1 variant configuration with the M1 engine"
"$ENGINE_BIN" check "$VARIANT_CONFIG" 2>&1 | tee "$FAIRYGROUND_DIR/augmentchess-m1-variant-check.log"

cat <<EOF
========== FAIRYGROUND M1 SETUP COMPLETE ==========
Fairyground commit: $ACTUAL_COMMIT
Fairyground directory: $FAIRYGROUND_DIR
Container bind host: $FAIRYGROUND_BIND_HOST
HTTP port: 5015
WebSocket engine backend port: 5016
For Docker bridge SSH access, forward both ports through SSH to the container bridge IP; do not expose them publicly.
Next: FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_m1.sh
EOF
