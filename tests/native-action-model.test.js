import test from 'node:test';
import assert from 'node:assert/strict';

import {
  actionData,
  cardSelectionProjection,
  moveOptionCoversSquare,
  moveOptionsFromOrigin,
  parseNativeAction,
} from '../src/native-action-model.js';

test('parses ordinary, promotion and special Native move action strings', () => {
  assert.deepEqual(parseNativeAction('e2e4'), {
    kind: 'move', from: 'e2', to: 'e4', promotion: null,
    promotionType: null, special: [], selectable: true, targetSquares: ['e4'],
  });
  assert.equal(parseNativeAction('e7e8q').promotion, 'q');
  const typed = parseNativeAction('a7a8=amazon:field-promotion:final-weapon');
  assert.equal(typed.promotionType, 'amazon');
  assert.deepEqual(typed.special, ['field-promotion', 'final-weapon']);
  const protectedHit = parseNativeAction('c3d5:protection-hit');
  assert.equal(protectedHit.selectable, false);
});

test('parses Native card action targets and explicit choice suffixes', () => {
  const cardInstanceId = 'ci1_' + 'A'.repeat(43);
  const parsed = parseNativeAction(
    'card_action:barricade:' + cardInstanceId + ':c4,d4:choice=horizontal'
  );
  assert.equal(parsed.kind, 'card');
  assert.equal(parsed.cardId, 'barricade');
  assert.equal(parsed.cardInstanceId, cardInstanceId);
  assert.deepEqual(parsed.squares, ['c4', 'd4']);
  assert.equal(parsed.choice, 'horizontal');
  assert.deepEqual(parseNativeAction('card_action:taboo:' + cardInstanceId + ':').squares, []);
});

test('move selection maps all legal landing footprint cells to the same Native action', () => {
  const actions = [
    { action: 'b3b8:big-rook', kind: 'move', from: 'b3', to: 'b8',
      targetSquares: ['b8', 'c8', 'b7', 'c7'], selectable: true },
    { action: 'b3b6:big-rook', kind: 'move', from: 'b3', to: 'b6',
      targetSquares: ['b6', 'c6', 'b5', 'c5'], selectable: true },
    { action: 'b3b5:protection-hit', kind: 'move', from: 'b3', to: 'b5',
      targetSquares: ['b5'], selectable: false },
    { action: 'c3d5', kind: 'move', from: 'c3', to: 'd5', targetSquares: ['d5'] },
  ];
  const selected = moveOptionsFromOrigin(actions, 'b3');
  assert.equal(selected.length, 2);
  assert.equal(selected[0].action, 'b3b8:big-rook');
  assert.equal(moveOptionCoversSquare(selected[0], 'c7'), true);
  assert.equal(moveOptionCoversSquare(selected[0], 'd7'), false);
  assert.equal(moveOptionsFromOrigin(actions, 'c3').length, 1);
});

test('card selection projection reveals only legal next squares and finish choices', () => {
  const candidates = [
    { action: 'card_action:chain:x:a1,b2', squares: ['a1', 'b2'], choice: null },
    { action: 'card_action:chain:x:a1,c2', squares: ['a1', 'c2'], choice: null },
    { action: 'card_action:chain:x:d1,e2', squares: ['d1', 'e2'], choice: null },
  ];
  const initial = cardSelectionProjection(candidates, []);
  assert.deepEqual(initial.nextTargets.sort(), ['a1', 'd1']);
  assert.equal(initial.complete.length, 0);

  const afterFirstTarget = cardSelectionProjection(candidates, ['a1']);
  assert.deepEqual(afterFirstTarget.nextTargets.sort(), ['b2', 'c2']);
  assert.equal(afterFirstTarget.complete.length, 0);

  const complete = cardSelectionProjection(candidates, ['a1', 'b2']);
  assert.equal(complete.viable.length, 1);
  assert.equal(complete.complete.length, 1);
  assert.deepEqual(complete.nextTargets, []);

  assert.equal(actionData({ action: 'a2a4' }).kind, 'move');
});


test('choice-required card selection chooses a direction before exposing board target squares', () => {
  const candidates = [
    { action: 'card_action:barricade:x:c4:choice=horizontal', squares: ['c4'], choice: 'horizontal' },
    { action: 'card_action:barricade:x:d4:choice=horizontal', squares: ['d4'], choice: 'horizontal' },
    { action: 'card_action:barricade:x:c4:choice=vertical', squares: ['c4'], choice: 'vertical' },
    { action: 'card_action:barricade:x:c5:choice=vertical', squares: ['c5'], choice: 'vertical' },
  ];
  const prompt = cardSelectionProjection(candidates, [], null);
  assert.deepEqual(prompt.nextTargets.sort(), ['c4', 'd4', 'c4', 'c5'].sort());

  const horizontal = cardSelectionProjection(candidates, [], 'horizontal');
  assert.deepEqual(horizontal.nextTargets.sort(), ['c4', 'd4']);
  const vertical = cardSelectionProjection(candidates, [], 'vertical');
  assert.deepEqual(vertical.nextTargets.sort(), ['c4', 'c5']);

  const completed = cardSelectionProjection(candidates, ['c4'], 'horizontal');
  assert.equal(completed.complete.length, 1);
  assert.equal(completed.complete[0].choice, 'horizontal');
});
