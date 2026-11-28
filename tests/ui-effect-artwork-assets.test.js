import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, existsSync} from 'node:fs';
import {resolve, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const FILES = [
  'barrier-honeycomb-UlrJAAlp.svg',
  'frontline-hex-6RuBCo3J.svg',
  'counterattack-outward-Dq52Ksey.svg',
  'grudge-mark-CkxjBvqS.svg',
  'severance-icon-vNRE2vGo.svg',
  'empty-lunchbox-aura-B7oeXyAA.svg'
];
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

test('all six exact source effect SVGs are installed, parseable, and free of active embedded content', () => {
  for (const name of FILES) {
    const path = resolve(ROOT, 'assets', name);
    assert.ok(existsSync(path), `missing ${path}`);
    const text = readFileSync(path, 'utf8');
    assert.match(text, /^\s*<svg\b/u, `${name} must be an SVG document`);
    assert.match(text, /viewBox=/u, `${name} must declare a viewBox`);
    assert.doesNotMatch(text, /<\s*(?:script|foreignObject)\b/iu, `${name} must not embed executable/foreign content`);
    assert.doesNotMatch(text, /(?:href|xlink:href)\s*=\s*["']https?:/iu, `${name} must not load a remote resource`);
  }
});

test('source parity CSS points each visible effect to its exact uploaded SVG', () => {
  const css = readFileSync(resolve(ROOT, 'src/original-piece-visuals.css'), 'utf8');
  for (const name of FILES) {
    assert.ok(css.includes(`url("/assets/${name}")`), `CSS does not reference ${name}`);
  }
  assert.doesNotMatch(css, /Offline fallbacks for six board-effect SVGs/u);
  assert.doesNotMatch(css, /repeating-linear-gradient\(60deg,transparent 0 8px/u);
  assert.doesNotMatch(css, /background-image:linear-gradient\(135deg,transparent 37%,rgba\(173,36,92/u);
});

test('the runtime asset manifest records the six supplemental board-effect assets with matching hashes', () => {
  const manifest = JSON.parse(readFileSync(resolve(ROOT, 'src/asset-manifest.json'), 'utf8'));
  const records = manifest.assets.filter(item => item.category === 'board-effect-artwork');
  assert.equal(records.length, FILES.length);
  for (const name of FILES) {
    const record = records.find(item => item.originalFilename === name);
    assert.ok(record, `manifest record missing for ${name}`);
    const bytes = readFileSync(resolve(ROOT, record.localPath));
    assert.equal(record.sha256, sha256(bytes), `${name} hash mismatch`);
    assert.ok(record.usageRoles.includes('boardEffectOverlay'));
    assert.equal(record.mappingStatus, 'FOUND_AND_MAPPED');
  }
  assert.equal(manifest.summary.assetRecordCount, manifest.assets.length);
  assert.equal(manifest.summary.categoryCounts['board-effect-artwork'], FILES.length);
  assert.equal(manifest.summary.allLocalPathsExistAndHashesMatch, true);
});
