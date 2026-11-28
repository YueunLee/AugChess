import test from 'node:test';
import assert from 'node:assert/strict';
import {
  CARD_CATALOG_V19, CARD_CATALOG_V19_METADATA, CARD_CATEGORIES,
  CARD_RARITIES, cardRarityLabel, resolveCardRarity, searchCards
} from '../src/catalog.js';

const byId = new Map(CARD_CATALOG_V19.map(card => [card.id, card]));
const countBy = (items, selector) => items.reduce((counts, item) => {
  const key = selector(item); counts[key] = (counts[key] ?? 0) + 1; return counts;
}, {});

test('current site V19 catalog contains 281 unique card IDs', () => {
  assert.equal(CARD_CATALOG_V19.length, 281);
  assert.equal(new Set(CARD_CATALOG_V19.map(card => card.id)).size, 281);
  assert.equal(CARD_CATALOG_V19_METADATA.uniqueIds, 281);
  assert.equal(CARD_CATALOG_V19_METADATA.catalogHash, 'Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY');
});

test('enabled and disabled card counts match the current site catalog', () => {
  assert.equal(CARD_CATALOG_V19.filter(card => card.enabled !== false).length, 272);
  assert.equal(CARD_CATALOG_V19.filter(card => card.enabled === false).length, 9);
  assert.equal(CARD_CATALOG_V19_METADATA.enabled, 272);
  assert.equal(CARD_CATALOG_V19_METADATA.disabled, 9);
});

test('PIECE is merged into MIDDLE in the current source catalog', () => {
  assert.deepEqual(CARD_CATEGORIES, ['OPENING', 'MIDDLE', 'END', 'RULE']);
  assert.deepEqual(countBy(CARD_CATALOG_V19, card => card.draftCategory), {
    RULE: 27, MIDDLE: 140, OPENING: 47, END: 67
  });
  assert.equal(CARD_CATALOG_V19.some(card => card.draftCategory === 'PIECE'), false);
  assert.equal(CARD_CATALOG_V19_METADATA.byDraftCategory.MIDDLE.total, 140);
});

test('current names and source descriptions include the November card updates', () => {
  assert.equal(byId.get('amazon').name, '아마존');
  assert.equal(byId.get('alekhine-machine-gun').name, '알레킨의 머신건');
  assert.equal(byId.get('slime')?.name, '슬라임');
  assert.equal(byId.get('summon-colossus').name, '메가체스트론');
  assert.equal(byId.get('judgment').name, '레드카드');
  assert.equal(byId.get('citadel').name, '성채');
  assert.equal(byId.get('omega-chesstron').name, '오메가체스트론');
  assert.equal(byId.get('hook').name, '구행');
  assert.equal(byId.get('hook').activation, 'PASSIVE');
  assert.equal(byId.get('reformation').name, '몬시뇰');
  assert.equal(byId.get('reformation').draftCategory, 'MIDDLE');
  assert.ok(byId.get('amazon').description.includes('나이트 하나를 희생'));
});

test('November 10 source rules and rarity changes are present verbatim in the V19 catalog', () => {
  assert.equal(byId.get('trojan-horse').turnPolicy, 'END_TURN');
  assert.equal(byId.get('false-start').rarity, 'epic');
  assert.match(byId.get('antichess').description, /4수 연속/u);
  assert.equal(byId.get('barricade').selection.choiceRequired, true);
  assert.match(byId.get('barricade').description, /가로 3칸/u);
  assert.match(byId.get('socialism').description, /다음 내 턴부터/u);
  assert.equal(byId.get('hook').activation, 'PASSIVE');
  assert.equal(byId.get('hook').rarity, 'epic');
  assert.equal(byId.get('reformation').rarity, 'rare');
  assert.equal(byId.get('reformation').draftCategory, 'MIDDLE');
  assert.equal(byId.get('summon-colossus').enabled, true);
  assert.equal(byId.get('judgment').enabled, true);
  assert.equal(byId.get('omega-chesstron').description.includes('6수 뒤'), true);
  assert.equal(byId.get('bombardment').description.includes('2수 뒤'), true);
});

test('rarity is resolved by the site cardRarity rule, not rendered as a rating', () => {
  assert.deepEqual(CARD_RARITIES, ['common', 'rare', 'epic', 'legendary']);
  const counts = countBy(CARD_CATALOG_V19, card => resolveCardRarity(card) ?? 'NONE');
  assert.deepEqual(counts, { NONE: 27, common: 103, rare: 71, epic: 63, legendary: 17 });
  assert.equal(resolveCardRarity(byId.get('acceleration')), null, 'RULE cards do not receive a rarity');
  assert.equal(resolveCardRarity(byId.get('hook')), 'epic', 'explicit rarity overrides a legendary fallback ID');
  assert.equal(resolveCardRarity(byId.get('summon-colossus')), 'legendary');
  assert.equal(resolveCardRarity(byId.get('citadel')), 'common');
  assert.equal(resolveCardRarity(byId.get('trojan-horse')), 'rare');
  assert.equal(cardRarityLabel(byId.get('summon-colossus')), 'LEGEND');
  assert.equal(cardRarityLabel(byId.get('acceleration')), null);
});

test('search filters by Korean name, category, availability, and resolved rarity', () => {
  assert.ok(searchCards({ query: '아마존' }).some(card => card.id === 'amazon'));
  assert.ok(searchCards({ category: 'MIDDLE' }).every(card => card.draftCategory === 'MIDDLE' && card.enabled !== false));
  assert.equal(searchCards({ category: 'PIECE', enabledOnly: false }).length, 0);
  assert.equal(searchCards({ rarity: 'legendary' }).every(card => resolveCardRarity(card) === 'legendary'), true);
  assert.equal(searchCards({ rarity: 'NONE', enabledOnly: false }).every(card => card.draftCategory === 'RULE'), true);
  assert.ok(searchCards({ enabledOnly: false }).some(card => card.id === 'beacon'));
  assert.ok(!searchCards({ query: '신호기' }).some(card => card.id === 'beacon'));
});
