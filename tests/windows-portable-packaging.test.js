import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (relative) => fs.readFileSync(path.join(root, relative), 'utf8');

test('Windows desktop shell starts the bundled backend on loopback and opens the embedded GUI', () => {
  const main = read('windows/desktop-shell/main.cjs');
  assert.match(main, /AugmentChessNativeBackend\\.exe/);
  assert.match(main, /127\\.0\\.0\\.1/);
  assert.match(main, /waitForBackend/);
  assert.match(main, /new BrowserWindow/);
  assert.match(main, /backendProcess\\.kill/);
});

test('Windows build compiles the Native game registration into the pyspiel module', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /target_sources\\(pyspiel PRIVATE/);
  assert.match(script, /registered_names\\(\\)/);
  assert.match(script, /Initial legal actions/);
  assert.match(script, /PyInstaller/);
  assert.match(script, /npm.*dist:win/);
});

test('Windows portable packaging has a single-file target and a Windows CI workflow', () => {
  const pkg = JSON.parse(read('windows/desktop-shell/package.json'));
  assert.equal(pkg.build.win.target[0].target, 'portable');
  assert.equal(pkg.build.win.target[0].arch[0], 'x64');
  assert.equal(pkg.build.win.artifactName, 'AugmentChess-Native-Portable.${ext}');
  const workflow = read('.github/workflows/build-windows-portable.yml');
  assert.match(workflow, /runs-on: windows-2022/);
  assert.match(workflow, /build_windows_portable\\.ps1/);
  assert.match(workflow, /AugmentChess-Native-Portable\\.exe/);
});

test('Windows loader checks registration inside pyspiel instead of loading a Linux shared object', () => {
  const loader = read('ai/openspiel/native_cpp/load_native_large_effects_dev.py');
  assert.match(loader, /if os\\.name == "nt"/);
  assert.match(loader, /pyspiel\\.registered_names\\(\\)/);
  assert.match(loader, /ctypes\\.CDLL/);
});

test('OpenSpiel Windows checkout avoids MAX_PATH and recovers incomplete clones', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /RUNNER_TEMP/);
  assert.match(script, /Split-Path \\$env:RUNNER_TEMP -Parent/);\n  assert.match(script, /Join-Path \\$HOME "\\.acw"/);
  assert.match(script, /core\\.longpaths=true/);
  assert.match(script, /OpenSpielCMakeLists/);
  assert.match(script, /OpenSpielCheckoutComplete/);
  assert.match(script, /incomplete/);
});
