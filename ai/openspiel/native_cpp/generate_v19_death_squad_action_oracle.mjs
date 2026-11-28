import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  CanonicalEditorSession,
  createGameConfiguration,
  applyV19GameTransition,
} from '../../../src/engine-v19-source.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const configuration = await createGameConfiguration({ mode: 'normal' });
const session = await CanonicalEditorSession.create({
  gameId: '123e4567-e89b-42d3-a456-426614174003',
  configuration,
  atMs: 0,
});

// Complete the ordinary opening draft only to initialize a source-valid V19
// session. Draft actions are not exposed in the native OpenSpiel game.
for (let n = 0; session.status === 'DRAFTING' && n < 20; ++n) {
  const game = session.snapshot({ includeHistory: false }).game;
  const actor = game.cardState.draft.pickingColor;
  const draft = session.draftChoices(actor);
  const choice = draft.choices[0];
  const result = await session.dispatch(
    actor,
    { schemaVersion: 1, kind: 'draft_pick', payload: {
      offerId: draft.offerId, choiceId: choice.choiceId,
    } },
    { expectedRevision: draft.revision, atMs: 0 },
  );
  if (!result.ok) throw new Error(`draft pick failed: ${JSON.stringify(result)}`);
}

const active = session.snapshot({ includeHistory: false }).game;
const actor = active.position.turn;
const grant = await session.grantDeveloperCard(actor, 'death-squad', { atMs: 0 });
if (!grant.ok) throw new Error(`Death Squad grant failed: ${JSON.stringify(grant)}`);
const gameWithCard = session.snapshot({ includeHistory: false }).game;
const card = gameWithCard.cardState.inventories[actor].find((entry) => entry.cardId === 'death-squad');
if (!card) throw new Error('Death Squad instance missing from source inventory');

// Query V19's real prefix-target API. The ordered prefixes are legal actions;
// they are not reduced to unordered combinations.
const root = session.listCardTargets(actor, card.cardInstanceId, [], null);
if (!root.ok) throw new Error(`root target query failed: ${JSON.stringify(root)}`);
const candidates = [];
function visit(prefix, query) {
  if (prefix.length > 0 && query.complete) candidates.push([...prefix]);
  if (prefix.length >= query.maxSquares) return;
  for (const square of query.squares) {
    const next = [...prefix, square];
    const nested = session.listCardTargets(actor, card.cardInstanceId, next, null);
    if (!nested.ok) throw new Error(`target query failed: ${JSON.stringify(nested)}`);
    visit(next, nested);
  }
}
visit([], root);

// Isolate only the supported card-action contract. Preserve V19 board,
// identities, profile/catalog, RNG state and card instance; remove unrelated
// cards/effects/triggers so the test measures this single rule path.
const clean = structuredClone(gameWithCard);
const authority = clean.cardState;
authority.inventories = { white: [], black: [] };
authority.inventories[actor] = [structuredClone(card)];
authority.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
authority.pending = { triggers: [], actionWindows: [] };
authority.draft = {
  schemaVersion: 2,
  version: authority.draft.version,
  phase: 'COMPLETE',
  status: 'COMPLETE',
  pickIndex: authority.draft.pickIndex,
  pickingColor: null,
  offer: null,
};

function toFen(position) {
  const ranks = position.board.map((row) => {
    let empty = 0;
    let text = '';
    for (const cell of row) {
      if (!cell) { ++empty; continue; }
      if (empty) { text += String(empty); empty = 0; }
      const piece = cell[1];
      text += cell[0] === 'w' ? piece.toUpperCase() : piece.toLowerCase();
    }
    if (empty) text += String(empty);
    return text;
  });
  const c = position.castlingRights;
  const rights = (c.white.kingSide ? 'K' : '') + (c.white.queenSide ? 'Q' : '') +
    (c.black.kingSide ? 'k' : '') + (c.black.queenSide ? 'q' : '') || '-';
  return `${ranks.join('/')} ${position.turn === 'white' ? 'w' : 'b'} ${rights} ` +
    `${position.enPassantTarget ?? '-'} ${position.halfmoveClock} ${position.fullmoveNumber}`;
}

const fixture = {
  fen: toFen(clean.position),
  authority_state_json: authority,
  actor,
  cardInstanceId: card.cardInstanceId,
  cardId: card.cardId,
  catalogHash: authority.profile.catalogHash,
  candidates,
  basePosition: clean.position,
  basePieceIdentity: clean.pieceIdentity,
};

const representative = [['a2'], ['a2', 'b2'], ['a2', 'b2', 'c2'], ['h2', 'g2', 'f2']];
fixture.sourceResults = [];
for (const squares of representative) {
  const action = {
    schemaVersion: 1,
    kind: 'card_action',
    payload: {
      cardInstanceId: card.cardInstanceId,
      selection: { schemaVersion: 1, kind: 'squares', squares, choice: null },
    },
  };
  const result = await applyV19GameTransition(clean, actor, action, {});
  fixture.sourceResults.push({
    squares,
    ok: result.ok,
    code: result.code ?? null,
    appliedEffect: result.resolution?.appliedEffect ?? null,
    turn: result.position?.turn ?? null,
    status: result.position?.status ?? null,
    inventory: result.cardState?.inventories?.[actor]?.find((entry) => entry.cardId === 'death-squad') ?? null,
    converted: squares.map((square) => {
      const row = 8 - Number(square[1]);
      const col = square.charCodeAt(0) - 97;
      const id = clean.pieceIdentity.board[row][col]?.instanceId;
      return { square, id, meta: result.cardState?.pieces?.[id] ?? null };
    }),
  });
}

const out = path.join(here, 'v19_death_squad_action_oracle.json');
fs.writeFileSync(out, `${JSON.stringify(fixture, null, 2)}\n`);
console.log(JSON.stringify({ out, catalogHash: fixture.catalogHash,
  card: fixture.cardId, orderedCandidates: candidates.length,
  ordinaryMoveCount: 20, rootTotal: 20 + candidates.length,
  testedTransitions: fixture.sourceResults.length }, null, 2));
