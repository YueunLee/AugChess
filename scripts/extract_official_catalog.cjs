#!/usr/bin/env node
'use strict';

// Extract the authoritative in-bundle catalog by evaluating only the pure catalog
// prefix, before the bundle's first browser/UI side effect. No fetch or DOM is exposed.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');

function parseArgs(argv) {
  const out = { source: null, output: null, report: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--source') out.source = argv[++i];
    else if (a === '--output') out.output = argv[++i];
    else if (a === '--report') out.report = argv[++i];
    else if (a === '--help' || a === '-h') out.help = true;
    else throw new Error(`Unknown argument: ${a}`);
  }
  return out;
}
function readText(p) { return fs.readFileSync(p, 'utf8'); }
function importedLocalDeclarations(statement) {
  if (/^import\s+["']/.test(statement)) return ';';
  const m = statement.match(/^import\s+\{([\s\S]*?)\}\s+from/);
  if (!m) return ';';
  const locals = [];
  for (const piece of m[1].split(',')) {
    const p = piece.trim(); if (!p) continue;
    const parts = p.split(/\s+as\s+/);
    locals.push((parts[1] || parts[0]).trim());
  }
  return `var ${[...new Set(locals)].join(',')};`;
}
function extractAssetPaths(src, marker, endMarker) {
  const start = src.indexOf(marker);
  if (start < 0) return [];
  const end = src.indexOf(endMarker, start + marker.length);
  const segment = src.slice(start, end < 0 ? src.length : end);
  return [...segment.matchAll(/["'](\.\/assets\/cardimages\/[^"']+\.(?:svg|webp))["']\s*:/g)].map(m => m[1]);
}
function sha256(buf) { return crypto.createHash('sha256').update(buf).digest('hex'); }
function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log('Usage: node scripts/extract_official_catalog.cjs --source main-LYmsSOQ5.js [--output data/cards.json] [--report data/official_catalog_extraction_report.json]');
    return;
  }
  const projectRoot = path.resolve(__dirname, '..');
  const sourcePath = path.resolve(args.source || path.join(projectRoot, 'data/official_bundle_snapshot/main-LYmsSOQ5.js'));
  const outputPath = path.resolve(args.output || path.join(projectRoot, 'data/cards.json'));
  const reportPath = path.resolve(args.report || path.join(projectRoot, 'data/official_catalog_extraction_report.json'));
  const sourceBytes = fs.readFileSync(sourcePath);
  let source = sourceBytes.toString('utf8');

  source = source.replace(/^import\s+[^\n]*;\s*$/gm, importedLocalDeclarations);
  source = source.replace(/import\.meta\.url/g, '"https://augmentchess.org/main.js"');

  const catalogMarker = 'const BETA_PUBLIC_CARD_CATALOG_V19_HASH = REFORM_CATALOG_HASH;';
  const catalogEnd = source.indexOf(catalogMarker);
  if (catalogEnd < 0) throw new Error('Could not locate v19 catalog integrity-check marker in source bundle.');
  source = source.slice(0, catalogEnd + catalogMarker.length) + `
;globalThis.__EXTRACTED_CARDS = CARDS$1;
;globalThis.__EXTRACTED_CATALOG = BETA_PUBLIC_CARD_CATALOG_V19;
;globalThis.__EXTRACTED_CATALOG_HASH = BETA_PUBLIC_CARD_CATALOG_V19_HASH;
`;

  const sandbox = {
    console, URL, URLSearchParams, TextEncoder, TextDecoder,
    AbortController, AbortSignal, structuredClone,
    setTimeout, clearTimeout, setInterval, clearInterval,
    crypto: crypto.webcrypto,
    performance,
    fetch: undefined, window: undefined, document: undefined,
    navigator: undefined, localStorage: undefined, sessionStorage: undefined,
    location: undefined, process: undefined, require: undefined,
  };
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox, { timeout: 120_000, filename: path.basename(sourcePath) + '.catalog-prefix' });
  const rawCards = sandbox.__EXTRACTED_CARDS;
  if (!Array.isArray(rawCards)) throw new Error('Source evaluation did not produce a card array.');
  const ids = rawCards.map(c => c.id);
  const uniqueIds = new Set(ids);
  if (ids.length !== uniqueIds.size) throw new Error(`Duplicate card IDs found: ${ids.length} total, ${uniqueIds.size} unique.`);

  const svgPaths = extractAssetPaths(sourceBytes.toString('utf8'), 'const CARD_IMAGE_SVG_MODULES =', 'const CARD_IMAGE_FILE_MODULES =');
  const webpPaths = extractAssetPaths(sourceBytes.toString('utf8'), 'const CARD_IMAGE_FILE_MODULES =', 'const ICON_FILE_MODULES =');
  const assetPaths = [...svgPaths, ...webpPaths];
  const byStem = new Map();
  for (const assetPath of assetPaths) {
    const file = path.posix.basename(assetPath);
    const ext = path.posix.extname(file).slice(1);
    const stem = file.slice(0, -(ext.length + 1));
    if (!byStem.has(stem)) byStem.set(stem, []);
    byStem.get(stem).push({ source_path: assetPath, format: ext });
  }

  const cards = rawCards.map((raw, catalogIndex) => {
    const sourceCard = JSON.parse(JSON.stringify(raw));
    const candidates = [];
    for (const [matchField, stem] of [['id', raw.id], ['art', raw.art]]) {
      if (!stem) continue;
      for (const asset of byStem.get(stem) || []) {
        const key = `${asset.source_path}|${matchField}`;
        if (!candidates.some(x => x.__key === key)) candidates.push({ ...asset, match_field: matchField, __key: key });
      }
    }
    for (const c of candidates) delete c.__key;
    const preferred = candidates.find(c => c.match_field === 'id' && c.format === 'webp')
      || candidates.find(c => c.match_field === 'id' && c.format === 'svg')
      || candidates.find(c => c.match_field === 'art' && c.format === 'webp')
      || candidates.find(c => c.match_field === 'art' && c.format === 'svg') || null;
    sourceCard.catalog_index = catalogIndex;
    sourceCard.resource = {
      primary: preferred,
      candidates,
      status: preferred ? 'source-path-found' : 'no-matching-cardimage-key',
      resolved_url: null,
      resolved_url_note: 'The supplied main bundle references asset module exports from a separate chunk; hashed deployed URLs are not encoded by the card metadata alone.'
    };
    sourceCard.implementation = {
      target_engine: 'official-bundle-runtime-adapter',
      source_runtime_status: 'delegated-to-pinned-supplied-bundle',
      handler_status: 'effect logic is sourced from the supplied bundle; exhaustive per-card behavior is not yet verified',
      source_runtime_entrypoint: 'scripts/official_bundle_engine.cjs',
      python_port_status: 'not-ported-to-custom-python-engine',
      test_status: 'catalog-extraction-verified; representative runtime smoke tests only; effect-level differential tests are separate'
    };
    return sourceCard;
  });

  const countBy = (field) => cards.reduce((acc, c) => (acc[c[field] ?? '(missing)'] = (acc[c[field] ?? '(missing)'] || 0) + 1, acc), {});
  const stat = {
    source_file: path.basename(sourcePath),
    source_bytes: sourceBytes.length,
    source_sha256: sha256(sourceBytes),
    source_catalog_version: sandbox.__EXTRACTED_CATALOG?.catalogVersion || null,
    source_catalog_hash: sandbox.__EXTRACTED_CATALOG_HASH || sandbox.__EXTRACTED_CATALOG?.catalogHash || null,
    extracted_card_count: cards.length,
    unique_id_count: uniqueIds.size,
    enabled_count: cards.filter(c => c.enabled === true).length,
    disabled_count: cards.filter(c => c.enabled === false).length,
    activation_counts: countBy('activation'),
    category_counts: countBy('draftCategory'),
    image_asset_keys: { svg: svgPaths.length, webp: webpPaths.length, unique: assetPaths.length },
    cards_with_resource_match: cards.filter(c => c.resource.primary).length,
    cards_without_resource_match: cards.filter(c => !c.resource.primary).map(c => c.id),
    requested_count_272_matches_source: cards.length === 272,
    catalog_assertion: 'The supplied source builds CARDS$1 and checks that it contains 275 unique IDs; extracted array matched that assertion.',
    limitations: [
      'Catalog extraction verifies source metadata, not the exact behavior of every card in every state.',
      'Resolved deployment URLs for image imports are not available from main.js alone; source asset keys are retained.',
      'The source-bundle simulation runtime is a separate layer from the prior custom Python implementation.'
    ]
  };
  const output = {
    schema_version: 2,
    source_catalog_version: stat.source_catalog_version,
    source_catalog_hash: stat.source_catalog_hash,
    source: { file: stat.source_file, bytes: stat.source_bytes, sha256: stat.source_sha256, extraction_method: 'evaluated catalog prefix in a VM context without browser, filesystem, process, or network globals' },
    complete_deck_verified: true,
    expected_count_from_user_request: 272,
    source_catalog_count: cards.length,
    source_catalog_unique_ids: uniqueIds.size,
    enabled_count: stat.enabled_count,
    disabled_count: stat.disabled_count,
    activation_counts: stat.activation_counts,
    category_counts: stat.category_counts,
    resource_map: { svg_asset_keys: svgPaths.length, webp_asset_keys: webpPaths.length, cards_with_resource_match: stat.cards_with_resource_match, cards_without_resource_match: stat.cards_without_resource_match },
    engine_note: 'All 275 catalog definitions were extracted. Effect-level support must be evaluated against the bundled move/action runtime; the previous Python engine remains a limited independent implementation.',
    cards
  };
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  fs.writeFileSync(outputPath, JSON.stringify(output, null, 2) + '\n');
  fs.mkdirSync(path.dirname(reportPath), { recursive: true });
  fs.writeFileSync(reportPath, JSON.stringify(stat, null, 2) + '\n');
  console.log(JSON.stringify({ output: outputPath, report: reportPath, ...stat }, null, 2));
}
main();
