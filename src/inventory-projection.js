import {resolveCardRarity, cardRarityLabel} from './catalog.js';

const OWNERS = Object.freeze(['white', 'black']);
const OWNER_LABELS = Object.freeze({ white: '백', black: '흑' });

/**
 * Builds the local inventory view directly from the authoritative V19 session.
 * This is a display/action-availability projection only; it never mutates state
 * and never duplicates card ownership or lifecycle in a local store.
 */
export function projectInventory(session, game, catalogById) {
  if (!session || !game || !(catalogById instanceof Map)) {
    throw new TypeError('INVALID_INVENTORY_PROJECTION_INPUT');
  }

  const responsePending = OWNERS.some(owner => session.responseChoices(owner).length > 0);
  const activeGame = session.status === 'ACTIVE';
  const currentTurn = game.position?.turn ?? null;

  return OWNERS.map(owner => {
    const cards = game.cardState?.inventories?.[owner] ?? [];
    const entries = cards.map(item => {
      const card = catalogById.get(item.cardId) ?? null;
      const usesRemaining = item.usesRemaining;
      const hasRemainingUse = Number.isSafeInteger(usesRemaining) && usesRemaining > 0;
      const pendingNextTurn = item.attributes?.draftNextTurnPending === true;
      const ownerTurn = owner === currentTurn;
      const availableInSourceState = item.status === 'AVAILABLE' && hasRemainingUse && !pendingNextTurn;
      const isActiveCard = card?.activation === 'ACTIVE' && card?.playTiming === 'OWN_TURN';
      const canUse = activeGame && ownerTurn && availableInSourceState && isActiveCard && !responsePending;
      const usesLabel = usesRemaining === null
        ? '횟수 제한 없음'
        : Number.isSafeInteger(usesRemaining)
          ? `남은 사용 ${usesRemaining}`
          : '사용 횟수 정보 없음';

      let unavailableReason = null;
      if (!activeGame) unavailableReason = '게임 진행 중이 아님';
      else if (!ownerTurn) unavailableReason = '현재 차례가 아님';
      else if (item.status !== 'AVAILABLE') unavailableReason = `카드 상태: ${item.status ?? 'UNKNOWN'}`;
      else if (!hasRemainingUse) unavailableReason = '남은 사용 횟수 없음';
      else if (pendingNextTurn) unavailableReason = '다음 턴부터 사용 가능';
      else if (!isActiveCard) unavailableReason = '직접 발동하는 액티브 카드가 아님';
      else if (responsePending) unavailableReason = '상대 카드 응답 대기 중';

      return Object.freeze({
        owner,
        ownerLabel: OWNER_LABELS[owner],
        cardId: item.cardId,
        cardInstanceId: item.cardInstanceId,
        name: card?.name ?? item.cardId,
        description: card?.description ?? item.cardId,
        rarity: card ? resolveCardRarity(card) : null,
        rarityLabel: card ? cardRarityLabel(card) : null,
        status: item.status ?? 'UNKNOWN',
        usesRemaining,
        usesLabel,
        activation: card?.activation ?? null,
        playTiming: card?.playTiming ?? null,
        acquiredPhase: item.acquiredPhase ?? null,
        pendingNextTurn,
        ownerTurn,
        responsePending,
        canUse,
        unavailableReason
      });
    });
    return Object.freeze({ owner, ownerLabel: OWNER_LABELS[owner], responsePending, cards: Object.freeze(entries) });
  });
}
