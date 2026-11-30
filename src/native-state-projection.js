function parseNativeEffectAttributes(raw) {
  if (typeof raw !== 'string' || !raw) return {};
  try {
    const value = JSON.parse(raw);
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch { return {}; }
}

export function parseNativeGlobalEffect(raw) {
  const value = String(raw ?? '');
  const marker = value.indexOf(':attrs=');
  const prefix = marker < 0 ? value : value.slice(0, marker);
  const sourceMarker = prefix.indexOf(':source=');
  return {
    kind: sourceMarker < 0 ? prefix : prefix.slice(0, sourceMarker),
    sourceCardInstanceId: sourceMarker < 0 ? null : (prefix.slice(sourceMarker + 8) || null),
    attributes: marker < 0 ? {} : parseNativeEffectAttributes(value.slice(marker + 7)),
  };
}

export function parseNativeColorEffect(raw) {
  const value = String(raw ?? '');
  const first = value.indexOf(':');
  const second = first < 0 ? -1 : value.indexOf(':', first + 1);
  if (first < 0 || second < 0) return null;
  return {
    color: value.slice(0, first),
    kind: value.slice(first + 1, second),
    attributes: parseNativeEffectAttributes(value.slice(second + 1)),
  };
}

export function nativeTurnCounts(fen) {
  const tokens = String(fen ?? '').split(/\s+/u);
  const fullmoveNumber = Math.max(1, Number(tokens[5]) || 1);
  const turn = tokens[1] === 'b' ? 'black' : 'white';
  return {
    turn,
    fullmoveNumber,
    moveCount: (fullmoveNumber - 1) * 2 + (turn === 'black' ? 1 : 0),
    turnsTaken: {
      white: fullmoveNumber - 1 + (turn === 'black' ? 1 : 0),
      black: fullmoveNumber - 1,
    },
  };
}

export function createNativeVisualContext(snapshot, projectPiece = piece => piece) {
  const {turn, fullmoveNumber, moveCount, turnsTaken} = nativeTurnCounts(snapshot?.fen);
  const pieces = {};
  const identityBoard = Array.from({length:8}, () => Array(8).fill(null));
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      const piece = snapshot?.board?.[row]?.[col];
      if (!piece?.id) continue;
      const metadata = projectPiece(piece);
      pieces[piece.id] = metadata;
      identityBoard[row][col] = {instanceId: piece.id, moved: Boolean(piece.moved)};
    }
  }
  const colors = {white: [], black: []};
  for (const raw of snapshot?.colorEffects ?? []) {
    const effect = parseNativeColorEffect(raw);
    if (effect && Object.hasOwn(colors, effect.color)) colors[effect.color].push(effect);
  }
  return {
    id: snapshot?.sessionId,
    moveCount,
    position: {turn, fullmoveNumber, board: snapshot?.board},
    pieceIdentity: {board: identityBoard},
    viewerColor: (snapshot?.viewer ?? snapshot?.currentPlayer) === 1 ? 'black' : 'white',
    cardState: {
      profile: {catalogHash: snapshot?.catalogHash ?? ''},
      pieces,
      turnsTaken,
      inventories: {
        white: (snapshot?.cards ?? []).filter(card => card.color === 'white'),
        black: (snapshot?.cards ?? []).filter(card => card.color === 'black'),
      },
      effects: {
        global: (snapshot?.globalEffects ?? []).map(parseNativeGlobalEffect),
        colors,
      },
    },
  };
}
