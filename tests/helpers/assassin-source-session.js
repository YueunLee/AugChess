import fs from 'node:fs';
import { createV19LocalSession } from '../../src/v19-session.js';
import { playSourceMove } from './amazon-source-session.js';

const behavior = JSON.parse(fs.readFileSync(new URL('../../src/data/variant-piece-current-fixtures-v19.json', import.meta.url), 'utf8'));
export const assassinFixture = behavior.fixtures.find(item => item.cardId === 'assassin');
export const fixedAssassinNow = () => 0;

export async function createAssassinSession() {
  if (!assassinFixture) throw new Error('The deterministic Assassin fixture is missing.');
  const session = await createV19LocalSession({
    gameId: assassinFixture.gameId,
    configurationOptions: { mode: 'grand' },
    seed: Buffer.alloc(32, assassinFixture.seedByte).toString('base64url'),
    atMs: 0,
    now: fixedAssassinNow
  });
  for (const expected of assassinFixture.draftSelections) {
    const actor = session.game.cardState.draft.pickingColor;
    if (actor !== expected.actor) throw new Error(`Unexpected draft actor for Assassin fixture: ${actor}`);
    const offer = session.draftChoices(actor);
    const choice = offer.choices.find(item => item.cardId === expected.cardId);
    if (!choice) throw new Error(`Deterministic draft offer is missing ${expected.cardId}.`);
    const picked = await session.pickDraft(actor, offer.offerId, choice.choiceId, { atMs: 0 });
    if (!picked.ok) throw new Error(`Draft pick failed for ${expected.cardId}: ${picked.code}`);
  }
  if (session.status !== 'ACTIVE') throw new Error('Assassin fixture did not enter ACTIVE state.');
  return session;
}

export async function activateAssassin(session) {
  await playSourceMove(session, 'white', 'a2', 'a4');
  await playSourceMove(session, 'black', 'a7', 'a5');
  await playSourceMove(session, 'white', 'h2', 'h4');
  const card = session.game.cardState.inventories.black.find(item => item.cardId === 'assassin');
  if (!card || card.status !== 'AVAILABLE') throw new Error('Black Assassin card is not available.');
  const square = assassinFixture.selectedSquares[0];
  const query = session.listCardTargets('black', card.cardInstanceId, []);
  if (!query.ok || !query.squares.includes(square)) throw new Error('Assassin target is not source-authorized.');
  const complete = await session.dispatchCardSelection('black', query, [square], null, { atMs: 0 });
  if (!complete.ok || complete.resolution?.appliedEffect !== 'assassin') throw new Error(`Assassin dispatch failed: ${complete.code}`);
  const [file, rank] = square;
  const row = 8 - Number(rank), col = file.charCodeAt(0) - 97;
  const identity = session.game.pieceIdentity.board[row][col]?.instanceId;
  if (!identity || session.game.cardState.pieces[identity]?.typeOverride !== 'assassin') throw new Error(`The piece on ${square} was not transformed into an Assassin.`);
  return identity;
}
