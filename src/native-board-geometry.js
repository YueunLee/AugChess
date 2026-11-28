const LARGE_PIECE_SPANS = new Map([
  ['big-rook', 2], ['big-bishop', 2], ['colossus', 2], ['omega-chesstron', 3],
]);

export function parseNativeSquare(square) {
  if (!/^[a-h][1-8]$/.test(square || '')) return null;
  return { row: 8 - Number(square[1]), col: 'abcdefgh'.indexOf(square[0]) };
}

export function nativeLargePieceDescriptor(piece, storageSquare = piece?.square) {
  const span = LARGE_PIECE_SPANS.get(String(piece?.type || ''));
  if (!span) return null;
  const attrs = piece.attributes || {};
  const anchorSquare = attrs.largeAnchor || storageSquare;
  const anchor = parseNativeSquare(anchorSquare);
  if (!anchor) return null;
  const footprint = String(attrs.footprint || '')
    .split(',').map(value => value.trim()).filter(value => /^[a-h][1-8]$/.test(value));
  const missing = String(attrs.missing || '').split(',')
    .map(value => value.trim()).filter(value => value !== '').map(Number)
    .filter(value => Number.isInteger(value) && value >= 0 && value < span * span);
  return { piece, storageSquare, anchorSquare, anchor, span, footprint, missing };
}

export function findNativeLargePieceAt(snapshot, square) {
  const target = parseNativeSquare(square);
  if (!target) return null;
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 8; col++) {
      const piece = snapshot.board[row]?.[col];
      if (!piece) continue;
      const storageSquare = `${'abcdefgh'[col]}${8-row}`;
      const descriptor = nativeLargePieceDescriptor(piece, storageSquare);
      if (!descriptor) continue;
      if (descriptor.footprint.includes(square)) return descriptor;
      if (!descriptor.footprint.length) {
        const { anchor, span, missing } = descriptor;
        const dr = target.row - anchor.row;
        const dc = target.col - anchor.col;
        if (dr >= 0 && dr < span && dc >= 0 && dc < span && !missing.includes(dr * span + dc)) return descriptor;
      }
    }
  }
  return null;
}
