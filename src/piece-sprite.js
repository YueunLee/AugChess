import {getPieceImageUrl} from './asset-resolver.js';

const BOARD_CODE_TO_TYPE = Object.freeze({
  K: 'king',
  Q: 'queen',
  R: 'rook',
  B: 'bishop',
  N: 'knight',
  P: 'pawn'
});

// These exceptional aliases are taken from the original V19 renderer and the
// local engine's CANONICAL_TYPE_TO_UI / CHESS_N_POW_30_TYPE_ALIASES maps.
const CANONICAL_TO_SOURCE_KEY = Object.freeze({
  'berolina-pawn': 'berolinaPawn',
  'colossus-core': 'core',
  'transmission-tower': 'transmissionTower',
  'revolving-door': 'revolvingDoor',
  'don-quixote': 'donQuixote',
  'prime-minister': 'primeMinister',
  'standard-bearer': 'standardBearer',
  'checker-king': 'checkerKing',
  'baby-bear': 'babyBear',
  'big-rook': 'bigRook',
  'big-bishop': 'bigBishop',
  'royal-knight': 'royalKnight',
  'shotgun-king': 'shotgunKing',
  'siege-ram': 'siegeRam',
  'magic-girl': 'magicGirl',
  'dark-wizard': 'darkWizard',
  alibaba: 'eagle',
  unicorn: 'pegasus',
  'log-rolling': 'logRolling',
  'windmill-bishop': 'windmillBishop',
  'windmill-rook': 'windmillRook'
});

function asSourceKey(type) {
  const value = String(type ?? '').trim();
  if (!value) return null;
  if (Object.hasOwn(CANONICAL_TO_SOURCE_KEY, value)) return CANONICAL_TO_SOURCE_KEY[value];
  return value.replace(/-([a-z])/gu, (_, letter) => letter.toUpperCase());
}

function canonicalPieceType(piece, boardCode) {
  const override = piece?.typeOverride;
  const rawOverride = typeof override === 'string'
    ? override
    : override && typeof override === 'object'
      ? (override.type ?? override.id ?? override.name)
      : null;
  if (typeof rawOverride === 'string' && rawOverride.trim()) return rawOverride.trim();
  if (typeof piece?.baseType === 'string' && piece.baseType) return piece.baseType;
  const code = typeof boardCode === 'string' ? boardCode : '';
  return BOARD_CODE_TO_TYPE[code[1]] ?? null;
}

/**
 * Resolve a board piece to the original PIECE_FILES key.
 * The displayName field is deliberately excluded: it is presentation text,
 * not a stable type identifier.
 */
export function resolvePieceSpriteType(piece, boardCode) {
  const canonical = canonicalPieceType(piece, boardCode);
  if (!canonical) return null;

  const attributes = piece?.attributes ?? {};
  if (attributes.omegaChesstron === true || piece?.omegaChesstron === true) return 'omegaChesstron';
  if (canonical === 'log' && attributes.logDir) return 'logRolling';
  if (canonical === 'windmill') {
    return attributes.windmillMode === 'rook' ? 'windmillRook' : 'windmillBishop';
  }
  if (canonical === 'beacon' && attributes.beaconActivation) return 'beaconActive';
  return asSourceKey(canonical);
}

/** Resolve the canonical piece type to a local copy of the original sprite. */
export function resolvePieceSprite(piece, boardCode, color) {
  const spriteType = resolvePieceSpriteType(piece, boardCode);
  if (!spriteType) return {spriteType: null, spriteUrl: null};
  const pieceColor = color ?? piece?.color ?? (boardCode?.[0] === 'b' ? 'black' : 'white');
  return {spriteType, spriteUrl: getPieceImageUrl(pieceColor, spriteType)};
}
