import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {CARD_CATALOG_V19, CARD_CATALOG_V19_METADATA, searchCards} from '../src/catalog.js';
import {getOriginalAssetManifest} from '../src/asset-resolver.js';
import {
  CARD_CATEGORY_LABELS,
  createCardArt,
  createCatalogCardButton,
  createDraftChoiceButton,
  renderCardDetail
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
  }
  append(...elements) { this.children.push(...elements); }
  replaceChildren(...elements) { this.children = [...elements]; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  addEventListener(name, callback, options) { this.listeners.set(name, {callback, options}); }
  click() { this.listeners.get('click')?.callback(); }
  dispatch(name) { this.listeners.get(name)?.callback(); }
}
const fakeDocument = {createElement: tagName => new FakeElement(tagName)};
function walk(node, predicate, results = []) {
  if (predicate(node)) results.push(node);
  for (const child of node.children ?? []) walk(child, predicate, results);
  return results;
}

test('UI-04 all 281 current catalog card IDs resolve to existing local art assets', () => {
  const manifest = getOriginalAssetManifest();
  assert.equal(CARD_CATALOG_V19.length, CARD_CATALOG_V19_METADATA.total);
  const missing = [];
  for (const card of CARD_CATALOG_V19) {
    const relative = manifest.resolvers.cardImageById[card.id];
    if (!relative || !fs.existsSync(path.join(ROOT, relative))) missing.push({id: card.id, relative});
  }
  assert.deepEqual(missing, []);
  assert.ok(Object.keys(manifest.resolvers.cardImageById).length >= CARD_CATALOG_V19.length);
});


test('UI-04 all catalog images are served successfully from the local HTTP root', async t => {
  const manifest = getOriginalAssetManifest();
  const server = http.createServer((request, response) => {
    const pathname = decodeURIComponent(new URL(request.url, 'http://127.0.0.1').pathname);
    const absolute = path.resolve(ROOT, `.${pathname}`);
    if (!absolute.startsWith(`${ROOT}${path.sep}`)) {
      response.writeHead(403).end();
      return;
    }
    fs.readFile(absolute, (error, bytes) => {
      if (error) {
        response.writeHead(404).end();
        return;
      }
      const extension = path.extname(absolute).toLowerCase();
      const contentType = extension === '.svg' ? 'image/svg+xml' : extension === '.webp' ? 'image/webp' : extension === '.png' ? 'image/png' : 'application/octet-stream';
      response.writeHead(200, {'content-type': contentType, 'content-length': bytes.length, 'cache-control': 'no-store'});
      response.end(bytes);
    });
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  t.after(() => new Promise(resolve => server.close(resolve)));
  const address = server.address();
  const imagePaths = [...new Set(CARD_CATALOG_V19.map(card => manifest.resolvers.cardImageById[card.id]))];
  const responses = await Promise.all(imagePaths.map(async relative => {
    const response = await fetch(`http://127.0.0.1:${address.port}/${relative}`);
    const body = await response.arrayBuffer();
    return {relative, status: response.status, type: response.headers.get('content-type'), bytes: body.byteLength};
  }));
  const failed = responses.filter(item => item.status !== 200 || !item.type?.startsWith('image/') || item.bytes === 0);
  assert.deepEqual(failed, []);
  assert.equal(responses.length, imagePaths.length);
  assert.ok(responses.length >= CARD_CATALOG_V19.length - 1);
});

test('UI-04 catalog tile renders original Korean name, local image, category and selected state', () => {
  const card = CARD_CATALOG_V19.find(item => item.id === 'acceleration');
  assert.equal(card.name, '가속');
  let selected = null;
  const button = createCatalogCardButton(fakeDocument, card, {
    selected: true,
    onSelect: value => { selected = value; }
  });
  assert.equal(button.dataset.cardId, card.id);
  assert.equal(button.attributes['aria-pressed'], 'true');
  const image = walk(button, node => node.tagName === 'IMG')[0];
  assert.ok(image.src.startsWith('file:') || (image.src.startsWith('http:') && new URL(image.src).hostname === 'localhost'));
  assert.ok(!image.src.startsWith('https:'));
  assert.equal(image.dataset.cardArtImage, card.id);
  assert.ok(button.children.some(child => child.textContent === card.name || walk(child, node => node.textContent === card.name).length > 0));
  button.click();
  assert.equal(selected, card);
});

test('UI-04 catalog selection detail includes art and verbatim source description', () => {
  const card = CARD_CATALOG_V19.find(item => item.id === 'amazon');
  const target = new FakeElement('div');
  renderCardDetail(fakeDocument, target, card);
  assert.equal(target.children.length, 1);
  assert.equal(target.children[0].className, 'card-detail-layout');
  assert.equal(walk(target, node => node.tagName === 'IMG').length, 1);
  assert.ok(walk(target, node => node.tagName === 'H3').some(node => node.textContent === card.name));
  assert.ok(walk(target, node => node.tagName === 'P').some(node => node.textContent === card.description));
});

test('UI-04 Draft choice keeps the exact source choiceId and adds original art/name/description', () => {
  const card = CARD_CATALOG_V19.find(item => item.id === 'amazon');
  const choice = {cardId: card.id, choiceId: 'offer-choice-original-17', attributes: {draftCategory: 'MIDDLE'}};
  let picked = null;
  const button = createDraftChoiceButton(fakeDocument, card, choice, {
    disabled: false,
    onPick: choiceId => { picked = choiceId; }
  });
  assert.equal(button.dataset.cardId, card.id);
  assert.equal(button.dataset.choiceId, choice.choiceId);
  assert.equal(walk(button, node => node.tagName === 'IMG').length, 1);
  assert.ok(walk(button, node => node.textContent === card.name).length > 0);
  assert.ok(walk(button, node => node.textContent === card.description).length > 0);
  button.click();
  assert.equal(picked, choice.choiceId);
});

test('UI-04 missing image path displays a local fallback instead of breaking the card layout', () => {
  const card = CARD_CATALOG_V19[0];
  const frame = createCardArt(fakeDocument, card, {variant: 'catalog'});
  const [image, fallback] = frame.children;
  assert.equal(image.hidden, false);
  assert.equal(fallback.hidden, true);
  image.dispatch('error');
  assert.equal(image.hidden, true);
  assert.equal(fallback.hidden, false);
  assert.equal(frame.dataset.assetState, 'missing');
});

test('UI-04 category labels remain a display-only mapping and catalog filtering is unchanged', () => {
  assert.equal(Object.hasOwn(CARD_CATEGORY_LABELS, 'PIECE'), false);
  assert.equal(CARD_CATEGORY_LABELS.RULE, '규칙');
  assert.equal(searchCards({query: '가속', category: 'ALL', enabledOnly: false}).some(card => card.id === 'acceleration'), true);
  assert.equal(searchCards({query: '', category: 'PIECE', enabledOnly: false}).length, 0);
  assert.equal(searchCards({query: '', category: 'ALL', enabledOnly: true}).some(card => card.enabled === false), false);
});

test('UI-04 catalog panel is full-width outside the side panel, with existing category/status filters', () => {
  const html = fs.readFileSync(path.join(ROOT, 'v19-reference.html'), 'utf8');
  const sideEnd = html.indexOf('</aside>');
  const catalogStart = html.indexOf('<section class="panel catalog-panel"');
  assert.ok(sideEnd >= 0 && catalogStart > sideEnd);
  assert.match(html, /id="card-search"/);
  for (const category of ['RULE', 'OPENING', 'MIDDLE', 'END']) assert.ok(html.includes(`value="${category}"`));
  assert.match(html, /id="card-rarity"/);
  for (const rarity of ['common', 'rare', 'epic', 'legendary', 'NONE']) assert.ok(html.includes(`value="${rarity}"`));
  assert.ok(html.includes('id="card-status"'));
});

test('UI-04 app uses the image-backed catalog and Draft renderers without altering card names', () => {
  const app = fs.readFileSync(path.join(ROOT, 'src/app.js'), 'utf8');
  assert.match(app, /createCatalogCardButton/);
  assert.match(app, /createDraftChoiceButton/);
  assert.match(app, /renderCardDetailView/);
  assert.match(app, /pickCurrentDraft\(choiceId\)/);
  assert.doesNotMatch(app, /card\.name\s*=|card\.name\s*\./);
});
