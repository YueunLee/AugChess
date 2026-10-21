#!/usr/bin/env node
'use strict';

// Representative per-card smoke audit against the pinned source runtime. For each
// enabled card, generate its source-defined targets on a standard board (with that
// card owned by White) and attempt to execute at least one legal source transition.
// A failure here is NOT automatically an unimplemented card: some effects require a
// specially constructed position, prior history, or an acquisition-time choice.
const path = require('node:path');
const fs = require('node:fs');
const { createRuntime, prepareState } = require('./official_bundle_engine.cjs');

const sourcePath = path.resolve(process.argv[2] || path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js'));
const outputPath = path.resolve(process.argv[3] || path.join(__dirname, '..', 'data', 'source_runtime_card_smoke_audit.json'));
const runtime = createRuntime(sourcePath);
const cards = runtime.api.sourceCards();
const rows = [];
const clone = (x) => JSON.parse(JSON.stringify(x));

for (const def of cards) {
  const row = {
    id: def.id,
    effect: def.effect,
    enabled: def.enabled === true,
    activation: def.activation,
    kind: def.activation === 'PASSIVE' ? 'passive-on-acquire-smoke' : 'active-action-smoke',
    generated_candidates: 0,
    attempted_candidates: 0,
    passed: false,
    status: null,
    message: null,
  };
  if (def.enabled === false) {
    row.status = 'disabled-by-source-catalog';
    rows.push(row);
    continue;
  }
  try {
    const prepared = prepareState(runtime, { ownedCards: { white: [def.id], black: [] } });
    const base = prepared.state;
    const slot = base.deckSlots.white.find((x) => x && x.id === def.id);
    if (!slot) throw new Error('card slot not present after state normalization');

    if (def.activation === 'PASSIVE') {
      // Passive cards with selection.kind=none are acquired without a board target.
      // generateCardTargets is intended mainly for active actions and may return
      // no candidates for a valid untargeted passive, so explicitly test null.
      const targets = slot.selection?.kind === 'none'
        ? [null]
        : runtime.api.generateCardTargets(base, slot, 'white');
      row.generated_candidates = Array.isArray(targets) ? targets.length : 0;
      for (const target of (Array.isArray(targets) ? targets : [])) {
        row.attempted_candidates += 1;
        const next = runtime.api.cloneState(base);
        const owned = next.deckSlots.white.find((x) => x && x.id === def.id);
        const result = runtime.api.runPassiveEffect(next, owned, 'white', target);
        if (result?.result?.ok) {
          row.passed = true;
          row.status = 'source-transition-smoke-passed';
          row.message = result.result.message || null;
          break;
        }
        row.message = result?.result?.message || 'source transition returned ok=false';
      }
    } else {
      const actions = runtime.api.generateActions(base, 'white').filter((a) => a.type === 'card' && a.cardId === def.id);
      row.generated_candidates = actions.length;
      for (const action of actions) {
        row.attempted_candidates += 1;
        const next = runtime.api.cloneState(base);
        const result = runtime.api.applyAction(next, runtime.api.cloneAction(action), 'white');
        if (result?.ok) {
          row.passed = true;
          row.status = 'source-transition-smoke-passed';
          row.message = result.message || null;
          break;
        }
        row.message = result?.message || 'source transition returned ok=false';
      }
    }
    if (!row.status) {
      if (row.generated_candidates === 0) row.status = 'no-candidate-in-standard-position';
      else row.status = 'all-candidates-rejected-in-standard-position';
    }
  } catch (error) {
    row.status = 'runtime-error';
    row.message = String(error?.message || error);
  }
  rows.push(row);
}

const tally = (predicate) => rows.filter(predicate).length;
const report = {
  source_file: path.basename(sourcePath),
  source_sha256: runtime.sourceSha256,
  catalog_count: cards.length,
  unique_id_count: new Set(cards.map((c) => c.id)).size,
  enabled_count: tally((r) => r.enabled),
  disabled_count: tally((r) => !r.enabled),
  enabled_smoke_passed: tally((r) => r.enabled && r.passed),
  enabled_smoke_unresolved: tally((r) => r.enabled && !r.passed),
  statuses: rows.reduce((acc, r) => ((acc[r.status] = (acc[r.status] || 0) + 1), acc), {}),
  caveat: 'Per-card smoke coverage only: standard starting position, card owned by White, at most one successful candidate per card. Failures may be caused by prerequisites, setup history, or selection context. Passing is not proof of exhaustive semantics or official-browser differential equivalence.',
  cards: rows,
};
fs.mkdirSync(path.dirname(outputPath), { recursive: true });
fs.writeFileSync(outputPath, JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify({ output: outputPath, ...report, cards: `[${rows.length} per-card records written]` }, null, 2));
