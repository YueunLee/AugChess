#!/usr/bin/env node
'use strict';

// Source-backed Augment Chess runtime for the exact user-provided bundle.
// The bundle is hash-pinned, external imports are stubbed, and network APIs are disabled.
// This is an adapter around the supplied implementation, not an independent port of its rules.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const cryptoNode = require('node:crypto');
const { performance } = require('node:perf_hooks');

const EXPECTED_SHA256 = 'ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d';

function importedBindings(statement) {
  if (/^import\s+["']/.test(statement)) return ';';
  const match = statement.match(/^import\s+\{([\s\S]*?)\}\s+from/);
  if (!match) return ';';
  const locals = [];
  for (const raw of match[1].split(',')) {
    const part = raw.trim();
    if (!part) continue;
    const names = part.split(/\s+as\s+/);
    locals.push((names[1] || names[0]).trim());
  }
  return `var ${[...new Set(locals)].map((name) => {
    if (name === 'getBetaAuthClient') return `${name}=__FAKE_AUTH_CLIENT`;
    if (name === 'loadPublishedReleaseTimestamp') return `${name}=__FAKE_RELEASE_LOADER`;
    return `${name}=__IMPORT_STUB`;
  }).join(',')};`;
}

function makeStubFactory() {
  let stubFactory;
  stubFactory = () => new Proxy(function inertImportedValue() { return stubFactory(); }, {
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
  return stubFactory;
}

function fakeElement(doc) {
  const style = { setProperty() {}, removeProperty() {}, getPropertyValue() { return ''; } };
  const ctx = { clearRect() {}, save() {}, restore() {}, beginPath() {}, arc() {}, fill() {}, stroke() {}, moveTo() {}, lineTo() {}, setTransform() {}, scale() {}, translate() {}, fillRect() {}, strokeRect() {}, closePath() {}, measureText() { return { width: 0 }; }, fillText() {}, drawImage() {}, getImageData() { return { data: new Uint8ClampedArray(4) }; }, putImageData() {} };
  const target = { style, dataset: {}, classList: { add() {}, remove() {}, toggle() { return false; }, contains() { return false; } }, children: [], childNodes: [], attributes: [], value: '', checked: false, disabled: false, hidden: false, innerHTML: '', textContent: '', innerText: '', id: '', tagName: 'DIV', offsetWidth: 0, offsetHeight: 0, clientWidth: 0, clientHeight: 0, scrollTop: 0, files: [], options: [], selectedIndex: 0, ownerDocument: doc };
  return new Proxy(target, {
    get(obj, prop) {
      if (prop in obj) return obj[prop];
      if (['addEventListener','removeEventListener','appendChild','insertBefore','removeChild','replaceWith','after','before','prepend','append','replaceChildren','remove','focus','blur','click','dispatchEvent','setAttribute','removeAttribute','scrollIntoView','scrollTo','select','play','pause','load'].includes(prop)) return () => undefined;
      if (['querySelector','getElementById','closest','cloneNode'].includes(prop)) return () => fakeElement(doc);
      if (['querySelectorAll','getElementsByTagName','getElementsByClassName'].includes(prop)) return () => [];
      if (prop === 'getContext') return () => ctx;
      if (prop === 'getAttribute') return () => null;
      if (prop === 'contains') return () => false;
      if (prop === 'getBoundingClientRect') return () => ({ x: 0, y: 0, left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 });
      return undefined;
    },
    set(obj, prop, value) { obj[prop] = value; return true; },
  });
}

function stableStringify(value) {
  if (Array.isArray(value)) return `[${value.map(stableStringify).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${stableStringify(value[k])}`).join(',')}}`;
  return JSON.stringify(value);
}

function createRuntime(sourcePath) {
  const abs = path.resolve(sourcePath || path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js'));
  const bytes = fs.readFileSync(abs);
  const sourceSha256 = cryptoNode.createHash('sha256').update(bytes).digest('hex');
  if (sourceSha256 !== EXPECTED_SHA256) throw new Error(`Unexpected main bundle SHA-256 ${sourceSha256}; refusing to run an unreviewed bundle.`);
  let src = bytes.toString('utf8');
  src = src.replace(/^import\s+[^\n]*;\s*$/gm, importedBindings).replace(/import\.meta\.url/g, '"http://local/main.js"');
  const exportAt = src.lastIndexOf('\nexport {');
  if (exportAt >= 0) src = src.slice(0, exportAt) + '\n';

  const doc = {};
  doc.body = fakeElement(doc); doc.head = fakeElement(doc); doc.documentElement = fakeElement(doc); doc.activeElement = fakeElement(doc);
  Object.assign(doc, { visibilityState: 'hidden', readyState: 'complete', querySelector: () => fakeElement(doc), querySelectorAll: () => [], getElementById: () => fakeElement(doc), createElement: () => fakeElement(doc), createElementNS: () => fakeElement(doc), createTextNode: (value) => ({ textContent: String(value), ownerDocument: doc }), addEventListener() {}, removeEventListener() {}, getElementsByTagName: () => [], cookie: '' });
  const storage = { getItem() { return null; }, setItem() {}, removeItem() {}, clear() {}, key() { return null; }, length: 0 };
  const win = { document: doc, location: { href: 'http://local/', origin: 'http://local', host: 'local', hostname: 'local', pathname: '/', search: '', hash: '', protocol: 'http:' }, navigator: { userAgent: 'node', language: 'ko-KR', onLine: false }, localStorage: storage, sessionStorage: storage, innerWidth: 1200, innerHeight: 800, devicePixelRatio: 1, performance, addEventListener() {}, removeEventListener() {}, matchMedia() { return { matches: false, addListener() {}, addEventListener() {}, removeListener() {} }; }, scrollTo() {}, open() { return null; }, confirm() { return false; }, alert() {}, prompt() { return null; }, requestAnimationFrame() { return 1; }, cancelAnimationFrame() {}, setTimeout() { return 1; }, clearTimeout() {}, setInterval() { return 1; }, clearInterval() {} };
  Object.assign(win, { window: win, top: win, parent: win, self: win });
  const __IMPORT_STUB = makeStubFactory();
  const __FAKE_RELEASE_LOADER = () => Promise.resolve(null);
  const __FAKE_AUTH_CLIENT = () => ({ auth: { getSession: () => Promise.resolve({ data: { session: null }, error: null }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }), signOut: () => Promise.resolve({ error: null }) }, storage: { from: () => ({ upload: async () => ({ data: null, error: null }), download: async () => ({ data: null, error: null }), remove: async () => ({ data: null, error: null }) }) }, from() { return { select() { return this; }, eq() { return this; }, limit() { return this; }, maybeSingle: async () => ({ data: null, error: null }), single: async () => ({ data: null, error: null }), insert: async () => ({ data: null, error: null }), upsert: async () => ({ data: null, error: null }), update() { return this; }, delete() { return this; } }; } });
  const sandbox = { getComputedStyle: () => ({ getPropertyValue: () => '' }), console: { log() {}, info() {}, warn() {}, error() {}, debug() {} }, URL, URLSearchParams, TextEncoder, TextDecoder, atob, btoa, Blob, AbortController, AbortSignal, structuredClone, crypto: cryptoNode.webcrypto, performance, document: doc, window: win, navigator: win.navigator, location: win.location, localStorage: storage, sessionStorage: storage, HTMLElement: function HTMLElement() {}, Element: function Element() {}, Node: function Node() {}, Event: function Event() {}, CustomEvent: function CustomEvent() {}, Image: function Image() {}, WebSocket: function WebSocket() {}, fetch: async () => ({ ok: false, status: 503, arrayBuffer: async () => new ArrayBuffer(0), json: async () => ({}), text: async () => '' }), process: undefined, require: undefined, Buffer: undefined, requestAnimationFrame: () => 1, cancelAnimationFrame() {}, queueMicrotask() {}, setTimeout: () => 1, clearTimeout() {}, setInterval() {}, clearInterval() {}, requestIdleCallback: () => 1, cancelIdleCallback() {}, __IMPORT_STUB, __FAKE_AUTH_CLIENT, __FAKE_RELEASE_LOADER };
  vm.createContext(sandbox);
  vm.runInContext(src + `
    globalThis.__augmentBridge = {
      sourceCardCount: CARDS$1.length,
      sourceCards: () => JSON.parse(JSON.stringify(CARDS$1)),
      // Expose static v19 manifest contracts for auditing. These are read-only
      // projections of functions already present in the pinned user-provided bundle.
      v19CardDefinition: (cardId) => {
        const definition = publicCardAuthorityDefinitionV19(cardId, REFORM_CATALOG_HASH);
        return definition ? JSON.parse(JSON.stringify(definition)) : null;
      },
      v19CardSelectionContract: (cardId) => {
        const contract = cardSelectionContractV19(cardId, { catalogHash: REFORM_CATALOG_HASH });
        return contract ? JSON.parse(JSON.stringify(contract)) : null;
      },
      v19SelectionMatchesContract: (selection, contract) => selectionMatchesCardSelectionContractV19(selection, contract),
      v19ValidateCardSelection: (selection) => {
        try { assertCardSelection(JSON.parse(JSON.stringify(selection))); return { ok: true }; }
        catch (error) { return { ok: false, message: String(error?.message || error) }; }
      },
      v19ValidateCardAction: (action) => {
        try { assertCardAction(JSON.parse(JSON.stringify(action))); return { ok: true }; }
        catch (error) { return { ok: false, message: String(error?.message || error) }; }
      },
      initialState: () => JSON.parse(JSON.stringify(state)),
      normalizeState: (raw) => normalizeState(raw),
      cloneState: (s) => cloneState(s),
      cloneAction: (a) => cloneAction(a),
      generateActions: (s, color) => generateActions(s, color),
      applyAction: (s, action, aiColor) => applyAction(s, action, aiColor),
      evaluateState: (s, color) => evaluateState(s, color),
      searchBestAction: (s, actions, color, depth, timeLimitMs) => searchBestAction(s, actions, color, depth, timeLimitMs),
      runPassiveEffect: (s, card, color, target = null) => {
        const previousGlobalState = state;
        state = s;
        try {
          // The source worker's knightmate handler assumes this legacy flag exists;
          // some normalized states omit it, so set its documented boolean default.
          if (!state.knightmate || typeof state.knightmate !== 'object') state.knightmate = { white: false, black: false };
          const oldTurn = state.turn;
          state.turn = color;
          let result;
          try { result = applyCard(card, target); }
          finally { state.turn = oldTurn; }
          const transitionedState = state;
          return { state: transitionedState, result };
        } finally {
          // Passive acquisition mutates its explicit state argument, but must not
          // replace the worker's module-level live state for the next audit case.
          state = previousGlobalState;
        }
      },
      generateCardTargets: (s, card, color) => generateCardTargets(s, card, color),
      applyCardEffectForAudit: (s, card, color, target = null) => {
        const previousGlobalState = state;
        state = s;
        try {
          const oldTurn = state.turn;
          state.turn = color;
          let result;
          try { result = applyCard(card, target); }
          finally { state.turn = oldTurn; }
          return { state, result };
        } finally {
          state = previousGlobalState;
        }
      }
    };
  `, sandbox, { timeout: 120000, filename: 'pinned-augmentchess-main-bundle.js' });
  return { sandbox, api: sandbox.__augmentBridge, sourceSha256, sourceBytes: bytes.length };
}

function cardMap(runtime) {
  return new Map(runtime.api.sourceCards().map((card) => [card.id, card]));
}
function legacyTargetFromCatalogCard(def) {
  // The V19 catalog exposes a structured `selection` contract. Some worker-side
  // action-generation helpers in this same bundle still use the older `target`
  // discriminator to decide whether to enumerate concrete target squares.
  // Translate only that routing discriminator; actual candidate generation and
  // effect application remain in the supplied bundle.
  if (def?.target != null || def?.selection?.kind !== 'squares') return def?.target;
  const requirement = String(def.drawRequirement || '');
  if (requirement.startsWith('OPPONENT_RANGED')) return 'enemy-ranged';
  if (requirement.startsWith('OPPONENT_SLIDER')) return 'enemy-slider';
  if (requirement.startsWith('OPPONENT_')) return 'enemy-nonking-piece';
  if (requirement === 'OWN_PAWN' || requirement === 'OWN_PAWN_FILE') return 'own-pawn';
  return 'own-nonking-piece';
}
function normalizeSlot(slot, color, index, byId) {
  if (slot == null || slot?.emptySlot) return slot ?? null;
  const id = typeof slot === 'string' ? slot : slot.id;
  if (typeof id !== 'string' || !byId.has(id)) throw new Error(`Unknown card in deckSlots.${color}[${index}]: ${String(id)}`);
  const def = byId.get(id);
  const input = typeof slot === 'string' ? {} : slot;
  const target = input.target ?? legacyTargetFromCatalogCard(def);
  return { ...def, ...input, ...(target == null ? {} : { target }), id: def.id, effect: def.effect, activation: def.activation, instanceId: input.instanceId || `manual-${color}-${index}-${id}`, color, used: Boolean(input.used), recovering: Boolean(input.recovering), emptySlot: false };
}
function prepareState(runtime, request) {
  const rawTop = request.state && typeof request.state === 'object' ? request.state : request;
  const hasStatePayload = Array.isArray(rawTop.board);
  let raw = JSON.parse(JSON.stringify(hasStatePayload ? rawTop : runtime.api.initialState()));
  const owned = request.ownedCards || request.owned_cards || raw.ownedCards || raw.owned_cards;
  delete raw.ownedCards; delete raw.owned_cards;
  const byId = cardMap(runtime);
  if (owned) {
    raw.deckSlots = { white: owned.white || [], black: owned.black || [] };
  }
  if (raw.deckSlots && typeof raw.deckSlots === 'object') {
    raw.deckSlots = { white: raw.deckSlots.white || [], black: raw.deckSlots.black || [] };
    for (const color of ['white', 'black']) raw.deckSlots[color] = raw.deckSlots[color].map((slot, index) => normalizeSlot(slot, color, index, byId));
  }
  if (!Array.isArray(raw.board)) throw new Error('state.board must be the 8x8 array used by the supplied main.js bundle. Run command "initial" to get a fully expanded template.');
  if (raw.board.length !== 8 || raw.board.some((row) => !Array.isArray(row) || row.length !== 8)) throw new Error('state.board must contain exactly 8 rows of 8 cells.');
  if (!['white', 'black'].includes(raw.turn)) throw new Error('state.turn must be "white" or "black".');
  if (raw.mode !== 'gameover') raw.mode = 'play';
  if (raw.aiSearchNoCards === undefined) raw.aiSearchNoCards = false;
  let state = runtime.api.normalizeState(raw);
  // The source normalizer omits this optional legacy field even though the
  // legacy `knightmate()` handler indexes it. Supply the state-schema default.
  if (!state.knightmate || typeof state.knightmate !== 'object') state.knightmate = { white: false, black: false };
  else { state.knightmate.white = Boolean(state.knightmate.white); state.knightmate.black = Boolean(state.knightmate.black); }

  // Optional, explicit initialization: apply source-defined acquisition effects for PASSIVE
  // cards. Preserve the order in each side's deck; report failures instead of hiding them.
  const passiveResults = [];
  if (request.initialize_passives === true && raw.deckSlots) {
    for (const color of ['white', 'black']) {
      for (const slot of raw.deckSlots[color] || []) {
        if (!slot || slot.activation !== 'PASSIVE') continue;
        const res = runtime.api.runPassiveEffect(state, slot, color);
        state = res.state;
        passiveResults.push({ color, card_id: slot.id, ok: Boolean(res.result?.ok), message: res.result?.message || null });
        if (!res.result?.ok) throw new Error(`Could not initialize passive ${slot.id} for ${color}: ${res.result?.message || 'source effect returned not-ok'}`);
      }
    }
  }
  return { state, passiveResults };
}
function squareName(cell) {
  if (!cell || !Number.isInteger(cell.row) || !Number.isInteger(cell.col) || cell.row < 0 || cell.row > 7 || cell.col < 0 || cell.col > 7) return null;
  return 'abcdefgh'[cell.col] + String(8 - cell.row);
}
function actionLabel(action) {
  if (action.type === 'move') return `${action.color || ''} ${squareName(action.from)}-${squareName(action.move)}${action.move?.promotion ? `=${action.move.promotion}` : ''}`.trim();
  if (action.type === 'card') return `${action.color || ''} card:${action.cardId} ${action.target ? JSON.stringify(action.target) : ''}`.trim();
  if (action.from) return `${action.color || ''} ${action.type} ${squareName(action.from)}`.trim();
  return `${action.color || ''} ${action.type}`.trim();
}
function analyze(runtime, request) {
  const { state, passiveResults } = prepareState(runtime, request);
  const color = request.color || state.turn;
  if (!['white', 'black'].includes(color)) throw new Error('color must be "white" or "black".');
  const actions = state.mode === 'gameover' ? [] : runtime.api.generateActions(state, color);
  const evaluationStart = performance.now();
  const evaluation = runtime.api.evaluateState(state, color);
  const evaluationMs = performance.now() - evaluationStart;
  const depth = Math.max(1, Math.min(8, Number(request.depth) || 3));
  const searchTimeLimitMs = Math.max(1, Math.min(15000, Number(request.time_limit_ms) || 2000));
  const searchStarted = performance.now();
  const bestResult = actions.length ? runtime.api.searchBestAction(runtime.api.cloneState(state), actions, color, depth, searchTimeLimitMs) : { action: null, score: evaluation, nodes: 0, cutoffs: 0, completedDepth: 0 };
  const searchMs = performance.now() - searchStarted;
  const topK = Math.max(0, Math.min(20, Number(request.top_k) || 5));
  const topKLimitMs = Math.max(0, Math.min(30000, Number(request.top_k_time_limit_ms ?? 5000)));
  const topStarted = performance.now();
  const ranked = [];
  let skipped = 0;
  for (const action of actions) {
    if (performance.now() - topStarted > topKLimitMs) { skipped += 1; continue; }
    const next = runtime.api.cloneState(state);
    const transition = runtime.api.applyAction(next, runtime.api.cloneAction(action), color);
    if (!transition?.ok) continue;
    let score;
    try { score = runtime.api.evaluateState(next, color); } catch { score = -Infinity; }
    ranked.push({ action, label: actionLabel(action), score, transition_score: transition.score || 0, type: action.type });
  }
  ranked.sort((a, b) => b.score - a.score || b.transition_score - a.transition_score || a.label.localeCompare(b.label));
  const bestAction = bestResult.action || null;
  return {
    ok: true,
    backend: 'source-bundle-runtime',
    source_sha256: runtime.sourceSha256,
    source_catalog_count: runtime.api.sourceCardCount,
    state,
    turn: state.turn,
    analyzing_color: color,
    evaluation,
    evaluation_time_ms: Number(evaluationMs.toFixed(3)),
    legal_actions: actions.map((action) => ({ ...action, label: actionLabel(action) })),
    legal_action_count: actions.length,
    best_move: bestAction ? { ...bestAction, label: actionLabel(bestAction) } : null,
    search: { score: bestResult.score, completed_depth: bestResult.completedDepth, nodes: bestResult.nodes, cutoffs: bestResult.cutoffs, forced: Boolean(bestResult.forced), opening_heuristic: Boolean(bestResult.opening), time_ms: Number(searchMs.toFixed(3)), requested_depth: depth, time_limit_ms: searchTimeLimitMs },
    top_k: ranked.slice(0, topK),
    top_k_scored_count: ranked.length,
    top_k_action_count: actions.length,
    top_k_complete: skipped === 0,
    top_k_time_ms: Number((performance.now() - topStarted).toFixed(3)),
    passive_initialization: passiveResults,
    limitations: ['Rules and state transitions are delegated to the exact supplied JS bundle, not independently reimplemented in Python.', 'The main bundle has unresolved external chunk imports; this runtime stubs imported modules, browser rendering, authentication, storage, and network access. Card/action functions defined in the bundle are available, but untested behavior depending on missing imported chunks may differ.', 'top_k scores are one-ply official evaluateState values and are not the same as the multi-ply search score of best_move.', 'Passives are only initialized from card metadata when initialize_passives=true; that setup mode may not reproduce acquisition history for every order-sensitive combination.']
  };
}

function main() {
  const command = process.argv[2] || 'analyze';
  const sourcePath = process.argv[3];
  let input = '';
  process.stdin.setEncoding('utf8');
  process.stdin.on('data', (chunk) => input += chunk);
  process.stdin.on('end', () => {
    try {
      const request = input.trim() ? JSON.parse(input) : {};
      const runtime = createRuntime(sourcePath);
      const byId = cardMap(runtime);
      if (command === 'catalog') {
        const cards = runtime.api.sourceCards();
        process.stdout.write(JSON.stringify({ ok: true, backend: 'source-bundle-runtime', source_sha256: runtime.sourceSha256, count: cards.length, cards }, null, 2));
        return;
      }
      if (command === 'initial') {
        let state = runtime.api.normalizeState(runtime.api.initialState());
        state.mode = 'play';
        process.stdout.write(JSON.stringify({ ok: true, backend: 'source-bundle-runtime', source_sha256: runtime.sourceSha256, state }, null, 2));
        return;
      }
      if (command === 'moves') {
        const prepared = prepareState(runtime, request);
        const { state } = prepared;
        const actions = state.mode === 'gameover' ? [] : runtime.api.generateActions(state, request.color || state.turn);
        process.stdout.write(JSON.stringify({ ok: true, backend: 'source-bundle-runtime', source_sha256: runtime.sourceSha256, state, legal_actions: actions.map((a) => ({ ...a, label: actionLabel(a) })), legal_action_count: actions.length, passive_initialization: prepared.passiveResults }, null, 2));
        return;
      }
      if (command === 'apply') {
        const prepared = prepareState(runtime, request);
        const state = prepared.state;
        const legal = state.mode === 'gameover' ? [] : runtime.api.generateActions(state, request.action?.color || state.turn);
        const userAction = { ...(request.action || {}) };
        delete userAction.label; // presentation-only field returned by moves/analyze
        const supplied = stableStringify(userAction);
        const matching = legal.find((a) => stableStringify(a) === supplied);
        if (!matching) throw new Error('The supplied action does not exactly match an action generated by the source runtime for this state.');
        const transition = runtime.api.applyAction(state, runtime.api.cloneAction(matching), matching.color || state.turn);
        if (!transition?.ok) throw new Error(`Source transition rejected generated action: ${JSON.stringify(transition)}`);
        process.stdout.write(JSON.stringify({ ok: true, backend: 'source-bundle-runtime', source_sha256: runtime.sourceSha256, transition, state }, null, 2));
        return;
      }
      if (command === 'analyze') {
        process.stdout.write(JSON.stringify(analyze(runtime, request), null, 2));
        return;
      }
      throw new Error(`Unknown command '${command}'. Use: initial, catalog, moves, analyze, apply.`);
    } catch (error) {
      process.stderr.write(`${error && error.stack || error}\n`);
      process.stdout.write(JSON.stringify({ ok: false, error: String(error?.message || error) }));
      process.exitCode = 1;
    }
  });
}

if (require.main === module) main();
module.exports = { createRuntime, prepareState, analyze, stableStringify };
