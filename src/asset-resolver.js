import manifest from './asset-manifest.json' with { type: 'json' };

const PROJECT_ROOT = new URL('../', import.meta.url);
const recordsById = new Map(manifest.assets.map(record => [record.assetId, record]));
const recordsByPath = new Map(manifest.assets.filter(record => record.localPath).map(record => [record.localPath, record]));

function localUrl(relativePath) {
  if (typeof relativePath !== 'string' || !relativePath || relativePath.startsWith('/') || relativePath.includes('://')) {
    return null;
  }
  return new URL(relativePath, PROJECT_ROOT).href;
}

/** Resolve a catalog card through the original CARD_IMAGE_FILES map. */
export function getCardImageUrl(cardId) {
  const path = manifest.resolvers.cardImageById[String(cardId ?? '')] ?? 'assets/cardimages/default.svg';
  return localUrl(path);
}

/** Resolve a piece sprite by the exact original PIECE_FILES color/type key. */
export function getPieceImageUrl(color, pieceType) {
  const colorKey = color === 'w' ? 'white' : color === 'b' ? 'black' : color;
  const byType = manifest.resolvers.pieceImageByColorAndType[colorKey];
  const requestedType = String(pieceType ?? '');
  const path = byType?.[requestedType] ?? (requestedType === 'omegaChesstron' && colorKey === 'white' ? 'assets/omega-chesstron-Bk9C397V.png' : null);
  return path ? localUrl(path) : null;
}

/** Resolve one of the original Chameleon eye overlays. */
export function getChameleonEyeUrl(eyeType = 'default') {
  const path = manifest.resolvers.chameleonEyeByType[String(eyeType)] ?? manifest.resolvers.chameleonEyeByType.default;
  return localUrl(path);
}

/** Resolve a known original UI icon by its exact manifest key. */
export function getIconUrl(iconName) {
  const path = manifest.resolvers.iconByName[String(iconName ?? '')];
  return path ? localUrl(path) : null;
}

/** Resolve source-confirmed supporting art that is not a catalog card or board sprite. */
export function getExtraAssetUrl(role) {
  const path = manifest.resolvers.extraAssetByRole[String(role ?? '')];
  return path ? localUrl(path) : null;
}

/** Resolve any manifest record by asset ID; returns null for unknown IDs. */
export function getAssetUrl(assetId) {
  const record = recordsById.get(String(assetId));
  return record?.localPath ? localUrl(record.localPath) : null;
}

export function getAssetRecordByPath(localPath) {
  return recordsByPath.get(String(localPath)) ?? null;
}

export function getOriginalAssetManifest() {
  return manifest;
}
