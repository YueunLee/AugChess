/**
 * Source-compatible clip path for damaged 2x2 Big Rook / Big Bishop bodies.
 * Omega Chesstron is not fractureable and therefore has no missing-cell clip.
 */
export function largeBodyClipPath(piece, flipped = false) {
  const missing = piece?.attributes?.largeMissingCells ?? piece?.largeMissingCells;
  if (!Array.isArray(missing) || missing.length === 0) return '';
  const sourceIndex = missing[0];
  if (!Number.isInteger(sourceIndex) || sourceIndex < 0 || sourceIndex > 3) return '';
  const index = flipped ? 3 - sourceIndex : sourceIndex;
  return [
    'polygon(50% 0,100% 0,100% 100%,0 100%,0 50%,50% 50%)',
    'polygon(0 0,50% 0,50% 50%,100% 50%,100% 100%,0 100%)',
    'polygon(0 0,100% 0,100% 100%,50% 100%,50% 50%,0 50%)',
    'polygon(0 0,100% 0,100% 50%,50% 50%,50% 100%,0 100%)'
  ][index];
}
