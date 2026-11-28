import fs from 'node:fs';
import { createV19LocalSession } from '../../src/v19-session.js';
import { playSourceMove } from './amazon-source-session.js';

const behavior = JSON.parse(fs.readFileSync(new URL('../../src/data/variant-piece-behavior-fixtures-v19.json', import.meta.url), 'utf8'));
export const archbishopFixture = behavior.fixtures.find(item => item.cardId === 'archbishop');
export const fixedArchbishopNow = () => 0;

export async function createArchbishopSession() {
  if (!archbishopFixture) throw new Error('The deterministic Archbishop fixture is missing.');
  const session = await createV19LocalSession({
    gameId: archbishopFixture.gameId,
    configurationOptions: { mode: 'grand' },
    seed: Buffer.alloc(32, archbishopFixture.seedByte).toString('base64url'),
    atMs: 0,
    now: fixedArchbishopNow
  });
  for (const expected of archbishopFixture.draftSelections) {
    const actor = session.game.cardState.draft.pickingColor;
    if (actor !== expected.actor) throw new Error(`Unexpected draft actor for Archbishop fixture: ${actor}`);
    const offer = session.draftChoices(actor);
    const choice = offer.choices.find(item => item.cardId === expected.cardId);
    if (!choice) throw new Error(`Deterministic draft offer is missing ${expected.cardId}.`);
    const picked = await session.pickDraft(actor, offer.offerId, choice.choiceId, { atMs: 0 });
    if (!picked.ok) throw new Error(`Draft pick failed for ${expected.cardId}: ${picked.code}`);
  }
  if (session.status !== 'ACTIVE') throw new Error('Archbishop fixture did not enter ACTIVE state.');
  return session;
}

export async function activateArchbishop(session) {
  await playSourceMove(session, 'white', 'a2', 'a4');
  const card = session.game.cardState.inventories.black.find(item => item.cardId === 'archbishop');
  if (!card || card.status !== 'AVAILABLE') throw new Error('Black Archbishop card is not available.');
  const squares = archbishopFixture.selectedSquares;
  let query = session.listCardTargets('black', card.cardInstanceId, []);
  if (!query.ok || !query.squares.includes(squares[0])) throw new Error('Archbishop first target is not source-authorized.');
  query = session.listCardTargets('black', card.cardInstanceId, [squares[0]]);
  if (!query.ok || !query.squares.includes(squares[1])) throw new Error('Archbishop second target is not source-authorized.');
  query = session.listCardTargets('black', card.cardInstanceId, squares);
  if (!query.ok || query.complete !== true) throw new Error('Archbishop selection did not complete.');
  const result = await session.dispatchCardSelection('black', query, squares, null, { atMs: 0 });
  if (!result.ok || result.resolution?.appliedEffect !== 'archbishop') throw new Error(`Archbishop dispatch failed: ${result.code}`);
  const identity = session.game.pieceIdentity.board[0][2]?.instanceId;
  if (!identity || session.game.cardState.pieces[identity]?.typeOverride !== 'archbishop') throw new Error('The c8 bishop was not transformed into an Archbishop.');
  return identity;
}
