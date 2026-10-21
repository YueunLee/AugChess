#!/usr/bin/env node
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { createRuntime } = require('./official_bundle_engine.cjs');
const runtime = createRuntime(path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js'));
const cards = runtime.api.sourceCards();
const rows = cards.map((card) => ({
  id: card.id,
  source_catalog: {
    name: card.name,
    effect: card.effect,
    activation: card.activation,
    enabled: card.enabled === true,
    drawRequirement: card.drawRequirement,
    selection: card.selection,
  },
  authority_definition: runtime.api.v19CardDefinition(card.id),
  v19_selection_contract: runtime.api.v19CardSelectionContract(card.id),
}));
const missingDefinitions = rows.filter((r) => !r.authority_definition).map((r) => r.id);
const missingSelections = rows.filter((r) => !r.v19_selection_contract).map((r) => r.id);
const report = {
  source_sha256: runtime.sourceSha256,
  source_catalog_count: cards.length,
  unique_id_count: new Set(cards.map((c) => c.id)).size,
  authority_definitions_found: rows.length - missingDefinitions.length,
  missing_authority_definitions: missingDefinitions,
  selection_contracts_found: rows.length - missingSelections.length,
  missing_selection_contracts: missingSelections,
  authority_tiers: rows.reduce((acc, r) => {
    const tier = r.authority_definition?.authority?.tier || 'missing';
    acc[tier] = (acc[tier] || 0) + 1; return acc;
  }, {}),
  note: 'These contracts are function results from the exact pinned bundle and are authoritative for its REFORM_CATALOG_HASH. They do not prove the independent Python engine implements the card behavior.',
  cards: rows,
};
const out = path.join(__dirname, '..', 'data', 'v19_card_runtime_contracts.json');
fs.writeFileSync(out, JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify({ ...report, cards: `[${rows.length} rows written]` }, null, 2));
