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
  gameId: '123e4567-e89b-42d3-a456-426614174007',
  configuration,
  atMs: 0,
});
for (let n = 0; session.status === 'DRAFTING' && n < 20; ++n) {
  const game = session.snapshot({ includeHistory: false }).game;
  const actor = game.cardState.draft.pickingColor;
  const draft = session.draftChoices(actor);
  const result = await session.dispatch(actor, { schemaVersion: 1, kind: 'draft_pick', payload: {
    offerId: draft.offerId, choiceId: draft.choices[0].choiceId,
  }}, { expectedRevision: draft.revision, atMs: 0 });
  if (!result.ok) throw new Error(`draft pick failed: ${JSON.stringify(result)}`);
}
const active = session.snapshot({ includeHistory: false }).game;
const actor = active.position.turn;
const grant = await session.grantDeveloperCard(actor, 'amazon', { atMs: 0 });
if (!grant.ok) throw new Error(`Amazon grant failed: ${JSON.stringify(grant)}`);
const gameWithCard = session.snapshot({ includeHistory: false }).game;
const card = gameWithCard.cardState.inventories[actor].find(x => x.cardId === 'amazon');
if (!card) throw new Error('Amazon instance missing');
const query = session.listCardTargets(actor, card.cardInstanceId, [], null);
if (!query.ok) throw new Error(`root query failed: ${JSON.stringify(query)}`);
const candidates = [];
function visit(prefix, q) {
  if (prefix.length > 0 && q.complete) candidates.push([...prefix]);
  if (prefix.length >= q.maxSquares) return;
  for (const square of q.squares) {
    const next = [...prefix, square];
    const nested = session.listCardTargets(actor, card.cardInstanceId, next, null);
    if (!nested.ok) throw new Error(`nested query failed: ${JSON.stringify(nested)}`);
    visit(next, nested);
  }
}
visit([], query);
const clean = structuredClone(gameWithCard);
const authority = clean.cardState;
authority.inventories = { white: [], black: [] };
authority.inventories[actor] = [structuredClone(card)];
authority.effects = { global: [], colors: { white: [], black: [] }, pieces: {}, timed: [] };
authority.pending = { triggers: [], actionWindows: [] };
authority.draft = { schemaVersion: 2, version: authority.draft.version,
  phase: 'COMPLETE', status: 'COMPLETE', pickIndex: authority.draft.pickIndex,
  pickingColor: null, offer: null };
function toFen(position) {
  const ranks = position.board.map(row => {
    let empty=0, out='';
    for (const cell of row) { if (!cell) { ++empty; continue; } if (empty) { out += String(empty); empty=0; } out += cell[0]==='w' ? cell[1].toUpperCase() : cell[1].toLowerCase(); }
    if (empty) out += String(empty); return out;
  });
  const c=position.castlingRights;
  const cr=(c.white.kingSide?'K':'')+(c.white.queenSide?'Q':'')+(c.black.kingSide?'k':'')+(c.black.queenSide?'q':'') || '-';
  return `${ranks.join('/')} ${position.turn==='white'?'w':'b'} ${cr} ${position.enPassantTarget??'-'} ${position.halfmoveClock} ${position.fullmoveNumber}`;
}
const fixture = {fen:toFen(clean.position), authority_state_json:authority, actor,
  cardInstanceId:card.cardInstanceId, cardId:card.cardId, catalogHash:authority.profile.catalogHash,
  rootQuery:query,candidates,basePosition:clean.position,basePieceIdentity:clean.pieceIdentity,
  sourceResults:[]};
for (const squares of candidates) {
  const action={schemaVersion:1,kind:'card_action',payload:{cardInstanceId:card.cardInstanceId,
    selection:{schemaVersion:1,kind:'squares',squares:[...squares],choice:null}}};
  const result=await applyV19GameTransition(clean,actor,action,{});
  const selected=squares.map(square=>{
    const row=8-Number(square[1]), col=square.charCodeAt(0)-97;
    const id=clean.pieceIdentity.board[row][col]?.instanceId;
    return {square,id,sourceMeta:result.cardState?.pieces?.[id]??null};
  });
  fixture.sourceResults.push({squares,ok:result.ok,code:result.code??null,
    appliedEffect:result.resolution?.appliedEffect??null,
    turn:result.position?.turn??null,status:result.position?.status??null,
    fen: result.position ? toFen(result.position):null,
    inventory:result.cardState?.inventories?.[actor]?.find(x=>x.cardId==='amazon')??null,
    selected, target: result.resolution?.cardTarget ?? null,
    pieceIdentity: result.pieceIdentity ?? null,
    pieces: result.cardState?.pieces ?? null});
}
const out=path.join(here,'v19_amazon_action_oracle.json');
fs.writeFileSync(out,JSON.stringify(fixture,null,2)+'\n');
console.log(JSON.stringify({out,card:fixture.cardId,catalogHash:fixture.catalogHash,actor,
  targetQuery:{minSquares:query.minSquares,maxSquares:query.maxSquares,firstSquares:query.squares,complete:query.complete},
  candidateCount:candidates.length,candidates,results:fixture.sourceResults.map(x=>({squares:x.squares,ok:x.ok,code:x.code,turn:x.turn,status:x.status,inventoryStatus:x.inventory?.status,appliedEffect:x.appliedEffect}))},null,2));
