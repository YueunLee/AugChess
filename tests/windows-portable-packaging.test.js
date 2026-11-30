import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (relative) => fs.readFileSync(path.join(root, relative), 'utf8');

test('Windows desktop shell starts the bundled backend on loopback and opens the embedded GUI', () => {
  const main = read('windows/desktop-shell/main.cjs');
  assert.match(main, /AugmentChessNativeBackend\.exe/);
  assert.match(main, /127\.0\.0\.1/);
  assert.match(main, /waitForBackend/);
  assert.match(main, /new BrowserWindow/);
  assert.match(main, /backendProcess\.kill/);
});

test('Windows build compiles the Native game registration into the pyspiel module', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /target_sources\(pyspiel PRIVATE/);
  assert.match(script, /registered_names\(\)/);
  assert.match(script, /Initial legal actions/);
  assert.match(script, /PyInstaller/);
  assert.match(script, /npm.*dist:win/);
});

test('Windows portable packaging is built locally through PowerShell without a GitHub Actions workflow', () => {
  const desktop = JSON.parse(read('windows/desktop-shell/package.json'));
  const rootPackage = JSON.parse(read('package.json'));
  const script = read('windows/build_windows_portable.ps1');
  assert.equal(desktop.build.win.target[0].target, 'portable');
  assert.equal(desktop.build.win.target[0].arch[0], 'x64');
  assert.ok(desktop.build.win.artifactName.startsWith('AugmentChess-Native-Portable.'));
  assert.match(rootPackage.scripts['build:windows:portable'], /powershell\.exe/);
  assert.match(script, /Join-Path \\$HOME "\.acw"/);
  assert.match(script, /pyspiel/);
  assert.equal(fs.existsSync(path.join(root, '.github', 'workflows', 'build-windows-portable.yml')), false);
});

test('Windows loader checks registration inside pyspiel instead of loading a Linux shared object', () => {
  const loader = read('ai/openspiel/native_cpp/load_native_large_effects_dev.py');
  assert.match(loader, /if os\.name == "nt"/);
  assert.match(loader, /pyspiel\.registered_names\(\)/);
  assert.match(loader, /ctypes\.CDLL/);
});

test('OpenSpiel Windows checkout avoids MAX_PATH and recovers incomplete clones', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /RUNNER_TEMP/);
  assert.match(script, /Split-Path \$env:RUNNER_TEMP -Parent/);
  assert.match(script, /Join-Path \$HOME "\.acw"/);
  assert.match(script, /core\.longpaths=true/);
  assert.match(script, /OpenSpielCMakeLists/);
  assert.match(script, /incomplete/);
});

test('Windows build fetches all OpenSpiel v2.0.2 external dependencies at pinned revisions', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /abseil-cpp 20250814\.1/);
  assert.match(script, /nlohmann\/json 9cca280/);
  assert.match(script, /pybind11_json d0bf434/);
  assert.match(script, /pybind11_abseil 73992b5/);
  assert.match(script, /bridge double-dummy solver/);
  assert.match(script, /Join-Path \$OpenSpielRoot "pybind11"/);
  assert.match(script, /pybind11 v3\.1\.0/);
  assert.match(script, /97bf890db679505a14dfe547a5e77bb2bd05dc90/);
  assert.match(script, /trampoline_self_life_support\.h/);
  assert.doesNotMatch(script, /pybind11 v2\.13\.6/);
  assert.doesNotMatch(script, /submodule update/);
});

test('Windows build runs Native movement regressions and exercises Bombardment in the frozen backend', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /test_native_gui\.py/);
  assert.match(script, /test_native_variant_pieces\.py/);
  assert.match(script, /ConvertFrom-Json -AsHashtable/);
  assert.match(script, /ci1_\[A-Za-z0-9_-\]\{43\}/);
  assert.match(script, /pending-bombardment/);
  assert.match(script, /Frozen backend Bombardment effect smoke: PASS/);
});

test('frozen backend resolves bundled GUI and catalog resources from PyInstaller extraction root', () => {
  const server = read('tools/native_gui_server.py');
  assert.match(server, /getattr\(sys, "frozen", False\)/);
  assert.match(server, /Path\(sys\._MEIPASS\)\.resolve\(\)/);
  assert.match(server, /ROOT = Path\(__file__\)\.resolve\(\)\.parents\[1\]/);
});

test('Windows backend smoke test prints frozen process stdout and stderr on early exit', () => {
  const script = read('windows/build_windows_portable.ps1');
  assert.match(script, /Get-Content -Raw -Path \$LogOut/);
  assert.match(script, /Get-Content -Raw -Path \$LogErr/);
  assert.match(script, /backend stderr/);
  assert.match(script, /backend stdout/);
});
