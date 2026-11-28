import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import { createV19LocalSession } from '../../../src/v19-session.js';

async function capture(type) {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({ length: 8 }, () => Array(8).fill(null));
  setup.board[0][7] = { color: 'black', type: 'king', moved: false, effects: [] };
  setup.board[7][7] = { color: 'white', type: 'king', moved: false, effects: [] };
  setup.board[5][1] = { color: 'white', type, moved: false, effects: [] };
  setup.details.turn = 'white';
  const session = await createV19LocalSession({
    gameId: randomUUID(),
    configurationOptions: { mode: 'editor', editorSetup: setup },
    seed: randomBytes(32).toString('base64url'), atMs: 0, now: () => 0,
  });
  const query = session.listMoves('white', 'b3');
  if (!query.ok || query.complete !== true) throw new Error(`${type} legal query incomplete: ${JSON.stringify(query)}`);
  return {
    type,
    from: 'b3',
    allowed: (query.allowed ?? []).map(x => x.intent.payload.to).sort(),
    count: query.allowed?.length ?? 0,
  };
}
const fixtures = [await capture('bigRook'), await capture('bigBishop')];
const data = {
  schemaVersion: 1,
  sourceFile: 'src/engine-v19-source.js',
  sourceSha256: 'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',
  note: 'Editor-mode V19 legal-action oracle for isolated, non-overlapping full 2x2 Big Rook and Big Bishop bodies at b3.',
  fixtures,
};
fs.writeFileSync(new URL('./v19_large_piece_movement_oracle.json', import.meta.url), JSON.stringify(data, null, 2) + '\n');
console.log(JSON.stringify(fixtures, null, 2));
