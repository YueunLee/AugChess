import fs from 'node:fs';
import { createV19LocalSession, restoreV19LocalSession } from '../../src/v19-session.js';

const behavior = JSON.parse(fs.readFileSync(
  new URL('../../src/data/variant-piece-behavior-fixtures-v19.json', import.meta.url),
  'utf8'
));
export const bigBishopFixture = behavior.fixtures.find(item => item.cardId === 'big-bishop');
export const fixedBigBishopNow = () => 0;
const FILES = 'abcdefgh';

function coordinates(square) {
  if (typeof square !== 'string' || !/^[a-h][1-8]$/.test(square)) {
    throw new TypeError(`Invalid fixture square: ${square}`);
  }
  return [8 - Number(square[1]), FILES.indexOf(square[0])];
}

function squareName(row, col) {
  return `${FILES[col]}${8 - row}`;
}

export async function createBigBishopSourceSession() {
  if (!bigBishopFixture) throw new Error('The deterministic Big Bishop fixture is missing.');
  const session = await createV19LocalSession({
    gameId: bigBishopFixture.gameId,
    configurationOptions: { mode: 'grand' },
    seed: Buffer.alloc(32, bigBishopFixture.seedByte).toString('base64url'),
    atMs: 0,
    now: fixedBigBishopNow
  });

  for (const expected of bigBishopFixture.draftSelections) {
    const actor = session.game.cardState.draft.pickingColor;
    if (actor !== expected.actor) {
      throw new Error(`Unexpected draft actor for Big Bishop fixture: ${actor}`);
    }
    const offer = session.draftChoices(actor);
    const choice = offer.choices.find(item => item.cardId === expected.cardId);
    if (!choice) throw new Error(`Deterministic draft offer is missing ${expected.cardId}.`);
    const picked = await session.pickDraft(actor, offer.offerId, choice.choiceId, { atMs: 0 });
    if (!picked.ok) throw new Error(`Big Bishop fixture draft pick failed for ${expected.cardId}: ${picked.code}`);
  }

  if (session.status !== 'ACTIVE') throw new Error('Big Bishop fixture did not enter ACTIVE state.');
  const bigBishopId = session.game.pieceIdentity.board[0][5]?.instanceId;
  const metadata = bigBishopId ? session.game.cardState.pieces[bigBishopId] : null;
  if (metadata?.typeOverride !== 'big-bishop' || metadata.baseType !== 'bishop') {
    throw new Error('The source Grand fixture did not transform the black f8 bishop into a Big Bishop.');
  }
  return session;
}

/**
 * Build a compact movement fixture from a real V19 Big Bishop acquisition.
 * Only the board arrangement changes; card authority, acquisition, identity,
 * movement generation, inspection and restore validation remain source-backed.
 */
export async function createBigBishopMovementSession({ blocker = null, extraPieces = [], installation = null, blackKingTo = 'a8', whiteKingTo = 'h1', statusesBySquare = {} } = {}) {
  const originalSession = await createBigBishopSourceSession();
  const firstMove = originalSession.listMoves('white', 'a2').allowed.find(
    item => item.intent.payload.to === 'a4'
  );
  if (!firstMove) throw new Error('The source fixture cannot make the a2-a4 setup move.');
  const handedOff = await originalSession.dispatch('white', firstMove.intent, { atMs: 0 });
  if (!handedOff.ok || originalSession.game.position.turn !== 'black') {
    throw new Error(`Unable to hand off the Big Bishop fixture to Black: ${handedOff.code ?? 'unexpected turn'}`);
  }

  const snapshot = originalSession.snapshot();
  snapshot.history = [];
  // The setup pawn move created an en-passant target. This compact, source-
  // session movement fixture does not test en-passant and must clear it.
  snapshot.game.position.enPassantTarget = null;
  snapshot.game.position.castlingRights = {
    white: { kingSide: false, queenSide: false },
    black: { kingSide: false, queenSide: false }
  };

  const board = snapshot.game.position.board;
  const identityBoard = snapshot.game.pieceIdentity.board;
  const pieceIdBoard = snapshot.game.cardState.board.pieceIds;
  const pieces = snapshot.game.cardState.pieces;
  const original = new Map();

  for (let row = 0; row < 8; row += 1) {
    for (let col = 0; col < 8; col += 1) {
      const identity = identityBoard[row][col];
      if (!identity?.instanceId) continue;
      const instanceId = identity.instanceId;
      original.set(squareName(row, col), {
        instanceId,
        code: board[row][col],
        identity,
        metadata: pieces[instanceId]
      });
    }
  }

  const assignments = [
    ['f8', 'd4'], // The source-transformed Big Bishop, relocated only for geometry tests.
    ['e8', blackKingTo], // Preserve the black King identity outside the tested ray.
    ['e1', whiteKingTo]  // Preserve the white King identity; tests may place it on a Big Bishop footprint.
  ];
  if (blocker) {
    if (typeof blocker.from !== 'string' || typeof blocker.to !== 'string') {
      throw new TypeError('A blocker requires source and destination squares.');
    }
    assignments.push([blocker.from, blocker.to]);
  }
  if (!Array.isArray(extraPieces)) throw new TypeError('extraPieces must be an array.');
  for (const piece of extraPieces) {
    if (!piece || typeof piece.from !== 'string' || typeof piece.to !== 'string') {
      throw new TypeError('Each extra fixture piece requires source and destination squares.');
    }
    assignments.push([piece.from, piece.to]);
  }

  const origins = new Set();
  const destinations = new Set();
  for (const [from, to] of assignments) {
    coordinates(from);
    coordinates(to);
    if (origins.has(from)) throw new Error(`Duplicate source piece in fixture: ${from}`);
    if (destinations.has(to)) throw new Error(`Duplicate destination in fixture: ${to}`);
    if (!original.has(from)) throw new Error(`Source fixture has no piece at ${from}`);
    origins.add(from);
    destinations.add(to);
  }

  for (let row = 0; row < 8; row += 1) {
    for (let col = 0; col < 8; col += 1) {
      board[row][col] = null;
      identityBoard[row][col] = null;
      pieceIdBoard[row][col] = null;
    }
  }

  const retainedMetadata = {};
  for (const [from, to] of assignments) {
    const piece = original.get(from);
    const [row, col] = coordinates(to);
    board[row][col] = piece.code;
    identityBoard[row][col] = structuredClone(piece.identity);
    pieceIdBoard[row][col] = piece.instanceId;
    retainedMetadata[piece.instanceId] = structuredClone(piece.metadata);

    if (piece.metadata.typeOverride === 'big-bishop') {
      retainedMetadata[piece.instanceId].attributes.largeAnchor = 'd4';
      retainedMetadata[piece.instanceId].attributes.largeFootprint = ['d4', 'e4', 'd3', 'e3'];
      retainedMetadata[piece.instanceId].attributes.largeMissingCells = [];
    }
  }

  if (!statusesBySquare || typeof statusesBySquare !== 'object' || Array.isArray(statusesBySquare)) {
    throw new TypeError('statusesBySquare must map fixture squares to status arrays.');
  }
  for (const [square, statuses] of Object.entries(statusesBySquare)) {
    if (!Array.isArray(statuses) || statuses.some(status => typeof status !== 'string')) {
      throw new TypeError(`Statuses for ${square} must be an array of strings.`);
    }
    const [row, col] = coordinates(square);
    const identity = identityBoard[row][col];
    if (!identity?.instanceId || !retainedMetadata[identity.instanceId]) {
      throw new Error(`No retained fixture piece exists at status target ${square}.`);
    }
    retainedMetadata[identity.instanceId].statuses = [...new Set([
      ...(retainedMetadata[identity.instanceId].statuses ?? []),
      ...statuses
    ])];
  }

  for (const instanceId of Object.keys(pieces)) delete pieces[instanceId];
  Object.assign(pieces, retainedMetadata);

  if (installation) {
    const [row, col] = coordinates(installation.square);
    if (typeof installation.kind !== 'string' || installation.kind.length === 0) {
      throw new TypeError('An installation requires a source-schema kind.');
    }
    snapshot.game.cardState.board.installations[row][col].push({
      installationId: `bi1_${'B'.repeat(43)}`,
      kind: installation.kind,
      owner: null,
      sourceCardInstanceId: null,
      statuses: ['active'],
      attributes: {}
    });
  }

  return restoreV19LocalSession(snapshot, { now: fixedBigBishopNow });
}
