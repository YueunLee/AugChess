import test from 'node:test';
import assert from 'node:assert/strict';
import {
  resolveHighwayVisualConnections,
  resolveRevolvingDoorMarkersAt,
  resolveSimpleEditorAuraOverlays
} from '../src/board-visuals.js';

const emptyBoard = () => Array.from({length:8},()=>Array(8).fill(null));

test('revolving-door markers follow the original clockwise eight-square ring and flip by 180 degrees',()=>{
  const board=emptyBoard();
  board[3][3]={type:'revolvingDoor'};
  const offsets=[[-1,-1],[-1,0],[-1,1],[0,1],[1,1],[1,0],[1,-1],[0,-1]];
  const ring=offsets.map(([dr,dc])=>({row:3+dr,col:3+dc}));
  for(let index=0;index<ring.length;index++){
    const point=ring[index],next=ring[(index+1)%ring.length];
    const angle=(Math.atan2(next.row-point.row,next.col-point.col)*180/Math.PI+360)%360;
    assert.deepEqual(resolveRevolvingDoorMarkersAt(board,point.row,point.col),[angle]);
    assert.deepEqual(resolveRevolvingDoorMarkersAt(board,point.row,point.col,true),[(angle+180)%360]);
  }
});

test('revolving-door markers are omitted unless all eight ring cells are in bounds',()=>{
  const board=emptyBoard();
  board[0][0]={type:'revolvingDoor'};
  assert.deepEqual(resolveRevolvingDoorMarkersAt(board,0,1),[]);
  board[3][3]={type:'revolvingDoor'};
  assert.deepEqual(resolveRevolvingDoorMarkersAt(board,2,2),[0]);
});

test('highway network follows source rule lanes and explicit rule-object cells',()=>{
  const state={highway:true,highwayCells:[]};
  assert.deepEqual(resolveHighwayVisualConnections(state,3,1),['north','south']);
  assert.equal(resolveHighwayVisualConnections(state,3,2),null);
  assert.deepEqual(resolveHighwayVisualConnections({highway:false,highwayCells:[{row:3,col:3},{row:3,col:4},{row:4,col:3}]},3,3),['east','south']);
  assert.deepEqual(resolveHighwayVisualConnections(state,3,1,8,8,true),['south','north']);
});

test('source editor aura bounds are clipped at board edges and mirrored when flipped',()=>{
  const board=emptyBoard();
  board[0][0]={type:'paladin'};
  board[3][3]={type:'clockwork'};
  board[7][7]={type:'siren'};
  const normal=resolveSimpleEditorAuraOverlays(board);
  assert.deepEqual(normal.map(({row,col,className,left,top,width,height})=>({row,col,className,left,top,width,height})),[
    {row:0,col:0,className:'paladin-aura-area',left:0,top:0,width:25,height:25},
    {row:3,col:3,className:'clockwork-aura-area',left:25,top:25,width:37.5,height:37.5},
    {row:7,col:7,className:'siren-aura-area',left:75,top:75,width:25,height:25}
  ]);
  const flipped=resolveSimpleEditorAuraOverlays(board,true);
  assert.deepEqual(flipped.map(({row,col,left,top,width,height})=>({row,col,left,top,width,height})),[
    {row:0,col:0,left:75,top:75,width:25,height:25},
    {row:3,col:3,left:37.5,top:37.5,width:37.5,height:37.5},
    {row:7,col:7,left:0,top:0,width:25,height:25}
  ]);
});
