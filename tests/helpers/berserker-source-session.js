import fs from 'node:fs';
import { createV19LocalSession, restoreV19LocalSession } from '../../src/v19-session.js';

const behavior = JSON.parse(fs.readFileSync(new URL('../../src/data/variant-piece-behavior-fixtures-v19.json', import.meta.url), 'utf8'));
export const berserkerFixture = behavior.fixtures.find(item => item.cardId === 'berserker');
export const fixedBerserkerNow = () => 0;
const FILES = 'abcdefgh';

function coordinates(square) {
  if (typeof square !== 'string' || !/^[a-h][1-8]$/.test(square)) throw new TypeError(`Invalid fixture square: ${square}`);
  return [8 - Number(square[1]), FILES.indexOf(square[0])];
}

function squareName(row, col) {
  return `${FILES[col]}${8 - row}`;
}

export async function createBerserkerSession() {
  if (!berserkerFixture) throw new Error('The deterministic Berserker fixture is missing.');
  const session = await createV19LocalSession({
    gameId: berserkerFixture.gameId,
    configurationOptions: { mode: 'grand' },
    seed: Buffer.alloc(32, berserkerFixture.seedByte).toString('base64url'),
    atMs: 0,
    now: fixedBerserkerNow
  });
  for (const expected of berserkerFixture.draftSelections) {
    const actor = session.game.cardState.draft.pickingColor;
    if (actor !== expected.actor) throw new Error(`Unexpected draft actor for Berserker fixture: ${actor}`);
    const offer = session.draftChoices(actor);
    const choice = offer.choices.find(item => item.cardId === expected.cardId);
    if (!choice) throw new Error(`Deterministic draft offer is missing ${expected.cardId}.`);
    const picked = await session.pickDraft(actor, offer.offerId, choice.choiceId, { atMs: 0 });
    if (!picked.ok) throw new Error(`Berserker fixture draft pick failed for ${expected.cardId}: ${picked.code}`);
  }
  if (session.status !== 'ACTIVE') throw new Error('Berserker fixture did not enter ACTIVE state.');
  const berserker = session.game.pieceIdentity.board[0][7]?.instanceId;
  if (!berserker || session.game.cardState.pieces[berserker]?.typeOverride !== 'berserker') {
    throw new Error('The source Grand fixture did not transform its h8 rook into a Berserker.');
  }
  return session;
}

/**
 * Construct a compact, schema-valid source-session snapshot for movement geometry tests.
 * The seed, draft, Berserker transform, card authority, and move-query implementation
 * all come from the captured V19 source session. Only the board arrangement is shaped
 * so that each source-defined Berserker population tier can be queried deterministically.
 */
export async function createBerserkerMovementSession({ blackPawns, whiteRookSquare, installation = null, advanceFreshness = true }) {
  if (!Array.isArray(blackPawns) || typeof whiteRookSquare !== 'string') {
    throw new TypeError('blackPawns and whiteRookSquare are required for a Berserker movement fixture.');
  }
  const originalSession = await createBerserkerSession();
  const snapshot = originalSession.snapshot();
  // The new compact position has no preceding move records; retain the source game,
  // draft history in the game state, revision, turn counters, and endgame record.
  snapshot.history = [];

  const board = snapshot.game.position.board;
  const identityBoard = snapshot.game.pieceIdentity.board;
  const pieceIdBoard = snapshot.game.cardState.board.pieceIds;
  const pieces = snapshot.game.cardState.pieces;
  const original = new Map();
  for (let row = 0; row < 8; row += 1) {
    for (let col = 0; col < 8; col += 1) {
      const identity = identityBoard[row][col];
      if (!identity?.instanceId) continue;
      original.set(squareName(row, col), {
        instanceId: identity.instanceId,
        code: board[row][col],
        identity,
        metadata: pieces[identity.instanceId]
      });
    }
  }

  const assignments = [
    ['h8', 'd4'], // The source-transformed Berserker.
    ['e8', 'a8'], // Retain the black royal identity away from tested rays.
    ...blackPawns,
    ['e1', 'h1'], // White's royal identity.
    ['a1', whiteRookSquare]
  ];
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
  }
  for (const instanceId of Object.keys(pieces)) delete pieces[instanceId];
  Object.assign(pieces, retainedMetadata);

  if (installation) {
    const [row, col] = coordinates(installation.square);
    snapshot.game.cardState.board.installations[row][col].push({
      installationId: `bi1_${'A'.repeat(43)}`,
      kind: installation.kind,
      owner: null,
      sourceCardInstanceId: null,
      statuses: ['active'],
      attributes: {}
    });
  }

  const session = await restoreV19LocalSession(snapshot, { now: fixedBerserkerNow });
  const whiteKingQuery = session.listMoves('white', 'h1');
  if (!whiteKingQuery.ok) throw new Error(`White fixture move query failed: ${whiteKingQuery.code}`);
  const whiteKingMove = whiteKingQuery.allowed.find(item => item.intent.payload.to === 'h2');
  if (!whiteKingMove) throw new Error('White King cannot make the fixture hand-off move h1-h2.');
  const handoff = await session.dispatch('white', whiteKingMove.intent, { atMs: 0 });
  if (!handoff.ok || session.game.position.turn !== 'black') {
    throw new Error(`Unable to hand off the fixture to Black: ${handoff.code ?? 'unexpected turn'}`);
  }

  if (advanceFreshness === false) {
    const earlyBerserkerId = session.game.pieceIdentity.board[4][3]?.instanceId;
    if (!earlyBerserkerId || session.game.cardState.pieces[earlyBerserkerId]?.typeOverride !== 'berserker') {
      throw new Error('The early Berserker fixture identity was not preserved at d4.');
    }
    return session;
  }

  // The source transformation grants a short no-capture freshness window.
  // Advance two additional legal plies without moving the Berserker so tests
  // can independently inspect ray captures and blocker behavior after expiry.
  const blackKingQuery = session.listMoves('black', 'a8');
  if (!blackKingQuery.ok) throw new Error(`Black royal move query failed: ${blackKingQuery.code}`);
  const blackKingMove = blackKingQuery.allowed.find(item => item.intent.payload.to === 'b8');
  if (!blackKingMove) throw new Error('Black King cannot make the fixture freshness-advance move a8-b8.');
  const blackAdvance = await session.dispatch('black', blackKingMove.intent, { atMs: 0 });
  if (!blackAdvance.ok || session.game.position.turn !== 'white') {
    throw new Error(`Unable to advance the Berserker fixture through Black: ${blackAdvance.code ?? 'unexpected turn'}`);
  }
  const whiteKingFollowup = session.listMoves('white', 'h2');
  if (!whiteKingFollowup.ok) throw new Error(`White royal follow-up query failed: ${whiteKingFollowup.code}`);
  const whiteFollowupMove = whiteKingFollowup.allowed.find(item => item.intent.payload.to === 'h3');
  if (!whiteFollowupMove) throw new Error('White King cannot make the fixture freshness-advance move h2-h3.');
  const whiteAdvance = await session.dispatch('white', whiteFollowupMove.intent, { atMs: 0 });
  if (!whiteAdvance.ok || session.game.position.turn !== 'black') {
    throw new Error(`Unable to advance the Berserker fixture through White: ${whiteAdvance.code ?? 'unexpected turn'}`);
  }

  const berserkerId = session.game.pieceIdentity.board[4][3]?.instanceId;
  if (!berserkerId || session.game.cardState.pieces[berserkerId]?.typeOverride !== 'berserker') {
    throw new Error('The Berserker identity was not preserved at d4.');
  }
  return session;
}
