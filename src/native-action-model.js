const MOVE_ACTION_RE = /^([a-h][1-8])([a-h][1-8])([qrbn])?(?:=([a-z0-9-]+))?(?::(.+))?$/;

export function parseNativeAction(action) {
  if (typeof action !== 'string') return { kind: 'other' };
  if (action.startsWith('card_action:')) {
    const parts = action.split(':');
    if (parts.length < 4 || parts[0] !== 'card_action') return { kind: 'other' };
    const cardId = parts[1];
    const cardInstanceId = parts[2];
    // Preserve the complete suffix: Array#split with a limit silently drops
    // fields beyond the limit, including the trailing :choice=... field.
    let remainder = parts.slice(3).join(':');
    let choice = null;
    const marker = ':choice=';
    const markerIndex = remainder.lastIndexOf(marker);
    if (markerIndex >= 0) {
      choice = remainder.slice(markerIndex + marker.length);
      remainder = remainder.slice(0, markerIndex);
    }
    return {
      kind: 'card',
      cardId,
      cardInstanceId,
      squares: remainder.split(',').filter(square => /^[a-h][1-8]$/.test(square)),
      choice,
    };
  }

  const match = action.match(MOVE_ACTION_RE);
  if (match) {
    const special = match[5] ? match[5].split(':') : [];
    return {
      kind: 'move',
      from: match[1],
      to: match[2],
      promotion: match[3] || null,
      promotionType: match[4] || null,
      special,
      selectable: !special.includes('protection-hit'),
      targetSquares: [match[2]],
    };
  }
  if (action.startsWith('chance:')) return { kind: 'chance' };
  return { kind: 'other' };
}

export function actionData(option) {
  if (!option || typeof option !== 'object') return parseNativeAction(option);
  return option.kind ? option : { ...parseNativeAction(option.action), ...option };
}

export function moveOptionsFromOrigin(options, origin) {
  if (!origin || !Array.isArray(options)) return [];
  return options.map(actionData).filter(option =>
    option.kind === 'move' && option.selectable !== false && option.from === origin);
}

export function moveOptionCoversSquare(option, square) {
  const targets = Array.isArray(option?.targetSquares) && option.targetSquares.length
    ? option.targetSquares : [option?.to];
  return targets.includes(square);
}

export function cardSelectionProjection(candidates, selectedSquares = [], selectedChoice = null) {
  const viable = (Array.isArray(candidates) ? candidates : []).filter(option =>
    (selectedChoice === null || option.choice === selectedChoice) &&
    selectedSquares.every((square, index) => option.squares?.[index] === square));
  const nextTargets = [...new Set(viable
    .filter(option => option.squares.length > selectedSquares.length)
    .map(option => option.squares[selectedSquares.length]))];
  const complete = viable.filter(option => option.squares.length === selectedSquares.length);
  return { viable, nextTargets, complete };
}
