import { randomBytes, randomUUID } from 'node:crypto';
import fs from 'node:fs';
import { createDefaultEditorSetup } from '../../../src/board-editor.js';
import { createV19LocalSession } from '../../../src/v19-session.js';

function uci(intent) { const p=intent.payload; const code={queen:'q',rook:'r',bishop:'b',knight:'n'}[p.promotion]??''; return `${p.from}${p.to}${code}`; }
async function makeSession(setup=createDefaultEditorSetup()) { return createV19LocalSession({gameId:randomUUID(),configurationOptions:{mode:'editor',editorSetup:setup},seed:randomBytes(32).toString('base64url'),atMs:0,now:()=>0}); }
async function applyUci(session, move) {
  const actor=session.game.position.turn, from=move.slice(0,2), to=move.slice(2,4), promotion=({q:'queen',r:'rook',b:'bishop',n:'knight'}[move.slice(4)]??null);
  const q=session.listMoves(actor,from);
  const found=(q.allowed??[]).find(x=>x.intent.payload.to===to&&(x.intent.payload.promotion??null)===promotion);
  if(!found) throw new Error(`source says ${move} is illegal`);
  const result=await session.dispatch(actor,found.intent,{atMs:0});
  if(!result.ok) throw new Error(`dispatch ${move}: ${JSON.stringify(result)}`);
}
const scenarios=[
 {label:'initial',prefix:[],candidates:['a2a3','e2e4','g1f3','b1c3']},
 {label:'opening_4ply',prefix:['e2e4','e7e5','g1f3','b8c6'],candidates:['a2a3','d1e2','f1b5','f1c4']},
 {label:'castling_available',prefix:['e2e4','e7e5','g1f3','b8c6','f1c4','g8f6'],candidates:['e1g1','e1f1','c4f7']},
 {label:'en_passant_available',prefix:['e2e4','a7a6','e4e5','d7d5'],candidates:['e5d6','d1e2','a2a3']},
 {label:'fools_mate_attacked_king',prefix:['f2f3','e7e5','g2g4','d8h4'],candidates:['e2e3','g1f3','f2f4']},
 {label:'midgame',prefix:['e2e4','c7c5','g1f3','d7d6','d2d4','c5d4','f3d4','g8f6','b1c3','a7a6','c1e3'],candidates:['d4f5','d4b3','e3f4','a2a3']}
];
const transitions=[];
for(const scenario of scenarios){
 for(const move of scenario.candidates){
  const session=await makeSession();
  for(const m of scenario.prefix) await applyUci(session,m);
  const before=session.game.position;
  const actor=before.turn;
  const query=session.listMoves(actor,move.slice(0,2));
  const intent=(query.allowed??[]).find(x=>uci(x.intent)===move)?.intent;
  if(!intent){ console.log('skip illegal candidate',scenario.label,move); continue; }
  const result=await session.dispatch(actor,intent,{atMs:0});
  if(!result.ok) throw new Error(`${scenario.label}/${move}: ${JSON.stringify(result)}`);
  transitions.push({label:scenario.label,move,actor,before,after:session.game.position});
 }
}
// Dedicated king-capture fixture: V19 ends immediately when the king is captured.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[0][0]={color:'black',type:'king',moved:false,effects:[]};
 setup.board[1][0]={color:'white',type:'queen',moved:false,effects:[]};
 setup.board[7][7]={color:'white',type:'king',moved:false,effects:[]};
 setup.details.turn='white';
 const session=await makeSession(setup);
 const before=session.game.position;
 const q=session.listMoves('white','a7');
 const candidate=(q.allowed??[]).find(x=>x.intent.payload.to==='a8');
 if(!candidate) throw new Error('V19 source did not permit a7a8 king capture');
 const result=await session.dispatch('white',candidate.intent,{atMs:0});
 if(!result.ok) throw new Error(`V19 rejected king capture: ${JSON.stringify(result)}`);
 transitions.push({label:'king_capture_terminal',move:'a7a8',actor:'white',before,after:session.game.position});
}
// Exact knight promotion transition.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[7][0]={color:'white',type:'king',moved:false,effects:[]};
 setup.board[1][1]={color:'white',type:'pawn',moved:false,effects:[]};
 setup.board[0][7]={color:'black',type:'king',moved:false,effects:[]};
 setup.details.turn='white';
 const session=await makeSession(setup);
 const before=session.game.position;
 const q=session.listMoves('white','b7');
 const candidate=(q.allowed??[]).find(x=>x.intent.payload.to==='b8'&&x.intent.payload.promotion==='knight');
 if(!candidate) throw new Error('V19 source did not offer knight promotion');
 const result=await session.dispatch('white',candidate.intent,{atMs:0});
 if(!result.ok) throw new Error(`V19 rejected knight promotion: ${JSON.stringify(result)}`);
 transitions.push({label:'knight_promotion',move:'b7b8n',actor:'white',before,after:session.game.position});
}
// Pawn on its promotion rank can capture the enemy king without promotion.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[7][7]={color:'white',type:'king',moved:false,effects:[]};
 setup.board[1][1]={color:'white',type:'pawn',moved:false,effects:[]};
 setup.board[0][0]={color:'black',type:'king',moved:false,effects:[]};
 setup.details.turn='white';
 const session=await makeSession(setup);
 const before=session.game.position;
 const q=session.listMoves('white','b7');
 const candidate=(q.allowed??[]).find(x=>x.intent.payload.to==='a8'&&x.intent.payload.promotion===null);
 if(!candidate) throw new Error('V19 source did not offer unpromoted king capture');
 const result=await session.dispatch('white',candidate.intent,{atMs:0});
 if(!result.ok) throw new Error(`V19 rejected pawn king capture: ${JSON.stringify(result)}`);
 transitions.push({label:'pawn_king_capture_terminal',move:'b7a8',actor:'white',before,after:session.game.position});
}
// Source no-legal-move loss: Black's entire remaining force is immobilized.
{
 const setup=createDefaultEditorSetup();
 setup.board=Array.from({length:8},()=>Array(8).fill(null));
 setup.board[0][0]={color:'white',type:'king',moved:true,effects:[]};
 setup.board[2][7]={color:'white',type:'queen',moved:true,effects:[]};
 for(let r=3;r<=6;r++) for(let c=0;c<8;c++) setup.board[r][c]={color:'black',type:'pawn',moved:true,effects:[]};
 for(let c=0;c<8;c++) setup.board[7][c]={color:'black',type:'rook',moved:true,effects:[]};
 setup.board[7][4]={color:'black',type:'king',moved:true,effects:[]};
 setup.details.turn='white';
 const session=await makeSession(setup);
 const before=session.game.position;
 const q=session.listMoves('white','h6');
 const candidate=(q.allowed??[]).find(x=>x.intent.payload.to==='g6');
 if(!candidate) throw new Error('V19 source did not offer h6g6 in no-legal fixture');
 const result=await session.dispatch('white',candidate.intent,{atMs:0});
 if(!result.ok) throw new Error(`V19 no-legal fixture dispatch failed: ${JSON.stringify(result)}`);
 if(session.game.position.termination!=='no_legal_move') throw new Error(`Expected no_legal_move, got ${session.game.position.termination}`);
 transitions.push({label:'no_legal_move_terminal',move:'h6g6',actor:'white',before,after:session.game.position});
}
const out={schemaVersion:1,sourceSha256:'a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61',transitions};
fs.writeFileSync(new URL('./v19_base_transition_oracle.json',import.meta.url),JSON.stringify(out,null,2)+'\n');
console.log(`wrote ${transitions.length} transition fixtures`);
