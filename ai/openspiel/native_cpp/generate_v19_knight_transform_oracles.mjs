import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import {
  CanonicalEditorSession,
  createGameConfiguration,
  applyV19GameTransition,
} from '../../../src/engine-v19-source.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const cardIds = ['assassin', 'knightmaster', 'paladin'];

function toFen(position) {
  const ranks = position.board.map(row => {
    let empty = 0, out = '';
    for (const piece of row) {
      if (!piece) { ++empty; continue; }
      if (empty) { out += String(empty); empty = 0; }
      out += piece[0] === 'w' ? piece[1].toUpperCase() : piece[1].toLowerCase();
    }
    if (empty) out += String(empty);
    return out;
  });
  const rights = position.castlingRights;
  const castling = (rights.white.kingSide ? 'K' : '') +
    (rights.white.queenSide ? 'Q' : '') +
    (rights.black.kingSide ? 'k' : '') +
    (rights.black.queenSide ? 'q' : '') || '-';
  return `${ranks.join('/')} ${position.turn === 'white' ? 'w' : 'b'} ${castling} ${position.enPassantTarget ?? '-'} ${position.halfmoveClock} ${position.fullmoveNumber}`;
}

function makeCleanEditorSetup() {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  setup.board[0][4] = { color: 'black', type: 'king', moved: false, effects: [] };
  setup.board[7][4] = { color: 'white', type: 'king', moved: false, effects: [] };
  setup.board[7][1] = { color: 'white', type: 'knight', moved: false, effects: [] };
  setup.board[7][6] = { color: 'white', type: 'knight', moved: false, effects: [] };
  setup.details.turn = 'white';
  return setup;
}

const configuration = await createGameConfiguration({
  mode: 'editor', editorSetup: makeCleanEditorSetup(),
});
const results = {};

for (const [index, cardId] of cardIds.entries()) {
  const gameId = randomUUID();
  const session = await CanonicalEditorSession.create({
    gameId, configuration, seed: randomBytes(32).toString('base64url'), atMs: 0,
  });
  if (session.status !== 'ACTIVE') throw new Error(`${cardId}: editor fixture is not active`);
  const actor = 'white';
  const grant = await session.grantDeveloperCard(actor, cardId, { atMs: 0 });
  if (!grant.ok) throw new Error(`${cardId}: grant failed: ${JSON.stringify(grant)}`);

  const gameWithCard = session.snapshot({ includeHistory: false }).game;
  const owned = gameWithCard.cardState.inventories[actor].find(x => x.cardId === cardId);
  if (!owned) throw new Error(`${cardId}: missing card instance`);
  const query = session.listCardTargets(actor, owned.cardInstanceId, [], null);
  if (!query.ok) throw new Error(`${cardId}: root target query failed: ${JSON.stringify(query)}`);

  // The editor fixture is intentionally free of unrelated draft effects.
  // Probe each board prefix in row-major order and retain only complete
  // V19-valid one-square selections; this is the same prefix contract used
  // by the card UI and avoids relying on display-only root target lists.
  const candidates = [];
  for (let row = 0; row < 8; ++row) for (let col = 0; col < 8; ++col) {
    const square = `${'abcdefgh'[col]}${8-row}`;
    const full = session.listCardTargets(actor, owned.cardInstanceId, [square], null);
    if (full.ok && full.complete) candidates.push([square]);
  }

  const clean = structuredClone(gameWithCard);
  const authority = clean.cardState;
  authority.inventories = { white: [], black: [] };
  authority.inventories[actor] = [structuredClone(owned)];
  authority.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
  authority.pending = { triggers: [], actionWindows: [] };
  authority.draft = {
    schemaVersion: 2,
    version: authority.draft.version,
    phase: 'COMPLETE',
    status: 'COMPLETE',
    pickIndex: authority.draft.pickIndex,
    pickingColor: null,
    offer: null,
  };

  const sourceResults = [];
  for (const squares of candidates) {
    const action = {
      schemaVersion: 1,
      kind: 'card_action',
      payload: {
        cardInstanceId: owned.cardInstanceId,
        selection: { schemaVersion: 1, kind: 'squares', squares: [...squares], choice: null },
      },
    };
    const beforeIdentity = structuredClone(clean.pieceIdentity);
    const result = await applyV19GameTransition(clean, actor, action, {});
    const selected = squares.map(square => {
      const row = 8 - Number(square[1]), col = square.charCodeAt(0) - 97;
      const id = beforeIdentity.board[row][col]?.instanceId;
      return {
        square,
        id,
        before: id ? clean.cardState.pieces[id] : null,
        after: id ? result.cardState?.pieces?.[id] ?? null : null,
      };
    });
    sourceResults.push({
      squares,
      ok: result.ok,
      code: result.code ?? null,
      appliedEffect: result.resolution?.appliedEffect ?? null,
      turn: result.position?.turn ?? null,
      status: result.position?.status ?? null,
      fen: result.position ? toFen(result.position) : null,
      inventory: result.cardState?.inventories?.[actor]?.find(x => x.cardInstanceId === owned.cardInstanceId) ?? null,
      selected,
      cardEvents: result.resolution?.cardEvents ?? [],
    });
  }

  results[cardId] = {
    actor,
    cardInstanceId: owned.cardInstanceId,
    catalogHash: authority.profile.catalogHash,
    fen: toFen(clean.position),
    authority_state_json: authority,
    rootQuery: query,
    candidates,
    sourceResults,
  };
}

const output = path.join(here, 'v19_knight_transform_action_oracles.json');
fs.writeFileSync(output, JSON.stringify({
  source: 'src/engine-v19-source.js',
  sourceSha256: 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',
  fixtureKind: 'clean-editor-two-kings-two-own-knights',
  cards: results,
}, null, 2) + '\n');
console.log(JSON.stringify(Object.fromEntries(Object.entries(results).map(([id, fixture]) => [id, {
  catalogHash: fixture.catalogHash,
  candidateCount: fixture.candidates.length,
  candidates: fixture.candidates,
  transitions: fixture.sourceResults.map(result => ({
    squares: result.squares,
    ok: result.ok,
    turn: result.turn,
    status: result.status,
    appliedEffect: result.appliedEffect,
  })),
}])), null, 2));
