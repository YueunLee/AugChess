import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {
  clearEditorPieceFootprint,
  editorLargePieceAnchorAt,
  editorPieceFootprint,
  editorPieceBadge,
  editorPlacementAnchor,
  getEditorPiecePaletteEntries
} from '../src/board-editor.js';
import {getPieceImageUrl} from '../src/asset-resolver.js';
import {largeBodyClipPath} from '../src/large-piece-geometry.js';
import {findLargePieceAtSquare, moveCapturesSquare, moveCoversSquare, moveTargetSquares} from '../src/move-targets.js';
import {createDefaultEditorSetup} from '../src/board-editor.js';
import {createGameConfiguration, createV19LocalSession} from '../src/v19-session.js';

const SOURCE_PALETTE_ORDER = [
  'king','queen','rook','bishop','knight','pawn',
  'berolinaPawn','fanatic','squire','checker','alfil','missionary','eagle','camel','log','standardBearer','guard','checkerKing','lobster','medium','protestant','killer','knightmaster','paladin','campfire','cannon','grasshopper','man','assassin','windmill','babyBear','revolvingDoor','octopus','clockwork','parrot','herald','pegasus','dragon','transmissionTower','barrier','offering','wanderer','siegeRam','slime','trickster','princess','magicGirl','siren','donQuixote','archbishop','cardinal','berserker','bigRook','bigBishop','chancellor','thief','hedgehog','primeMinister','jester','reaper','recruiter','wizard','idol','undead','brutus','colossus','grappler','amazon','hook',
  'bear','omegaChesstron','core','scarecrow','monster','crown','vip','royalKnight','merchant'
];

test('editor transform palette follows the source ordering and its BIG/MER badges', () => {
  assert.deepEqual(getEditorPiecePaletteEntries().map(entry => entry.type), SOURCE_PALETTE_ORDER);
  assert.equal(editorPieceBadge('bigRook'), 'BIG');
  assert.equal(editorPieceBadge('bigBishop'), 'BIG');
  assert.equal(editorPieceBadge('merchant'), 'MER');
  assert.equal(editorPieceBadge('rook'), '');
  assert.equal(editorPieceBadge('bishop'), '');
  assert.equal(editorPieceBadge('king'), '');
});

test('black Omega Chesstron resolves to the actual black SVG, not the white PNG', async () => {
  const white = getPieceImageUrl('white', 'omegaChesstron');
  const black = getPieceImageUrl('black', 'omegaChesstron');
  assert.match(white, /omega-chesstron-[A-Za-z0-9_-]+\.png$/u);
  assert.match(black, /omega-chesstron-black\.svg$/u);
  assert.notEqual(white, black);
  const svg = await readFile(new URL('../assets/omega-chesstron-black.svg', import.meta.url), 'utf8');
  assert.match(svg, /<svg[\s>]/u);
  assert.match(svg, /#000|black|currentColor/iu);
});

test('Omega placement uses the source center-cell-to-anchor coordinate transform', () => {
  assert.deepEqual(editorPlacementAnchor({type:'omegaChesstron'}, 4, 4), {row:3,col:3});
  assert.deepEqual(editorPlacementAnchor({type:'bigRook'}, 4, 4), {row:4,col:4});
  assert.deepEqual(editorPlacementAnchor({type:'bigBishop'}, 4, 4), {row:4,col:4});
});

test('placing a large footprint removes every touched piece and any touched large-piece owner', () => {
  const board = Array.from({length:8}, () => Array(8).fill(null));
  const queen = {type:'queen',color:'white'};
  const bigRook = {type:'bigRook',color:'black'};
  const bishop = {type:'bishop',color:'white'};
  board[2][2] = queen;
  board[3][3] = bigRook;
  board[4][4] = bishop;
  const omegaFootprint = Array.from({length:3}, (_,dr) => Array.from({length:3}, (_,dc) => ({row:2+dr,col:2+dc}))).flat();
  assert.equal(editorLargePieceAnchorAt(board, 4, 4).piece, bigRook);
  const removed = clearEditorPieceFootprint(board, omegaFootprint);
  assert.equal(removed.length, 3);
  assert.ok(removed.includes(queen));
  assert.ok(removed.includes(bigRook));
  assert.ok(removed.includes(bishop));
  assert.ok(board.flat().every(piece => piece === null));
});


test('fractured big rook and big bishop footprints omit their missing cells', () => {
  const piece={type:'bigRook',largeMissingCells:[0]};
  assert.deepEqual(editorPieceFootprint(piece,3,4),[
    {row:3,col:4},{row:4,col:3},{row:4,col:4}
  ]);
  const board=Array.from({length:8},()=>Array(8).fill(null));
  board[3][4]=piece;
  assert.equal(editorLargePieceAnchorAt(board,3,3),null);
  assert.equal(editorLargePieceAnchorAt(board,3,4)?.piece,piece);
  assert.equal(editorLargePieceAnchorAt(board,4,3)?.piece,piece);
  assert.equal(editorLargePieceAnchorAt(board,4,4)?.piece,piece);
});

test('a missing fractured body cell can be occupied without removing its large-piece owner', () => {
  const board=Array.from({length:8},()=>Array(8).fill(null));
  const damaged={type:'bigBishop',color:'white',largeMissingCells:[0]};
  board[3][4]=damaged;
  const replacement={type:'queen',color:'black'};
  const removed=clearEditorPieceFootprint(board,[{row:3,col:3}]);
  board[3][3]=replacement;
  assert.deepEqual(removed,[]);
  assert.equal(board[3][4],damaged);
  assert.equal(board[3][3],replacement);
});

test('a live V19 large-piece move exposes every destination body cell and the exact captured cell', async () => {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({length:8}, () => Array(8).fill(null));
  setup.board[7][7] = {color:'white',type:'king',moved:true,effects:[]};
  setup.board[0][7] = {color:'black',type:'king',moved:true,effects:[]};
  setup.board[5][1] = {color:'white',type:'bigRook',moved:true,effects:[]};
  setup.board[0][2] = {color:'black',type:'pawn',moved:true,effects:[]};
  const configuration = await createGameConfiguration({mode:'editor',editorSetup:setup});
  const session = await createV19LocalSession({
    gameId:'30000000-0000-4000-8000-000000000005',
    configuration,
    seed:Buffer.alloc(32,35).toString('base64url'),
    atMs:0,
    now:() => 0
  });
  const origin = findLargePieceAtSquare(session.game, 'c3');
  assert.ok(origin);
  assert.equal(origin.anchor, 'b3');
  assert.equal(origin.piece.color, 'white');

  const query = session.listMoves('white', 'b3');
  const capture = query.allowed.find(move => move.intent.payload.to === 'b8');
  assert.ok(capture);
  assert.deepEqual(moveTargetSquares(capture), ['b8','c8','b7','c7']);
  for (const square of ['b8','c8','b7','c7']) assert.equal(moveCoversSquare(capture, square), true, square);
  assert.equal(moveCapturesSquare(capture, 'c8'), true);
  assert.equal(moveCapturesSquare(capture, 'b8'), false);
});

test('large-piece lookup resolves each occupied body cell to the same anchor', () => {
  const game = {
    pieceIdentity:{board:Array.from({length:8},()=>Array(8).fill(null))},
    cardState:{pieces:{
      'large-1':{color:'black',typeOverride:'big-bishop',attributes:{largeAnchor:'d4',largeFootprint:['d4','e4','d5','e5']}}
    }}
  };
  for (const square of ['d4','e4','d5','e5']) {
    const found = findLargePieceAtSquare(game,square);
    assert.equal(found?.instanceId,'large-1');
    assert.equal(found?.anchor,'d4');
  }
});


test('gameplay board does not draw non-source footprint area borders or overlap warnings', async () => {
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  const css=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
  assert.doesNotMatch(renderer,/classList\.add\('large-footprint-(?:cell|missing|overlap)'\)/u);
  assert.doesNotMatch(css,/\.large-footprint-(?:cell|missing|overlap)\s*\{/u);
});

test('editor large-piece overlays are visual-only and do not add a visible footprint label', async () => {
  const source = await readFile(new URL('../src/board-editor.js', import.meta.url), 'utf8');
  const css = await readFile(new URL('../src/simple-editor-local.css', import.meta.url), 'utf8');
  assert.match(source, /cell\.dataset\.simpleBoardPiece=`\$\{logicalRow\},\$\{logicalCol\}`/u);
  assert.match(source, /cell\.draggable=true/u);
  assert.match(source, /large\.setAttribute\('aria-hidden','true'\)/u);
  assert.match(source, /el\('span','','simple-editor-large-piece'\)/u);
  assert.doesNotMatch(source, /대형 기물 영역/u);
  assert.match(css, /\.simple-board-editor \.simple-editor-large-piece\s*\{[^}]*pointer-events:\s*none/isu);
});


test('fractured large-piece clipping matches the source polygons and board-flip index', () => {
  const expected = [
    'polygon(50% 0,100% 0,100% 100%,0 100%,0 50%,50% 50%)',
    'polygon(0 0,50% 0,50% 50%,100% 50%,100% 100%,0 100%)',
    'polygon(0 0,100% 0,100% 100%,50% 100%,50% 50%,0 50%)',
    'polygon(0 0,100% 0,100% 50%,50% 50%,50% 100%,0 100%)'
  ];
  for (let missing = 0; missing < 4; missing += 1) {
    assert.equal(largeBodyClipPath({largeMissingCells:[missing]}), expected[missing]);
    assert.equal(largeBodyClipPath({largeMissingCells:[missing]}, true), expected[3 - missing]);
  }
  assert.equal(largeBodyClipPath({type:'omegaChesstron'}), '');
  assert.equal(largeBodyClipPath({largeMissingCells:[]}), '');
});

test('gameplay and editor renderers apply the source fracture clip path', async () => {
  const {readFile} = await import('node:fs/promises');
  const editor = await readFile(new URL('../src/board-editor.js', import.meta.url), 'utf8');
  const renderer = await readFile(new URL('../src/board-renderer.js', import.meta.url), 'utf8');
  assert.match(editor, /large\.style\.clipPath=largeBodyClipPath\(entry,boardFlipped\)/u);
  assert.match(renderer, /overlay\.style\.clipPath=largeBodyClipPath\(\{largeMissingCells:piece\.largeMissingCells\},boardFlipped\)/u);
});
