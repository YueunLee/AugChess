const REVOLVING_DOOR_RING_OFFSETS = Object.freeze([
  [-1, -1], [-1, 0], [-1, 1], [0, 1],
  [1, 1], [1, 0], [1, -1], [0, -1]
]);

const HIGHWAY_DIRECTIONS = Object.freeze([
  [-1, 0, 'north'], [0, 1, 'east'], [1, 0, 'south'], [0, -1, 'west']
]);

const FLIPPED_DIRECTION = Object.freeze({ north: 'south', south: 'north', east: 'west', west: 'east' });
const REVOLVING_DOOR_TYPES = new Set(['revolvingDoor', 'revolving-door']);
const AURA_CLASS_BY_PIECE_TYPE = Object.freeze({
  paladin: 'paladin-aura-area',
  clockwork: 'clockwork-aura-area',
  knightmaster: 'knightmaster-aura-area',
  idol: 'idol-aura-area',
  siren: 'siren-aura-area',
  reaper: 'reaper-aura-area'
});

function inBounds(board, row, col) {
  return Number.isInteger(row) && Number.isInteger(col) &&
    row >= 0 && row < board.length && col >= 0 && col < (board[row]?.length ?? 0);
}

/**
 * Reproduce the original revolvingDoorMarkersAt() helper.
 * A revolving door contributes a marker only when its complete eight-square
 * ring exists on the board; the marker is attached to the source square that
 * moves to the next clockwise square in that ring.
 */
export function resolveRevolvingDoorMarkersAt(board, row, col, flipped = false) {
  if (!Array.isArray(board) || !inBounds(board, row, col)) return [];

  const angles = new Set();
  for (let doorRow = Math.max(0, row - 1); doorRow <= Math.min(board.length - 1, row + 1); doorRow++) {
    const doorRowWidth = board[doorRow]?.length ?? 0;
    for (let doorCol = Math.max(0, col - 1); doorCol <= Math.min(doorRowWidth - 1, col + 1); doorCol++) {
      if (!REVOLVING_DOOR_TYPES.has(board[doorRow]?.[doorCol]?.type)) continue;

      const ring = REVOLVING_DOOR_RING_OFFSETS.map(([dr, dc]) => ({ row: doorRow + dr, col: doorCol + dc }));
      if (ring.some(point => !inBounds(board, point.row, point.col))) continue;

      const fromIndex = ring.findIndex(point => point.row === row && point.col === col);
      if (fromIndex < 0) continue;
      const from = ring[fromIndex];
      const to = ring[(fromIndex + 1) % ring.length];
      const rotation = (Math.atan2(to.row - from.row, to.col - from.col) * 180 / Math.PI + (flipped ? 180 : 0) + 360) % 360;
      angles.add(rotation);
    }
  }
  return [...angles];
}

function normalizeHighwayCell(value) {
  if (typeof value === 'string' && /^[a-h][1-8]$/.test(value)) {
    return `${8 - Number(value[1])},${value.charCodeAt(0) - 97}`;
  }
  if (value && Number.isInteger(Number(value.row)) && Number.isInteger(Number(value.col))) {
    return `${Number(value.row)},${Number(value.col)}`;
  }
  return null;
}

/**
 * Reproduce the original isHighwayTerrainCell()/highwayVisualConnections()
 * calculation. Returns null for a non-road square and an (possibly empty)
 * direction array for a road square. Direction names are already oriented for
 * the displayed board when `flipped` is true.
 */
export function resolveHighwayVisualConnections(state, row, col, rows = 8, cols = 8, flipped = false) {
  if (![row, col, rows, cols].every(Number.isInteger) || row < 0 || row >= rows || col < 0 || col >= cols) return null;

  const highwayCells = new Set((Array.isArray(state?.highwayCells) ? state.highwayCells : [])
    .map(normalizeHighwayCell).filter(Boolean));
  const highway = state?.highway === true;
  const isHighwayCell = (r, c) => r >= 0 && r < rows && c >= 0 && c < cols &&
    (highway && (c === 1 || c === cols - 2) || highwayCells.has(`${r},${c}`));

  if (!isHighwayCell(row, col)) return null;
  const directions = HIGHWAY_DIRECTIONS
    .filter(([dr, dc]) => isHighwayCell(row + dr, col + dc))
    .map(([, , direction]) => direction);
  return flipped ? directions.map(direction => FLIPPED_DIRECTION[direction]) : directions;
}

/** Return source-equivalent aura overlay descriptors for the 8x8 editor. */
export function resolveSimpleEditorAuraOverlays(board, flipped = false) {
  if (!Array.isArray(board) || !board.length) return [];
  const size = board.length;
  const overlays = [];
  for (let row = 0; row < size; row++) {
    for (let col = 0; col < (board[row]?.length ?? 0); col++) {
      const piece = board[row][col];
      const className = AURA_CLASS_BY_PIECE_TYPE[piece?.type];
      if (!piece || !className) continue;

      const displayRow = flipped ? size - row - 1 : row;
      const displayCol = flipped ? size - col - 1 : col;
      const minRow = Math.max(0, displayRow - 1);
      const maxRow = Math.min(size - 1, displayRow + 1);
      const minCol = Math.max(0, displayCol - 1);
      const maxCol = Math.min(size - 1, displayCol + 1);
      overlays.push({
        row, col, className,
        left: minCol * 100 / size,
        top: minRow * 100 / size,
        width: (maxCol - minCol + 1) * 100 / size,
        height: (maxRow - minRow + 1) * 100 / size
      });
    }
  }
  return overlays;
}
