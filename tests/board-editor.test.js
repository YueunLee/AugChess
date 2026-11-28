import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomBytes, randomUUID } from 'node:crypto';
import { createDefaultEditorSetup, validateEditorSetupShape, editorPieceFootprint, editorRuleObjectFootprint } from '../src/board-editor.js';
import { CARD_CATALOG_V19 } from '../src/catalog.js';
import { createGameConfiguration } from '../src/engine-v19-source.js';
import { createV19LocalSession } from '../src/v19-session.js';

const seed = () => randomBytes(32).toString('base64url');

test('board editor starts from a standard editable 8x8 position with unconstrained empty decks', () => {
  const setup = createDefaultEditorSetup();
  assert.equal(validateEditorSetupShape(setup), null);
  assert.equal(setup.board.length, 8);
  assert.equal(setup.board[0].length, 8);
  assert.deepEqual(setup.board[0].map(piece => piece.type), ['rook','knight','bishop','queen','king','bishop','knight','rook']);
  assert.equal(setup.board[1].every(piece => piece.type === 'pawn' && piece.color === 'black'), true);
  assert.equal(setup.board[6].every(piece => piece.type === 'pawn' && piece.color === 'white'), true);
  assert.deepEqual(setup.decks, {white: [], black: []});
  assert.equal(setup.details.turn, 'white');
});


test('board editor calculates 2x2 large-piece and black-hole footprints correctly', () => {
  assert.deepEqual(editorPieceFootprint({type:'bigRook'},2,3),[
    {row:2,col:3},{row:2,col:4},{row:3,col:3},{row:3,col:4}
  ]);
  assert.deepEqual(editorPieceFootprint({type:'omegaChesstron'},2,3),Array.from({length:9},(_,index)=>({row:2+Math.floor(index/3),col:3+index%3})));
  assert.deepEqual(editorPieceFootprint({type:'bigBishop'},2,3),[
    {row:2,col:3},{row:2,col:4},{row:3,col:3},{row:3,col:4}
  ]);
  assert.deepEqual(editorRuleObjectFootprint({type:'blackHole',row:5,col:6}),[
    {row:5,col:6},{row:5,col:7},{row:6,col:6},{row:6,col:7}
  ]);
});

test('board editor shape guard rejects unsupported wide boards and malformed turn/deck inputs', () => {
  const setup = createDefaultEditorSetup();
  setup.board = Array.from({length:12},()=>Array(12).fill(null));
  assert.match(validateEditorSetupShape(setup), /8×8/);
  const valid = createDefaultEditorSetup();
  valid.details.turn = 'sideways';
  assert.match(validateEditorSetupShape(valid), /턴/);
  const missingDeck = createDefaultEditorSetup();
  delete missingDeck.decks.black;
  assert.match(validateEditorSetupShape(missingDeck), /카드 덱/);
  const maximumDeck = createDefaultEditorSetup();
  maximumDeck.decks.white = Array(4096).fill('amazon');
  assert.equal(validateEditorSetupShape(maximumDeck), null);
  maximumDeck.decks.white.push('amazon');
  assert.match(validateEditorSetupShape(maximumDeck), /4096/);
});

test('board editor reports V19-incompatible effect targets with square, piece and effect context', () => {
  const cases = [
    { type:'pawn', effect:'grudge', expected:/a2.*폰.*원한.*적용할 수 없습니다/u },
    { type:'monster', effect:'recurrence', expected:/a2.*괴물 기물.*회귀.*적용할 수 없습니다/u },
    { type:'pawn', effect:'chimera', expected:/a2.*폰.*키메라.*메이저 기물/u }
  ];
  for (const item of cases) {
    const setup=createDefaultEditorSetup();
    setup.board[6][0]={color:'white',type:item.type,moved:false,effects:[{id:item.effect}]};
    assert.match(validateEditorSetupShape(setup),item.expected);
  }
  const compatible=createDefaultEditorSetup();
  compatible.board[7][3].effects=[{id:'grudge'},{id:'recurrence'},{id:'chimera'},{id:'metalized'}];
  assert.equal(validateEditorSetupShape(compatible),null);
});

test('V19 engine and editor guard agree on incompatible grudge, recurrence and chimera targets', async () => {
  for (const [type,effect] of [['pawn','grudge'],['monster','recurrence'],['pawn','chimera']]) {
    const setup=createDefaultEditorSetup();
    setup.board[6][0]={color:'white',type,moved:false,effects:[{id:effect}]};
    assert.match(validateEditorSetupShape(setup),/a2/u);
    await assert.rejects(
      () => createGameConfiguration({mode:'editor',editorSetup:setup}),
      /Invalid editor game setup/u
    );
  }
});

test('board editor rejects per-piece effect overflow before the engine start step', () => {
  const setup=createDefaultEditorSetup();
  setup.board[7][0].effects=Array.from({length:17},(_,index)=>({id:`custom${index}`}));
  assert.match(validateEditorSetupShape(setup),/a1 기물의 효과는 최대 16개/u);
});

test('editor effect controls show compatibility reasons and disable incompatible choices immediately', () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const module = fs.readFileSync(path.join(root, 'src/board-editor.js'), 'utf8');
  assert.match(module,/editorEffectTargetCompatibilityV19\(effect\.id,entry\)/u);
  assert.match(module,/cb\.disabled=Boolean\(reason\)&&!checked/u);
  assert.match(module,/data-effect-reason/u);
  assert.match(module,/기물을 먼저 선택해야 합니다/u);
  assert.match(module,/효과는 최대 16개까지 지정할 수 있습니다/u);
});

test('V19 editor configuration accepts decks beyond the former normal 3-card and chaos/grand 6-card slots', async () => {
  const setup = createDefaultEditorSetup();
  const selectable = CARD_CATALOG_V19.filter(card => card.enabled !== false && card.draftCategory !== 'RULE').map(card => card.id);
  assert.ok(selectable.length > 12);
  setup.decks.white = selectable.slice(0, 12);
  setup.decks.black = selectable.slice(12, 23);
  const configuration = await createGameConfiguration({mode:'editor', editorSetup:setup});
  assert.equal(configuration.mode, 'editor');
  assert.equal(configuration.editorSetup.decks.white.length, 12);
  assert.equal(configuration.editorSetup.decks.black.length, 11);
});

test('V19 editor session preserves custom pieces, moved flags, effects, linked effects, rule objects and large decks', async () => {
  const setup = createDefaultEditorSetup();
  setup.board[3][3] = {color:'white',type:'archbishop',moved:true,effects:[
    {id:'freeze',remaining:2},
    {id:'chain',linkId:'editor-chain-test',role:'source'}
  ]};
  setup.board[4][4] = {color:'black',type:'paladin',moved:false,effects:[
    {id:'sacrificeProtection'},
    {id:'chain',linkId:'editor-chain-test',role:'partner'}
  ]};
  setup.ruleObjects = [
    {id:'portal-a',type:'portal',row:2,col:2,movable:true},
    {id:'portal-b',type:'portal',row:5,col:5,movable:true},
    {id:'high-ground-1',type:'highGround',row:3,col:4,movable:true}
  ];
  // Exceed both the old 3/6 slot counts and the old 64-card inventory bound.
  setup.decks.white = Array(70).fill('amazon');
  setup.decks.black = Array(68).fill('alekhine-machine-gun');
  const configuration = await createGameConfiguration({mode:'editor',editorSetup:setup});
  const session = await createV19LocalSession({
    gameId:randomUUID(), configuration, seed:seed(), atMs:Date.now(), now:()=>Date.now()
  });
  const game = session.game;
  assert.equal(session.status, 'ACTIVE');
  assert.equal(game.configuration.mode, 'editor');
  assert.equal(game.cardState.inventories.white.length, 70);
  assert.equal(game.cardState.inventories.black.length, 68);
  assert.ok(game.cardState.effects.global.some(effect => effect.kind === 'portal-pair'));
  assert.ok(game.cardState.effects.global.some(effect => effect.kind === 'chain-bond'));
  assert.ok(game.cardState.board.installations[3][4].some(item => item.kind === 'high-ground'));
  const whiteId = game.pieceIdentity.board[3][3].instanceId;
  const blackId = game.pieceIdentity.board[4][4].instanceId;
  assert.equal(game.cardState.pieces[whiteId].typeOverride, 'archbishop');
  assert.equal(game.cardState.pieces[whiteId].attributes.moved, true);
  assert.ok(game.cardState.pieces[whiteId].statuses.includes('frozen'));
  assert.equal(game.cardState.pieces[blackId].typeOverride, 'paladin');
  assert.ok(game.cardState.pieces[blackId].statuses.includes('sacrifice-protection'));
});


test('piece palette exactly matches the V19 editor piece-type allowlist', () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const editor = fs.readFileSync(path.join(root, 'src/board-editor.js'), 'utf8');
  const engine = fs.readFileSync(path.join(root, 'src/engine-v19-source.js'), 'utf8');
  const uiBlock = editor.match(/const PIECES = \[([\s\S]*?)\n\];/)?.[1];
  const engineStart = engine.indexOf('const EDITOR_PIECE_TYPES =');
  const engineOpen = engine.indexOf('[', engineStart);
  const engineClose = engine.indexOf('\n]);', engineOpen);
  const engineBlock = engine.slice(engineOpen + 1, engineClose);
  assert.ok(uiBlock, 'UI piece palette source found');
  assert.ok(engineBlock, 'V19 editor piece allowlist source found');
  const uiTypes = [...uiBlock.matchAll(/\['([^']+)'/g)].map(match => match[1]).sort();
  const engineTypes = [...engineBlock.matchAll(/"([^"]+)"/g)].map(match => match[1]).sort();
  assert.deepEqual(uiTypes, engineTypes);
});

test('board editor is connected to the running page and exposes JSON setup transfer', () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
  const html = read('v19-reference.html');
  const app = read('src/app.js');
  assert.match(html, /id="open-board-editor"/);
  assert.match(html, /board-editor\.css/);
  assert.match(app, /createBoardEditor/);
  assert.match(app, /mode:'editor',editorSetup/);
  const module = read('src/board-editor.js');
  assert.match(module, /JSON 설정 불러오기/);
  assert.match(module, /현재 설정 JSON 내보내기/);
  assert.match(module, /고급 기물 상태 JSON/);
  assert.match(module, /카드 장수 제한 없이 백·흑 덱을 구성할 수 있습니다/);
  assert.doesNotMatch(module, /양자 중첩/);
  assert.match(module, /LARGE_PIECE_TYPES/);
});


test('neutral RULE-object palette follows the captured original editor tile model without exposing unsupported wall pieces', () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const editor = fs.readFileSync(path.join(root, 'src/board-editor.js'), 'utf8');
  const css = fs.readFileSync(path.join(root, 'src/simple-editor-reference.css'), 'utf8');
  const objectsBlock = editor.match(/const OBJECTS = \[([\s\S]*?)\n\];/)?.[1];
  assert.ok(objectsBlock, 'RULE-object palette source found');
  const objectTypes = [...objectsBlock.matchAll(/\['([^']+)'/g)].map(match => match[1]);
  for (const type of ['whiteFlag','blackFlag','monster','football','crown','bomb','blackHole','platform','portal','highGround','highway','conveyorUp','conveyorDown','conveyorLeft','conveyorRight','collapsed']) {
    assert.ok(objectTypes.includes(type), `neutral palette includes ${type}`);
  }
  assert.ok(!objectTypes.includes('wall'), 'unsupported wall is not offered');
  assert.match(editor, /\['neutral','기타'\]/u);
  assert.match(editor, /data-simple-misc-tool/u);
  assert.match(editor, /'high-ground'/u);
  assert.match(editor, /'highway'/u);
  assert.match(editor, /'editor-conveyor-icon'/u);
  assert.match(editor, /'collapsed'/u);
  assert.match(editor, /function selectBoardObject\(type\)/u);
  assert.match(editor, /simple-editor-card-library/u);
  assert.match(editor, /simple-editor-library-dialog/u);
  assert.match(editor, /data-simple-card-phase/u);
  assert.match(editor, /function openCardLibrary\(color,index\)/u);
  assert.match(editor, /function closeCardLibrary\(\)/u);
  assert.match(editor, /＋ 카드 추가/u);
  assert.match(css, /\.simple-editor-card-library\[hidden\]/u);
  assert.match(css, /\.simple-editor-library-dialog/u);
  assert.match(css, /\.simple-editor-misc-effect\.high-ground/u);
  assert.match(css, /\.simple-editor-misc-effect\.highway/u);
  assert.match(css, /\.simple-editor-misc-effect\.editor-conveyor-icon/u);
  assert.match(css, /\.simple-editor-misc-effect\.collapsed/u);
});


test('board editor root is connected before first render and can recover from a partial initialization', () => {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const editor = fs.readFileSync(path.join(root, 'src/board-editor.js'), 'utf8');
  const ensureStart = editor.indexOf('function ensureRoot()');
  const attachAt = editor.indexOf('document.body.append(root)', ensureStart);
  const firstRenderAt = editor.indexOf('renderAll();', ensureStart);
  const initializedAt = editor.indexOf("root.dataset.editorInitialized='true'", ensureStart);
  const openAt = editor.indexOf('open(){', initializedAt);
  assert.ok(ensureStart >= 0, 'lazy editor root initializer exists');
  assert.ok(attachAt > ensureStart && attachAt < firstRenderAt, 'root is attached before renderAll performs document-dependent lookups');
  assert.ok(firstRenderAt > attachAt && initializedAt > firstRenderAt, 'editor is marked initialized only after first render completes');
  assert.match(editor, /root\?\.dataset\.editorInitialized==='true' && root\.isConnected/u, 'partial or detached roots are rebuilt rather than reused');
  assert.match(editor, /root\.querySelector\('#editor-piece-label'\)/u, 'inspector queries are scoped to the editor root');
  assert.match(editor.slice(openAt, openAt + 900), /document\.body\.classList\.remove\('simple-board-editor-open'\)/u, 'failed initialization releases the body scroll lock');
  assert.match(editor.slice(openAt, openAt + 900), /document\.documentElement\.classList\.remove\('simple-board-editor-open'\)/u, 'failed initialization releases the document scroll lock');
  const app = fs.readFileSync(path.join(root, 'src/app.js'), 'utf8');
  assert.match(app, /Board editor failed to initialize/u, 'toolbar reports initialization errors instead of silently leaving a blank screen');
});
