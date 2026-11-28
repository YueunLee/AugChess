import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import { CanonicalEditorSession, createGameConfiguration } from '../../../src/engine-v19-source.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const sourceSha256 = 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61';
const toFen = (position) => {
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
};
const setup = () => {
  const s = createDefaultEditorSetup();
  s.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  const put = (square, color, type) => {
    const row = 8 - Number(square[1]), col = square.charCodeAt(0) - 97;
    s.board[row][col] = { color, type, moved: false, effects: [] };
  };
  put('e8', 'black', 'king');
  put('e1', 'white', 'king');
  put('a3', 'white', 'rook');
  put('c3', 'white', 'knight');
  put('f3', 'white', 'bishop');
  for (const square of ['b4', 'd4', 'e4', 'g4']) put(square, 'black', 'pawn');
  s.details.turn = 'white';
  return s;
};

const configuration = await createGameConfiguration({ mode: 'editor', editorSetup: setup() });
const base = {};
let expectedCandidates = null;
for (const selectedSquare of ['a3', 'c3', 'f3']) {
  const session = await CanonicalEditorSession.create({
    gameId: randomUUID(), configuration,
    seed: randomBytes(32).toString('base64url'), atMs: 0,
  });
  if (session.status !== 'ACTIVE') throw new Error('Editor fixture is not ACTIVE');
  const grant = await session.grantDeveloperCard('white', 'basic-training', { atMs: 0 });
  if (!grant.ok) throw new Error(`grant failed: ${JSON.stringify(grant)}`);
  const seeded = session.snapshot({ includeHistory: false }).game;
  seeded.cardState.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
  seeded.cardState.pending = { triggers: [], actionWindows: [] };
  const cleanSession = new CanonicalEditorSession(seeded);
  const before = cleanSession.snapshot({ includeHistory: false }).game;
  const owned = before.cardState.inventories.white.find(card => card.cardId === 'basic-training');
  if (!owned) throw new Error('Missing Basic Training instance');
  const query = cleanSession.listCardTargets('white', owned.cardInstanceId, [], null);
  if (!query.ok) throw new Error(`root candidate query failed: ${JSON.stringify(query)}`);
  if (expectedCandidates === null) expectedCandidates = query.squares;
  if (JSON.stringify(query.squares) !== JSON.stringify(expectedCandidates))
    throw new Error(`candidate order differs: ${JSON.stringify(query.squares)} vs ${JSON.stringify(expectedCandidates)}`);
  if (!query.squares.includes(selectedSquare)) throw new Error(`missing candidate ${selectedSquare}`);
  const selection = {
    ok: true, gameId: query.gameId, revision: query.revision,
    actor: 'white', cardInstanceId: owned.cardInstanceId, cardId: 'basic-training',
  };
  const applied = await cleanSession.dispatchCardSelection('white', selection, [selectedSquare], null, { atMs: 0 });
  if (!applied.ok) throw new Error(`${selectedSquare}: card application failed ${applied.code}`);
  const after = cleanSession.snapshot({ includeHistory: false }).game;
  const row = 8 - Number(selectedSquare[1]), col = selectedSquare.charCodeAt(0) - 97;
  const moves = cleanSession.listMoves('white', selectedSquare);
  if (!moves.ok || !moves.complete) throw new Error(`${selectedSquare}: source movement query incomplete: ${JSON.stringify(moves)}`);
  const moveRows = moves.allowed.map(entry => ({
    to: entry.intent.payload.to,
    capture: entry.presentation.capture,
    actionKind: entry.presentation.actionKind,
  }));
  const pieceId = after.pieceIdentity.board[row][col]?.instanceId;
  const pieceMeta = pieceId ? after.cardState.pieces[pieceId] : null;
  if (!pieceMeta?.statuses?.includes('basic-training')) throw new Error(`${selectedSquare}: status missing after transition`);
  const cardAfter = after.cardState.inventories.white.find(card => card.cardInstanceId === owned.cardInstanceId);
  if (cardAfter.status !== 'CONSUMED' || cardAfter.usesRemaining !== 0) throw new Error(`${selectedSquare}: card was not consumed`);
  if (after.position.turn !== 'white') throw new Error(`${selectedSquare}: turn was not preserved`);
  base[selectedSquare] = {
    cardInstanceId: owned.cardInstanceId,
    fen: toFen(before.position),
    authority_state_json: before.cardState,
    candidateQuery: query,
    appliedEffect: applied.resolution?.appliedEffect ?? null,
    appliedTurn: after.position.turn,
    cardAfter,
    pieceId,
    pieceAfter: pieceMeta,
    moves: moveRows,
    movementQueryComplete: moves.complete,
  };

  if (selectedSquare === 'c3') {
    const guardSeeded = structuredClone(before);
    const guardId = guardSeeded.pieceIdentity.board[4][3]?.instanceId;
    if (!guardId || !guardSeeded.cardState.pieces[guardId]) throw new Error('Missing d4 guard-test target');
    guardSeeded.cardState.pieces[guardId].typeOverride = 'guard';
    const guardSession = new CanonicalEditorSession(guardSeeded);
    const guardBefore = guardSession.snapshot({ includeHistory: false }).game;
    const guardOwned = guardBefore.cardState.inventories.white.find(card => card.cardId === 'basic-training');
    const guardQuery = guardSession.listCardTargets('white', guardOwned.cardInstanceId, [], null);
    if (!guardQuery.ok || !guardQuery.squares.includes('c3')) throw new Error('Guard fixture Basic Training target missing');
    const guardSelection = {
      ok: true, gameId: guardQuery.gameId, revision: guardQuery.revision,
      actor: 'white', cardInstanceId: guardOwned.cardInstanceId, cardId: 'basic-training',
    };
    const guardApplied = await guardSession.dispatchCardSelection('white', guardSelection, ['c3'], null, { atMs: 0 });
    if (!guardApplied.ok) throw new Error(`Guard fixture card application failed: ${guardApplied.code}`);
    const guardMoves = guardSession.listMoves('white', 'c3');
    if (!guardMoves.ok || !guardMoves.complete) throw new Error(`Guard fixture source move query incomplete: ${JSON.stringify(guardMoves)}`);
    const guardAfter = guardSession.snapshot({ includeHistory: false }).game;
    const guardPieceId = guardAfter.pieceIdentity.board[5][2]?.instanceId;
    const guardCard = guardAfter.cardState.inventories.white.find(card => card.cardInstanceId === guardOwned.cardInstanceId);
    base[selectedSquare].guardTargetCase = {
      fen: toFen(guardBefore.position),
      authority_state_json: guardBefore.cardState,
      cardInstanceId: guardOwned.cardInstanceId,
      pieceId: guardPieceId,
      cardAfter: guardCard,
      moves: guardMoves.allowed.map(entry => ({
        to: entry.intent.payload.to,
        capture: entry.presentation.capture,
        actionKind: entry.presentation.actionKind,
      })),
    };

    const freshSeeded = structuredClone(before);
    const freshId = freshSeeded.pieceIdentity.board[5][2]?.instanceId;
    if (!freshId || !freshSeeded.cardState.pieces[freshId]) throw new Error('Missing c3 fresh-lock test target');
    freshSeeded.cardState.pieces[freshId].attributes.freshNoCaptureUntilPly = 100;
    const freshSession = new CanonicalEditorSession(freshSeeded);
    const freshBefore = freshSession.snapshot({ includeHistory: false }).game;
    const freshOwned = freshBefore.cardState.inventories.white.find(card => card.cardId === 'basic-training');
    const freshQuery = freshSession.listCardTargets('white', freshOwned.cardInstanceId, [], null);
    if (!freshQuery.ok || !freshQuery.squares.includes('c3')) throw new Error('Fresh-lock fixture Basic Training target missing');
    const freshSelection = {
      ok: true, gameId: freshQuery.gameId, revision: freshQuery.revision,
      actor: 'white', cardInstanceId: freshOwned.cardInstanceId, cardId: 'basic-training',
    };
    const freshApplied = await freshSession.dispatchCardSelection('white', freshSelection, ['c3'], null, { atMs: 0 });
    if (!freshApplied.ok) throw new Error(`Fresh-lock fixture card application failed: ${freshApplied.code}`);
    const freshMoves = freshSession.listMoves('white', 'c3');
    if (!freshMoves.ok || !freshMoves.complete) throw new Error(`Fresh-lock source move query incomplete: ${JSON.stringify(freshMoves)}`);
    const freshAfter = freshSession.snapshot({ includeHistory: false }).game;
    const freshPieceId = freshAfter.pieceIdentity.board[5][2]?.instanceId;
    const freshCard = freshAfter.cardState.inventories.white.find(card => card.cardInstanceId === freshOwned.cardInstanceId);
    base[selectedSquare].freshCaptureLockCase = {
      fen: toFen(freshBefore.position),
      authority_state_json: freshBefore.cardState,
      cardInstanceId: freshOwned.cardInstanceId,
      pieceId: freshPieceId,
      cardAfter: freshCard,
      moves: freshMoves.allowed.map(entry => ({
        to: entry.intent.payload.to,
        capture: entry.presentation.capture,
        actionKind: entry.presentation.actionKind,
      })),
    };
  }
}
// A separate black-side case verifies that pawn-like movement follows the
// source color direction (toward increasing board rows for Black).
{
  const s = createDefaultEditorSetup();
  s.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  const put = (square, color, type) => {
    const row = 8 - Number(square[1]), col = square.charCodeAt(0) - 97;
    s.board[row][col] = { color, type, moved: false, effects: [] };
  };
  put('e8', 'black', 'king');
  put('e1', 'white', 'king');
  put('c6', 'black', 'knight');
  put('d5', 'white', 'pawn');
  s.details.turn = 'black';
  const blackConfiguration = await createGameConfiguration({ mode: 'editor', editorSetup: s });
  const session = await CanonicalEditorSession.create({
    gameId: randomUUID(), configuration: blackConfiguration,
    seed: randomBytes(32).toString('base64url'), atMs: 0,
  });
  if (session.status !== 'ACTIVE') throw new Error('Black editor fixture is not ACTIVE');
  const grant = await session.grantDeveloperCard('black', 'basic-training', { atMs: 0 });
  if (!grant.ok) throw new Error(`black grant failed: ${JSON.stringify(grant)}`);
  const seeded = session.snapshot({ includeHistory: false }).game;
  seeded.cardState.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
  seeded.cardState.pending = { triggers: [], actionWindows: [] };
  const cleanSession = new CanonicalEditorSession(seeded);
  const before = cleanSession.snapshot({ includeHistory: false }).game;
  const owned = before.cardState.inventories.black.find(card => card.cardId === 'basic-training');
  if (!owned) throw new Error('Missing black Basic Training instance');
  const query = cleanSession.listCardTargets('black', owned.cardInstanceId, [], null);
  if (!query.ok || JSON.stringify(query.squares) !== JSON.stringify(['c6']))
    throw new Error(`black candidate query mismatch: ${JSON.stringify(query)}`);
  const selection = {
    ok: true, gameId: query.gameId, revision: query.revision,
    actor: 'black', cardInstanceId: owned.cardInstanceId, cardId: 'basic-training',
  };
  const applied = await cleanSession.dispatchCardSelection('black', selection, ['c6'], null, { atMs: 0 });
  if (!applied.ok) throw new Error(`black card application failed: ${applied.code}`);
  const after = cleanSession.snapshot({ includeHistory: false }).game;
  const moves = cleanSession.listMoves('black', 'c6');
  if (!moves.ok || !moves.complete) throw new Error(`black source movement query incomplete: ${JSON.stringify(moves)}`);
  const pieceId = after.pieceIdentity.board[2][2]?.instanceId;
  const pieceAfter = pieceId ? after.cardState.pieces[pieceId] : null;
  const cardAfter = after.cardState.inventories.black.find(card => card.cardInstanceId === owned.cardInstanceId);
  if (!pieceAfter?.statuses?.includes('basic-training')) throw new Error('black piece training status missing');
  if (cardAfter.status !== 'CONSUMED' || cardAfter.usesRemaining !== 0) throw new Error('black card was not consumed');
  if (after.position.turn !== 'black') throw new Error('black turn was not preserved');
  base['black-c6'] = {
    cardInstanceId: owned.cardInstanceId,
    fen: toFen(before.position),
    authority_state_json: before.cardState,
    candidateQuery: query,
    appliedEffect: applied.resolution?.appliedEffect ?? null,
    appliedTurn: after.position.turn,
    cardAfter,
    pieceId,
    pieceAfter,
    moves: moves.allowed.map(entry => ({
      to: entry.intent.payload.to,
      capture: entry.presentation.capture,
      actionKind: entry.presentation.actionKind,
    })),
    movementQueryComplete: moves.complete,
  };
}

const output = {
  source: 'src/engine-v19-source.js',
  sourceSha256,
  fixtureKind: 'editor-basic-training-white-rook-knight-bishop-and-black-knight',
  actor: 'white',
  candidates: expectedCandidates,
  blackCandidates: ['c6'],
  scenarios: base,
};
const outputPath = path.join(here, 'v19_basic_training_action_oracle.json');
fs.writeFileSync(outputPath, JSON.stringify(output, null, 2) + '\n');
console.log(JSON.stringify({
  candidates: expectedCandidates,
  scenarios: Object.fromEntries(Object.entries(base).map(([square, value]) => [square, {
    appliedEffect: value.appliedEffect,
    cardStatus: value.cardAfter.status,
    pieceStatus: value.pieceAfter.statuses,
    moveCount: value.moves.length,
    moves: value.moves,
  }])),
}, null, 2));
