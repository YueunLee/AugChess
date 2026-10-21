#!/usr/bin/env node
'use strict';

// Diagnostic only: execute the supplied, hash-pinned main bundle in a Node VM with
// browser/network APIs stubbed, then expose its internal worker's initial-position moves.
// This is not a secure general-purpose sandbox and must not be used on arbitrary bundles.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const cryptoNode = require('node:crypto');
const { performance } = require('node:perf_hooks');

const file = process.argv[2] || path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js');
const sourceBytes = fs.readFileSync(file);
const sourceSha256 = cryptoNode.createHash('sha256').update(sourceBytes).digest('hex');
const EXPECTED_SHA256 = 'ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d';
if (sourceSha256 !== EXPECTED_SHA256) {
  throw new Error(`Unexpected source SHA-256 ${sourceSha256}; expected ${EXPECTED_SHA256}. This probe is pinned to the analyzed source.`);
}
let src = sourceBytes.toString('utf8');

function importedBindings(statement) {
  if (/^import\s+["']/.test(statement)) return ';';
  const match = statement.match(/^import\s+\{([\s\S]*?)\}\s+from/);
  if (!match) return ';';
  const locals = [];
  for (const partRaw of match[1].split(',')) {
    const part = partRaw.trim();
    if (!part) continue;
    const names = part.split(/\s+as\s+/);
    locals.push((names[1] || names[0]).trim());
  }
  const declarations = [...new Set(locals)].map((name) => {
    if (name === 'getBetaAuthClient') return `${name}=__FAKE_AUTH_CLIENT`;
    if (name === 'loadPublishedReleaseTimestamp') return `${name}=__FAKE_RELEASE_LOADER`;
    return `${name}=__IMPORT_STUB`;
  });
  return `var ${declarations.join(',')};`;
}

src = src.replace(/^import\s+[^\n]*;\s*$/gm, importedBindings)
  .replace(/import\.meta\.url/g, '"http://local/main.js"');
const exportAt = src.lastIndexOf('\nexport {');
if (exportAt >= 0) src = src.slice(0, exportAt) + '\n';

const stubFactory = () => new Proxy(function inertImportedValue() { return stubFactory(); }, {
  get(_target, prop) {
    if (prop === 'then') return undefined;
    if (prop === Symbol.iterator) return function* emptyIterator() {};
    if (prop === Symbol.toPrimitive) return () => '';
    if (prop === 'toString') return () => '';
    if (prop === 'valueOf') return () => 0;
    return stubFactory();
  },
  set() { return true; },
  apply() { return stubFactory(); },
  construct() { return stubFactory(); },
  ownKeys() { return []; },
  getOwnPropertyDescriptor() { return undefined; },
});
const __IMPORT_STUB = stubFactory();
const __FAKE_RELEASE_LOADER = () => Promise.resolve(null);
const __FAKE_AUTH_CLIENT = () => ({
  auth: {
    getSession: () => Promise.resolve({ data: { session: null }, error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
    signOut: () => Promise.resolve({ error: null }),
  },
  storage: { from: () => ({ upload: async () => ({ data: null, error: null }), download: async () => ({ data: null, error: null }), remove: async () => ({ data: null, error: null }) }) },
  from() { return { select() { return this; }, eq() { return this; }, limit() { return this; }, maybeSingle: async () => ({ data: null, error: null }), single: async () => ({ data: null, error: null }), insert: async () => ({ data: null, error: null }), upsert: async () => ({ data: null, error: null }), update() { return this; }, delete() { return this; } }; },
});

function fakeElement() {
  const style = { setProperty() {}, removeProperty() {}, getPropertyValue() { return ''; } };
  const backing = { style, dataset: {}, classList: { add() {}, remove() {}, toggle() { return false; }, contains() { return false; } }, children: [], childNodes: [], attributes: [], value: '', checked: false, disabled: false, hidden: false, innerHTML: '', textContent: '', innerText: '', id: '', tagName: 'DIV', offsetWidth: 0, offsetHeight: 0, clientWidth: 0, clientHeight: 0, scrollTop: 0, files: [], options: [], selectedIndex: 0 };
  const context2d = { clearRect() {}, save() {}, restore() {}, beginPath() {}, arc() {}, fill() {}, stroke() {}, moveTo() {}, lineTo() {}, setTransform() {}, scale() {}, translate() {}, fillRect() {}, strokeRect() {}, closePath() {}, measureText() { return { width: 0 }; }, fillText() {}, drawImage() {}, getImageData() { return { data: new Uint8ClampedArray(4) }; }, putImageData() {} };
  return new Proxy(backing, {
    get(target, prop) {
      if (prop in target) return target[prop];
      if (['addEventListener','removeEventListener','appendChild','insertBefore','removeChild','replaceWith','after','before','prepend','append','replaceChildren','remove','focus','blur','click','dispatchEvent','setAttribute','removeAttribute','scrollIntoView','scrollTo','select','play','pause','load'].includes(prop)) return () => undefined;
      if (['querySelector','getElementById','closest','cloneNode'].includes(prop)) return () => fakeElement();
      if (['querySelectorAll','getElementsByTagName','getElementsByClassName'].includes(prop)) return () => [];
      if (prop === 'getContext') return () => context2d;
      if (prop === 'getAttribute') return () => null;
      if (prop === 'contains') return () => false;
      if (prop === 'getBoundingClientRect') return () => ({ x: 0, y: 0, left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 });
      if (prop === 'classList') return target.classList;
      if (prop === 'style') return target.style;
      return undefined;
    },
    set(target, prop, value) { target[prop] = value; return true; },
  });
}
const doc = fakeElement();
const docEl = () => { const e = fakeElement(); e.ownerDocument = doc; return e; };
doc.body = docEl(); doc.head = docEl(); doc.documentElement = docEl(); doc.activeElement = docEl();
doc.visibilityState = 'hidden'; doc.readyState = 'complete'; doc.querySelector = () => docEl(); doc.querySelectorAll = () => [];
doc.getElementById = () => docEl(); doc.createElement = () => docEl(); doc.createElementNS = () => docEl();
doc.createTextNode = (value) => ({ textContent: String(value), ownerDocument: doc }); doc.addEventListener = () => {}; doc.removeEventListener = () => {};
doc.getElementsByTagName = () => []; doc.cookie = '';
const storage = { getItem() { return null; }, setItem() {}, removeItem() {}, clear() {}, key() { return null; }, length: 0 };
const win = { document: doc, location: { href: 'http://local/', origin: 'http://local', host: 'local', hostname: 'local', pathname: '/', search: '', hash: '', protocol: 'http:' }, navigator: { userAgent: 'node', language: 'ko-KR', onLine: false }, localStorage: storage, sessionStorage: storage, innerWidth: 1200, innerHeight: 800, devicePixelRatio: 1, performance, addEventListener() {}, removeEventListener() {}, matchMedia() { return { matches: false, addListener() {}, addEventListener() {}, removeListener() {} }; }, scrollTo() {}, open() { return null; }, confirm() { return false; }, alert() {}, prompt() { return null; }, requestAnimationFrame() { return 1; }, cancelAnimationFrame() {}, setTimeout() { return 1; }, clearTimeout() {}, setInterval() { return 1; }, clearInterval() {} };
Object.assign(win, { window: win, top: win, parent: win, self: win });
const sandbox = { getComputedStyle: () => ({ getPropertyValue: () => '' }), console: { log() {}, info() {}, warn() {}, error() {}, debug() {} }, URL, URLSearchParams, TextEncoder, TextDecoder, atob, btoa, Blob, AbortController, AbortSignal, structuredClone, crypto: cryptoNode.webcrypto, performance, document: doc, window: win, navigator: win.navigator, location: win.location, localStorage: storage, sessionStorage: storage, HTMLElement: function HTMLElement() {}, Element: function Element() {}, Node: function Node() {}, Event: function Event() {}, CustomEvent: function CustomEvent() {}, Image: function Image() {}, WebSocket: function WebSocket() {}, fetch: async () => ({ ok: false, status: 503, arrayBuffer: async () => new ArrayBuffer(0), json: async () => ({}), text: async () => '' }), process: undefined, require: undefined, Buffer: undefined, requestAnimationFrame: () => 1, cancelAnimationFrame() {}, queueMicrotask() {}, setTimeout: () => 1, clearTimeout() {}, setInterval() {}, clearInterval() {}, requestIdleCallback: () => 1, cancelIdleCallback() {}, __IMPORT_STUB, __FAKE_AUTH_CLIENT, __FAKE_RELEASE_LOADER };
vm.createContext(sandbox);
vm.runInContext(src + `
  const normalized = normalizeState(state);
  const actions = generateActions(normalized, "white");
  const probeSquareName__ = (row, col) => "abcdefgh"[col] + String(8 - row);
  globalThis.__probeResult = {
    catalogCount: CARDS$1.length,
    moves: actions.filter(a => a.type === "move").map(a => ({ from: probeSquareName__(a.from.row, a.from.col), to: probeSquareName__(a.move.row, a.move.col) }))
  };
`, sandbox, { timeout: 90000, filename: 'supplied-main-bundle.js', importModuleDynamically: async () => ({}) });
const result = { source_sha256: sourceSha256, catalog_count: sandbox.__probeResult.catalogCount, moves: sandbox.__probeResult.moves };
process.stdout.write(JSON.stringify(result));
