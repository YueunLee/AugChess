import test from 'node:test';
import assert from 'node:assert/strict';
import {initialState,legalMovesFrom,playMove,inCheck,allLegalMoves} from '../src/engine.js';

test('initial position has 20 legal moves',()=>{const s=initialState();assert.equal(allLegalMoves(s).length,20);});
test('pawn double-step sets en-passant target',()=>{let s=initialState();let r=playMove(s,'e2','e4');assert.equal(r.ok,true);assert.deepEqual(r.state.enPassant,[5,4]);assert.equal(r.state.turn,'black');});
test('blocked rook has no legal moves',()=>{const s=initialState();assert.equal(legalMovesFrom(s,7,0).length,0);});
test('knight can jump from b1',()=>{const s=initialState();assert.deepEqual(legalMovesFrom(s,7,1).map(m=>m.to),[[5,0],[5,2]]);});
test('illegal move is rejected without mutating input',()=>{const s=initialState();const before=JSON.stringify(s);assert.equal(playMove(s,'e2','e5').ok,false);assert.equal(JSON.stringify(s),before);});
test('castling is available after clearing path and preserving king safety',()=>{let s=initialState();for(const [a,b] of [['g1','f3'],['a7','a6'],['g2','g3'],['a6','a5'],['f1','g2'],['b7','b6']]){const r=playMove(s,a,b);assert.equal(r.ok,true,`${a}-${b}`);s=r.state;}assert.ok(legalMovesFrom(s,7,4).some(m=>m.castle==='K'));});
test('checkmate is detected (Fool’s Mate)',()=>{let s=initialState();for(const [a,b] of [['f2','f3'],['e7','e5'],['g2','g4'],['d8','h4']]){const r=playMove(s,a,b);assert.equal(r.ok,true);s=r.state;}assert.equal(s.status,'checkmate');assert.equal(s.winner,'black');});
