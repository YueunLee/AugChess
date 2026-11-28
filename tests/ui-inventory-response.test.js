import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {CARD_CATALOG_V19} from '../src/catalog.js';
import {getOriginalAssetManifest} from '../src/asset-resolver.js';
import {
  createInventoryCardButton,
  renderCardIdentity,
  createCardActionChoiceButton,
  createResponseItem
} from '../src/card-ui.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

class FakeElement {
  constructor(tagName) {
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.dataset = {};
    this.attributes = {};
    this.listeners = new Map();
    this.hidden = false;
    this.disabled = false;
    this.textContent = '';
    this.className = '';
    this.title = '';
    this.classList = {add: (...names) => {
      const classes = new Set(this.className.split(/\s+/).filter(Boolean));
      names.forEach(name => classes.add(name));
      this.className = [...classes].join(' ');
    }};
  }
  append(...elements) { this.children.push(...elements); }
  replaceChildren(...elements) { this.children = [...elements]; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  addEventListener(name, callback, options) { this.listeners.set(name, {callback, options}); }
  click() { if (!this.disabled) this.listeners.get('click')?.callback(); }
  dispatch(name) { this.listeners.get(name)?.callback(); }
}
const fakeDocument = {createElement: tagName => new FakeElement(tagName)};
function walk(node, predicate, results = []) {
  if (predicate(node)) results.push(node);
  for (const child of node.children ?? []) walk(child, predicate, results);
  return results;
}

const cardById = new Map(CARD_CATALOG_V19.map(card => [card.id, card]));

test('UI-05 Inventory card uses the exact owned card ID, local art, source status and availability', () => {
  const card = cardById.get('mistake-card');
  assert.ok(card);
  const entry = {
    owner: 'white', cardId: card.id, cardInstanceId: 'instance-white-01',
    name: card.name, description: card.description, status: 'AVAILABLE',
    activation: 'ACTIVE', playTiming: 'OWN_TURN', usesLabel: '남은 사용 1',
    canUse: true, unavailableReason: null
  };
  let used = 0;
  const button = createInventoryCardButton(fakeDocument, entry, {onUse: () => used++});
  assert.equal(button.dataset.cardId, card.id);
  assert.equal(button.dataset.cardInstanceId, entry.cardInstanceId);
  assert.equal(button.dataset.turnLegal, 'true');
  assert.equal(button.disabled, false);
  assert.equal(walk(button, item => item.tagName === 'IMG').length, 1);
  assert.equal(walk(button, item => item.tagName === 'STRONG')[0].textContent, card.name);
  assert.equal(walk(button, item => item.tagName === 'SMALL')[0].textContent,
    'AVAILABLE · ACTIVE / OWN_TURN · 남은 사용 1');
  button.click();
  assert.equal(used, 1);
});

test('UI-05 unavailable and passive inventory entries stay disabled without inventing a use action', () => {
  const card = cardById.get('apprentice-knights');
  assert.ok(card);
  const entry = {
    owner: 'white', cardId: card.id, cardInstanceId: 'instance-passive-01',
    name: card.name, description: card.description, status: 'APPLIED',
    activation: 'PASSIVE', playTiming: 'ON_ACQUIRE', usesLabel: '횟수 제한 없음',
    canUse: false, unavailableReason: '수동 발동 대상이 아님'
  };
  let used = 0;
  const button = createInventoryCardButton(fakeDocument, entry, {onUse: () => used++});
  assert.equal(button.disabled, true);
  assert.equal(button.dataset.turnLegal, 'false');
  assert.match(button.title, /수동 발동 대상이 아님/);
  button.click();
  assert.equal(used, 0);
});

test('UI-05 selected card-use identity includes its original image and source text', () => {
  const card = cardById.get('barricade');
  const target = new FakeElement('p');
  renderCardIdentity(fakeDocument, target, card, {variant: 'action'});
  assert.ok(target.className.includes('card-identity'));
  assert.equal(walk(target, item => item.tagName === 'IMG').length, 1);
  assert.equal(walk(target, item => item.className === 'card-identity-label')[0].textContent,
    `${card.name} · ${card.description}`);
});

test('UI-05 card-valued engine choices display the corresponding image but preserve the exact option label', () => {
  const card = cardById.get('acceleration');
  assert.ok(card);
  let chosen = 0;
  const button = createCardActionChoiceButton(fakeDocument, card, card.name, {onSelect: () => chosen++});
  assert.equal(button.dataset.cardId, card.id);
  assert.equal(walk(button, item => item.tagName === 'IMG').length, 1);
  assert.equal(walk(button, item => item.tagName === 'STRONG')[0].textContent, card.name);
  assert.equal(button.textContent, ''); // Fake DOM does not aggregate child text.
  button.click();
  assert.equal(chosen, 1);
});

test('UI-05 Response card identity follows sourceCardInstanceId, never window.kind', () => {
  const card = cardById.get('trolley');
  const window = {windowId: 'response-window-1', sourceCardInstanceId: 'source-instance-exact', kind: 'trolley'};
  let selected = [];
  const item = createResponseItem(fakeDocument, '백', window, card, {onChoose: choice => selected.push(choice)});
  assert.equal(item.dataset.windowId, window.windowId);
  assert.equal(item.dataset.sourceCardInstanceId, window.sourceCardInstanceId);
  assert.equal(walk(item, node => node.tagName === 'IMG').length, 1);
  assert.ok(walk(item, node => node.tagName === 'STRONG').some(node => node.textContent === `백 응답 필요 · ${card.name}`));
  const buttons = walk(item, node => node.tagName === 'BUTTON');
  assert.deepEqual(buttons.map(button => button.textContent), ['왼쪽 묶음 제거', '오른쪽 묶음 제거']);
  buttons[0].click(); buttons[1].click();
  assert.deepEqual(selected, ['remove_left', 'remove_right']);
});

test('UI-05 unknown Response source card uses a neutral fallback and still preserves exact response choices', () => {
  const item = createResponseItem(fakeDocument, '흑', {
    windowId: 'response-window-2', sourceCardInstanceId: 'not-in-inventory', kind: 'trolley'
  }, null);
  assert.equal(walk(item, node => node.tagName === 'IMG').length, 0);
  assert.ok(walk(item, node => node.tagName === 'STRONG').some(node => node.textContent === '흑 응답 필요 · trolley'));
  assert.deepEqual(walk(item, node => node.tagName === 'BUTTON').map(button => button.dataset.responseChoice),
    ['remove_left', 'remove_right']);
});

test('UI-05 app keeps target selection on board-square clicks and engine-provided target queries', () => {
  const app = fs.readFileSync(path.join(ROOT, 'src/app.js'), 'utf8');
  assert.match(app, /createInventoryCardButton/);
  assert.match(app, /projectInventory\(session,game,cardById\)/);
  assert.match(app, /cardInstanceId===entry\.cardInstanceId/);
  assert.match(app, /if\(selectedCardUse\?\.mode==='targets'\)\{await selectCardTargetSquare\(square\);return;\}/);
  assert.match(app, /session\.listCardTargets\(state\.actor,state\.item\.cardInstanceId,next,state\.choice\)/);
  assert.match(app, /function undoLastCardTarget\(\)/);
  assert.match(app, /state\.squares\.slice\(0,-1\)/);
  assert.match(app, /session\.dispatchCardSelection\(state\.actor,state\.targetQuery,state\.squares,state\.choice/);
  assert.match(app, /createResponseItem/);
  assert.match(app, /item\.cardInstanceId===window\.sourceCardInstanceId/);
  assert.match(app, /session\.responseChoices\(actor\)/);
  assert.match(app, /session\.dispatchCardResponse\(actor,window,choice/);
});

test('UI-05 every response and inventory art path remains inside the complete local card manifest', () => {
  const manifest = getOriginalAssetManifest();
  const ids = new Set(CARD_CATALOG_V19.map(card => card.id));
  for (const id of ids) {
    const relative = manifest.resolvers.cardImageById[id];
    assert.ok(relative, `missing resolver for ${id}`);
    assert.ok(fs.existsSync(path.join(ROOT, relative)), `missing local file for ${id}: ${relative}`);
  }
});
