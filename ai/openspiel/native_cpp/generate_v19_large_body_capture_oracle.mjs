import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import { createV19LocalSession } from '../../../src/v19-session.js';

async function makeSession({ largeAt, rookAt, rookTo, missing = [] }) {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  setup.board[0][7] = { color: 'black', type: 'king', moved: false, effects: [] };
  setup.board[7][0] = { color: 'white', type: 'king', moved: false, effects: [] };
  const [lr, lc] = [8 - Number(largeAt[1]), largeAt.charCodeAt(0) - 97];
  setup.board[lr][lc] = { color: 'black', type: 'bigBishop', moved: false, effects: [] };
  const [rr, rc] = [8 - Number(rookAt[1]), rookAt.charCodeAt(0) - 97];
  setup.board[rr][rc] = { color: 'white', type: 'rook', moved: false, effects: [] };
  setup.details.turn = 'white';
  const session = await createV19LocalSession({
    gameId: randomUUID(),
    configurationOptions: { mode: 'editor', editorSetup: setup },
    seed: randomBytes(32).toString('base64url'), atMs: 0, now: () => 0,
  });
  const beforePiece = Object.entries(session.game.cardState.pieces).find(([, p]) => p.typeOverride === 'big-bishop');
  if (!beforePiece) throw new Error('Big Bishop source identity missing');
  const actor = session.game.position.turn;
  const query = session.listMoves(actor, rookAt);
  if (!query.ok || query.complete !== true) throw new Error(`incomplete source move query ${JSON.stringify(query)}`);
  const candidate = (query.allowed ?? []).find(x => x.intent.payload.to === rookTo);
  if (!candidate) throw new Error(`source did not allow ${rookAt}${rookTo}`);
  const result = await session.dispatch(actor, candidate.intent, { atMs: 0 });
  if (!result.ok) throw new Error(`source rejected ${rookAt}${rookTo}: ${JSON.stringify(result)}`);
  const [pieceId, afterPiece] = Object.entries(session.game.cardState.pieces).find(([, p]) => p.typeOverride === 'big-bishop') ?? [null, null];
  return {
    largeAt, rookAt, rookTo,
    sourceAllowed: true,
    sourceMoveKind: result.resolution?.kind ?? result.resolution?.move?.kind ?? 'piece_move',
    pieceSurvives: Boolean(afterPiece),
    largePieceId: pieceId,
    afterLargeAttributes: afterPiece?.attributes ?? null,
    afterBoard: session.game.position.board,
    wordCursorAfter: session.game.cardState.rng.wordCursor,
    cardGlobalEffectsAfter: session.game.cardState.effects.global.map(x => x.kind),
  };
}

const fixtures = [];
fixtures.push(await makeSession({ largeAt: 'd4', rookAt: 'e2', rookTo: 'e3' }));
fixtures.push(await makeSession({ largeAt: 'd4', rookAt: 'c4', rookTo: 'd4' }));
const output = {
  schemaVersion: 1,
  sourceFile: 'src/engine-v19-source.js',
  sourceSha256: 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',
  scope: 'Targeted source oracle for ordinary piece contact with canonical Big Bishop 2x2 footprint. Captures only large-body movement metadata; unrelated random effects are recorded but not compared.',
  fixtures,
};
fs.writeFileSync(new URL('./v19_large_body_capture_oracle.json', import.meta.url), JSON.stringify(output, null, 2) + '\n');
console.log(JSON.stringify(fixtures.map(x => ({largeAt:x.largeAt,rookAt:x.rookAt,rookTo:x.rookTo,pieceSurvives:x.pieceSurvives,attrs:x.afterLargeAttributes,wordCursor:x.wordCursorAfter})), null, 2));
