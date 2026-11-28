import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = relative => fs.readFileSync(path.join(ROOT, relative), 'utf8');

test('default page is the Native OpenSpiel GUI, not the V19 JavaScript gameplay page', () => {
  const html = read('index.html');
  assert.match(html, /src\/native-app\.js/);
  assert.match(html, /native-open-editor/);
  assert.match(html, /native-board/);
  assert.match(html, /native-piece-info/);
  assert.match(html, /native-flip-board/);
  assert.doesNotMatch(html, /src\/app\.js/);
  assert.ok(fs.existsSync(path.join(ROOT, 'v19-reference.html')));
});

test('Native GUI server delegates gameplay transitions to OpenSpiel Game/State', () => {
  const server = read('tools/native_gui_server.py');
  assert.match(server, /from load_native_large_effects_dev import load_game/);
  assert.match(server, /game\.new_initial_state\(\)/);
  assert.match(server, /session\.state\.child\(matches\[0\]\)/);
  assert.match(server, /self.state.information_state_string\(viewer\)/);
  assert.doesNotMatch(server, /engine-v19-source|createV19LocalSession|dispatchV19Move/);
});

test('Native GUI exposes only supported editor piece/effect/RULE scope and reports unsupported settings', () => {
  const editor = read('src/native-board-editor.js');
  const server = read('tools/native_gui_server.py');
  assert.match(editor, /NATIVE_EDITOR_TYPES/);
  assert.match(editor, /RULE 카드 전역 규칙은 현재 Native GUI 어댑터에서 지원하지 않습니다/);
  assert.match(editor, /앙파상 목표 칸 하나만 지원/);
  assert.match(server, /현재 Native OpenSpiel 엔진은 NORMAL 8×8 규칙만 지원합니다/);
  assert.match(server, /AI 제외 정책에 따라 Native GUI 카드 덱에서 제외됩니다/);
  assert.match(server, /image\/svg\+xml/);
});


test('Native GUI renders complete large-piece footprints and resolves body clicks to the Native storage square', () => {
  const app = read('src/native-app.js');
  const css = read('src/native-gui.css');
  assert.match(app, /nativeLargePieceDescriptor/);
  assert.match(app, /largeBodyClipPath/);
  assert.match(app, /native-large-piece-overlay/);
  assert.match(app, /findNativeLargePieceAt/);
  assert.match(read('src/native-action-model.js'), /a-z0-9-/);
  assert.match(app, /findNativeLargePieceAt\(snapshot, target\)/);
  assert.match(app, /pieceSquare = large\.storageSquare/);
  assert.match(css, /\.native-large-piece-overlay/);
  assert.match(read('src/large-piece-geometry.js'), /export function largeBodyClipPath/);
  assert.ok(fs.existsSync(path.join(ROOT, 'src/native-board-geometry.js')));
});


test('Native GUI uses V19-style board clicks for card target sequences and move footprints', () => {
  const app = read('src/native-app.js');
  const model = read('src/native-action-model.js');
  const server = read('tools/native_gui_server.py');
  const css = read('src/native-gui.css');

  assert.match(app, /beginCardSelection\(card\)/);
  assert.match(app, /catalogCard\?\.selection\?\.choiceRequired/);
  assert.match(app, /chooseCardTargetChoice\(choice\)/);
  assert.match(app, /selectCardTargetSquare\(square\)/);
  assert.match(app, /moveOptionCoversSquare\(item, square\)/);
  assert.match(app, /cardNextTargets\(\)/);
  assert.match(app, /native-inventory-card/);
  assert.doesNotMatch(app, /MOVE_PATTERN/);
  assert.doesNotMatch(app, /groupCardActions/);

  assert.match(model, /promotionType/);
  assert.match(model, /protection-hit/);
  assert.match(model, /cardSelectionProjection/);
  assert.match(server, /token_urlsafe\(32\)/);
  assert.match(server, /describe_native_action\(label, board\)/);
  assert.match(server, /footprint_raw = attrs\.get\("footprint"/);
  assert.match(server, /anchor_raw = attrs\.get\("largeAnchor"/);
  assert.match(css, /\.native-inventory-card\.selected/);
  assert.match(css, /\.native-selection-summary/);
});
