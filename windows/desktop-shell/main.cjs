'use strict';

const { app, BrowserWindow, dialog } = require('electron');
const { spawn } = require('node:child_process');
const net = require('node:net');
const fs = require('node:fs');
const path = require('node:path');

let backendProcess = null;
let mainWindow = null;
let backendLogStream = null;
let quitting = false;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function reserveLoopbackPort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      const port = address && typeof address === 'object' ? address.port : null;
      server.close((error) => error ? reject(error) : resolve(port));
    });
  });
}

async function waitForBackend(url, timeoutMs = 90000) {
  const started = Date.now();
  let lastError = null;
  while (Date.now() - started < timeoutMs) {
    if (backendProcess && backendProcess.exitCode !== null) {
      throw new Error(`Native backend exited early (code ${backendProcess.exitCode}).`);
    }
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1800) });
      if (response.ok) {
        const payload = await response.json();
        if (payload && payload.ok === true) return payload;
      }
    } catch (error) {
      lastError = error;
    }
    await sleep(350);
  }
  throw new Error(`Native backend did not become ready. ${lastError || ''}`);
}

function backendExecutablePath() {
  if (app.isPackaged) {
    return path.join(process.resourcesPath, 'backend', 'AugmentChessNativeBackend.exe');
  }
  return path.resolve(__dirname, '..', '..', 'dist', 'backend', 'AugmentChessNativeBackend.exe');
}

function writeLog(message) {
  const line = `[${new Date().toISOString()}] ${message}\r\n`;
  if (backendLogStream) backendLogStream.write(line);
}

async function startApplication() {
  const exePath = backendExecutablePath();
  if (!fs.existsSync(exePath)) {
    throw new Error(`Bundled Native backend was not found: ${exePath}`);
  }

  const userDataDir = app.getPath('userData');
  fs.mkdirSync(userDataDir, { recursive: true });
  backendLogStream = fs.createWriteStream(path.join(userDataDir, 'native-backend.log'), { flags: 'a' });

  const port = await reserveLoopbackPort();
  backendProcess = spawn(exePath, [String(port)], {
    cwd: userDataDir,
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONUTF8: '1' },
  });
  backendProcess.stdout.on('data', (chunk) => writeLog(chunk.toString().trimEnd()));
  backendProcess.stderr.on('data', (chunk) => writeLog(`ERROR: ${chunk.toString().trimEnd()}`));
  backendProcess.once('error', (error) => writeLog(`SPAWN ERROR: ${error.stack || error}`));
  backendProcess.once('exit', (code, signal) => {
    writeLog(`Backend exit: code=${code}, signal=${signal}`);
    if (!quitting && mainWindow && !mainWindow.isDestroyed()) {
      dialog.showErrorBox(
        'Augment Chess Native',
        `Native 게임 엔진이 종료되었습니다.\n로그: ${path.join(userDataDir, 'native-backend.log')}`,
      );
      app.quit();
    }
  });

  const baseUrl = `http://127.0.0.1:${port}`;
  await waitForBackend(`${baseUrl}/api/health`);

  mainWindow = new BrowserWindow({
    width: 1540,
    height: 1000,
    minWidth: 1100,
    minHeight: 760,
    show: false,
    autoHideMenuBar: true,
    backgroundColor: '#171a20',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  mainWindow.once('ready-to-show', () => mainWindow.show());
  mainWindow.on('closed', () => { mainWindow = null; });
  await mainWindow.loadURL(baseUrl);
  writeLog(`GUI ready at ${baseUrl}`);
}

function stopBackend() {
  quitting = true;
  if (backendProcess && backendProcess.exitCode === null) {
    try { backendProcess.kill(); } catch (_) { /* Process may have exited. */ }
  }
  if (backendLogStream) {
    backendLogStream.end();
    backendLogStream = null;
  }
}

app.whenReady().then(async () => {
  app.setAppUserModelId('org.augmentchess.native');
  try {
    await startApplication();
  } catch (error) {
    const userDataDir = app.getPath('userData');
    writeLog(error.stack || String(error));
    dialog.showErrorBox(
      'Augment Chess Native 실행 실패',
      `${error.message}\n\n로그 위치: ${path.join(userDataDir, 'native-backend.log')}`,
    );
    app.quit();
  }
});

app.on('before-quit', stopBackend);
app.on('window-all-closed', () => app.quit());
