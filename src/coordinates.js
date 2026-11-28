/** Convert zero-based matrix coordinates to algebraic board notation. */
export function squareName(row, col) {
  if (!Number.isInteger(row) || !Number.isInteger(col) || row < 0 || row > 7 || col < 0 || col > 7) {
    throw new RangeError('INVALID_BOARD_COORDINATE');
  }
  return `${'abcdefgh'[col]}${8 - row}`;
}
