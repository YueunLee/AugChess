import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import { createV19LocalSession } from '../../../src/v19-session.js';

const setup = createDefaultEditorSetup();
setup.board = Array.from({ length: 8 }, () => Array(8).fill(null));
setup.board[0][2] = { color: 'black', type: 'pawn', moved: false, effects: [] };
setup.board[0][7] = { color: 'black', type: 'king', moved: false, effects: [] };
setup.board[5][1] = { color: 'white', type: 'bigRook', moved: false, effects: [] };
setup.board[7][7] = { color: 'white', type: 'king', moved: false, effects: [] };
setup.details.turn = 'white';
const session = await createV19LocalSession({
  gameId: randomUUID(), configurationOptions: { mode: 'editor', editorSetup: setup },
  seed: randomBytes(32).toString('base64url'), atMs: 0, now: () => 0,
});
const before = session.game.position;
const query = session.listMoves('white', 'b3');
if (!query.ok || query.complete !== true) throw new Error('source Big Rook move query incomplete');
const candidate = (query.allowed ?? []).find(x => x.intent.payload.to === 'b8');
if (!candidate) throw new Error('source did not permit Big Rook b3-b8');
const result = await session.dispatch('white', candidate.intent, { atMs: 0 });
if (!result.ok) throw new Error(`source Big Rook dispatch failed: ${JSON.stringify(result)}`);
const [pieceId, piece] = Object.entries(session.game.cardState.pieces).find(([, p]) => p.typeOverride === 'big-rook') ?? [null, null];
const out = {
  schemaVersion: 1,
  sourceFile: 'src/engine-v19-source.js',
  sourceSha256: 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',
  move: 'b3b8',
  sourceAllowed: true,
  result: result.resolution,
  afterPosition: session.game.position,
  pieceId,
  largeRookAttributes: piece?.attributes ?? null,
  blackPawnAtC8Removed: !session.game.position.board[0][2],
  wordCursorAfter: session.game.cardState.rng.wordCursor,
};
fs.writeFileSync(new URL('./v19_large_move_transition_oracle.json', import.meta.url), JSON.stringify(out, null, 2) + '\n');
console.log(JSON.stringify({move:out.move,attrs:out.largeRookAttributes,board:out.afterPosition.board,blackPawnAtC8Removed:out.blackPawnAtC8Removed},null,2));
