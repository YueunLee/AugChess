import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, stat} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import cards from '../src/data/card-catalog-v19.json' with {type:'json'};
import {
  getAssetRecordByPath,
  getAssetUrl,
  getCardImageUrl,
  getChameleonEyeUrl,
  getIconUrl,
  getExtraAssetUrl,
  getOriginalAssetManifest,
  getPieceImageUrl
} from '../src/asset-resolver.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const manifest = getOriginalAssetManifest();
const hash = data => createHash('sha256').update(data).digest('hex');

async function localAsset(relativePath) {
  const fullPath = path.join(ROOT, relativePath);
  const bytes = await readFile(fullPath);
  return {fullPath, bytes};
}

test('UI-02 manifest contains all implementation payload assets without archived screenshots', () => {
  assert.equal(manifest.summary.payloadAssetCount, 587);
  assert.equal(manifest.assets.some(item => item.category === 'ui-screenshot'), false);
  assert.equal(manifest.summary.catalogCardCount, 281);
  assert.equal(manifest.summary.catalogCardsMapped, 281);
  assert.deepEqual(manifest.summary.catalogCardIdsWithoutSourceResolver, []);
  assert.deepEqual(manifest.summary.mappedCatalogCardFilesMissing, []);
});

test('UI-02 every manifest local path exists and its SHA-256 matches copied bytes', async () => {
  assert.equal(manifest.summary.allLocalPathsExistAndHashesMatch, true);
  for (const item of manifest.assets) {
    assert.ok(item.localPath, `${item.assetId} has no local path`);
    const {bytes} = await localAsset(item.localPath);
    assert.equal(bytes.byteLength, item.bytes, `${item.assetId} byte size mismatch`);
    assert.equal(hash(bytes), item.sha256, `${item.assetId} SHA-256 mismatch`);
    assert.ok(['FOUND_AND_MAPPED','FOUND_BUT_UNMAPPED','EXTRA_UNUSED','REFERENCED_BUT_MISSING','AMBIGUOUS','INVALID_FILE'].includes(item.mappingStatus));
  }
});

test('UI-02 all Korean V19 catalog cards resolve through the original source mapping', async () => {
  const cardMap = manifest.resolvers.cardImageById;
  assert.equal(Object.keys(cardMap).length, 325);
  for (const card of cards) {
    const relativePath = cardMap[card.id];
    assert.ok(relativePath, `missing original image mapping for ${card.id}`);
    assert.equal(relativePath.startsWith('assets/cardimages/'), true);
    const filename = path.basename(relativePath);
    const rec = manifest.assets.find(item => item.category === 'card-image' && item.originalFilename === filename);
    assert.ok(rec, `manifest has no image record for ${card.id} -> ${filename}`);
    assert.equal(rec.mappingStatus, 'FOUND_AND_MAPPED');
    assert.equal(getCardImageUrl(card.id), new URL(relativePath, new URL('../', import.meta.url)).href);
  }
  assert.ok(cards.some(card => /[가-힣]/u.test(card.name)), 'Korean catalog names should remain present');
});

test('UI-02 all original white/black/neutral piece resolver entries are local', () => {
  const pieceMap = manifest.resolvers.pieceImageByColorAndType;
  assert.deepEqual(Object.fromEntries(Object.entries(pieceMap).map(([k,v]) => [k,Object.keys(v).length])), {white:89,black:90,neutral:8});
  for (const [color, byType] of Object.entries(pieceMap)) {
    for (const [type, relativePath] of Object.entries(byType)) {
      assert.ok(relativePath.startsWith('assets/'));
      assert.ok(getPieceImageUrl(color, type));
      assert.ok(manifest.assets.some(item => item.localPath === relativePath && item.mappingStatus === 'FOUND_AND_MAPPED'));
    }
  }
  assert.equal(getPieceImageUrl('white', '__unknown_piece__'), null);
});

test('UI-02 original special overlays and all Vite UI icon modules are mapped separately', () => {
  assert.equal(Object.keys(manifest.resolvers.chameleonEyeByType).length, 13);
  assert.equal(Object.keys(manifest.resolvers.iconByName).length, 20);
  assert.equal(Object.keys(manifest.resolvers.extraAssetByRole).length, 16);
  for (const url of Object.values(manifest.resolvers.chameleonEyeByType)) assert.ok(url.startsWith('assets/pieces/'));
  for (const url of Object.values(manifest.resolvers.iconByName)) assert.ok(url.startsWith('assets/icons/'));
  assert.ok(getChameleonEyeUrl('default'));
  assert.ok(getChameleonEyeUrl('not-in-source-map'));
  assert.ok(getIconUrl('game-style-normal'));
  for (const role of Object.keys(manifest.resolvers.extraAssetByRole)) assert.ok(getExtraAssetUrl(role));
  assert.ok(getExtraAssetUrl('chaosModeGuideImage'));
  assert.equal(getIconUrl('not-in-source-map'), null);
  assert.ok(getAssetUrl('card-image:default.svg'));
  assert.ok(getAssetRecordByPath('assets/cardimages/default.svg'));
});

test('UI-02 runtime resolver constructs only project-local asset URLs', () => {
  const urls = [getCardImageUrl(cards[0].id), getPieceImageUrl('white','king'), getIconUrl('game-style-normal'), getChameleonEyeUrl('default')];
  for (const value of urls) {
    assert.ok(value);
    const url = new URL(value);
    assert.equal(url.protocol, 'file:');
    assert.equal(url.pathname.includes('/assets/'), true);
  }
  assert.equal(manifest.summary.mappingStatusCounts.FOUND_AND_MAPPED, 569);
  assert.equal(manifest.summary.mappingStatusCounts.FOUND_BUT_UNMAPPED, 12);
  assert.equal(manifest.summary.mappingStatusCounts.EXTRA_UNUSED, 7);
  assert.equal(manifest.summary.mappingStatusCounts.REFERENCED_BUT_MISSING ?? 0, 0);
  assert.equal(manifest.summary.mappingStatusCounts.AMBIGUOUS ?? 0, 0);
  assert.equal(manifest.summary.mappingStatusCounts.INVALID_FILE ?? 0, 0);
});
