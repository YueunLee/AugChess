import cards from './data/card-catalog-v19.json' with { type: 'json' };
import metadata from './data/card-catalog-v19-meta.json' with { type: 'json' };
import {resolveCardRarityV19} from './engine-v19-source.js';

export const CARD_CATALOG_V19 = Object.freeze(cards.map(card => Object.freeze(card)));
export const CARD_CATALOG_V19_METADATA = Object.freeze(metadata);
export const CARD_CATEGORIES = Object.freeze(['OPENING', 'MIDDLE', 'END', 'RULE']);
export const CARD_RARITIES = Object.freeze(['common', 'rare', 'epic', 'legendary']);
export const CARD_RARITY_LABELS = Object.freeze({common: 'COMMON', rare: 'RARE', epic: 'EPIC', legendary: 'LEGEND'});

/** Resolve rarity with the exact cardRarity implementation shipped by the site. */
export function resolveCardRarity(card) {
  return resolveCardRarityV19(card);
}

export function cardRarityLabel(card) {
  const rarity = resolveCardRarity(card);
  return rarity ? CARD_RARITY_LABELS[rarity] : null;
}

export function searchCards({ query = '', category = 'ALL', rarity = 'ALL', enabledOnly = true } = {}) {
  const normalized = String(query).trim().toLocaleLowerCase('ko-KR');
  return CARD_CATALOG_V19.filter(card => {
    if (enabledOnly && card.enabled === false) return false;
    if (category !== 'ALL' && card.draftCategory !== category) return false;
    const resolvedRarity = resolveCardRarity(card);
    if (rarity === 'NONE' && resolvedRarity !== null) return false;
    if (rarity !== 'ALL' && rarity !== 'NONE' && resolvedRarity !== rarity) return false;
    if (!normalized) return true;
    return [card.name, card.id, card.description, card.effect]
      .some(value => String(value ?? '').toLocaleLowerCase('ko-KR').includes(normalized));
  });
}
