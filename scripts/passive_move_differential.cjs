#!/usr/bin/env node
'use strict';
const { createRuntime, prepareState } = require('./official_bundle_engine.cjs');
const runtime = createRuntime();
const sq = (s) => ({ row: 8 - Number(s[1]), col: 'abcdefgh'.indexOf(s[0]) });
const put = (raw, type, color, square) => {
  const p = sq(square);
  raw.board[p.row][p.col] = { type, color, moved: false, shielded: false, id: `${color}-${type}-${square}`, origin: square };
};
const fixtures = [
  { name: 'retreat', cards: { white: ['retreat'], black: [] }, from: ['d4'], pieces: [['king','white','a1'],['king','black','h8'],['pawn','white','d4'],['pawn','black','e3']] },
  { name: 'sprint', cards: { white: ['sprint'], black: [] }, from: ['a2'], pieces: [['king','white','a1'],['king','black','h8'],['pawn','white','a2']] },
  { name: 'leap', cards: { white: ['leap'], black: [] }, from: ['d4'], pieces: [['king','white','a1'],['king','black','h8'],['pawn','white','d4'],['pawn','black','d5']] },
  { name: 'early-promotion', cards: { white: ['early-promotion'], black: [] }, from: ['a5'], pieces: [['king','white','h1'],['king','black','h8'],['pawn','white','a5']] },
  { name: 'fast-growth', cards: { white: ['fast-growth'], black: [] }, from: ['a4'], pieces: [['king','white','h1'],['king','black','h8'],['pawn','white','a4']] },
  { name: 'geneva-convention', cards: { white: [], black: ['geneva-convention'] }, from: ['d4'], pieces: [['king','white','a1'],['king','black','h8'],['queen','white','d4'],['pawn','black','e5']] },
];
const results = [];
for (const fixture of fixtures) {
  const raw = runtime.api.initialState();
  raw.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  for (const piece of fixture.pieces) put(raw, ...piece);
  raw.turn = 'white';
  raw.mode = 'play';
  const prepared = prepareState(runtime, { state: raw, ownedCards: fixture.cards, initialize_passives: true });
  const state = prepared.state;
  const sources = fixture.from.map((from) => {
    const pos = sq(from);
    const acts = runtime.api.generateActions(state, 'white').filter((a) => a.type === 'move' && a.from.row === pos.row && a.from.col === pos.col);
    return { from, destinations: [...new Set(acts.map((a) => `${'abcdefgh'[a.move.col]}${8-a.move.row}`))].sort(), action_count: acts.length };
  });
  results.push({ id: fixture.name, initialization: prepared.passiveResults, sources });
}
console.log(JSON.stringify({ source_sha256: runtime.sourceSha256, cases: results }, null, 2));
