import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {
  formatClockTime,
  playerClockPresentation,
  gameResultPresentation,
  updateClockElements,
  updateTerminalElements
} from '../src/game-ui.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

class FakeElement {
  constructor(id = '') {
    this.id = id;
    this.textContent = '';
    this.hidden = false;
    this.dataset = {};
  }
}
class FakeDocument {
  constructor(ids) { this.elements = new Map(ids.map(id => [id, new FakeElement(id)])); }
  getElementById(id) { return this.elements.get(id) ?? null; }
}

test('UI-06 clock formatting is stable for seconds, minutes, hours, null and invalid values', () => {
  assert.equal(formatClockTime(0), '00:00');
  assert.equal(formatClockTime(1), '00:01');
  assert.equal(formatClockTime(59_001), '01:00');
  assert.equal(formatClockTime(179_000), '02:59');
  assert.equal(formatClockTime(3_661_000), '01:01:01');
  assert.equal(formatClockTime(null), '—');
  assert.equal(formatClockTime(Number.NaN), '—');
});

test('UI-06 player clock derives only from the source session projection and shows unlimited when absent', () => {
  assert.deepEqual(playerClockPresentation({clock: null, firstMoveClock: null}, 'white', 1_000), {
    main: '시간 제한 없음', sub: '', running: false, phase: 'NO_CLOCK'
  });
  const presentation = playerClockPresentation({
    clock: {phase: 'RUNNING', runningColor: 'white', remainingMs: {white: 179_000, black: 180_000}},
    firstMoveClock: {
      runningColor: 'white', anchorServerTimeMs: 0,
      remainingMs: {white: 60_000, black: 60_000}, completed: {white: false, black: false}
    }
  }, 'white', 1_000);
  assert.deepEqual(presentation, {main: '02:59', sub: '첫 수 제한 00:59', running: true, phase: 'RUNNING'});
});

test('UI-06 player clock presentation keeps the inactive opponent clock independent', () => {
  const info = {
    clock: {phase: 'RUNNING', runningColor: 'black', remainingMs: {white: 175_000, black: 168_000}},
    firstMoveClock: {runningColor: 'black', anchorServerTimeMs: 5_000, remainingMs: {white: 60_000, black: 55_000}, completed: {white: true, black: false}}
  };
  assert.deepEqual(playerClockPresentation(info, 'white', 7_000), {
    main: '02:55', sub: '', running: false, phase: 'RUNNING'
  });
  assert.deepEqual(playerClockPresentation(info, 'black', 7_000), {
    main: '02:48', sub: '첫 수 제한 00:53', running: true, phase: 'RUNNING'
  });
});

test('UI-06 clock DOM updates both player panels without mutating the session projection', () => {
  const document = new FakeDocument(['white-clock', 'black-clock', 'white-first-move-clock', 'black-first-move-clock']);
  const session = {clockInfo: atMs => ({
    atMs,
    clock: {phase: 'RUNNING', runningColor: 'white', remainingMs: {white: 120_000, black: 90_000}},
    firstMoveClock: null
  })};
  const before = JSON.stringify(session);
  updateClockElements(document, session, 3_000);
  assert.equal(document.getElementById('white-clock').textContent, '02:00');
  assert.equal(document.getElementById('white-clock').dataset.running, 'true');
  assert.equal(document.getElementById('black-clock').textContent, '01:30');
  assert.equal(document.getElementById('black-clock').dataset.running, 'false');
  assert.equal(document.getElementById('white-first-move-clock').hidden, true);
  assert.equal(JSON.stringify(session), before);
});

test('UI-06 terminal panel distinguishes a winner, a draw, and a still-active match', () => {
  assert.deepEqual(gameResultPresentation({position: {winner: 'white'}}, 'FINISHED'), {
    visible: true, title: '백 승리', detail: '원본 V19 세션이 종료되었습니다.'
  });
  assert.equal(gameResultPresentation({position: {winner: 'black'}}, 'FINISHED').title, '흑 승리');
  assert.equal(gameResultPresentation({position: {winner: null}}, 'FINISHED').title, '무승부');
  assert.equal(gameResultPresentation({position: {winner: 'white'}}, 'ACTIVE').visible, false);
});

test('UI-06 terminal DOM state toggles and preserves the source winner result', () => {
  const document = new FakeDocument(['terminal-panel', 'terminal-title', 'terminal-detail']);
  const result = updateTerminalElements(document, {position: {winner: 'black'}}, 'FINISHED');
  assert.equal(result.title, '흑 승리');
  assert.equal(document.getElementById('terminal-panel').hidden, false);
  assert.equal(document.getElementById('terminal-title').textContent, '흑 승리');
  updateTerminalElements(document, {position: {winner: 'black'}}, 'ACTIVE');
  assert.equal(document.getElementById('terminal-panel').hidden, true);
});

test('UI-06 integrated page retains every existing tested game, save, Draft, inventory, Response and catalog hook', () => {
  const html = fs.readFileSync(path.join(ROOT, 'v19-reference.html'), 'utf8');
  assert.ok(fs.existsSync(path.join(ROOT, 'src/asset-manifest.json')),
    'the runtime asset manifest must be present');
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(ids.length, new Set(ids).size, 'all document IDs are unique');
  const required = [
    'board', 'status', 'white-status', 'black-status', 'white-clock', 'black-clock',
    'draft-panel', 'draft-status', 'draft-choices', 'white-inventory', 'black-inventory',
    'card-use-panel', 'card-use-status', 'card-use-choices', 'response-panel', 'response-choices',
    'selection', 'move-list', 'move-list-count', 'game-mode', 'game-mode-badge',
    'new-game', 'terminal-panel', 'terminal-title', 'terminal-detail', 'terminal-new-game',
    'undo', 'offer-draw', 'resign', 'save-export', 'save-import', 'save-import-file',
    'save-local', 'refresh-local-saves', 'local-save-list', 'save-management-select',
    'save-management-name', 'rename-local-save', 'delete-local-save',
    'card-search', 'card-category', 'card-status', 'card-results', 'card-detail'
  ];
  for (const id of required) assert.ok(ids.includes(id), `missing #${id}`);
  assert.match(html, /src\/local-save-import-ui\.js/);
  assert.match(html, /src\/local-save-list-ui\.js/);
  assert.match(html, /src\/local-save-management-ui\.js/);
});

test('UI-06 app refreshes source clock display and terminal view without replacing canonical controls', () => {
  const app = fs.readFileSync(path.join(ROOT, 'src/app.js'), 'utf8');
  assert.match(app, /updateClockElements/);
  assert.match(app, /updateTerminalElements/);
  assert.match(app, /updateClockElements\(document,session,Date\.now\(\)\)/);
  assert.match(app, /setTimeout\(\(\)=>\{clockDisplayTimer=null;renderClockPanels\(\);\},1000\)/);
  assert.match(app, /session\.dispatch\(actor,intent/);
  assert.match(app, /session\.undo\(Date\.now\(\)\)/);
  assert.match(app, /session\.agreeDraw\(actor/);
  assert.match(app, /session\.resign\(actor/);
  assert.match(app, /window\.augmentChessLocalSession=Object\.freeze/);
  assert.match(app, /createLocalSaveExport\(session\.snapshot\(\)/);
});

test('UI-06 responsive game shell retains desktop, tablet and mobile layout breakpoints', () => {
  const css = fs.readFileSync(path.join(ROOT, 'src/style.css'), 'utf8');
  assert.match(css, /\.layout\{max-width:1240px;grid-template-columns:minmax\(300px,680px\) minmax\(270px,370px\)/);
  assert.match(css, /@media\(max-width:800px\)/);
  assert.match(css, /@media\(max-width:600px\)/);
  assert.match(css, /@media\(prefers-reduced-motion:reduce\)/);
  assert.match(css, /\.player-strip/);
  assert.match(css, /\.board-frame/);
  assert.match(css, /\.terminal-panel/);
});
