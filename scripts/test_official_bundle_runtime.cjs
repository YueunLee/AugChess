#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { createRuntime, prepareState } = require('./official_bundle_engine.cjs');

const sourcePath = process.argv[2] || path.join(__dirname, '..', 'data', 'official_bundle_snapshot', 'main-LYmsSOQ5.js');
const runtime = createRuntime(sourcePath);
const cards = runtime.api.sourceCards();
assert.equal(cards.length, 275, 'source card catalog should match CARDS$1');
assert.equal(new Set(cards.map((c) => c.id)).size, 275, 'source catalog IDs should be unique');

const initialRaw = runtime.api.initialState();
const initial = prepareState(runtime, { state: initialRaw }).state;
initial.mode = 'play';
const initialActions = runtime.api.generateActions(initial, initial.turn);
assert.equal(initialActions.filter((a) => a.type === 'move').length, 20, 'standard no-card opening should have 20 moves');
const e2e4 = initialActions.find((a) => a.type === 'move' && a.from.row === 6 && a.from.col === 4 && a.move.row === 4 && a.move.col === 4);
assert.ok(e2e4, 'e2-e4 should be generated');
const moved = runtime.api.cloneState(initial);
const moveResult = runtime.api.applyAction(moved, runtime.api.cloneAction(e2e4), initial.turn);
assert.equal(moveResult.ok, true, 'generated e2-e4 action should apply');
assert.equal(moved.turn, 'black', 'a normal move should pass the turn');
assert.equal(moved.board[4][4]?.type, 'pawn', 'pawn should arrive on e4');

const cardSetup = prepareState(runtime, { ownedCards: { white: ['barricade'], black: [] } });
const cardActions = runtime.api.generateActions(cardSetup.state, 'white').filter((a) => a.type === 'card' && a.cardId === 'barricade');
assert.ok(cardActions.length > 0, 'source rules should generate active barricade targets');
const cardNext = runtime.api.cloneState(cardSetup.state);
const cardResult = runtime.api.applyAction(cardNext, runtime.api.cloneAction(cardActions[0]), 'white');
assert.equal(cardResult.ok, true, 'generated barricade action should apply in source runtime');
assert.ok(cardNext.deckSlots.white.some((c) => c?.id === 'barricade' && c.used), 'active card should be marked used');
assert.ok(cardNext.board.flat().some((p) => p?.type === 'wall' && p?.color === 'neutral'), 'barricade should create neutral walls');

const passiveSetup = prepareState(runtime, { ownedCards: { white: ['retreat'], black: [] }, initialize_passives: true });
assert.equal(passiveSetup.state.retreat.white, true, 'source-defined passive application should enable retreat');
assert.equal(passiveSetup.passiveResults.length, 1, 'passive initialization result should be recorded');

// The V19 catalog stores a structured selection contract, while some source worker
// helpers still route target enumeration through the legacy `target` discriminator.
// Ensure the adapter bridges that schema seam and returns executable target variants.
const trainingSetup = prepareState(runtime, { ownedCards: { white: ['basic-training'], black: [] } });
const trainingActions = runtime.api.generateActions(trainingSetup.state, 'white').filter((a) => a.type === 'card' && a.cardId === 'basic-training');
assert.ok(trainingActions.length > 1, 'targeted card should expose concrete selectable actions');
assert.ok(trainingActions.every((a) => a.target && Number.isInteger(a.target.row) && Number.isInteger(a.target.col)), 'targeted actions should contain explicit board targets');
const trainingNext = runtime.api.cloneState(trainingSetup.state);
const trainingResult = runtime.api.applyAction(trainingNext, runtime.api.cloneAction(trainingActions[0]), 'white');
assert.equal(trainingResult.ok, true, 'generated targeted card action should apply through source transition');

const enemyTargetSetup = prepareState(runtime, { ownedCards: { white: ['witch-trial'], black: [] } });
const witchActions = runtime.api.generateActions(enemyTargetSetup.state, 'white').filter((a) => a.type === 'card' && a.cardId === 'witch-trial');
assert.ok(witchActions.length > 0 && witchActions.every((a) => a.target), 'enemy-targeted card should enumerate valid targets');
const witchNext = runtime.api.cloneState(enemyTargetSetup.state);
const witchResult = runtime.api.applyAction(witchNext, runtime.api.cloneAction(witchActions[0]), 'white');
assert.equal(witchResult.ok, true, 'generated enemy-targeted card action should apply');

const ordered = runtime.api.searchBestAction(runtime.api.cloneState(initial), initialActions, 'white', 1, 1000);
assert.ok(ordered.action, 'source search should return a legal fallback/best action');
assert.ok(initialActions.some((a) => JSON.stringify(a) === JSON.stringify(ordered.action)), 'source search result should come from generated actions');

process.stdout.write(JSON.stringify({
  ok: true,
  source_file: path.basename(sourcePath),
  source_sha256: runtime.sourceSha256,
  catalog_count: cards.length,
  unique_card_ids: new Set(cards.map((c) => c.id)).size,
  checks: {
    catalog_unique: true,
    initial_position_20_moves: true,
    generated_move_transition: true,
    generated_active_card_transition_barricade: true,
    passive_initialization_retreat: true,
    targeted_card_candidates_expanded: true,
    own_target_card_transition: true,
    enemy_target_card_transition: true,
    source_search_returns_generated_action: true
  },
  source_search: { action: ordered.action, completed_depth: ordered.completedDepth, opening_heuristic: Boolean(ordered.opening) },
  caveat: 'These are source-runtime integration smoke tests, not exhaustive per-card correctness or official browser-client differential tests.'
}, null, 2));
