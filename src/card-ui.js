import {getCardImageUrl} from './asset-resolver.js';
import {cardRarityLabel, resolveCardRarity} from './catalog.js';

export const CARD_CATEGORY_LABELS = Object.freeze({
  RULE: '규칙',
  OPENING: '오프닝',
  MIDDLE: '미들게임',
  END: '엔드게임'
});

function textElement(document, tagName, value, className = '') {
  const element = document.createElement(tagName);
  element.textContent = String(value ?? '');
  if (className) element.className = className;
  return element;
}

/**
 * Create an image frame for one catalog card. The source always comes from the
 * local, source-verified card-image manifest; card.art is deliberately ignored.
 */
export function createCardArt(document, card, {variant = 'catalog', loading} = {}) {
  const frame = document.createElement('span');
  frame.className = `card-art-frame card-art-frame--${variant}`;
  frame.dataset.cardArtId = String(card?.id ?? '');

  const image = document.createElement('img');
  image.className = 'card-art-image';
  image.src = getCardImageUrl(card?.id);
  image.alt = '';
  image.draggable = false;
  image.decoding = 'async';
  image.loading = loading ?? (variant === 'draft' || variant === 'detail' ? 'eager' : 'lazy');
  image.dataset.cardArtImage = String(card?.id ?? '');

  const fallback = textElement(document, 'span', '이미지 누락', 'card-art-fallback');
  fallback.hidden = true;
  image.addEventListener('error', () => {
    image.hidden = true;
    fallback.hidden = false;
    frame.dataset.assetState = 'missing';
  }, {once: true});

  frame.append(image, fallback);
  return frame;
}

function categoryLabel(card) {
  return CARD_CATEGORY_LABELS[card?.draftCategory] ?? card?.draftCategory ?? '분류 없음';
}

function rarityBadge(document, card, className = 'card-rarity') {
  const rarity = resolveCardRarity(card);
  if (!rarity) return null;
  const badge = textElement(document, 'span', cardRarityLabel(card), className);
  badge.dataset.rarity = rarity;
  return badge;
}

/** Build the image-backed catalog tile used by the actual catalog list. */
export function createCatalogCardButton(document, card, {selected = false, onSelect} = {}) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = `card-entry${card.enabled === false ? ' disabled' : ''}${selected ? ' selected' : ''}`;
  button.dataset.cardId = card.id;
  button.setAttribute('role', 'listitem');
  button.setAttribute('aria-label', `${card.name} 카드 상세 보기`);
  button.setAttribute('aria-pressed', String(selected));

  button.append(createCardArt(document, card, {variant: 'catalog'}));
  const copy = document.createElement('span');
  copy.className = 'card-entry-copy';
  copy.append(textElement(document, 'strong', card.name, 'card-entry-name'));

  const badges = document.createElement('span');
  badges.className = 'card-entry-badges';
  badges.append(textElement(document, 'span', categoryLabel(card), 'card-phase'));
  badges.append(textElement(document, 'span', card.enabled === false ? '비활성' : '사용 가능', 'card-availability'));
  const rarity = rarityBadge(document, card);
  if (rarity) badges.append(rarity);
  copy.append(badges);
  button.append(copy);
  button.addEventListener('click', () => onSelect?.(card));
  return button;
}

/** Render selected card art and verbatim source catalog text into the detail pane. */
export function renderCardDetail(document, container, card) {
  container.replaceChildren();
  if (!card) {
    container.append(textElement(document, 'p', '카드를 선택하면 원본 이미지와 상세 설명을 확인할 수 있습니다.', 'hint'));
    return;
  }

  const layout = document.createElement('div');
  layout.className = 'card-detail-layout';
  layout.append(createCardArt(document, card, {variant: 'detail'}));

  const copy = document.createElement('div');
  copy.className = 'card-detail-copy';
  copy.append(textElement(document, 'h3', card.name));
  copy.append(textElement(document, 'p', card.description));
  const metadata = [
    card.id,
    categoryLabel(card),
    card.enabled === false ? '비활성' : '사용 가능',
    card.activation,
    card.playTiming,
    cardRarityLabel(card) ? `희귀도 ${cardRarityLabel(card)}` : null,
    `효과: ${card.effect}`
  ].filter(Boolean);
  copy.append(textElement(document, 'p', metadata.join(' · '), 'detail-meta'));
  copy.append(textElement(document, 'p', `선택 방식: ${card.selection.kind} (${card.selection.minSquares}–${card.selection.maxSquares}칸) · 획득 조건: ${card.drawRequirement}`));
  layout.append(copy);
  container.append(layout);
}

/**
 * A Draft offer remains a one-click choice. Its visual content is enriched,
 * but the original choiceId is still passed unchanged to the existing handler.
 */
export function createDraftChoiceButton(document, card, choice, {disabled = false, onPick} = {}) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'draft-card';
  button.disabled = disabled;
  button.dataset.cardId = String(card?.id ?? choice?.cardId ?? '');
  button.dataset.choiceId = String(choice?.choiceId ?? '');
  button.setAttribute('aria-label', `${card?.name ?? choice?.cardId ?? '카드'} 선택`);

  if (card) button.append(createCardArt(document, card, {variant: 'draft'}));
  else button.append(textElement(document, 'span', '이미지 매핑 없음', 'card-art-fallback card-art-fallback--unknown'));

  const copy = document.createElement('span');
  copy.className = 'draft-card-copy';
  copy.append(textElement(document, 'strong', card?.name ?? choice?.cardId ?? '알 수 없는 카드'));
  const category = choice?.attributes?.draftCategory ?? card?.draftCategory;
  if (category) copy.append(textElement(document, 'span', categoryLabel({draftCategory: category}), 'draft-card-category'));
  if (card) {
    const rarity = rarityBadge(document, card, 'draft-card-rarity');
    if (rarity) copy.append(rarity);
  }
  if (card?.description) copy.append(textElement(document, 'small', card.description, 'draft-card-description'));
  button.append(copy);
  button.addEventListener('click', () => onPick?.(choice?.choiceId));
  return button;
}

/** Build an Inventory action button from the read-only engine projection. */
export function createInventoryCardButton(document, entry, {disabled = false, onUse} = {}) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = `inventory-card-use${entry.canUse ? ' can-use' : ' cannot-use'}`;
  button.disabled = disabled || !entry.canUse;
  button.dataset.turnLegal = String(entry.canUse);
  button.dataset.cardId = String(entry.cardId ?? '');
  button.dataset.cardInstanceId = String(entry.cardInstanceId ?? '');
  button.setAttribute('aria-label', `${entry.name} · ${entry.status} · ${entry.canUse ? '사용 가능' : entry.unavailableReason ?? '사용 불가'}`);
  button.title = entry.unavailableReason ? `${entry.description} · ${entry.unavailableReason}` : entry.description;

  const card = {id: entry.cardId, name: entry.name};
  button.append(createCardArt(document, card, {variant: 'inventory'}));
  const copy = document.createElement('span');
  copy.className = 'inventory-card-copy';
  copy.append(textElement(document, 'strong', entry.name));
  copy.append(textElement(document, 'small', `${entry.status} · ${entry.activation ?? '?'} / ${entry.playTiming ?? '?'} · ${entry.usesLabel}`));
  if (entry.rarity) copy.append(textElement(document, 'small', `희귀도 ${entry.rarityLabel ?? entry.rarity.toUpperCase()}`, 'inventory-card-rarity'));
  if (entry.unavailableReason) copy.append(textElement(document, 'small', entry.unavailableReason, 'inventory-card-reason'));
  button.append(copy);
  button.addEventListener('click', () => onUse?.());
  return button;
}

/** Replace the Card Use status line with a local-art identity while retaining
 * its original text prefix (`Korean card name · source description`). */
export function renderCardIdentity(document, container, card, {variant = 'action'} = {}) {
  container.replaceChildren();
  container.classList?.add?.('card-identity');
  const frame = createCardArt(document, card, {variant});
  const label = textElement(document, 'span', `${card?.name ?? card?.id ?? '카드'} · ${card?.description ?? ''}`, 'card-identity-label');
  container.append(frame, label);
}

/** Image-backed card-valued choice (e.g. a source-generated Joker option). */
export function createCardActionChoiceButton(document, card, label, {disabled = false, onSelect} = {}) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'card-action-choice';
  button.disabled = disabled;
  button.dataset.cardId = String(card?.id ?? '');
  if (card) button.append(createCardArt(document, card, {variant: 'choice'}));
  const copy = document.createElement('span');
  copy.className = 'card-action-choice-copy';
  copy.append(textElement(document, 'strong', label ?? card?.name ?? '선택'));
  if (card?.description) button.title = card.description;
  button.append(copy);
  button.addEventListener('click', () => onSelect?.());
  return button;
}

/** A Response window is keyed back to the exact source card instance when that
 * inventory entry is present; no card identity is guessed from window.kind. */
export function createResponseItem(document, actorLabel, window, card, {disabled = false, onChoose} = {}) {
  const item = document.createElement('div');
  item.className = 'response-item';
  item.dataset.windowId = String(window?.windowId ?? '');
  item.dataset.sourceCardInstanceId = String(window?.sourceCardInstanceId ?? '');

  const heading = document.createElement('div');
  heading.className = 'response-item-heading';
  if (card) heading.append(createCardArt(document, card, {variant: 'response'}));
  const copy = document.createElement('span');
  copy.className = 'response-item-copy';
  copy.append(textElement(document, 'strong', `${actorLabel} 응답 필요 · ${card?.name ?? window?.kind ?? '카드 응답'}`));
  if (card?.description) copy.append(textElement(document, 'small', card.description));
  else copy.append(textElement(document, 'small', `원본 응답 유형: ${window?.kind ?? 'UNKNOWN'}`));
  heading.append(copy);
  item.append(heading);
  item.append(textElement(document, 'p', '두 묶음 중 제거할 쪽을 선택하세요.', 'hint'));

  for (const [choice, label] of [['remove_left', '왼쪽 묶음 제거'], ['remove_right', '오른쪽 묶음 제거']]) {
    const button = textElement(document, 'button', label);
    button.type = 'button';
    button.disabled = disabled;
    button.dataset.responseChoice = choice;
    button.addEventListener('click', () => onChoose?.(choice));
    item.append(button);
  }
  return item;
}
