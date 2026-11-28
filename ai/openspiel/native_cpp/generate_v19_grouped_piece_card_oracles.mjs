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
const cardIds = [
  'local-conscription', 'wizard', 'octopus', 'reformation', 'windmill',
  'chancellor', 'archbishop',
];
const files = 'abcdefgh';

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
  const castling = ((rights.white.kingSide ? 'K' : '') +
    (rights.white.queenSide ? 'Q' : '') +
    (rights.black.kingSide ? 'k' : '') +
    (rights.black.queenSide ? 'q' : '')) || '-';
  return `${ranks.join('/')} ${position.turn === 'white' ? 'w' : 'b'} ${castling} ${position.enPassantTarget ?? '-'} ${position.halfmoveClock} ${position.fullmoveNumber}`;
}

function makeCleanEditorSetup() {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  setup.board[0][4] = { color: 'black', type: 'king', moved: false, effects: [] };
  setup.board[7][4] = { color: 'white', type: 'king', moved: false, effects: [] };
  setup.board[4][3] = { color: 'white', type: 'queen', moved: false, effects: [] };
  setup.board[7][1] = { color: 'white', type: 'knight', moved: false, effects: [] };
  setup.board[7][2] = { color: 'white', type: 'bishop', moved: false, effects: [] };
  setup.board[7][7] = { color: 'white', type: 'rook', moved: false, effects: [] };
  setup.details.turn = 'white';
  return setup;
}

function identityAt(board, square) {
  const row = 8 - Number(square[1]);
  const col = square.charCodeAt(0) - 97;
  return board[row][col]?.instanceId ?? null;
}

const configuration = await createGameConfiguration({
  mode: 'editor', editorSetup: makeCleanEditorSetup(),
});
const results = {};

for (const cardId of cardIds) {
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
  if (!query.ok && cardId !== 'reformation')
    throw new Error(`${cardId}: root target query failed: ${JSON.stringify(query)}`);

  const required = cardId === 'reformation' ? 0 :
    (cardId === 'windmill' || cardId === 'chancellor' || cardId === 'archbishop' ? 2 : 1);
  const candidates = [];
  if (required === 0) {
    candidates.push([]);
  } else if (required === 1) {
    for (const first of query.squares ?? []) {
      const full = session.listCardTargets(actor, owned.cardInstanceId, [first], null);
      if (full.ok && full.complete) candidates.push([first]);
    }
  } else {
    // Follow V19's actual target-query protocol: enumerate legal first
    // selections, then legal continuations for each prefix. This matters for
    // Chancellor/Archbishop, whose first selection must be the Knight even
    // though the lower-level transition validator can parse either order.
    for (const first of query.squares ?? []) {
      const next = session.listCardTargets(actor, owned.cardInstanceId, [first], null);
      if (!next.ok) continue;
      for (const second of next.squares ?? []) {
        const full = session.listCardTargets(actor, owned.cardInstanceId, [first, second], null);
        if (full.ok && full.complete) candidates.push([first, second]);
      }
    }
  }
  if (!candidates.length) throw new Error(`${cardId}: no valid source candidates`);

  const clean = structuredClone(gameWithCard);
  const authority = clean.cardState;
  authority.inventories = { white: [], black: [] };
  authority.inventories[actor] = [structuredClone(owned)];
  authority.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
  authority.pending = { triggers: [], actionWindows: [] };
  authority.draft = {
    schemaVersion: 2,
    version: authority.draft.version,
    phase: 'COMPLETE', status: 'COMPLETE', pickIndex: authority.draft.pickIndex,
    pickingColor: null, offer: null,
  };

  const sourceResults = [];
  for (const squares of candidates) {
    const selectionKind = required === 0 ? 'none' : 'squares';
    const action = {
      schemaVersion: 1,
      kind: 'card_action',
      payload: {
        cardInstanceId: owned.cardInstanceId,
        selection: { schemaVersion: 1, kind: selectionKind, squares: [...squares], choice: null },
      },
    };
    const beforeIdentity = structuredClone(clean.pieceIdentity);
    const beforeFen = toFen(clean.position);
    const beforePieceIds = [...new Set(beforeIdentity.board.flat().filter(Boolean).map(x => x.instanceId))];
    const result = await applyV19GameTransition(clean, actor, action, {});
    if (!result.ok) throw new Error(`${cardId} ${JSON.stringify(squares)}: source transition failed ${result.code}`);
    const changedPieces = beforePieceIds.map(id => ({
      id,
      before: clean.cardState.pieces[id] ?? null,
      after: result.cardState?.pieces?.[id] ?? null,
    })).filter(x => JSON.stringify(x.before) !== JSON.stringify(x.after));
    const removedPieces = beforePieceIds.filter(id =>
      !result.pieceIdentity.board.flat().some(x => x?.instanceId === id));
    sourceResults.push({
      selectionKind,
      squares,
      beforeFen,
      rngCursorBefore: clean.rng?.wordCursor ?? clean.cardState?.rng?.wordCursor ?? null,
      rngCursorAfter: result.rng?.wordCursor ?? result.cardState?.rng?.wordCursor ?? null,
      unusedMediumRandomWords: result.unusedMediumRandomWords ?? null,
      ok: result.ok,
      code: result.code ?? null,
      appliedEffect: result.resolution?.appliedEffect ?? null,
      turn: result.position?.turn ?? null,
      status: result.position?.status ?? null,
      fen: result.position ? toFen(result.position) : null,
      inventory: result.cardState?.inventories?.[actor]?.find(x => x.cardInstanceId === owned.cardInstanceId) ?? null,
      changedPieces,
      removedPieces,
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

const output = path.join(here, 'v19_grouped_piece_card_action_oracles.json');
fs.writeFileSync(output, JSON.stringify({
  source: 'src/engine-v19-source.js',
  sourceSha256: 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',
  fixtureKind: 'clean-editor-kings-queen-knight-bishop-rook',
  cards: results,
}, null, 2) + '\n');
console.log(JSON.stringify(Object.fromEntries(Object.entries(results).map(([id, fixture]) => [id, {
  catalogHash: fixture.catalogHash,
  candidateCount: fixture.candidates.length,
  candidates: fixture.candidates,
  transitions: fixture.sourceResults.map(result => ({
    selectionKind: result.selectionKind,
    squares: result.squares,
    ok: result.ok,
    appliedEffect: result.appliedEffect,
    changedPieceCount: result.changedPieces.length,
    removedPieceCount: result.removedPieces.length,
  })),
}])), null, 2));
