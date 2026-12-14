#!/usr/bin/env bash
# Build pinned Fairyground and install manifest-driven AugChess variants/artwork.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIRYGROUND_COMMIT="dee73aeb6b5d7ad84894e0eb19996b05a135ecb9"
FAIRYGROUND_DIR="${FAIRYGROUND_DIR:-$ROOT/build/fairyground}"
ENGINE_BIN="${AUGCHESS_ENGINE_BIN:-$ROOT/engine/src/stockfish}"
CATALOG="$ROOT/variants/fairyground/variant_catalog.json"
BIND_HOST="${FAIRYGROUND_BIND_HOST:-127.0.0.1}"
case "$BIND_HOST" in 127.0.0.1|0.0.0.0) ;; *) echo "FAIRYGROUND_BIND_HOST must be 127.0.0.1 or 0.0.0.0." >&2; exit 2;; esac
[[ "$FAIRYGROUND_DIR" == /* ]] || FAIRYGROUND_DIR="$ROOT/$FAIRYGROUND_DIR"
for tool in git node npm python3; do command -v "$tool" >/dev/null 2>&1 || { echo "Missing required command: $tool" >&2; exit 1; }; done
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
[[ "$NODE_MAJOR" =~ ^[0-9]+$ && "$NODE_MAJOR" -ge 18 ]] || { echo "Node.js 18+ required (found $NODE_MAJOR)." >&2; exit 1; }
[[ -x "$ENGINE_BIN" ]] || { echo "AugChess Fairy-Stockfish engine missing: $ENGINE_BIN" >&2; exit 1; }
[[ -s "$CATALOG" ]] || { echo "Variant catalog missing: $CATALOG" >&2; exit 1; }
while IFS= read -r archive; do
  [[ -s "$ROOT/$archive" ]] || { echo "Exact artwork archive missing: $ROOT/$archive" >&2; exit 1; }
done < <(python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1],encoding="utf-8"))["artwork_archives"]))' "$CATALOG")

mkdir -p "$(dirname "$FAIRYGROUND_DIR")"
if [[ ! -d "$FAIRYGROUND_DIR/.git" ]]; then
  [[ ! -e "$FAIRYGROUND_DIR" ]] || { echo "Refusing non-Git Fairyground directory: $FAIRYGROUND_DIR" >&2; exit 1; }
  git clone https://github.com/fairy-stockfish/fairyground.git "$FAIRYGROUND_DIR"
fi
git -C "$FAIRYGROUND_DIR" fetch --quiet origin "$FAIRYGROUND_COMMIT"
git -C "$FAIRYGROUND_DIR" reset --hard "$FAIRYGROUND_COMMIT"
git -C "$FAIRYGROUND_DIR" checkout --detach "$FAIRYGROUND_COMMIT"
[[ "$(git -C "$FAIRYGROUND_DIR" rev-parse HEAD)" == "$FAIRYGROUND_COMMIT" ]] || { echo "Fairyground pin mismatch." >&2; exit 1; }

# Fairyground's WebSocket backend has no auth; bind only to loopback/private container bridge.
python3 - "$FAIRYGROUND_DIR/src/js/server.js" "$BIND_HOST" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]); host=sys.argv[2]; s=p.read_text(encoding="utf-8-sig")
patches=(
 ('const httpserver = app.listen(port, function () {', f'const httpserver = app.listen(port, "{host}", function () {{'),
 ('const wss = new WebSocketServer({ port: port + 1 }, () => {', f'const wss = new WebSocketServer({{ port: port + 1, host: "{host}" }}, () => {{'),
)
for old,new in patches:
 if new in s: continue
 if s.count(old)!=1: raise SystemExit(f"Expected one Fairyground bind anchor: {old}")
 s=s.replace(old,new,1)
if f'app.listen(port, "{host}"' not in s or f'host: "{host}"' not in s: raise SystemExit("Bind-host patch verification failed.")
p.write_text(s,encoding="utf-8")
PY

echo "[fairyground] Running AugChess GUI integration tests"
python3 -m unittest discover -s "$ROOT/tests/nnue" -p 'test_fairyground_augchess_gui.py' -v
echo "[fairyground] Patching variant loader and Board Setup labels"
python3 "$ROOT/scripts/patch_fairyground_augchess_ui.py" --fairyground-dir "$FAIRYGROUND_DIR" --repo-root "$ROOT" --catalog "$CATALOG" --stage source
echo "[fairyground] Installing pinned npm dependencies and building"
(cd "$FAIRYGROUND_DIR" && npm ci --no-audit --no-fund && npm run build)
python3 "$ROOT/scripts/patch_fairyground_augchess_ui.py" --fairyground-dir "$FAIRYGROUND_DIR" --repo-root "$ROOT" --catalog "$CATALOG" --stage public
python3 "$ROOT/scripts/prepare_fairyground_augchess_engines.py" --catalog "$CATALOG" --repo-root "$ROOT" --fairyground-dir "$FAIRYGROUND_DIR" --engine-bin "$ENGINE_BIN"

SERVER="$FAIRYGROUND_DIR/server.js"; PUBLIC="$FAIRYGROUND_DIR/public"
grep -Fq "app.listen(port, \"$BIND_HOST\"" "$SERVER" || { echo "HTTP bind check failed." >&2; exit 1; }
grep -Fq "new WebSocketServer({ port: port + 1, host: \"$BIND_HOST\" }" "$SERVER" || { echo "WebSocket bind check failed." >&2; exit 1; }
[[ -s "$PUBLIC/index.html" && -s "$PUBLIC/augmentchess_engine_presets.json" ]] || { echo "Built Fairyground UI/presets missing." >&2; exit 1; }
grep -Fq 'augchessVariantPieceNames' "$PUBLIC/index.html" || { echo "Custom piece names missing from UI." >&2; exit 1; }
grep -Fq 'fairyground-variant-system-ready' "$PUBLIC/index.html" || { echo "Variant readiness event missing." >&2; exit 1; }
grep -Fq 'fairyground-ffish-ready' "$PUBLIC/bundle.js" || { echo "ffish readiness event missing from bundle." >&2; exit 1; }
python3 - "$CATALOG" "$PUBLIC" <<'PY'
import json,sys
from pathlib import Path
catalog=json.load(open(sys.argv[1],encoding="utf-8")); public=Path(sys.argv[2])
for v in catalog["variants"]:
 expected={f'{side}_{p["asset"]}.{p["extension"]}' for p in v["pieces"] for side in ("w","b")}
 folder=public/"assets/images/pieces"/v["piece_theme"]
 actual={p.name for p in folder.iterdir() if p.is_file()} if folder.is_dir() else set()
 if actual!=expected: raise SystemExit(f'{v["id"]}: exact artwork set mismatch; missing={sorted(expected-actual)} extra={sorted(actual-expected)}')
 css=(public/"assets"/("theme-piece-"+v["piece_theme"]+".css")).read_text(encoding="utf-8")
 for name in expected:
  if name not in css: raise SystemExit(f'{v["id"]}: CSS does not reference {name}')
 if not (public/v["public_config"]).is_file(): raise SystemExit(f'{v["id"]}: public INI missing')
print("Exact custom artwork and config checks: PASS")
PY
"$ENGINE_BIN" check "$ROOT/variants/augmentchess_stage0_nnue.ini" 2>&1 | tee "$FAIRYGROUND_DIR/augmentchess-stage0-check.log"
echo "========== AUGCHESS FAIRYGROUND SETUP COMPLETE =========="
echo "Fairyground: $FAIRYGROUND_DIR"
echo "Variant: $(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["default_variant"])' "$CATALOG")"
echo "Bind: $BIND_HOST; HTTP 5015; WebSocket 5016"
echo "Next: FAIRYGROUND_BIND_HOST=$BIND_HOST bash scripts/start_fairyground_augchess.sh"
