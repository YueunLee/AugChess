export const FILES = 'abcdefgh';
export const COLORS = ['white', 'black'];
export const PIECE_GLYPHS = {
  wK:'♔', wQ:'♕', wR:'♖', wB:'♗', wN:'♘', wP:'♙',
  bK:'♚', bQ:'♛', bR:'♜', bB:'♝', bN:'♞', bP:'♟'
};

const opposite = c => c === 'white' ? 'black' : 'white';
const colorOf = p => p?.[0] === 'w' ? 'white' : p?.[0] === 'b' ? 'black' : null;
const typeOf = p => p?.[1] ?? null;
const inside = (r,c) => r >= 0 && r < 8 && c >= 0 && c < 8;
const clone = s => structuredClone(s);

export function initialState() {
  const board = Array.from({length:8}, () => Array(8).fill(null));
  const back = ['R','N','B','Q','K','B','N','R'];
  for (let c=0;c<8;c++) {
    board[0][c] = `b${back[c]}`; board[1][c] = 'bP';
    board[6][c] = 'wP'; board[7][c] = `w${back[c]}`;
  }
  return {board, turn:'white', castling:{white:{K:true,Q:true},black:{K:true,Q:true}}, enPassant:null, halfmove:0, fullmove:1, status:'active', winner:null, history:[]};
}

export function squareName(r,c) { return `${FILES[c]}${8-r}`; }
export function parseSquare(s) { if (!/^[a-h][1-8]$/.test(s)) return null; return [8-Number(s[1]), FILES.indexOf(s[0])]; }

export function isAttacked(state, r, c, byColor) {
  const b = state.board;
  // Pawn attacks are directional and do not depend on target occupancy.
  const pawnRow = r + (byColor === 'white' ? 1 : -1);
  for (const dc of [-1,1]) if (inside(pawnRow,c+dc) && b[pawnRow][c+dc] === `${byColor==='white'?'w':'b'}P`) return true;
  const knight = `${byColor==='white'?'w':'b'}N`;
  for (const [dr,dc] of [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]])
    if (inside(r+dr,c+dc) && b[r+dr][c+dc] === knight) return true;
  const king = `${byColor==='white'?'w':'b'}K`;
  for (let dr=-1;dr<=1;dr++) for (let dc=-1;dc<=1;dc++)
    if ((dr||dc) && inside(r+dr,c+dc) && b[r+dr][c+dc] === king) return true;
  const rays = [
    [-1,0,'RQ'],[1,0,'RQ'],[0,-1,'RQ'],[0,1,'RQ'],
    [-1,-1,'BQ'],[-1,1,'BQ'],[1,-1,'BQ'],[1,1,'BQ']
  ];
  for (const [dr,dc,types] of rays) {
    let rr=r+dr, cc=c+dc;
    while (inside(rr,cc)) {
      const p=b[rr][cc];
      if (p) { if (colorOf(p)===byColor && types.includes(typeOf(p))) return true; break; }
      rr+=dr; cc+=dc;
    }
  }
  return false;
}

export function inCheck(state, color) {
  const king = `${color==='white'?'w':'b'}K`;
  for (let r=0;r<8;r++) for (let c=0;c<8;c++) if (state.board[r][c]===king)
    return isAttacked(state,r,c,opposite(color));
  // Missing-king handling belongs to the Augment-specific authority layer.
  return false;
}

function pseudoMoves(state, r, c) {
  const p=state.board[r][c], color=colorOf(p), type=typeOf(p), out=[];
  if (!p) return out;
  const add=(rr,cc,extra={})=>{ if(inside(rr,cc) && colorOf(state.board[rr][cc])!==color) out.push({from:[r,c],to:[rr,cc],...extra}); };
  if(type==='P') {
    const d=color==='white'?-1:1, start=color==='white'?6:1;
    if(inside(r+d,c) && !state.board[r+d][c]) {
      add(r+d,c);
      if(r===start && !state.board[r+2*d][c]) add(r+2*d,c,{doublePawn:true});
    }
    for(const dc of [-1,1]) if(inside(r+d,c+dc)) {
      const target=state.board[r+d][c+dc];
      if(target && colorOf(target)!==color) add(r+d,c+dc);
      else if(state.enPassant && state.enPassant[0]===r+d && state.enPassant[1]===c+dc) add(r+d,c+dc,{enPassant:true});
    }
  } else if(type==='N') {
    for(const [dr,dc] of [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]]) add(r+dr,c+dc);
  } else if(type==='K') {
    for(let dr=-1;dr<=1;dr++) for(let dc=-1;dc<=1;dc++) if(dr||dc) add(r+dr,c+dc);
    const home=color==='white'?7:0, enemy=opposite(color);
    if(r===home && c===4 && !inCheck(state,color)) {
      const cr=state.castling[color];
      if(cr.K && !state.board[home][5] && !state.board[home][6] && state.board[home][7]===`${color==='white'?'w':'b'}R` && !isAttacked(state,home,5,enemy) && !isAttacked(state,home,6,enemy)) add(home,6,{castle:'K'});
      if(cr.Q && !state.board[home][1] && !state.board[home][2] && !state.board[home][3] && state.board[home][0]===`${color==='white'?'w':'b'}R` && !isAttacked(state,home,3,enemy) && !isAttacked(state,home,2,enemy)) add(home,2,{castle:'Q'});
    }
  } else {
    const dirs=type==='R'?[[1,0],[-1,0],[0,1],[0,-1]]:type==='B'?[[1,1],[1,-1],[-1,1],[-1,-1]]:[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
    for(const [dr,dc] of dirs) { let rr=r+dr,cc=c+dc; while(inside(rr,cc)) { if(!state.board[rr][cc]) out.push({from:[r,c],to:[rr,cc]}); else { if(colorOf(state.board[rr][cc])!==color) out.push({from:[r,c],to:[rr,cc]}); break; } rr+=dr;cc+=dc; } }
  }
  return out;
}

function applyUnchecked(state, move, promotion='Q') {
  const s=clone(state), [[fr,fc],[tr,tc]]= [move.from,move.to];
  const piece=s.board[fr][fc], color=colorOf(piece), captured=s.board[tr][tc];
  s.board[fr][fc]=null;
  if(move.enPassant) s.board[fr][tc]=null;
  s.board[tr][tc]=typeOf(piece)==='P' && (tr===0||tr===7) ? `${piece[0]}${promotion}` : piece;
  if(move.castle) {
    if(move.castle==='K') { s.board[tr][5]=s.board[tr][7]; s.board[tr][7]=null; }
    else { s.board[tr][3]=s.board[tr][0]; s.board[tr][0]=null; }
  }
  if(typeOf(piece)==='K') s.castling[color]={K:false,Q:false};
  if(typeOf(piece)==='R') {
    if(fr===7&&fc===0) s.castling.white.Q=false; if(fr===7&&fc===7) s.castling.white.K=false;
    if(fr===0&&fc===0) s.castling.black.Q=false; if(fr===0&&fc===7) s.castling.black.K=false;
  }
  if(captured && typeOf(captured)==='R') {
    if(tr===7&&tc===0) s.castling.white.Q=false; if(tr===7&&tc===7) s.castling.white.K=false;
    if(tr===0&&tc===0) s.castling.black.Q=false; if(tr===0&&tc===7) s.castling.black.K=false;
  }
  s.enPassant=typeOf(piece)==='P' && Math.abs(tr-fr)===2 ? [(fr+tr)/2,fc] : null;
  s.halfmove=typeOf(piece)==='P'||captured||move.enPassant?0:s.halfmove+1;
  if(color==='black') s.fullmove++;
  s.turn=opposite(color);
  return s;
}

export function legalMovesFrom(state,r,c) {
  const p=state.board[r]?.[c]; if(!p||colorOf(p)!==state.turn||state.status!=='active') return [];
  return pseudoMoves(state,r,c).filter(m=>!inCheck(applyUnchecked(state,m),state.turn));
}
export function allLegalMoves(state,color=state.turn) {
  const original=state.turn, probe=original===color?state:{...state,turn:color}, moves=[];
  for(let r=0;r<8;r++) for(let c=0;c<8;c++) moves.push(...legalMovesFrom(probe,r,c));
  return moves;
}
export function playMove(state, from, to, promotion='Q') {
  const [fr,fc]=typeof from==='string'?parseSquare(from):from;
  const [tr,tc]=typeof to==='string'?parseSquare(to):to;
  if(![fr,fc,tr,tc].every(Number.isInteger)) return {ok:false,reason:'INVALID_SQUARE'};
  const move=legalMovesFrom(state,fr,fc).find(m=>m.to[0]===tr&&m.to[1]===tc);
  if(!move) return {ok:false,reason:'ILLEGAL_MOVE'};
  const piece=state.board[fr][fc], needsPromotion=typeOf(piece)==='P'&&(tr===0||tr===7);
  if(needsPromotion&&!['Q','R','B','N'].includes(promotion)) return {ok:false,reason:'INVALID_PROMOTION'};
  const next=applyUnchecked(state,move,promotion);
  const check=inCheck(next,next.turn), replies=allLegalMoves(next);
  if(replies.length===0) { next.status=check?'checkmate':'stalemate'; next.winner=check?state.turn:null; }
  else if(next.halfmove>=100) next.status='fifty-move-draw';
  next.history=[...state.history,{from:squareName(fr,fc),to:squareName(tr,tc),piece,promotion:needsPromotion?promotion:null,captured:state.board[tr][tc]??(move.enPassant?'en-passant':null),check}];
  return {ok:true,state:next,move,check};
}
