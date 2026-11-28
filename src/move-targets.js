/**
 * UI selection policy for authoritative V19 move-query entries.
 * A protection-hit is a turn-consuming no-capture resolution in the source
 * rules engine. It remains part of engine query/history semantics, but the
 * board UI must not offer it as an attack destination.
 */
export function isSelectableMove(move) {
  return move?.inspection?.kind !== 'protection-hit'
    && move?.presentation?.protectionHit !== true;
}

export function selectableMovesFromQuery(query) {
  if (query?.ok !== true || !Array.isArray(query.allowed)) return [];
  return query.allowed.filter(isSelectableMove);
}

function asSquare(value) {
  if (typeof value === 'string' && /^[a-h][1-8]$/.test(value)) return value;
  if (value && Number.isInteger(value.row) && Number.isInteger(value.col)
    && value.row >= 0 && value.row < 8 && value.col >= 0 && value.col < 8) {
    return `${'abcdefgh'[value.col]}${8 - value.row}`;
  }
  return null;
}

function squareCollection(values) {
  if (!Array.isArray(values)) return [];
  return values.map(asSquare).filter(Boolean);
}

/** All destination cells which the source game treats as part of a move. */
export function moveTargetSquares(move) {
  const values = [
    ...squareCollection(move?.presentation?.footprint),
    ...squareCollection(move?.inspection?.footprint),
    ...squareCollection(move?.presentation?.captureSquares),
    ...squareCollection(move?.inspection?.captures?.map(capture => capture?.square)),
    ...squareCollection(move?.presentation?.displayCells),
    ...squareCollection(move?.inspection?.displayCells),
    ...squareCollection(move?.presentation?.highlightCells),
    ...squareCollection(move?.inspection?.highlightCells),
  ];
  if (!values.length) {
    const destination = asSquare(move?.intent?.payload?.to)
      ?? asSquare(move?.presentation?.destination)
      ?? asSquare(move?.inspection?.destination)
      ?? asSquare(move?.presentation);
    if (destination) values.push(destination);
  }
  return [...new Set(values)];
}

/** Match a physical board cell against an entire large-piece move footprint. */
export function moveCoversSquare(move, square) {
  const target = asSquare(square);
  if (!target) return false;
  return moveTargetSquares(move).includes(target);
}

/** Capture cells are kept distinct from the rest of a large-piece landing area. */
export function moveCapturesSquare(move, square) {
  const target = asSquare(square);
  if (!target) return false;
  const captures = [
    ...squareCollection(move?.presentation?.captureSquares),
    ...squareCollection(move?.inspection?.captures?.map(capture => capture?.square)),
  ];
  if (captures.length) return captures.includes(target);
  const destination = asSquare(move?.intent?.payload?.to)
    ?? asSquare(move?.inspection?.destination)
    ?? asSquare(move?.presentation?.destination);
  return destination === target && (move?.presentation?.capture === true
    || move?.inspection?.captures?.length > 0);
}

/**
 * Resolve a click on any cell of a multi-cell piece to the source engine's
 * storage/selection anchor. The returned piece is the authoritative V19
 * metadata object, not a reconstructed board piece.
 */
export function findLargePieceAtSquare(game, square) {
  const target = asSquare(square);
  if (!target) return null;
  const [file, rank] = [target[0], Number(target[1])];
  const row = 8 - rank;
  const col = 'abcdefgh'.indexOf(file);
  const id = game?.pieceIdentity?.board?.[row]?.[col]?.instanceId;
  const pieces = game?.cardState?.pieces ?? {};
  const candidates = id && pieces[id]
    ? [[id, pieces[id]], ...Object.entries(pieces).filter(([otherId]) => otherId !== id)]
    : Object.entries(pieces);
  for (const [instanceId, piece] of candidates) {
    const attributes = piece?.attributes ?? piece ?? {};
    const footprint = Array.isArray(attributes.largeFootprint) ? attributes.largeFootprint : [];
    if (!footprint.includes(target)) continue;
    const anchor = asSquare(attributes.largeAnchor) ?? asSquare(footprint[0]);
    if (anchor) return { instanceId, piece, anchor };
  }
  return null;
}
