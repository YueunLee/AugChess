import {createDefaultEditorSetup} from '../../src/board-editor.js';
import {createGameConfiguration, createV19LocalSession} from '../../src/v19-session.js';

export const fixedBarrierNow = () => 0;

export async function createBarrierSession() {
  const setup = createDefaultEditorSetup();
  setup.decks = {white: ['severance'], black: ['barrier']};
  const configuration = await createGameConfiguration({mode: 'editor', editorSetup: setup});
  const session = await createV19LocalSession({
    gameId: '20000000-0000-4000-8000-000000000019',
    configuration,
    seed: Buffer.alloc(32, 18).toString('base64url'),
    atMs: 0,
    now: fixedBarrierNow
  });
  if (session.status !== 'ACTIVE') throw new Error('Barrier editor fixture did not enter ACTIVE state.');
  if (!session.game.cardState.inventories.black.some(item => item.cardId === 'barrier' && item.status === 'APPLIED')) {
    throw new Error('The source Barrier passive was not applied to the black editor deck.');
  }
  return session;
}
