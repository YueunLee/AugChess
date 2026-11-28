import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import { createDefaultEditorSetup } from '../../..//src/board-editor.js';
import { createV19LocalSession } from '../../../src/v19-session.js';

function uci(intent) {
  const p=intent.payload;
  const code={queen:'q',rook:'r',bishop:'b',knight:'n'}[p.promotion]??'';
  return `${p.from}${p.to}${code}`;
}
async function makeSession(setup) {
  return createV19LocalSession({
    gameId: randomUUID(),
    configurationOptions: {mode:'editor',editorSetup:setup},
    seed: randomBytes(32).toString('base64url'),
    atMs:0, now:()=>0
  });
}
async function capture(session, label) {
  const game=session.game;
  const actor=game.position.turn;
  const color=actor;
  const moves=[];
  for(let row=0;row<8;row++) for(let col=0;col<8;col++) {
    const piece=game.position.board[row][col];
    if(!piece || !piece.startsWith(color==='white'?'w':'b')) continue;
    const from=`${'abcdefgh'[col]}${8-row}`;
    const q=session.listMoves(actor,from);
    if(!q.ok || q.complete!==true) throw new Error(`incomplete legal query ${label} ${from}: ${JSON.stringify(q)}`);
    for(const x of q.allowed??[]) moves.push(uci(x.intent));
  }
  return {
    label,
    position: game.position,
    board: game.position.board,
    turn: game.position.turn,
    castlingRights: game.position.castlingRights,
    enPassantTarget: game.position.enPassantTarget,
    halfmoveClock: game.position.halfmoveClock,
    fullmoveNumber: game.position.fullmoveNumber,
    moves: [...new Set(moves)].sort()
  };
}
async function applyUci(session, move) {
  const actor=session.game.position.turn;
  const from=move.slice(0,2), to=move.slice(2,4), promotion=move.slice(4)||null;
  const q=session.listMoves(actor,from);
  if(!q.ok) throw new Error(`source query failed for ${move}: ${JSON.stringify(q)}`);
  const found=(q.allowed??[]).find(x=>x.intent.payload.to===to && (x.intent.payload.promotion ?? null)===promotion);
  if(!found) throw new Error(`V19 says ${move} is not legal at ${JSON.stringify(q)}`);
  const result=await session.dispatch(actor,found.intent,{atMs:0});
  if(!result.ok) throw new Error(`V19 rejected ${move}: ${JSON.stringify(result)}`);
}

const fixtures=[];
const seqs=[
  {label:'initial', moves:[]},
  {label:'opening_4ply',moves:['e2e4','e7e5','g1f3','b8c6']},
  {label:'castling_available',moves:['e2e4','e7e5','g1f3','b8c6','f1c4','g8f6']},
  {label:'en_passant_available',moves:['e2e4','a7a6','e4e5','d7d5']},
  {label:'fools_mate_attacked_king',moves:['f2f3','e7e5','g2g4','d8h4']},
  {label:'midgame',moves:['e2e4','c7c5','g1f3','d7d6','d2d4','c5d4','f3d4','g8f6','b1c3','a7a6','c1e3']}
];
for(const seq of seqs){
  const setup=createDefaultEditorSetup();
  const session=await makeSession(setup);
  for(const m of seq.moves) await applyUci(session,m);
  fixtures.push(await capture(session,seq.label));
}
// Exact base-promotion fixture: only the four source-defined promotions are legal.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[7][0]={color:'white',type:'king',moved:false,effects:[]};
 setup.board[1][1]={color:'white',type:'pawn',moved:false,effects:[]};
 setup.board[0][7]={color:'black',type:'king',moved:false,effects:[]};
 setup.details.turn='white';
 fixtures.push(await capture(await makeSession(setup),'promotion_available'));
}
// A pawn may capture the king on its final rank without supplying promotion.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[7][7]={color:'white',type:'king',moved:false,effects:[]};
 setup.board[1][1]={color:'white',type:'pawn',moved:false,effects:[]};
 setup.board[0][0]={color:'black',type:'king',moved:false,effects:[]};
 setup.details.turn='white';
 fixtures.push(await capture(await makeSession(setup),'promotion_rank_king_capture'));
}
const out={schemaVersion:1,sourceFile:'src/engine-v19-source.js',sourceSha256:'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',fixtures};
fs.writeFileSync(new URL('./v19_base_chess_oracle.json',import.meta.url),JSON.stringify(out,null,2)+'\n');
console.log(JSON.stringify(fixtures.map(x=>({label:x.label,turn:x.turn,count:x.moves.length,moves:x.moves})),null,2));
