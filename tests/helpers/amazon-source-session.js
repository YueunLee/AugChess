import fs from 'node:fs';
import { createV19LocalSession } from '../../src/v19-session.js';

const behavior = JSON.parse(fs.readFileSync(new URL('../../src/data/variant-piece-behavior-fixtures-v19.json', import.meta.url), 'utf8'));
export const amazonFixture = behavior.fixtures.find(item => item.cardId === 'amazon');
export const fixedNow = () => 0;

export async function createAmazonSession() {
  if (!amazonFixture) throw new Error('The deterministic Amazon fixture is missing.');
  const session = await createV19LocalSession({
    gameId: amazonFixture.gameId,
    configurationOptions: { mode: 'grand' },
    seed: Buffer.alloc(32, amazonFixture.seedByte).toString('base64url'),
    atMs: 0,
    now: fixedNow
  });
  for (const expected of amazonFixture.draftSelections) {
    const actor = session.game.cardState.draft.pickingColor;
    if (actor !== expected.actor) throw new Error(`Unexpected draft actor for Amazon fixture: ${actor}`);
    const offer = session.draftChoices(actor);
    const choice = offer.choices.find(item => item.cardId === expected.cardId);
    if (!choice) throw new Error(`Deterministic draft offer is missing ${expected.cardId}.`);
    const picked = await session.pickDraft(actor, offer.offerId, choice.choiceId, { atMs: 0 });
    if (!picked.ok) throw new Error(`Draft pick failed for ${expected.cardId}: ${picked.code}`);
  }
  if (session.status !== 'ACTIVE') throw new Error('Amazon fixture did not enter ACTIVE state.');
  return session;
}

export async function playSourceMove(session, actor, from, to) {
  const query = session.listMoves(actor, from);
  if (!query.ok) throw new Error(`${actor} move query from ${from} failed: ${query.code}`);
  const found = query.allowed.find(item => item.intent.payload.to === to);
  if (!found) throw new Error(`Source-authorized move ${actor} ${from}-${to} is unavailable.`);
  const result = await session.dispatch(actor, found.intent, { atMs: 0 });
  if (!result.ok) throw new Error(`Source dispatch ${actor} ${from}-${to} failed: ${result.code}`);
  return result;
}

export async function activateAmazon(session) {
  await playSourceMove(session, 'white', 'a2', 'a4');
  const card = session.game.cardState.inventories.black.find(item => item.cardId === 'amazon');
  if (!card || card.status !== 'AVAILABLE') throw new Error('Black Amazon card is not available.');
  const squares = amazonFixture.selectedSquares;
  let query = session.listCardTargets('black', card.cardInstanceId, []);
  if (!query.ok || !query.squares.includes(squares[0])) throw new Error('Amazon first target is not source-authorized.');
  query = session.listCardTargets('black', card.cardInstanceId, [squares[0]]);
  if (!query.ok || !query.squares.includes(squares[1])) throw new Error('Amazon second target is not source-authorized.');
  query = session.listCardTargets('black', card.cardInstanceId, squares);
  if (!query.ok || query.complete !== true) throw new Error('Amazon card selection did not complete.');
  const result = await session.dispatchCardSelection('black', query, squares, null, { atMs: 0 });
  if (!result.ok || result.resolution?.appliedEffect !== 'amazon') throw new Error(`Amazon card dispatch failed: ${result.code}`);
  const amazonId = session.game.pieceIdentity.board[0][3]?.instanceId;
  if (!amazonId || session.game.cardState.pieces[amazonId]?.typeOverride !== 'amazon') throw new Error('Amazon identity was not transformed at d8.');
  return amazonId;
}

export async function prepareAmazonCapturePosition(session) {
  const amazonId = await activateAmazon(session);
  for (const [actor, from, to] of [
    ['black', 'a7', 'a6'], ['white', 'e2', 'e4'],
    ['black', 'a6', 'a5'], ['white', 'e4', 'e5'],
    ['black', 'h7', 'h6'], ['white', 'e5', 'e6']
  ]) await playSourceMove(session, actor, from, to);
  if (session.game.position.turn !== 'black') throw new Error('Amazon owner is not to move in prepared position.');
  const capturedId = session.game.pieceIdentity.board[2][4]?.instanceId;
  if (!capturedId || session.game.position.board[2][4] !== 'wP') throw new Error('White pawn did not reach the e6 capture target.');
  return { amazonId, capturedId };
}
