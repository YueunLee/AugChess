import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolvePieceSprite, resolvePieceSpriteType} from '../src/piece-sprite.js';
import {getOriginalAssetManifest, getPieceImageUrl} from '../src/asset-resolver.js';

const manifest = getOriginalAssetManifest();
const pieceMap = manifest.resolvers.pieceImageByColorAndType;

function localPath(url) {
  const parsed = new URL(url);
  assert.equal(parsed.protocol, 'file:');
  return decodeURIComponent(parsed.pathname);
}

test('UI-03 all base board piece codes resolve to the original local color sprites', () => {
  const expected = {K:'king', Q:'queen', R:'rook', B:'bishop', N:'knight', P:'pawn'};
  for (const color of ['white', 'black']) {
    const prefix = color === 'white' ? 'w' : 'b';
    for (const [code, type] of Object.entries(expected)) {
      assert.equal(resolvePieceSpriteType(null, `${prefix}${code}`), type);
      const resolved = resolvePieceSprite(null, `${prefix}${code}`, color);
      assert.equal(resolved.spriteType, type);
      assert.equal(resolved.spriteUrl, getPieceImageUrl(color, type));
    }
  }
});

test('UI-03 original canonical type aliases resolve without using display labels', () => {
  const cases = {
    'berolina-pawn':'berolinaPawn', 'colossus-core':'core',
    'transmission-tower':'transmissionTower', 'revolving-door':'revolvingDoor',
    'don-quixote':'donQuixote', 'prime-minister':'primeMinister',
    'standard-bearer':'standardBearer', 'checker-king':'checkerKing',
    'baby-bear':'babyBear', 'big-rook':'bigRook', 'big-bishop':'bigBishop',
    'royal-knight':'royalKnight', 'shotgun-king':'shotgunKing',
    'siege-ram':'siegeRam', 'magic-girl':'magicGirl', 'dark-wizard':'darkWizard',
    alibaba:'eagle', unicorn:'pegasus', 'log-rolling':'logRolling',
    'windmill-bishop':'windmillBishop', 'windmill-rook':'windmillRook'
  };
  for (const [canonical, sourceKey] of Object.entries(cases)) {
    assert.equal(resolvePieceSpriteType({typeOverride:canonical}, 'wP'), sourceKey, canonical);
    assert.ok(pieceMap.white[sourceKey], `missing original sprite key ${sourceKey}`);
  }
  assert.equal(resolvePieceSpriteType({typeOverride:{displayName:'임의 표시명',type:'big-rook'}}, 'wR'), 'bigRook');
});

test('UI-03 dynamic original piece art follows log, windmill, and beacon state', () => {
  assert.equal(resolvePieceSpriteType({typeOverride:'log',attributes:{logDir:null}},'wP'),'log');
  assert.equal(resolvePieceSpriteType({typeOverride:'log',attributes:{logDir:{dr:1,dc:0}}},'wP'),'logRolling');
  assert.equal(resolvePieceSpriteType({typeOverride:'windmill',attributes:{windmillMode:'bishop'}},'wR'),'windmillBishop');
  assert.equal(resolvePieceSpriteType({typeOverride:'windmill',attributes:{windmillMode:'rook'}},'wR'),'windmillRook');
  assert.equal(resolvePieceSpriteType({typeOverride:'beacon',attributes:{}},'wR'),'beacon');
  assert.equal(resolvePieceSpriteType({typeOverride:'beacon',attributes:{beaconActivation:{by:'white',remaining:2}}},'wR'),'beaconActive');
});

test('UI-03 every original source PIECE_FILES key resolves to an existing local asset', async () => {
  for (const [color, byType] of Object.entries(pieceMap)) {
    for (const [type, relativePath] of Object.entries(byType)) {
      const url = getPieceImageUrl(color, type);
      assert.ok(url, `${color}/${type} has no URL`);
      const absolutePath = localPath(url);
      const bytes = await readFile(absolutePath);
      assert.ok(bytes.byteLength > 0, `${color}/${type} is empty`);
      assert.ok(relativePath.endsWith(absolutePath.split('/').at(-1)));
    }
  }
});

test('UI-03 unknown canonical piece types do not silently fall back to a misleading sprite', () => {
  assert.equal(resolvePieceSpriteType({typeOverride:'unmapped-original-piece'},'wP'),'unmappedOriginalPiece');
  assert.deepEqual(resolvePieceSprite({typeOverride:'unmapped-original-piece'},'wP','white'), {
    spriteType:'unmappedOriginalPiece', spriteUrl:null
  });
  assert.equal(getPieceImageUrl('white','unmapped-original-piece'),null);
});

test('UI-03 board keeps the original square interaction and large-piece footprint metadata', async () => {
  const app = await readFile(new URL('../src/app.js', import.meta.url), 'utf8');
  const renderer = await readFile(new URL('../src/board-renderer.js', import.meta.url), 'utf8');
  const css = await readFile(new URL('../src/style.css', import.meta.url), 'utf8');
  assert.match(app, /import \{renderBoard\} from '\.\/board-renderer\.js'/u);
  assert.match(renderer, /square\.addEventListener\('click',\(\)=>onSquare\(name\)\)/u);
  assert.match(renderer, /square\.dataset\.largePieceFootprint=piece\.largeFootprint\.join\(' '\)/u);
  assert.match(renderer, /overlay\.dataset\.largePieceOverlay='true'/u);
  assert.match(renderer, /token\.style\.setProperty\('background-image'/u);
  assert.match(css, /\.piece-large-overlay\{[^}]*width:calc\(100% \* var\(--large-piece-span,2\)\);height:calc\(100% \* var\(--large-piece-span,2\)\)/u);
  assert.match(renderer, /largeSpan=piece=>piece\?\.attributes\?\.omegaChesstron===true/u);
});

test('UI-03 Omega Chesstron board variant resolves to the bundled source image', async () => {
  const omega = {typeOverride:'colossus', attributes:{omegaChesstron:true}};
  const resolved = resolvePieceSprite(omega, 'wR', 'white');
  const blackResolved = resolvePieceSprite(omega, 'bR', 'black');
  assert.equal(resolved.spriteType, 'omegaChesstron');
  assert.match(resolved.spriteUrl, /assets\/omega-chesstron-Bk9C397V\.png$/u);
  assert.match(blackResolved.spriteUrl, /assets\/omega-chesstron-black\.svg$/u);
  assert.notEqual(resolved.spriteUrl, blackResolved.spriteUrl);
  const bytes = await readFile(localPath(resolved.spriteUrl));
  const blackBytes = await readFile(localPath(blackResolved.spriteUrl));
  assert.ok(bytes.byteLength > 0 && blackBytes.byteLength > 0);
  const editor = await readFile(new URL('../src/board-editor.js', import.meta.url), 'utf8');
  const renderer = await readFile(new URL('../src/board-renderer.js', import.meta.url), 'utf8');
  assert.match(editor, /const span=entry\.type==='omegaChesstron'\?3:2/u);
  assert.match(renderer, /omegaChesstron===true\?3/u);
});

class FakeClassList {
  constructor() { this.values = new Set(); }
  add(...tokens) { for (const token of tokens) if (token) this.values.add(token); }
  contains(token) { return this.values.has(token); }
  reset(value) { this.values = new Set(String(value ?? '').split(/\s+/u).filter(Boolean)); }
}

class FakeElement {
  constructor(ownerDocument, tagName) {
    this.ownerDocument = ownerDocument;
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.dataset = {};
    this.attributes = {};
    this.listeners = new Map();
    this.classList = new FakeClassList();
    this.styleValues = {};
    this.style = {setProperty:(key,value)=>{this.styleValues[key]=value;}};
    this.isConnected = false;
  }
  set className(value) { this._className = String(value); this.classList.reset(value); }
  get className() { return this._className ?? ''; }
  append(child) { child.parentElement = this; child.isConnected = this.isConnected; this.children.push(child); }
  replaceChildren(...children) { this.children = []; for (const child of children) this.append(child); }
  setAttribute(name,value) { this.attributes[name] = String(value); }
  addEventListener(name,callback,options) { this.listeners.set(name,{callback,options}); }
  replaceWith(other) {
    const siblings = this.parentElement?.children;
    if (!siblings) return;
    const index = siblings.indexOf(this);
    if (index >= 0) { other.parentElement = this.parentElement; other.isConnected = this.isConnected; siblings[index] = other; }
  }
}

class FakeDocument {
  createElement(tagName) { return new FakeElement(this,tagName); }
}

function createBoardFixture() {
  const positionBoard = Array.from({length:8},()=>Array(8).fill(null));
  const identityBoard = Array.from({length:8},()=>Array(8).fill(null));
  const installations = Array.from({length:8},()=>Array.from({length:8},()=>[]));
  const pieces = {};
  const locate = square => ({row:8-Number(square[1]),col:square.charCodeAt(0)-97});
  const add = (square,code,instanceId,metadata) => {
    const {row,col}=locate(square);
    positionBoard[row][col]=code;
    identityBoard[row][col]={instanceId};
    pieces[instanceId]=metadata;
  };
  add('e1','wK','white-king',{color:'white',baseType:'king',typeOverride:null,statuses:[],attributes:{}});
  add('e8','bK','black-king',{color:'black',baseType:'king',typeOverride:null,statuses:[],attributes:{}});
  add('a2','wP','white-pawn',{color:'white',baseType:'pawn',typeOverride:null,statuses:[],attributes:{}});
  add('d4','bB','big-bishop',{color:'black',baseType:'bishop',typeOverride:'big-bishop',statuses:[],attributes:{largeAnchor:'d4',largeFootprint:['d4','e4','d5','e5'],largeMissingCells:[]}});
  add('g3','wR','windmill-rook',{color:'white',baseType:'rook',typeOverride:'windmill',statuses:[],attributes:{windmillMode:'rook'}});
  add('f3','bR','active-beacon',{color:'black',baseType:'rook',typeOverride:'beacon',statuses:[],attributes:{beaconActivation:{by:'black',remaining:2}}});
  add('h3','bN','unknown-piece',{color:'black',baseType:'knight',typeOverride:'unmapped-transform',statuses:[],attributes:{}});
  add('c3','wP','neutral-bomb',{color:'neutral',baseType:'pawn',typeOverride:'bomb',statuses:[],attributes:{}});
  return {
    position:{board:positionBoard,turn:'white'},
    pieceIdentity:{board:identityBoard},
    cardState:{pieces,board:{installations}}
  };
}

test('UI-03 headless board fixture renders 64 squares, original sprites, variants, large footprints, and targets', async () => {
  const {renderBoard} = await import('../src/board-renderer.js');
  const doc = new FakeDocument();
  const board = new FakeElement(doc,'div');
  board.isConnected = true;
  const clicked = [];
  renderBoard(board,createBoardFixture(),{
    selectedSquare:'e1',
    selectedMoves:[{intent:{payload:{to:'e2'}},inspection:{footprint:['e2','f2','e3','f3'],captures:[{square:'f3'}]},presentation:{footprint:['e2','f2','e3','f3'],captureSquares:['f3']}}],
    selectedCardUse:{mode:'targets',targetQuery:{squares:['a1']},squares:['b1']},
    onSquare:square=>clicked.push(square)
  });
  assert.equal(board.children.length,64);
  assert.ok(board.children.every(square=>square.tagName==='BUTTON'&&square.attributes.role==='gridcell'));
  const at = square => board.children.find(item=>item.dataset.square===square);
  assert.ok(at('e1').classList.contains('selected'));
  const pieceAt=square=>square.children.find(node=>node.className?.split(/\s+/u).includes('piece'))??null;
  const tokenAt=square=>pieceAt(square)?.children.find(node=>node.className?.split(/\s+/u).includes('piece-token'))??null;
  const backgroundAt=square=>tokenAt(square)?.styleValues['background-image']??'';
  assert.match(backgroundAt(at('e1')),/w_king\.svg/u);
  assert.match(backgroundAt(at('e8')),/b_king\.svg/u);
  assert.match(backgroundAt(at('a2')),/w_pawn\.svg/u);
  assert.match(backgroundAt(at('g3')),/w_windmill-rook\.svg/u);
  assert.ok(pieceAt(at('g3')).className.split(/\s+/u).includes('windmill'),'source wrapper uses the canonical piece type, not the dynamic sprite key');
  assert.equal(at('g3').dataset.pieceSpriteType,'windmillRook');
  assert.match(backgroundAt(at('f3')),/b_beacon-active\.svg/u);
  assert.ok(pieceAt(at('f3')).className.split(/\s+/u).includes('beacon'),'source wrapper keeps the canonical beacon class');
  assert.equal(at('f3').dataset.pieceSpriteType,'beaconActive');
  assert.match(backgroundAt(at('c3')),/bomb\.svg/u);
  assert.equal(at('c3').dataset.pieceSpriteType,'bomb');
  assert.ok(at('e2').classList.contains('move-target'));
  assert.ok(at('f2').classList.contains('move-target'));
  assert.ok(at('e3').classList.contains('move-target'));
  assert.ok(at('f3').classList.contains('capture-target'));
  assert.equal(at('f2').dataset.square,'f2');
  assert.ok(at('a1').classList.contains('card-target'));
  assert.ok(at('b1').classList.contains('card-selected'));
  assert.ok(at('d4').classList.contains('large-piece-anchor'));
  assert.equal(at('d4').dataset.largePieceFootprint,'d4 e4 d5 e5');
  const overlay=at('d4').children.find(child=>child.dataset.largePieceOverlay==='true');
  assert.ok(overlay);
  assert.match(overlay.children[0].children[0].styleValues['background-image'],/b_bishop\.svg/u);
  assert.equal(at('e4').dataset.largeFootprintOwnerPieceIds, at('d4').dataset.pieceId);
  assert.equal(at('e4').children.length,0);
  assert.equal(at('e4').classList.contains('large-footprint-cell'), false);
  assert.equal(tokenAt(at('h3')).textContent,'unm');
  at('e1').listeners.get('click').callback();
  assert.deepEqual(clicked,['e1']);
});

test('UI-03 large-piece square offsets retain the anchor geometry', async () => {
  const {renderBoard} = await import('../src/board-renderer.js');
  const doc = new FakeDocument();
  const board = new FakeElement(doc,'div');
  board.isConnected = true;
  renderBoard(board,createBoardFixture());
  const anchor=board.children.find(square=>square.dataset.square==='d4');
  assert.equal(anchor.children[0].className,'piece-large-overlay');
  assert.equal(anchor.children[0].styleValues['--large-piece-offset-x'],'0%');
  assert.equal(anchor.children[0].styleValues['--large-piece-offset-y'],'0%');
});
