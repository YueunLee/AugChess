import test from 'node:test';
import assert from 'node:assert/strict';
import { CARD_CATALOG_V19 } from '../src/catalog.js';
import { projectInventory } from '../src/inventory-projection.js';
import { createGameConfiguration, createV19LocalSession, restoreV19LocalSession } from '../src/v19-session.js';
import { createDefaultEditorSetup } from '../src/board-editor.js';

const catalogById = new Map(CARD_CATALOG_V19.map(card => [card.id, card]));
const fixedNow = () => 0;
const normalGameId = '00000000-0000-4000-8000-000000000001';

/**
 * Use editor-presets rather than seeded random drafts: catalog balance changes
 * are allowed to change draft offers, but must not make projection tests flaky.
 */
async function createInventorySession({ whiteCards = [], blackCards = [], gameStyle = 'normal', gameId = normalGameId } = {}) {
  const setup = createDefaultEditorSetup();
  setup.gameStyle = gameStyle;
  setup.decks = { white: [...whiteCards], black: [...blackCards] };
  const configuration = await createGameConfiguration({ mode: 'editor', editorSetup: setup });
  return createV19LocalSession({
    gameId,
    configuration,
    seed: Buffer.alloc(32, 7).toString('base64url'),
    atMs: 0,
    now: fixedNow
  });
}

async function createNormalInventorySession() {
  return createInventorySession({ whiteCards: ['mistake-card'], blackCards: ['clockwork'] });
}

async function createGrandFixture(_seedByte, desiredCardId) {
  const cardsByTest = {
    'apprentice-knights': { whiteCards: ['apprentice-knights'], blackCards: [], gameStyle: 'grand' },
    trolley: { whiteCards: ['royal-command'], blackCards: ['trolley'], gameStyle: 'grand' }
  };
  const fixture = cardsByTest[desiredCardId];
  assert.ok(fixture, `No deterministic inventory fixture for ${desiredCardId}`);
  return createInventorySession({ ...fixture, gameId: `10000000-0000-4000-8000-${desiredCardId === 'trolley' ? '000000000012' : '000000000009'}` });
}

async function playAnyMove(session, actor) {
  const board = session.game.position.board;
  for (let row = 0; row < 8; row += 1) {
    for (let col = 0; col < 8; col += 1) {
      const code = board[row][col];
      if (code?.[0] !== (actor === 'white' ? 'w' : 'b')) continue;
      const from = `${'abcdefgh'[col]}${8 - row}`;
      const query = session.listMoves(actor, from);
      if (!query.ok || !query.allowed.length) continue;
      const result = await session.dispatch(actor, query.allowed[0].intent, { atMs: 0 });
      assert.equal(result.ok, true, result.code);
      return;
    }
  }
  assert.fail(`No legal move found for ${actor}`);
}

function ownerView(session, color) {
  return projectInventory(session, session.game, catalogById).find(group => group.owner === color);
}

test('Inventory projection derives ownership, original Korean names, status, uses, and timing from V19 state', async () => {
  const session = await createNormalInventorySession();
  const white = ownerView(session, 'white');
  const black = ownerView(session, 'black');
  assert.equal(white.ownerLabel, '백');
  assert.equal(black.ownerLabel, '흑');
  assert.equal(white.cards.length, 1);
  assert.equal(black.cards.length, 1);

  const mistake = white.cards[0];
  assert.equal(mistake.cardId, 'mistake-card');
  assert.equal(mistake.name, '실수');
  assert.equal(mistake.status, 'AVAILABLE');
  assert.equal(mistake.usesRemaining, 1);
  assert.equal(mistake.usesLabel, '남은 사용 1');
  assert.equal(mistake.activation, 'ACTIVE');
  assert.equal(mistake.playTiming, 'OWN_TURN');
  assert.equal(mistake.canUse, true);

  const clockwork = black.cards[0];
  assert.equal(clockwork.cardId, 'clockwork');
  assert.equal(clockwork.name, catalogById.get('clockwork').name);
  assert.equal(clockwork.status, 'AVAILABLE');
  assert.equal(clockwork.usesRemaining, 1);
  assert.equal(clockwork.canUse, false, 'black card is not usable while white owns the turn');
  assert.equal(clockwork.unavailableReason, '현재 차례가 아님');
});

test('Inventory projection updates after activation, snapshot restore, and undo without a duplicate inventory store', async () => {
  const session = await createNormalInventorySession();
  const before = ownerView(session, 'white').cards[0];
  const beforeSnapshot = session.snapshot();
  const restored = await restoreV19LocalSession(beforeSnapshot, { now: fixedNow });
  assert.deepEqual(projectInventory(restored, restored.game, catalogById), projectInventory(session, session.game, catalogById));

  const owned = restored.game.cardState.inventories.white.find(item => item.cardId === 'mistake-card');
  const used = await restored.dispatchCardWithoutTargets('white', owned.cardInstanceId, { atMs: 0 });
  assert.equal(used.ok, true);
  const consumed = ownerView(restored, 'white').cards[0];
  assert.equal(consumed.status, 'CONSUMED');
  assert.equal(consumed.usesRemaining, 0);
  assert.equal(consumed.usesLabel, '남은 사용 0');
  assert.equal(consumed.canUse, false);

  const undone = await restored.undo(0);
  assert.equal(undone.ok, true);
  const afterUndo = ownerView(restored, 'white').cards[0];
  assert.deepEqual(afterUndo, before);
  assert.equal(restored.game.cardState.inventories.white[0].status, 'AVAILABLE');
});

test('Inventory availability follows the source active turn and is recalculated after a legal turn change', async () => {
  const session = await createNormalInventorySession();
  assert.equal(ownerView(session, 'black').cards[0].canUse, false);
  const move = session.listMoves('white', 'e2').allowed.find(item => item.intent?.payload?.to === 'e4');
  assert.ok(move);
  const committed = await session.dispatch('white', move.intent, { expectedRevision: session.revision, atMs: 0 });
  assert.equal(committed.ok, true);

  assert.equal(session.game.position.turn, 'black');
  assert.equal(ownerView(session, 'white').cards[0].canUse, false);
  const blackCard = ownerView(session, 'black').cards[0];
  assert.equal(blackCard.canUse, true, 'black active card becomes usable on the source-defined black turn');
});

test('Passive acquisition is shown as APPLIED and is never exposed as a manual active use', async () => {
  const session = await createGrandFixture(9, 'apprentice-knights');
  const passive = ownerView(session, 'white').cards.find(entry => entry.cardId === 'apprentice-knights');
  assert.ok(passive);
  assert.equal(passive.name, '견습 기사단');
  assert.equal(passive.status, 'APPLIED');
  assert.equal(passive.usesRemaining, null);
  assert.equal(passive.usesLabel, '횟수 제한 없음');
  assert.equal(passive.activation, 'PASSIVE');
  assert.equal(passive.playTiming, 'ON_ACQUIRE');
  assert.equal(passive.canUse, false);
});

test('Pending response Trolley response disables otherwise-available active inventory until resolution', async () => {
  const session = await createGrandFixture(12, 'trolley');
  if (session.game.position.turn === 'white') await playAnyMove(session, 'white');
  assert.equal(session.game.position.turn, 'black');
  const blackInventory = session.game.cardState.inventories.black;
  const trolley = blackInventory.find(item => item.cardId === 'trolley');
  assert.ok(trolley);
  const played = await session.dispatchCardWithoutTargets('black', trolley.cardInstanceId, { atMs: 0 });
  assert.equal(played.ok, true);
  assert.equal(session.responseChoices('white').length, 1);

  const duringResponse = ownerView(session, 'white');
  assert.ok(duringResponse.responsePending);
  const stillAvailable = duringResponse.cards.find(entry => entry.cardId === 'royal-command');
  assert.ok(stillAvailable);
  assert.equal(stillAvailable.status, 'AVAILABLE');
  assert.equal(stillAvailable.usesRemaining, 1);
  assert.equal(stillAvailable.canUse, false);
  assert.equal(stillAvailable.unavailableReason, '상대 카드 응답 대기 중');

  const [window] = session.responseChoices('white');
  const response = await session.dispatchCardResponse('white', window, 'remove_left', { atMs: 1 });
  assert.equal(response.ok, true);
  const afterResponse = ownerView(session, 'white');
  assert.equal(afterResponse.responsePending, false);
  assert.equal(afterResponse.cards.find(entry => entry.cardId === 'royal-command').canUse, true);
});
