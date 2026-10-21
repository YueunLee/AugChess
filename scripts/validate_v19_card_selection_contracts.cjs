#!/usr/bin/env node
'use strict';
// Validate all 275 per-card selection contracts using functions from the pinned bundle.
// This tests input/selection contracts only, not the card's board-state semantics.
const fs = require('node:fs');
const path = require('node:path');
const { createRuntime } = require('./official_bundle_engine.cjs');
const runtime = createRuntime(path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js'));
const cards = runtime.api.sourceCards();
const sampleSquares = ['a1','b2','c3','d4','e5','f6','g7','h8'];
const makeSelection = (contract) => {
  const kind = contract.kind;
  if (kind === 'none') return { schemaVersion: 1, kind, squares: [], choice: null };
  if (kind === 'on_acquire') return null;
  const n = Number(contract.minSquares || 0);
  const squares = sampleSquares.slice(0, n);
  const choice = contract.choiceRequired
    ? ((Array.isArray(contract.allowedChoices) && contract.allowedChoices.length) ? contract.allowedChoices[0] : 'test_choice')
    : null;
  return { schemaVersion: 1, kind, squares, choice };
};
const invalidVariant = (selection) => {
  if (!selection) return null;
  if (selection.kind === 'none') return { schemaVersion: 1, kind: 'squares', squares: ['a1'], choice: null };
  if (selection.kind === 'squares') return { schemaVersion: 1, kind: 'none', squares: [], choice: null };
  if (selection.kind === 'choice') return { schemaVersion: 1, kind: 'none', squares: [], choice: null };
  if (selection.kind === 'squares_and_choice') return { schemaVersion: 1, kind: 'squares', squares: selection.squares.slice(), choice: null };
  return { schemaVersion: 1, kind: 'none', squares: [], choice: null };
};
const rows = [];
for (const card of cards) {
  const contract = runtime.api.v19CardSelectionContract(card.id);
  const row = { id: card.id, enabled: card.enabled === true, activation: card.activation, contract, status: null,
    valid_selection_accepted: null, invalid_selection_rejected: null, action_schema_accepted: null, message: null };
  if (!contract) {
    row.status = 'missing-contract';
    rows.push(row); continue;
  }
  if (card.activation === 'PASSIVE' && contract.kind === 'on_acquire') {
    row.status = card.enabled === false ? 'disabled-acquisition-only' : 'acquisition-only-not-player-action';
    rows.push(row); continue;
  }
  const sel = makeSelection(contract);
  try {
    row.valid_selection_accepted = runtime.api.v19ValidateCardSelection(sel).ok;
    row.valid_contract_accepted = runtime.api.v19SelectionMatchesContract(sel, contract);
    const wrong = invalidVariant(sel);
    row.invalid_selection_schema_valid = runtime.api.v19ValidateCardSelection(wrong).ok;
    row.invalid_selection_rejected = !runtime.api.v19SelectionMatchesContract(wrong, contract);
    const action = { schemaVersion: 1, kind: 'card_action', payload: {
      cardInstanceId: 'ci1_' + 'A'.repeat(43), selection: sel
    }};
    row.action_schema_accepted = runtime.api.v19ValidateCardAction(action).ok;
    if (!row.valid_selection_accepted || !row.valid_contract_accepted || !row.invalid_selection_rejected || !row.action_schema_accepted) {
      row.status = 'contract-validation-failed';
    } else row.status = card.enabled === false ? 'disabled-action-contract-validated' : 'active-action-contract-validated';
    if (!row.invalid_selection_schema_valid) row.message = 'Negative test rejected by generic selection schema before per-card matching.';
  } catch (error) {
    row.status = 'validation-error'; row.message = String(error?.message || error);
  }
  rows.push(row);
}
const count = (status) => rows.filter(r => r.status === status).length;
const summary = {
  source_sha256: runtime.sourceSha256,
  catalog_count: cards.length,
  unique_id_count: new Set(cards.map(c => c.id)).size,
  contracts_found: rows.filter(r => r.contract).length,
  statuses: rows.reduce((o, r) => ((o[r.status] = (o[r.status] || 0) + 1), o), {}),
  active_contracts_validated: rows.filter(r => r.status === 'active-action-contract-validated').length,
  disabled_action_contracts_validated: rows.filter(r => r.status === 'disabled-action-contract-validated').length,
  acquisition_only: rows.filter(r => r.status === 'acquisition-only-not-player-action').length,
  disabled_acquisition_only: rows.filter(r => r.status === 'disabled-acquisition-only').length,
  failures: rows.filter(r => r.status === 'missing-contract' || r.status === 'contract-validation-failed' || r.status === 'validation-error').map(r => ({id:r.id,status:r.status,message:r.message})),
  caveat: 'This is an exhaustive V19 selection/action-shape contract check against the pinned bundle. It does not execute card effects, build authoritative states, validate board transitions, or prove win/loss and interaction semantics.',
  cards: rows,
};
const out = path.join(__dirname, '..', 'data', 'v19_selection_contract_validation.json');
fs.writeFileSync(out, JSON.stringify(summary, null, 2) + '\n');
console.log(JSON.stringify({...summary, cards: `[${rows.length} records written]`}, null, 2));
if (summary.failures.length) process.exitCode = 1;
