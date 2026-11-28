import test from 'node:test';
import assert from 'node:assert/strict';
import { createV19LocalSession } from '../src/v19-session.js';
import { nextV19SessionDeadline, advanceV19SessionDeadlines } from '../src/session-deadlines.js';

const seed = byte => Buffer.alloc(32, byte).toString('base64url');
const gameId = byte => `30000000-0000-4000-8000-${String(byte + 1).padStart(12, '0')}`;
const fixedNow = () => 0;

async function createGrandFixture(seedByte, desiredCardId) {
  const session = await createV19LocalSession({
    gameId: `10000000-0000-4000-8000-${String(seedByte + 1).padStart(12, '0')}`,
    configurationOptions: { mode: 'grand' },
    seed: seed(seedByte),
    atMs: 0,
    now: fixedNow
  });
  while (session.status === 'DRAFTING') {
    const actor = session.game.cardState.draft.pickingColor;
    const offer = session.draftChoices(actor);
    const desired = offer.choices.find(choice => choice.cardId === desiredCardId);
    const result = await session.pickDraft(actor, offer.offerId, (desired ?? offer.choices[0]).choiceId, { atMs: 0 });
    assert.equal(result.ok, true);
  }
  if (session.game.position.turn === 'white') {
    const board = session.game.position.board;
    let committed = false;
    for (let row = 0; row < 8 && !committed; row++) {
      for (let col = 0; col < 8 && !committed; col++) {
        if (board[row][col]?.[0] !== 'w') continue;
        const from = `${'abcdefgh'[col]}${8 - row}`;
        const query = session.listMoves('white', from);
        if (query.ok && query.allowed.length) {
          const move = await session.dispatch('white', query.allowed[0].intent, { atMs: 0 });
          assert.equal(move.ok, true);
          committed = true;
        }
      }
    }
    assert.equal(committed, true);
  }
  return session;
}

test('Normal draft without a configured deadline does not schedule a timeout', async () => {
  const session = await createV19LocalSession({
    gameId: '30000000-0000-4000-8000-000000000100',
    configurationOptions: { mode: 'normal' },
    seed: seed(100), atMs: 0, now: fixedNow
  });
  assert.equal(session.status, 'DRAFTING');
  assert.equal(nextV19SessionDeadline(session), null);
});

test('Grand draft exposes the source-defined session deadline', async () => {
  const session = await createV19LocalSession({
    gameId: '30000000-0000-4000-8000-000000000101',
    configurationOptions: { mode: 'grand' },
    seed: seed(101), atMs: 0, now: fixedNow
  });
  assert.equal(session.status, 'DRAFTING');
  assert.equal(nextV19SessionDeadline(session), 20_000);
  const before = await advanceV19SessionDeadlines(session, 19_999);
  assert.equal(before.changed, false);
  assert.equal(session.status, 'DRAFTING');
});

test('source-managed Trolley response deadline resolves through the UI scheduler helper', async () => {
  const session = await createGrandFixture(12, 'trolley');
  const trolley = session.game.cardState.inventories.black.find(card => card.cardId === 'trolley');
  assert.ok(trolley);
  const played = await session.dispatchCardWithoutTargets('black', trolley.cardInstanceId, { atMs: 0 });
  assert.equal(played.ok, true);
  const [window] = session.responseChoices('white');
  assert.ok(window);
  assert.equal(nextV19SessionDeadline(session), 20_000);

  const before = await advanceV19SessionDeadlines(session, 19_999);
  assert.equal(before.changed, false);
  assert.equal(session.responseChoices('white').length, 1);

  const expired = await advanceV19SessionDeadlines(session, 20_000);
  assert.equal(expired.changed, true);
  assert.equal(session.responseChoices('white').length, 0);
  assert.equal(nextV19SessionDeadline(session), null);
});
