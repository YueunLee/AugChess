import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {resolvePieceEffects} from '../src/piece-effects.js';
import {createPieceEffectPreview,renderBoard,resolveBoardCheckState} from '../src/board-renderer.js';
import {createGameConfiguration,createV19LocalSession,restoreV19LocalSession} from '../src/v19-session.js';
import {createDefaultEditorSetup} from '../src/board-editor.js';
import {createBarrierSession} from './helpers/barrier-source-session.js';
import {selectableMovesFromQuery} from '../src/move-targets.js';

class FakeClassList {
  constructor(){this.values=new Set();}
  add(...tokens){for(const token of tokens)if(token)this.values.add(token);}
  contains(token){return this.values.has(token);}
  reset(value){this.values=new Set(String(value??'').split(/\s+/u).filter(Boolean));}
}
class FakeHTMLCollection {
  constructor(){this.nodes=[];}
  get length(){return this.nodes.length;}
  item(index){return this.nodes[index]??null;}
  push(...nodes){
    for(const node of nodes){
      const index=this.nodes.length;
      this.nodes.push(node);
      Object.defineProperty(this,String(index),{configurable:true,enumerable:true,get:()=>this.nodes[index]});
    }
  }
  clear(){for(const key of Object.keys(this))if(/^\d+$/u.test(key))delete this[key];this.nodes=[];}
  [Symbol.iterator](){return this.nodes[Symbol.iterator]();}
}
class FakeElement {
  constructor(ownerDocument,tagName){
    this.ownerDocument=ownerDocument;this.tagName=tagName.toUpperCase();this.children=ownerDocument?.htmlCollectionChildren?new FakeHTMLCollection():[];
    this.dataset={};this.attributes={};this.listeners=new Map();this.classList=new FakeClassList();
    this.styleValues={};this.style={setProperty:(key,value)=>{this.styleValues[key]=value;}};this.isConnected=false;
  }
  set className(value){this._className=String(value);this.classList.reset(value);}
  get className(){return this._className??'';}
  append(...children){for(const child of children){child.parentElement=this;child.isConnected=this.isConnected;this.children.push(child);}}
  replaceChildren(...children){if(this.children instanceof FakeHTMLCollection)this.children.clear();else this.children=[];this.append(...children);}
  setAttribute(name,value){this.attributes[name]=String(value);}
  getAttribute(name){return this.attributes[name]??null;}
  addEventListener(name,callback,options){this.listeners.set(name,{callback,options});}
  replaceWith(other){const siblings=this.parentElement?.children;if(!siblings)return;const index=siblings.indexOf(this);if(index>=0){other.parentElement=this.parentElement;other.isConnected=this.isConnected;siblings[index]=other;}}
}
class FakeDocument {
  constructor({htmlCollectionChildren=false}={}){this.htmlCollectionChildren=htmlCollectionChildren;}
  createElement(tagName){return new FakeElement(this,tagName);}
  createElementNS(_namespace,tagName){return new FakeElement(this,tagName);}
}
function createState(metadata,{catalogHash=null,fullmoveNumber=1,turn='white'}={}){
  const board=Array.from({length:8},()=>Array(8).fill(null));
  const identities=Array.from({length:8},()=>Array(8).fill(null));
  const pieces={};
  const add=(square,code,id,piece)=>{const row=8-Number(square[1]),col=square.charCodeAt(0)-97;board[row][col]=code;identities[row][col]={instanceId:id};pieces[id]=piece;};
  add('e1','wK','p-effect',metadata);
  add('e8','bK','p-king',{color:'black',baseType:'king',typeOverride:null,statuses:[],attributes:{}});
  return {position:{board,turn,fullmoveNumber},pieceIdentity:{board:identities},cardState:{profile:catalogHash?{catalogHash}:undefined,pieces,board:{installations:Array.from({length:8},()=>Array.from({length:8},()=>[]))}}};
}
function at(board,square){return board.children.find(node=>node.dataset.square===square);}
function placePiece(state,square,code,id,piece){const row=8-Number(square[1]),col=square.charCodeAt(0)-97;state.position.board[row][col]=code;state.pieceIdentity.board[row][col]={instanceId:id};state.cardState.pieces[id]=piece;}
function pieceOf(square){
  const visit=node=>{if(node?.classList?.contains('piece'))return node;for(const child of node?.children??[]){const found=visit(child);if(found)return found;}return null;};
  return visit(square);
}
function pieceChildren(square){return pieceOf(square)?.children??[];}
function layerOf(square){const piece=pieceOf(square);return piece&&piece.children.some(node=>!node.classList.contains('piece-token'))?piece:undefined;}
function effectNodesOf(square){const piece=pieceOf(square);return piece?.children.filter(node=>!node.classList.contains('piece-token'))??[];}
function byEffect(square,id){return effectNodesOf(square).find(node=>node.dataset.pieceEffect===id);}
function hasClass(square,className){return effectNodesOf(square).some(node=>node.classList.contains(className));}

async function createAlekhineProtectionSession(){
  const setup=createDefaultEditorSetup();
  setup.decks={white:[],black:['alekhine-machine-gun']};
  const configuration=await createGameConfiguration({mode:'editor',editorSetup:setup});
  const session=await createV19LocalSession({
    gameId:'40000000-0000-4000-8000-000000000015',
    configuration,
    seed:Buffer.alloc(32,14).toString('base64url'),
    atMs:0,now:()=>0
  });
  const cardInstanceId=session.game.cardState.inventories.black.find(item=>item.cardId==='alekhine-machine-gun')?.cardInstanceId??null;
  assert.ok(cardInstanceId,'Black editor deck must acquire the real Alekhine Machine Gun card');
  if(session.game.position.turn==='white'){
    const firstMove=session.listMoves('white','a2').allowed.find(item=>item.intent.payload.to==='a4');
    assert.ok(firstMove);
    assert.equal((await session.dispatch('white',firstMove.intent,{expectedRevision:session.revision,atMs:0})).ok,true);
  }
  assert.equal(session.game.position.turn,'black');

  const snapshot=session.snapshot();
  snapshot.history=[];
  snapshot.game.position.enPassantTarget=null;
  snapshot.game.position.castlingRights={white:{kingSide:false,queenSide:false},black:{kingSide:false,queenSide:false}};
  const board=snapshot.game.position.board;
  const identityBoard=snapshot.game.pieceIdentity.board;
  const pieceIdBoard=snapshot.game.cardState.board.pieceIds;
  const formation=[{from:[0,0],to:[4,3],square:'d4'},{from:[0,7],to:[5,3],square:'d3'}];
  for(const {from:[fr,fc],to:[tr,tc],square} of formation){
    assert.equal(board[tr][tc],null,`target ${square} must be empty`);
    board[tr][tc]=board[fr][fc];board[fr][fc]=null;
    identityBoard[tr][tc]=structuredClone(identityBoard[fr][fc]);identityBoard[fr][fc]=null;
    pieceIdBoard[tr][tc]=pieceIdBoard[fr][fc];pieceIdBoard[fr][fc]=null;
    const movedIdentity=identityBoard[tr][tc];
    movedIdentity.moved=true;
    const metadata=snapshot.game.cardState.pieces[movedIdentity.instanceId];
    metadata.attributes??={};metadata.attributes.moved=true;
  }
  const restored=await restoreV19LocalSession(snapshot,{now:()=>0});
  assert.equal(restored.status,'ACTIVE');
  assert.equal(restored.game.position.turn,'black');
  return {
    session:restored,
    cardInstanceId,
    formationIds:['d8','d4','d3'].map(square=>{
      const row=8-Number(square[1]),col=square.charCodeAt(0)-97;
      return restored.game.pieceIdentity.board[row][col].instanceId;
    })
  };
}


test('Board Editor Witch Trial palette and board previews use the original suspect hat SVG',()=>{
  const doc=new FakeDocument();
  for(const mode of ['palette','board']){
    const preview=createPieceEffectPreview(doc,{
      color:'white',type:'pawn',spriteUrl:'/assets/w_pawn.svg',
      effects:[{id:'witchTrial',remaining:2,label:'의심'}],
      [mode]:true
    });
    const badge=preview.children.find(node=>node.classList.contains('suspect-badge'));
    assert.ok(badge,`${mode} preview must create the source suspect badge`);
    const hat=badge.children.find(node=>node.tagName==='IMG'&&node.classList.contains('original-effect-image'));
    assert.ok(hat,`${mode} preview must render the actual hat image, not only an empty badge`);
    assert.match(hat.src,/assets\/extra\/ico-suspect-BigiOpQY\.svg$/u);
    const count=preview.children.find(node=>node.classList.contains('suspect-count'));
    assert.equal(count?.textContent,'2',`${mode} preview retains the source countdown`);
  }
});

test('board-editor Basic Training preview uses the source pawn badge artwork',()=>{
  const doc=new FakeDocument();
  const preview=createPieceEffectPreview(doc,{color:'black',type:'queen',spriteUrl:'/assets/black-queen.svg',effects:[{id:'basicTraining'}],board:true});
  const badges=preview.children.filter(node=>node.classList.contains('basic-training-badge'));
  assert.equal(badges.length,1);
  assert.equal(badges[0].attributes['aria-label'],'기초 교습');
  assert.match(badges[0].styleValues['background-image'],/pieces\/b_pawn\.svg/u);
});

test('renderer traverses browser-style HTMLCollection children without Array-only methods',()=>{
  const doc=new FakeDocument({htmlCollectionChildren:true});
  const preview=createPieceEffectPreview(doc,{color:'black',type:'queen',spriteUrl:'/assets/black-queen.svg',effects:[{id:'basicTraining'}],board:true});
  assert.equal(typeof preview.children.some,'undefined','HTMLCollection must not expose Array.prototype.some');
  const badge=Array.from(preview.children).find(node=>node.classList.contains('basic-training-badge'));
  assert.ok(badge,'Basic Training badge is created when the DOM children collection has no .some()');

  const state=createState({color:'white',baseType:'darkWizard',statuses:[],attributes:{darkMagicCircle:{}}});
  const board=new FakeElement(doc,'div');board.isConnected=true;
  assert.doesNotThrow(()=>renderBoard(board,state,{viewerColor:'white'}),
    'dark-magic overlay lookup must not call .find() on the board HTMLCollection');
  const centerSquare=Array.from(board.children).find(node=>node.dataset.square==='e1');
  assert.ok(Array.from(centerSquare.children).some(node=>node.classList.contains('dark-magic-circle-cell')),
    'dark-magic circle markers are appended to the affected board squares');
});

test('piece effect projection maps canonical V19 statuses and countdown attributes to original overlay data',()=>{
  const effects=resolvePieceEffects({
    color:'white',statuses:['frozen','nullification','recurrence','poison-stun','witch-trial','shielded','chameleon','inertia'],
    attributes:{frozenRemaining:2,poisonStunTurns:1,witchTrialRemaining:2}
  },'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  for(const id of ['frozen','nullification','recurrence','poison-stun','witch-trial','shielded','chameleon','inertia'])assert.ok(byId.has(id),id);
  assert.equal(byId.get('frozen').detail,'2');
  assert.equal(byId.get('poison-stun').detail,'1');
  assert.equal(byId.get('witch-trial').detail,'2');
  assert.match(byId.get('witch-trial').iconUrl,/ico-suspect/u);
  assert.match(byId.get('chameleon').iconUrl,/eye-/u);
  assert.ok(byId.has('inertia'));
});

test('piece attribute-only effects, protection sources, grudge loss and resources are projected',()=>{
  const effects=resolvePieceEffects({
    color:'white',statuses:[],attributes:{
      grudge:true,grudgeLoss:5,counterattackReady:true,frontlineGrantedTo:'p1',
      barrierAura:true,metalized:true,metalCooldown:2,protected:true,
      hp:2,maxHp:3,mana:1,maxMana:4,ammo:3,maxAmmo:5,gold:7
    }
  },'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  for(const id of ['grudge','grudge-loss-rook','grudge-loss-knight','counterattack-ready','frontline','barrier','metalized','protection','hit-points'])assert.ok(byId.has(id),id);
  assert.equal(byId.has('mana'),false,'ordinary kings do not receive a mana badge');
  assert.equal(byId.has('ammo'),false,'Shotgun ammunition is not rendered on the board');
  assert.equal(byId.has('gold'),false,'ordinary kings do not receive merchant gold');
  assert.equal(byId.get('hit-points').detail,'2/3');
  assert.match(byId.get('hit-points').iconUrl,/ico-HP/u);
  assert.equal(byId.get('frontline').label,'철벽');
});

test('display metadata reads original top-level piece fields and nested V19 attributes with nested values taking precedence',()=>{
  const topLevel={color:'white',baseType:'rook',statuses:[],grudge:true,grudgeLoss:1,brutalKnight:true,attributes:{brutalKnight:false}};
  const effects=resolvePieceEffects(topLevel,'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  assert.ok(byId.has('grudge'),'top-level source metadata must be projected');
  assert.ok(byId.has('grudge-loss-rook'));
  assert.equal(byId.has('brutal-knight'),false,'nested canonical attribute wins over the legacy top-level projection');

  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,createState({color:'white',baseType:'rook',statuses:[],protected:true,attributes:{}}));
  assert.ok(pieceOf(at(board,'e1')).classList.contains('protected'),'top-level V19 display fields remain visible on the source piece wrapper');
});

test('all canonical V19 piece statuses have an explicit Korean visual label',()=>{
  const canonical=[
    'sacrifice-protection','last-resistance','coronation-protected','shielded','evasion','parry',
    'basic-training','stealth','loyalist','ghost','chameleon','submerged','frozen','witch-trial',
    'staked','calling-card','empty-lunchbox','poison-stun','disarmed','explosive','poisoned-pawn',
    'permanent-protection','trojan-horse','severed','inertia','outpost-protected','nullification',
    'recurrence','winter-frozen','crown-bearer','manner-no-capture','underground-bunker','ice-sheet',
    'blood-curse','promotion-rush','frenzy','pawn-storm-no-capture','quantum','spy'
  ];
  const effects=resolvePieceEffects({color:'white',statuses:canonical,attributes:{}},'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  for(const id of canonical){
    assert.ok(byId.has(id),`missing visual effect ${id}`);
    assert.ok(byId.get(id).label.length>0,`missing label ${id}`);
  }
});

test('attribute-derived capture locks and original effect icons are projected without state mutation',()=>{
  const attributes={
    potionManner:true,coolGuyCapturedLast:true,potionSaturation:true,capturesMade:3,
    stakedRemaining:2,witchTrialRemaining:1,iceKing:{remaining:2,by:'black'},
    grudgeLoss:15
  };
  const before=JSON.stringify(attributes);
  const effects=resolvePieceEffects({color:'white',baseType:'pawn',statuses:[],attributes},'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  for(const id of ['manner-no-capture','saturation-no-capture','frozen','grudge-loss-rook','grudge-loss-bishop','grudge-loss-knight','grudge-loss-camel'])assert.ok(byId.has(id),id);
  assert.equal(byId.has('ice-king'),false,'Ice King is represented by the ordinary frozen effect, not a second badge');
  assert.match(byId.get('saturation-no-capture').detail,/3/u);
  assert.equal(JSON.stringify(attributes),before,'projection must be read-only');
});

test('status artwork uses the original local SVG and opposing-piece assets where the source renderer does',()=>{
  const effects=resolvePieceEffects({color:'white',baseType:'pawn',statuses:['staked','basic-training','trojan-horse','witch-trial','chameleon'],attributes:{}},'p1');
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  for(const id of ['staked','basic-training','trojan-horse','witch-trial','chameleon']){
    const path=byId.get(id).iconUrl??byId.get(id).pieceIconUrl;
    assert.ok(path,`${id} source icon URL missing`);
    assert.match(path,/^file:/u,`${id} icon must be local in node tests`);
  }
});

test('board renderer uses original named overlays and local art rather than generic emoji rails',()=>{
  const state=createState({
    color:'white',baseType:'shotgunKing',typeOverride:null,
    statuses:['frozen','nullification','recurrence','poison-stun','witch-trial','shielded','chameleon','inertia','unmapped-status','staked','basic-training'],
    attributes:{frozenRemaining:2,poisonStunTurns:1,witchTrialRemaining:2,stakedRemaining:2,counterattackReady:true,grudge:true,grudgeLoss:3,frontlineGrantedTo:'p-effect',metalized:true,metalCooldown:1,hp:2,maxHp:3,protected:true}
  });
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const square=at(board,'e1'),nodes=effectNodesOf(square);
  const ids=nodes.map(node=>node.dataset.pieceEffect);
  assert.ok(ids.length>=20,`expected original overlay elements, got ${ids.length}`);
  for(const id of ['frozen','nullification','recurrence','poison-stun','witch-trial','shielded','chameleon','inertia','counterattack-ready','grudge','grudge-loss-rook','grudge-loss-bishop','frontline','metalized','staked','protection'])assert.ok(ids.includes(id),id);
  assert.equal(ids.includes('unmapped-status'),false,'unknown states must not receive an invented generic visual');
  assert.equal(byEffect(square,'unmapped-status'),undefined,'unknown states do not get a generic star overlay');
  assert.ok(pieceChildren(square).some(node=>node.classList.contains('hp-bar')),'HP-bearing piece uses the source HP bar rather than a generic resource badge');
  for(const className of ['frozen-overlay','frozen-count-badge','piece-status-nullification','piece-status-recurrence','poison-stun-effect','poison-stun-count','suspect-badge','chameleon-eye','piece-shield-effect','piece-protection-effect','piece-grudge-effect','piece-counterattack-effect','piece-frontline-effect','metal-armor-overlay','staked-overlay','staked-badge','basic-training-badge'])assert.ok(hasClass(square,className),`missing original visual class ${className}`);
  const grudgeBadge=byEffect(square,'grudge-loss-rook');
  assert.ok(grudgeBadge,'grudge loss badge exists');
  assert.ok(grudgeBadge.children.some(child=>child.classList.contains('grudge-loss-icon')),'source grudge badge contains a nested grudge-loss-icon instead of painting the piece sprite on the hidden outer badge');
  assert.equal(grudgeBadge.styleValues['background-image'],undefined,'the piece sprite belongs to the nested icon, never the hidden outer badge');
  assert.ok(byEffect(square,'witch-trial').children.some(child=>child.tagName==='IMG'));
  assert.ok(byEffect(square,'chameleon').children.some(child=>child.tagName==='IMG'));
  assert.equal(effectNodesOf(square).find(node=>node.classList.contains('staked-badge'))?.textContent,'2','source stake badge displays its remaining-turn count as text');
  assert.equal(effectNodesOf(square).find(node=>node.classList.contains('frozen-count-badge'))?.attributes['aria-label'],'빙결 2수 남음');
  assert.equal(effectNodesOf(square).find(node=>node.classList.contains('poison-stun-count'))?.attributes['aria-label'],'독으로 1수 이동 불가');
  assert.equal(effectNodesOf(square).find(node=>node.classList.contains('suspect-count'))?.attributes['aria-label'],'의심 대상, 남은 2수');
  assert.equal(effectNodesOf(square).find(node=>node.classList.contains('staked-badge'))?.attributes['aria-label'],'말뚝 해제까지 2수: 2');
  assert.ok(byEffect(square,'nullification').children.some(child=>child.tagName==='SVG'));
  assert.ok(byEffect(square,'recurrence').children.some(child=>child.tagName==='SVG'));
  assert.equal(byEffect(square,'counterattack-ready').children.some(child=>child.tagName==='SVG'),false,'Counterattack arrow artwork is supplied by the original CSS background SVG, not duplicate inline paths');
  assert.ok(nodes.every(node=>node.attributes.role==='img'&&node.attributes['aria-label']&&node.title));
  assert.equal(layerOf(at(board,'e8')),undefined);
  assert.match(square.attributes['aria-label'],/효과/u);
  assert.match(square.title,/빙결/u);
  assert.equal(square.dataset.pieceEffectCount,String(resolvePieceEffects(state.cardState.pieces['p-effect'],'p-effect',{game:state}).length));
});

test('original status effect layer disappears when effects are removed',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,createState({color:'white',baseType:'king',statuses:['shielded'],attributes:{}}));
  assert.ok(layerOf(at(board,'e1')));
  renderBoard(board,createState({color:'white',baseType:'king',statuses:[],attributes:{}}));
  assert.equal(layerOf(at(board,'e1')),undefined);
  assert.equal(at(board,'e1').dataset.pieceEffectCount,undefined);
});

test('original effect artwork is rendered as direct children of the source-sized piece wrapper',async()=>{
  const css=await readFile(new URL('../src/original-piece-visuals.css',import.meta.url),'utf8');
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.match(css,/\.piece\s*\{[^}]*width:\s*88%;[^}]*height:\s*88%/u);
  assert.match(css,/\.piece-status-effect\s*\{[^}]*position:\s*absolute/u);
  assert.ok(renderer.includes('node.className=`piece ${piece.color} ${typeClass}'), 'piece wrapper class uses original source structure');
  assert.match(renderer,/node\.append\(token\)/u);
  assert.match(renderer,/renderOriginalPieceEffects\(doc,square,piece\.effects,piece,game,pieceNode\)/u);
  assert.match(css,/\.piece > \.piece-shield-effect/u);
  assert.match(css,/\.piece > \.piece-barrier-effect/u);
  const layoutCss=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
  assert.match(layoutCss,/\.piece-large-overlay\{[^}]*width:calc\(100% \* var\(--large-piece-span,2\)\);height:calc\(100% \* var\(--large-piece-span,2\)\)/u);
  assert.doesNotMatch(renderer,/piece-effect-rail|piece-effect-glyph|piece-effect-badge/u);
});

test('colossus effect nodes remain inside the 2x2 source piece wrapper',()=>{
  const boardState=createState({color:'white',baseType:'colossus',typeOverride:null,statuses:['frozen'],attributes:{frozenRemaining:2,largeFootprint:['e1','f1','e2','f2'],largeAnchor:'e1'}});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,boardState);
  const piece=pieceOf(at(board,'e1'));
  assert.ok(piece);
  assert.ok(at(board,'e1').children.some(node=>node.classList.contains('piece-large-overlay')));
  assert.ok(piece.children.some(node=>node.classList.contains('piece-token')));
  assert.ok(piece.children.some(node=>node.classList.contains('frozen-overlay')));
  assert.equal(piece.classList.contains('colossus-effect-layer'),false);
});


test('protection, shield and barrier are three independent original states',()=>{
  const plain=createState({color:'white',baseType:'king',statuses:[],attributes:{barrierAuraSource:true}});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,plain);
  assert.equal(hasClass(at(board,'e1'),'piece-protection-effect'),false,'a source marker alone is not protection');
  assert.equal(hasClass(at(board,'e1'),'piece-barrier-effect'),false,'a royal needs an actual friendly barrier source');

  const protectedState=createState({color:'white',baseType:'king',statuses:['outpost-protected'],attributes:{}});
  renderBoard(board,protectedState);
  assert.ok(hasClass(at(board,'e1'),'piece-protection-effect'),'outpost-protected maps to the original protection overlay');

  const auraState=createState({color:'white',baseType:'king',statuses:[],attributes:{}},{catalogHash:'eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8'});
  placePiece(auraState,'a2','wR','barrier-source',{color:'white',baseType:'barrier',typeOverride:null,statuses:[],attributes:{}});
  renderBoard(board,auraState);
  assert.ok(hasClass(at(board,'e1'),'piece-barrier-effect'),'friendly barrier sources protect royal recipients with the barrier overlay');
  assert.equal(hasClass(at(board,'a2'),'piece-barrier-effect'),false,'the barrier source does not receive its own aura');
  assert.equal(hasClass(at(board,'e8'),'piece-barrier-effect'),false,'the aura does not cross to the opposing side');

  const oldPolicy=createState({color:'white',baseType:'king',statuses:[],attributes:{}},{catalogHash:'old-catalog-hash'});
  placePiece(oldPolicy,'a2','wR','barrier-source',{color:'white',baseType:'barrier',typeOverride:null,statuses:[],attributes:{}});
  renderBoard(board,oldPolicy);
  assert.equal(hasClass(at(board,'e1'),'piece-barrier-effect'),false,'the October 27 aura is not projected under an older catalog');
});

test('capture restriction uses the original visible frenzy badge glyph and correct rule label',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const immune=createState({color:'white',baseType:'rook',statuses:[],attributes:{captureRestriction:'immune'}});
  renderBoard(board,immune);
  const badge=effectNodesOf(at(board,'e1')).find(node=>node.classList.contains('frenzy-badge'));
  assert.ok(badge);
  assert.equal(badge.textContent,'⊘');
  assert.equal(badge.title,'포획 불가');

  const trickster=createState({color:'white',baseType:'trickster',statuses:[],attributes:{tricksterMoveType:'jester'}});
  renderBoard(board,trickster);
  const jesterBadge=effectNodesOf(at(board,'e1')).find(node=>node.classList.contains('frenzy-badge'));
  assert.ok(jesterBadge);
  assert.equal(jesterBadge.textContent,'⊘');
  assert.equal(jesterBadge.title,'왕족만 포획 가능');
});

test('new-piece capture lock uses only the original cooling class until its absolute ply lock expires',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const active=createState({color:'white',baseType:'pawn',statuses:[],attributes:{freshNoCaptureUntilPly:2}},{turn:'white',fullmoveNumber:1});
  renderBoard(board,active);
  assert.ok(pieceOf(at(board,'e1')).classList.contains('cooling'));
  assert.equal(effectNodesOf(at(board,'e1')).some(node=>node.classList.contains('frenzy-badge')),false,'fresh-piece lock is not an explicit capture-restriction badge');

  active.position.turn='white';
  active.position.fullmoveNumber=2;
  renderBoard(board,active);
  assert.equal(pieceOf(at(board,'e1')).classList.contains('cooling'),false,'expired capture lock no longer applies the cooling class');
});

test('pawn-storm capture lock uses cooling only and never receives the explicit capture-restriction badge',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'pawn',statuses:['pawn-storm-no-capture'],attributes:{}});
  renderBoard(board,state);
  const square=at(board,'e1');
  assert.ok(pieceOf(square).classList.contains('cooling'));
  assert.equal(effectNodesOf(square).some(node=>node.classList.contains('frenzy-badge')),false);
});

test('royal-like global badges use original recipient classes, counters, and source timing rules',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{} });
  placePiece(state,'a2','wR','ice-target',{color:'white',baseType:'rook',typeOverride:null,statuses:[],attributes:{iceSheet:{remaining:4}}});
  placePiece(state,'b2','wR','ordinary',{color:'white',baseType:'bishop',typeOverride:null,statuses:[],attributes:{}});
  placePiece(state,'h1','wR','merchant',{color:'white',baseType:'merchant',typeOverride:'merchant',statuses:[],attributes:{}});
  state.cardState.pendingBombardments=[{by:'white',col:3,remaining:2}];
  state.cardState.armistice={remaining:5};
  state.cardState.pendingGales=[{color:'black',remainingOwnTurns:2},{color:'white',remaining:4}];
  state.cardState.turnsTaken={white:3,black:1};
  state.cardState.royalCommand={white:{activeTurn:2,expiresTurn:5}};
  state.cardState.ultimatum={remainingHalfTurns:5,movedIds:[]};
  state.cardState.prophecy={white:{remainingHalfTurns:4}};
  renderBoard(board,state);

  const king=at(board,'e1');
  const royalNodes=pieceChildren(king);
  const byClass=(nodes,className)=>nodes.find(node=>node.classList.contains(className));
  assert.equal(byClass(royalNodes,'ice-sheet-badge')?.textContent,'4');
  assert.equal(byClass(royalNodes,'bombardment-countdown-badge')?.textContent,'2');
  assert.equal(byClass(royalNodes,'bombardment-countdown-badge')?.getAttribute('aria-label'),'폭격 d파일: 2수');
  assert.equal(byClass(royalNodes,'armistice-king-badge')?.textContent,'5');
  assert.equal(byClass(royalNodes,'gale-king-badge')?.textContent,'2');
  assert.equal(byClass(royalNodes,'royal-command-badge')?.textContent,'2');
  assert.equal(byClass(royalNodes,'ultimatum-badge')?.textContent,'3');
  assert.equal(byClass(royalNodes,'prophecy-badge')?.textContent,'2');

  const merchant=at(board,'h1');
  assert.ok(byClass(pieceChildren(merchant),'bombardment-countdown-badge'),'merchant is royal-like for bombardment markers');
  assert.ok(byClass(pieceChildren(merchant),'ice-sheet-badge'),'merchant is royal-like for ice-sheet markers');
  assert.ok(byClass(pieceChildren(merchant),'armistice-king-badge'),'merchant is royal-like for armistice markers');
  assert.ok(byClass(pieceChildren(merchant),'gale-king-badge'),'merchant is royal-like for gale markers');
  assert.equal(byClass(pieceChildren(merchant),'royal-command-badge'),undefined,'merchant is not a king-augment recipient');
  assert.equal(byClass(pieceChildren(merchant),'prophecy-badge'),undefined,'merchant is not a king-augment recipient');
  assert.equal(byClass(pieceChildren(at(board,'b2')),'bombardment-countdown-badge'),undefined,'ordinary bishop is not royal-like');
});

test('all source capture-lock branches project the original cooling class with monster and Barrier exceptions',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const scenarios=[
    ['reposition second move',{attributes:{repositionSecondMove:true}},{}],
    ['free-move color lock',{attributes:{}},{freeMoveCaptureLock:{white:true}}],
    ['promotion rush',{statuses:['promotion-rush'],attributes:{}},{}],
    ['quantum pending',{attributes:{}},{quantumPending:{white:true}}],
    ['quantum absolute ply',{attributes:{quantumNoCaptureUntilPly:2}},{}],
    ['cool-guy after capture',{attributes:{coolGuyCapturedLast:true}},{effects:{global:[{kind:'cool-guy'}]}}],
    ['potion manner after capture',{attributes:{potionManner:true,coolGuyCapturedLast:true}},{}],
    ['pawn storm until turn',{attributes:{}},{pawnStormNoCaptureUntil:{white:1}}]
  ];
  for(const [label,pieceDelta,cardDelta] of scenarios){
    const metadata={color:'white',baseType:'rook',statuses:[],attributes:{...(pieceDelta.attributes??{})},...(pieceDelta.statuses?{statuses:pieceDelta.statuses}:{})};
    const state=createState(metadata);
    Object.assign(state.cardState,cardDelta);
    renderBoard(board,state);
    assert.ok(pieceOf(at(board,'e1')).classList.contains('cooling'),`${label} should use the original cooling class`);
  }
  const monster=createState({color:'white',baseType:'monster',statuses:[],attributes:{} });
  monster.cardState.freeMoveCaptureLock={white:true};
  renderBoard(board,monster);
  assert.equal(pieceOf(at(board,'e1')).classList.contains('cooling'),false,'the original monster exception bypasses manner capture locks');
});

test('horse-riding and Imperial Study badges are limited to king augment recipients and use source grid positions',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{imperialMoves:['rook','bishop','knight','queen']}});
  state.cardState.kingKnight={white:true};
  state.cardState.imperialStudies={white:true};
  state.cardState.inventories={white:[{cardId:'horse-riding',status:'APPLIED'},{cardId:'imperial-studies',status:'APPLIED'}]};
  renderBoard(board,state);
  const king=at(board,'e1');
  const learned=pieceChildren(king).filter(node=>node.classList.contains('imperial-study-badge'));
  assert.equal(learned.length,4);
  assert.ok(pieceChildren(king).some(node=>node.classList.contains('horse-riding-badge')));
  assert.deepEqual(learned.slice(0,4).map(node=>[node.styleValues['--imperial-row'],node.styleValues['--imperial-col']]),[['0','2'],['0','1'],['1','1'],['1','0']]);

  const merchant=createState({color:'white',baseType:'merchant',statuses:[],attributes:{imperialMoves:['rook']}});
  merchant.cardState.inventories=state.cardState.inventories;
  renderBoard(board,merchant);
  assert.equal(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('horse-riding-badge')),false);
  assert.equal(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('imperial-study-badge')),false);
});

test('potion saturation uses the original numeric saturation badge instead of an empty capture-lock dot',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const saturated=createState({color:'white',baseType:'rook',statuses:[],attributes:{potionSaturation:true,capturesMade:3}});
  renderBoard(board,saturated);
  const square=at(board,'e1');
  const badge=effectNodesOf(square).find(node=>node.classList.contains('saturation-badge'));
  assert.ok(badge);
  assert.equal(badge.textContent,'3');
  assert.ok(pieceOf(square).classList.contains('saturation-locked'));
  assert.equal(effectNodesOf(square).some(node=>node.classList.contains('frenzy-badge')),false);
});

test('original expansion-square marks, highway trails, and revolving-door direction render on their actual board cells',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={
    global:[
      {kind:'highway'},
      {kind:'highway-trail',attributes:{cells:['d4','c3']}}
    ],
    colors:{
      white:[
        {kind:'d4'},
        {kind:'e4'},
        {kind:'taboo-pending',attributes:{square:'f5'}}
      ],
      black:[]
    }
  };
  placePiece(state,'c3','wX','revolving-door',{color:'white',baseType:'revolvingDoor',typeOverride:null,statuses:[],attributes:{}});
  renderBoard(board,state);

  const d4=at(board,'d4');
  assert.ok(d4.children.some(node=>node.className==='expansion-square-effect expansion-friendly'&&node.textContent==='⊘'));
  assert.ok(d4.classList.contains('highway-connected'));
  assert.ok(d4.children.some(node=>node.classList.contains('highway-network')));
  assert.ok(at(board,'e4').children.some(node=>node.className==='expansion-square-effect expansion-destination'&&node.textContent==='◎'));
  assert.ok(at(board,'f5').children.some(node=>node.className==='expansion-square-effect expansion-taboo'&&node.textContent==='!'));
  assert.ok(at(board,'c3').classList.contains('highway-connected'));
  assert.ok(at(board,'c4').children.some(node=>node.classList.contains('revolving-door-marker')));
});

test('flipped board rotates highway connectivity rather than retaining screen-inverted source directions',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={global:[{kind:'highway'}],colors:{white:[],black:[]}};
  renderBoard(board,state,{flipped:true});
  const b1=at(board,'b1').children.find(node=>node.classList.contains('highway-network'));
  assert.ok(b1);
  assert.ok(b1.children.some(node=>node.className==='highway-arm south'));
  assert.equal(b1.children.some(node=>node.className==='highway-arm north'),false);
});

test('active barricade installations render as original blocker elements on empty and occupied squares',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.board.installations[0][0].push({
    installationId:'wall-a8',kind:'wall',statuses:['active'],sourceCardInstanceId:'card-barricade',attributes:{direction:'horizontal'}
  });
  state.cardState.board.installations[7][4].push({
    installationId:'wall-e1',kind:'wall',statuses:['active'],sourceCardInstanceId:'card-barricade',attributes:{direction:'vertical'}
  });
  state.cardState.board.installations[0][1].push({
    installationId:'wall-b8-expired',kind:'wall',statuses:['expired'],attributes:{direction:'horizontal'}
  });
  renderBoard(board,state);

  const empty=at(board,'a8');
  const occupied=at(board,'e1');
  const wallA8=empty.children.find(node=>node.dataset.installationId==='wall-a8');
  const wallE1=occupied.children.find(node=>node.dataset.installationId==='wall-e1');
  assert.ok(wallA8);
  assert.ok(wallE1);
  assert.ok(wallA8.classList.contains('blocker'));
  assert.equal(wallA8.className,'blocker','source createBlockerElement emits only the blocker class');
  assert.equal(wallE1.className,'blocker','orientation is installation metadata, not an invented source class');
  assert.equal(wallA8.dataset.installationDirection,'horizontal');
  assert.equal(wallE1.dataset.installationDirection,'vertical');
  assert.ok(pieceOf(occupied),'installation does not replace the occupant');
  assert.equal(at(board,'b8').children.some(node=>node.dataset.installationId==='wall-b8-expired'),false);
  assert.ok(empty.attributes['aria-label'].includes('바리케이드'));
});

test('barricade and protection rendering use source classes and do not intercept square input',async()=>{
  const css=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.match(renderer,/node\.className='blocker'/u);
  assert.match(renderer,/resolvePieceEffects\(piece,identity\?\?null,\{game,row,col\}\)/u);
  const sourceCss=await readFile(new URL('../src/original-piece-visuals.css',import.meta.url),'utf8');
  assert.match(sourceCss,/\.piece > \.piece-protection-effect/u);
  assert.match(sourceCss,/\.piece > \.piece-barrier-effect/u);
  const boardEffectsCss=await readFile(new URL('../src/original-source-effects.css',import.meta.url),'utf8');
  assert.match(boardEffectsCss,/\.blocker\s*\{/u);
  assert.match(sourceCss,/\.frenzy-badge[\s\S]*?display:\s*grid/u);
  assert.match(renderer,/square\.addEventListener\('click',\(\)=>onSquare\(name\)\)/u);
});


test('real V19 Barrier card marks only same-color royal recipients and not its source piece',async()=>{
  const session=await createBarrierSession();
  const state=session.game;
  const barrierEntry=Object.entries(state.cardState.pieces).find(([,piece])=>(piece.typeOverride??piece.baseType)==='barrier');
  assert.ok(barrierEntry,'deterministic Barrier fixture has a Barrier piece');
  const [barrierId,barrierPiece]=barrierEntry;
  assert.equal(barrierPiece.color,'black');
  const royalId=Object.entries(state.cardState.pieces).find(([,piece])=>piece.color==='black'&&(piece.typeOverride??piece.baseType)==='king')?.[0];
  assert.ok(royalId,'black royal is present');

  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const royalSquare=state.pieceIdentity.board.flatMap((row,rowIndex)=>row.map((cell,colIndex)=>cell?.instanceId===royalId?`${'abcdefgh'[colIndex]}${8-rowIndex}`:null)).find(Boolean);
  const sourceSquare=state.pieceIdentity.board.flatMap((row,rowIndex)=>row.map((cell,colIndex)=>cell?.instanceId===barrierId?`${'abcdefgh'[colIndex]}${8-rowIndex}`:null)).find(Boolean);
  assert.ok(royalSquare&&sourceSquare);
  assert.ok(hasClass(at(board,royalSquare),'piece-barrier-effect'));
  assert.equal(hasClass(at(board,sourceSquare),'piece-barrier-effect'),false);
  assert.equal(hasClass(at(board,'e1'),'piece-barrier-effect'),false,'opposing royal is not protected');
});

test('real V19 Barricade card installations are drawn on their authoritative board squares',async()=>{
  const byte=20;
  const session=await createV19LocalSession({
    gameId:`10000000-0000-4000-8000-${String(byte+1).padStart(12,'0')}`,
    configurationOptions:{mode:'grand'},
    seed:Buffer.alloc(32,byte).toString('base64url'),
    atMs:0,now:()=>0
  });
  while(session.status==='DRAFTING'){
    const actor=session.game.cardState.draft.pickingColor;
    const offer=session.draftChoices(actor);
    const choice=offer.choices.find(item=>item.cardId==='barricade')??offer.choices[0];
    const result=await session.pickDraft(actor,offer.offerId,choice.choiceId,{atMs:0});
    assert.equal(result.ok,true);
  }
  if(session.game.position.turn==='white'){
    let moved=false;
    for(let row=0;row<8&&!moved;row++)for(let col=0;col<8&&!moved;col++){
      if(session.game.position.board[row][col]?.[0]!=='w')continue;
      const from=`${'abcdefgh'[col]}${8-row}`;
      const query=session.listMoves('white',from);
      if(!query.ok||!query.allowed.length)continue;
      const result=await session.dispatch('white',query.allowed[0].intent,{atMs:0});
      assert.equal(result.ok,true);moved=true;
    }
    assert.equal(moved,true);
  }
  const owned=session.game.cardState.inventories.black.find(card=>card.cardId==='barricade');
  assert.ok(owned);
  const candidates=session.listCardTargets('black',owned.cardInstanceId,[],'horizontal');
  assert.ok(candidates.ok&&candidates.squares.length);
  const square=candidates.squares[0];
  const complete=session.listCardTargets('black',owned.cardInstanceId,[square],'horizontal');
  const applied=await session.dispatchCardSelection('black',complete,[square],'horizontal',{atMs:1});
  assert.equal(applied.ok,true);

  const installations=session.game.cardState.board.installations;
  const wallCells=[];
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    for(const item of installations[row]?.[col]??[])if(item?.sourceCardInstanceId===owned.cardInstanceId&&item.kind==='wall')wallCells.push({row,col,item});
  }
  assert.equal(wallCells.length,3);
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,session.game);
  for(const {row,col,item} of wallCells){
    const name=`${'abcdefgh'[col]}${8-row}`;
    const node=at(board,name).children.find(child=>child.dataset.installationId===item.installationId);
    assert.ok(node,`wall installation ${item.installationId} is visible on ${name}`);
    assert.ok(node.classList.contains('blocker'));
    assert.equal(node.dataset.installationDirection,'horizontal');
  }
});


test('real V19 fresh-created piece uses the original cooling state only until the canonical capture-lock ply expires',async()=>{
  const behavior=JSON.parse(await readFile(new URL('../src/data/variant-piece-behavior-fixtures-v19.json',import.meta.url),'utf8'));
  const fixture=behavior.fixtures.find(item=>item.cardId==='elephant-escape');
  assert.ok(fixture);
  const session=await createV19LocalSession({
    gameId:'20000000-0000-4000-8000-000000000001',
    configurationOptions:{mode:'grand'},
    seed:Buffer.alloc(32,1).toString('base64url'),
    atMs:0,now:()=>0
  });
  let acquiredElephantEscape=false;
  while(session.status==='DRAFTING'){
    const actor=session.game.cardState.draft.pickingColor;
    const offer=session.draftChoices(actor);
    const card=actor==='black'?offer.choices.find(item=>item.cardId==='elephant-escape'):null;
    const choice=card??offer.choices[0];
    const picked=await session.pickDraft(actor,offer.offerId,choice.choiceId,{atMs:0});
    assert.equal(picked.ok,true);
    acquiredElephantEscape ||= actor==='black'&&card!==undefined;
  }
  assert.equal(acquiredElephantEscape,true,'Black must acquire Elephant Escape from a source-generated V19 draft offer');
  const pieceId=session.game.pieceIdentity.board[2][0]?.instanceId;
  assert.ok(pieceId);
  assert.equal(session.game.cardState.pieces[pieceId].attributes.freshNoCaptureUntilPly,2);
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,session.game);
  assert.ok(pieceOf(at(board,'a6')).classList.contains('cooling'));
  assert.equal(effectNodesOf(at(board,'a6')).some(node=>node.classList.contains('frenzy-badge')),false);

  const query=session.listMoves('white','c2');
  assert.equal(query.ok,true);
  const move=query.allowed.find(item=>item.intent.payload.to==='c4');
  assert.ok(move);
  const committed=await session.dispatch('white',move.intent,{atMs:1});
  assert.equal(committed.ok,true);
  renderBoard(board,session.game);
  assert.ok(pieceOf(at(board,'a6')).classList.contains('cooling'),'the newly spawned black piece remains locked during Black turn');

  const blackQuery=session.listMoves('black','b7');
  assert.equal(blackQuery.ok,true);
  const blackMove=blackQuery.allowed.find(item=>item.intent.payload.to==='b5');
  assert.ok(blackMove);
  assert.equal((await session.dispatch('black',blackMove.intent,{atMs:2})).ok,true);
  const whiteQuery=session.listMoves('white','e2');
  assert.equal(whiteQuery.ok,true);
  const whiteMove=whiteQuery.allowed.find(item=>item.intent.payload.to==='e4');
  assert.ok(whiteMove);
  assert.equal((await session.dispatch('white',whiteMove.intent,{atMs:3})).ok,true);
  renderBoard(board,session.game);
  assert.equal(pieceOf(at(board,'a6')).classList.contains('cooling'),false,'the cooling state disappears once the authoritative capture-lock ply expires');
});


test('real V19 Alekhine Machine Gun protection renders the original protection overlay only on the three protected formation pieces',async()=>{
  const {session,cardInstanceId,formationIds}=await createAlekhineProtectionSession();
  const applied=await session.dispatchCardWithoutTargets('black',cardInstanceId,{expectedRevision:session.revision,atMs:1});
  assert.equal(applied.ok,true,JSON.stringify(applied));
  for(const id of formationIds)assert.ok(session.game.cardState.pieces[id].statuses.includes('permanent-protection'));
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,session.game);
  const idToSquare=new Map();
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=session.game.pieceIdentity.board[row][col]?.instanceId;
    if(id)idToSquare.set(id,`${'abcdefgh'[col]}${8-row}`);
  }
  for(const id of formationIds){
    const square=idToSquare.get(id);
    assert.ok(square);
    assert.ok(hasClass(at(board,square),'piece-protection-effect'),`${square} must show V19 ordinary protection`);
    assert.equal(hasClass(at(board,square),'piece-barrier-effect'),false,'permanent protection is not a Barrier aura');
  }
  const kingId=session.game.pieceIdentity.board[0][4].instanceId;
  assert.ok(kingId);
  assert.equal(hasClass(at(board,'e8'),'piece-protection-effect'),false,'unrelated king must not inherit the card protection');
});


test('attribute-only V19 effects create their original DOM overlays and twin-link nodes',()=>{
  const state=createState({
    color:'white',baseType:'pawn',statuses:[],attributes:{
      frozen:true,witchTrial:{remaining:2},disarmed:{remaining:1},severed:{remaining:2},
      inertia:true,frenzy:true,poisonedPawn:true,evasion:true,ghost:true,submerged:true,
      loyalist:true,parry:true,emptyLunchbox:{remaining:0,deadlineTurn:0},basicTraining:true,
      staked:{remaining:2},twinBondId:'bond-17',callingCard:true,metalized:true,metalCooldown:2,
      stealth:true
    }
  });
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const square=at(board,'e1');
  const ids=effectNodesOf(square).map(node=>node.dataset.pieceEffect);
  for(const id of ['frozen','witch-trial','disarmed','severed','inertia','frenzy','poisoned-pawn','evasion','submerged','loyalist','parry','empty-lunchbox','staked','twin-bond','calling-card','metalized']){
    assert.ok(ids.includes(id),`nested V19 attribute ${id} must reach the visible effect layer`);
  }
  for(const className of ['frozen-overlay','suspect-badge','disarm-overlay','severance-overlay','inertia-badge','frenzy-badge','poisoned-pawn-badge','evasion-badge','submerge-smoke','loyalist-effect','parry-effect','empty-lunchbox-panic-effect','basic-training-badge','staked-overlay','metal-armor-overlay']){
    assert.ok(hasClass(square,className),`missing source-specific overlay ${className}`);
  }
  assert.ok(pieceOf(square).classList.contains('ghosted'),'ghost is expressed by the original .piece.ghosted class, not a fabricated child overlay');
  assert.ok(pieceOf(square).classList.contains('stealthed'),'stealth is expressed by the original .piece.stealthed class, not a fabricated child overlay');
  const twin=byEffect(square,'twin-bond');
  assert.ok(twin,'twin bond is not merely a wrapper class');
  assert.equal(twin.children.length,2,'original twins-link-effect contains two linked endpoints');
  assert.ok(twin.children.every(child=>child.tagName==='I'));
  assert.ok(pieceOf(square).classList.contains('twins-linked'));
});

test('expired staked, disarmed and severance timers do not leave active overlays',()=>{
  const state=createState({color:'white',baseType:'pawn',statuses:['staked','disarmed','severed'],attributes:{
    staked:{remaining:0},disarmed:{remaining:0},severed:{remaining:0}
  }});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const square=at(board,'e1');
  assert.equal(hasClass(square,'staked-overlay'),false);
  assert.equal(hasClass(square,'disarm-overlay'),false);
  assert.equal(hasClass(square,'severance-aura'),false);
  assert.equal(hasClass(square,'severance-overlay'),false);
  assert.equal(hasClass(square,'staked-piece'),false,'zero-turn stake is not represented as an active movement lock');
});

test('exhaustion and dice locks render the original visible overlays with original immunity and recipient rules',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const exhausted=createState({color:'white',baseType:'merchant',statuses:[],attributes:{}});
  exhausted.cardState.exhaustion={white:{enabled:true,pieceId:'p-effect',count:3}};
  renderBoard(board,exhausted);
  assert.ok(pieceOf(at(board,'e1')).classList.contains('exhaustion-locked'));
  assert.ok(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('exhaustion-effect')));
  assert.equal(pieceChildren(at(board,'e8')).some(node=>node.classList.contains('exhaustion-effect')),false);

  const kingState=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  kingState.cardState.exhaustion={white:{enabled:true,pieceId:'p-effect',count:3}};
  kingState.cardState.diceLocks={white:{remaining:2,type:'king'}};
  renderBoard(board,kingState);
  assert.equal(pieceOf(at(board,'e1')).classList.contains('exhaustion-locked'),false,'king identity is immune to exhaustion');
  assert.ok(pieceOf(at(board,'e1')).classList.contains('dice-locked'));
  assert.ok(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('dice-lock-badge')));
  assert.equal(pieceChildren(at(board,'e8')).some(node=>node.classList.contains('dice-lock-badge')),false,'opponent lock is not inherited');
});

test('Parrot and Medium retain their source badge even before any movement memory exists',()=>{
  const state=createState({color:'white',baseType:'pawn',statuses:[],attributes:{abilities:['parrot']}});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const badge=pieceChildren(at(board,'e1')).find(node=>node.classList.contains('parrot-movement-badge'));
  assert.ok(badge,'the ability badge is present even without a memory record');
  assert.equal(badge.textContent,'–');
  assert.match(badge.attributes['aria-label'],/최근 아군 이동 기록 없음/u);

  const medium=createState({color:'white',baseType:'pawn',statuses:[],attributes:{abilities:{medium:true}}});
  renderBoard(board,medium);
  const mediumBadge=pieceChildren(at(board,'e1')).find(node=>node.classList.contains('parrot-movement-badge'));
  assert.ok(mediumBadge);
  assert.equal(mediumBadge.textContent,'–');
  assert.match(mediumBadge.attributes['aria-label'],/잡힌 기물 없음/u);
});

test('Feudal-contract guardian badge resolves the guardian by live board identity',()=>{
  const state=createState({color:'white',baseType:'pawn',statuses:[],attributes:{feudalContractId:'contract-1'}});
  placePiece(state,'a4','wR','guardian-1',{color:'white',baseType:'rook',typeOverride:null,statuses:[],attributes:{}});
  state.cardState.feudalContracts=[{id:'contract-1',pawnId:'p-effect',guardianId:'guardian-1'}];
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const badge=pieceChildren(at(board,'e1')).find(node=>node.classList.contains('feudal-guardian-badge'));
  assert.ok(badge);
  assert.match(badge.attributes['aria-label'],/rook/u);
  assert.match(badge.styleValues['background-image'],/file:/u);
});


test('severance countdown honors source expiresFullMove semantics and expires on the exact full move',()=>{
  const active=createState({color:'white',baseType:'pawn',statuses:['severed'],attributes:{severed:{expiresFullMove:7}}},{fullmoveNumber:5});
  const activePiece=active.cardState.pieces['p-effect'];
  const activeEffect=resolvePieceEffects(activePiece,'p-effect',{game:active}).find(effect=>effect.id==='severed');
  assert.ok(activeEffect);
  assert.equal(activeEffect.detail,'2');
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,active);
  assert.ok(hasClass(at(board,'e1'),'severance-aura'));
  assert.ok(hasClass(at(board,'e1'),'severance-overlay'));
  assert.equal(byEffect(at(board,'e1'),'severed').title,'절단 (2)');

  const expired=createState({color:'white',baseType:'pawn',statuses:['severed'],attributes:{severed:{expiresFullMove:7}}},{fullmoveNumber:7});
  const expiredEffects=resolvePieceEffects(expired.cardState.pieces['p-effect'],'p-effect',{game:expired});
  assert.equal(expiredEffects.some(effect=>effect.id==='severed'),false);
  renderBoard(board,expired);
  assert.equal(hasClass(at(board,'e1'),'severance-aura'),false);
  assert.equal(hasClass(at(board,'e1'),'severance-overlay'),false);
});

test('empty-lunchbox countdown falls back to deadlineTurn minus the affected side turn count',()=>{
  const state=createState({color:'white',baseType:'pawn',statuses:[],attributes:{emptyLunchbox:{by:'black',deadlineTurn:7}}});
  state.cardState.turnsTaken={white:4,black:3};
  const effect=resolvePieceEffects(state.cardState.pieces['p-effect'],'p-effect',{game:state}).find(item=>item.id==='empty-lunchbox');
  assert.ok(effect);
  assert.equal(effect.detail,'3');
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const count=effectNodesOf(at(board,'e1')).find(node=>node.classList.contains('empty-lunchbox-count'));
  assert.ok(count);
  assert.equal(count.textContent,'3');
  assert.equal(count.attributes['aria-label'],'빈 찬합 자결까지 3수');
});

test('magic-girl awakening uses canonical global surge and editor override and renders its dedicated overlay',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const global=createState({color:'white',baseType:'magicGirl',statuses:[],attributes:{}});
  global.cardState.magicGirlSurge={white:true};
  renderBoard(board,global);
  assert.ok(pieceOf(at(board,'e1')).classList.contains('magic-girl-awakened'));
  assert.ok(pieceChildren(at(board,'e1')).find(node=>node.classList.contains('magic-girl-awakening-effect')));

  const override=createState({color:'white',baseType:'magicGirl',statuses:[],attributes:{simpleEditorMagicGirlAwakened:true}});
  renderBoard(board,override);
  assert.ok(pieceOf(at(board,'e1')).classList.contains('magic-girl-awakened'));
  assert.ok(pieceChildren(at(board,'e1')).find(node=>node.classList.contains('magic-girl-awakening-effect')));

  const inactive=createState({color:'white',baseType:'magicGirl',statuses:[],attributes:{simpleEditorMagicGirlAwakened:false}});
  inactive.cardState.magicGirlSurge={white:true};
  renderBoard(board,inactive);
  assert.equal(pieceOf(at(board,'e1')).classList.contains('magic-girl-awakened'),false,'explicit editor false overrides the global surge');
  assert.equal(pieceChildren(at(board,'e1')).find(node=>node.classList.contains('magic-girl-awakening-effect')),undefined);
});

test('regency badge switches from R to the king sprite only when regency is active',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const dormant=createState({color:'white',baseType:'queen',statuses:[],attributes:{regencyHeir:true}});
  renderBoard(board,dormant);
  const dormantBadge=byEffect(at(board,'e1'),'regency-heir');
  assert.ok(dormantBadge);
  assert.equal(dormantBadge.classList.contains('regency-badge'),true);
  assert.equal(dormantBadge.textContent,'R');
  assert.equal(dormantBadge.children.length,0);

  const active=createState({color:'white',baseType:'queen',statuses:[],attributes:{regencyHeir:true}});
  active.cardState.kingDead={white:true};
  active.cardState.regency={white:true};
  renderBoard(board,active);
  const activeBadge=byEffect(at(board,'e1'),'regency-heir');
  assert.ok(activeBadge);
  assert.equal(activeBadge.classList.contains('regency-king-badge'),true);
  assert.equal(activeBadge.children.length,1);
  assert.equal(activeBadge.children[0].className,'regency-king-icon');
});


test('frozenByCard-only V19 metadata restores the frozen overlay and correct remaining-turn count',()=>{
  const state=createState({color:'white',baseType:'rook',statuses:[],attributes:{frozenByCard:{remaining:2,source:'black'}}});
  const effect=resolvePieceEffects(state.cardState.pieces['p-effect'],'p-effect',{game:state}).find(item=>item.id==='frozen');
  assert.ok(effect);
  assert.equal(effect.detail,'2');
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  assert.ok(hasClass(at(board,'e1'),'frozen-overlay'));
  assert.equal(effectNodesOf(at(board,'e1')).find(node=>node.classList.contains('frozen-count-badge'))?.textContent,'2');
  assert.equal(effectNodesOf(at(board,'e1')).find(node=>node.classList.contains('frozen-count-badge'))?.attributes['aria-label'],'빙결 2수 남음');
});

test('Reaper soul counter uses the original integer badge while retaining target count in its accessible label',()=>{
  const state=createState({color:'white',baseType:'reaper',statuses:[],attributes:{abilities:['reaper'],reaperCaptures:2}});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state);
  const badge=pieceChildren(at(board,'e1')).find(node=>node.classList.contains('reaper-soul-count'));
  assert.ok(badge);
  assert.equal(badge.textContent,'2');
  assert.equal(badge.attributes['aria-label'],'사신 영혼 2/3');
});

test('Locust Swarm first-jump badge follows the original September 18 catalog whitelist',()=>{
  const currentHash='eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8';
  const renderLocust=(type,{catalogHash=currentHash,september18Balance}={})=>{
    const state=createState({color:'white',baseType:type,statuses:[],attributes:{moved:false,locustUsed:false,locustOrigin:{row:7,col:4}}},{catalogHash});
    if(september18Balance!==undefined)state.september18Balance=september18Balance;
    state.cardState.inventories={white:[{cardId:'locust-swarm',status:'APPLIED'}]};
    const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
    renderBoard(board,state);
    return pieceChildren(at(board,'e1')).some(node=>node.classList.contains('locust-jump-badge'));
  };

  for(const type of ['knight','bishop','camel','rook']){
    assert.equal(renderLocust(type),true,`${type} is eligible under the current V19 catalog policy`);
  }
  for(const type of ['queen','king','amazon']){
    assert.equal(renderLocust(type),false,`${type} is excluded under the current V19 catalog policy`);
  }
  assert.equal(renderLocust('queen',{catalogHash:null,september18Balance:false}),true,
    'legacy snapshots with September 18 balance explicitly disabled retain the broader original eligibility');
  assert.equal(renderLocust('queen',{catalogHash:'unlisted-catalog'}),true,
    'an unlisted catalog hash does not activate the September 18 restriction');
});


test('Paladin and all source 3x3 aura renderers create board-level area overlays, not piece badges',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'d4','wN','paladin-aura',{color:'white',baseType:'knight',typeOverride:'paladin',statuses:[],attributes:{}});
  placePiece(state,'a8','wN','clockwork-aura',{color:'white',baseType:'knight',typeOverride:'clockwork',statuses:[],attributes:{}});
  placePiece(state,'h8','wQ','idol-aura',{color:'white',baseType:'queen',typeOverride:'idol',statuses:[],attributes:{}});
  placePiece(state,'a1','wR','siren-aura',{color:'white',baseType:'rook',typeOverride:'siren',statuses:[],attributes:{}});
  placePiece(state,'h1','wB','reaper-aura',{color:'white',baseType:'bishop',typeOverride:'reaper',statuses:[],attributes:{}});
  renderBoard(board,state);
  const overlays=board.children.filter(node=>/^-aura-area$/.test(node.className.slice(node.className.indexOf('-'))));
  const byType=type=>board.children.find(node=>node.dataset.auraType===type);
  for(const type of ['paladin','clockwork','idol','siren','reaper'])assert.ok(byType(type),`${type} board aura exists`);
  const paladin=byType('paladin');
  assert.equal(paladin.className,'paladin-aura-area');
  assert.equal(paladin.styleValues.left,'25%');
  assert.equal(paladin.styleValues.top,'37.5%');
  assert.equal(paladin.styleValues.width,'37.5%');
  assert.equal(paladin.styleValues.height,'37.5%');
  assert.equal(overlays.length>=5,true);
});

test('revolving door draws the eight ring arrows with the source next-cell angular mapping',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'d4','wX','door-center',{color:'white',baseType:'revolvingDoor',statuses:[],attributes:{}});
  renderBoard(board,state);
  const center={row:4,col:3};
  const offsets=[[-1,-1],[-1,0],[-1,1],[0,1],[1,1],[1,0],[1,-1],[0,-1]];
  const ring=offsets.map(([dr,dc])=>({row:center.row+dr,col:center.col+dc}));
  const found=[];
  for(let index=0;index<ring.length;index++){
    const point=ring[index],name=`${'abcdefgh'[point.col]}${8-point.row}`;
    const marker=at(board,name).children.find(node=>node.classList.contains('revolving-door-marker'));
    assert.ok(marker,`source ring cell ${name} has an arrow`);
    const next=ring[(index+1)%8];
    const angle=(Math.atan2(next.row-point.row,next.col-point.col)*180/Math.PI+360)%360;
    assert.equal(marker.styleValues['--rotation'],`${angle}deg`);
    found.push(marker);
  }
  assert.equal(found.length,8);
});

test('chain bonds are rendered as the source 800x800 SVG chain with endpoint shackles and links',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'b2','wR','chain-a',{color:'white',baseType:'rook',statuses:[],attributes:{}});
  placePiece(state,'c4','wB','chain-b',{color:'white',baseType:'bishop',statuses:[],attributes:{}});
  state.cardState.effects={global:[{effectId:'fx-chain-1',kind:'chain-bond',attributes:{aId:'chain-a',bId:'chain-b',by:'white'}}],colors:{white:[],black:[]}};
  renderBoard(board,state);
  const layer=board.children.find(node=>node.classList.contains('chain-bond-layer'));
  assert.ok(layer);
  assert.equal(layer.attributes.viewBox,'0 0 800 800');
  const group=layer.children.find(node=>node.classList.contains('chain-bond'));
  assert.ok(group);
  assert.equal(group.dataset.chainOwner,'white');
  assert.equal(group.dataset.chainLength,'sqrt5');
  assert.equal(group.children.filter(node=>node.classList.contains('chain-bond-shackle')).length,2);
  assert.equal(group.children.filter(node=>node.classList.contains('chain-bond-link')).length,9);
});

test('conveyor rule and individual conveyor markers use source directions and rotate on flipped boards',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={global:[
    {kind:'conveyor-rule',attributes:{}},
    {kind:'individual-conveyors',attributes:{cells:[{row:3,col:3,direction:'up'}]}}
  ],colors:{white:[],black:[]}};
  renderBoard(board,state);
  assert.ok(at(board,'b8').children.some(node=>node.className==='conveyor-marker conveyor-right'));
  assert.ok(at(board,'h7').children.some(node=>node.className==='conveyor-marker conveyor-down'));
  assert.ok(at(board,'d5').children.some(node=>node.className==='conveyor-marker conveyor-up'));
  const flippedDoc=new FakeDocument(),flippedBoard=new FakeElement(flippedDoc,'div');flippedBoard.isConnected=true;
  renderBoard(flippedBoard,state,{flipped:true});
  assert.ok(at(flippedBoard,'b8').children.some(node=>node.className==='conveyor-marker conveyor-left'));
  assert.ok(at(flippedBoard,'d5').children.some(node=>node.className==='conveyor-marker conveyor-down'));
});

test('check state marks the checked royal square with the source king-threat-check class',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'e6','bR','checking-rook',{color:'black',baseType:'rook',statuses:[],attributes:{}});
  renderBoard(board,state);
  assert.ok(at(board,'e1').classList.contains('king-threat-check'));
  assert.match(at(board,'e1').attributes['aria-label'],/체크/u);
  assert.equal(at(board,'e8').classList.contains('king-threat-check'),false);
});

test('conveyor-factory arrows follow the original alternating nested-ring direction, including board flipping',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.campaign={setup:'conveyorFactory'};
  renderBoard(board,state);
  const directionAt=(square)=>at(board,square).children.find(node=>node.classList.contains('conveyor-marker'))?.className;
  assert.equal(directionAt('a8'),'conveyor-marker conveyor-right');
  assert.equal(directionAt('h8'),'conveyor-marker conveyor-down');
  assert.equal(directionAt('h1'),'conveyor-marker conveyor-left');
  assert.equal(directionAt('a1'),'conveyor-marker conveyor-up');
  assert.equal(directionAt('b7'),'conveyor-marker conveyor-down','the second ring is reversed from the outer ring');
  assert.equal(directionAt('g7'),'conveyor-marker conveyor-left');
  assert.equal(directionAt('c6'),'conveyor-marker conveyor-right','the third ring returns to the forward direction');

  const flippedDoc=new FakeDocument(),flippedBoard=new FakeElement(flippedDoc,'div');flippedBoard.isConnected=true;
  renderBoard(flippedBoard,state,{flipped:true});
  assert.equal(at(flippedBoard,'a8').children.find(node=>node.classList.contains('conveyor-marker'))?.className,'conveyor-marker conveyor-left');
  assert.equal(at(flippedBoard,'b7').children.find(node=>node.classList.contains('conveyor-marker'))?.className,'conveyor-marker conveyor-up');
});

test('file-conveyor markers use the source inactive opacity rule and source direction vocabulary',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={global:[
    {kind:'file-conveyor',attributes:{col:2,direction:-1,active:false}},
    {kind:'file-conveyor',attributes:{col:4,direction:1}}
  ],colors:{white:[],black:[]}};
  renderBoard(board,state);
  const up=at(board,'c8').children.find(node=>node.className==='conveyor-marker conveyor-up');
  const down=at(board,'e8').children.find(node=>node.className==='conveyor-marker conveyor-down');
  assert.ok(up&&down);
  assert.equal(up.styleValues.opacity,'.32');
  assert.equal(down.styleValues.opacity,'.32','missing active flag is also inactive in the original renderer');
});


test('Dark Wizard renders the original 3x3 domain and circle cell layers from nested attributes',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'d5','bW','dark-wizard',{color:'black',baseType:'darkWizard',statuses:[],attributes:{darkMagicCircle:{centerRow:3,centerCol:3}}});
  renderBoard(board,state);
  const affected=board.children.flatMap(square=>square.children.map(node=>({square,node}))).filter(({node})=>node.classList.contains('dark-magic-circle-cell'));
  const domains=board.children.flatMap(square=>square.children).filter(node=>node.classList.contains('dark-magic-domain-cell'));
  assert.equal(affected.length,9);
  assert.equal(domains.length,9);
  const center=at(board,'d5').children.find(node=>node.classList.contains('dark-magic-circle-cell'));
  assert.equal(center.styleValues['--dark-magic-x'],'50%');
  assert.equal(center.styleValues['--dark-magic-y'],'50%');
});

test('Black-hole global cells render as one source-positioned board image overlay',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.board.installations[2][3].push({kind:'black-hole',statuses:['active']});
  state.cardState.board.installations[2][4].push({kind:'black-hole',statuses:['active']});
  state.cardState.board.installations[3][3].push({kind:'black-hole',statuses:['active']});
  state.cardState.board.installations[3][4].push({kind:'black-hole',statuses:['active']});
  renderBoard(board,state);
  const overlay=board.children.find(node=>node.classList.contains('black-hole-overlay'));
  assert.ok(overlay);
  assert.equal(overlay.styleValues.left,'37.5%');
  assert.equal(overlay.styleValues.top,'25%');
  assert.equal(overlay.styleValues.width,'25%');
  assert.equal(overlay.styleValues.height,'25%');
  assert.match(overlay.styleValues['background-image'],/black-hole\.svg/u);
});

test('Quantum origin leaves a translucent piece ghost at the stored source cell',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'knight',statuses:[],attributes:{quantum:{row:2,col:4}}});
  renderBoard(board,state);
  const ghost=board.children.find(node=>node.classList.contains('quantum-ghost'));
  assert.ok(ghost);
  assert.equal(ghost.dataset.quantumPieceId,'p-effect');
  assert.equal(ghost.styleValues.left,'50%');
  assert.equal(ghost.styleValues.top,'25%');
  assert.equal(ghost.styleValues.width,'12.5%');
  assert.equal(ghost.styleValues.height,'12.5%');
  assert.equal(ghost.attributes['aria-hidden'],'true');
});

test('stored chainBonds array is normalized and deduplicated with global chain effects',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'b2','wR','bond-a',{color:'white',baseType:'rook',statuses:[],attributes:{}});
  placePiece(state,'c4','wB','bond-b',{color:'white',baseType:'bishop',statuses:[],attributes:{}});
  state.cardState.chainBonds=[{id:'stored-bond',aId:'bond-a',bId:'bond-b',by:'black'}];
  state.cardState.effects={global:[{effectId:'global-bond',kind:'chain-bond',attributes:{aId:'bond-b',bId:'bond-a',by:'white'}}],colors:{white:[],black:[]}};
  renderBoard(board,state);
  const layer=board.children.find(node=>node.classList.contains('chain-bond-layer'));
  assert.ok(layer);
  assert.equal(layer.children.length,1);
  assert.equal(layer.children[0].dataset.chainOwner,'white','global source order wins, matching its active state record');
});

test('Penta check progress renders the source five-dot SVG around the opposing royal recipient',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={colors:{white:[],black:[{kind:'penta-check',attributes:{count:3}}]},global:[]};
  renderBoard(board,state);
  const marker=pieceChildren(at(board,'e1')).find(node=>node.classList.contains('oct13-penta-progress'));
  assert.ok(marker);
  assert.equal(marker.attributes.role,'img');
  assert.equal(marker.attributes['aria-label'],'펜타 체크 3/5');
  const svg=marker.children.find(node=>node.tagName==='SVG');
  assert.equal(svg.attributes.viewBox,'-3 -4 106 106');
  const arc=svg.children.find(node=>node.tagName==='PATH');
  assert.ok(arc.classList.contains('penta-arc'));
  assert.equal(arc.attributes.d,'M8 44A42 38 0 0 1 92 44');
  const dots=svg.children.filter(node=>node.tagName==='CIRCLE');
  assert.equal(dots.length,5);
  assert.equal(dots.filter(node=>node.classList.contains('filled')).length,3);
  assert.equal(dots.filter(node=>node.classList.contains('empty')).length,2);
});

test('Penta check progress is omitted when the October 13 card policy is disabled or count is null',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.effects={colors:{white:[],black:[]},global:[]};
  renderBoard(board,state);
  assert.equal(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('oct13-penta-progress')),false);
  state.cardState.effects.colors.black=[{kind:'penta-check',attributes:{count:null}}];
  renderBoard(board,state);
  assert.equal(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('oct13-penta-progress')),false);
});

test('canonical pending triggers render original otherworld, ascension, scarecrow and lobster square elements',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.moveCount=10;
  state.cardState.pending={triggers:[
    {triggerId:'ow',kind:'otherworld-return',actor:'white',payload:{square:'a3',remainingMoves:8,color:'white'}},
    {triggerId:'asc',kind:'ascension-return',actor:'black',payload:{square:'h6',remaining:2,color:'black'}},
    {triggerId:'sc',kind:'scarecrow-installation',actor:'white',payload:{square:'c3',reserved:true,remainingOwnTurns:2}},
    {triggerId:'lob',kind:'lobster-summon',actor:'black',payload:{square:'f6',duePly:16}}
  ]};
  renderBoard(board,state);
  const otherworld=at(board,'a3');
  assert.ok(otherworld.children.some(node=>node.classList.contains('otherworld-origin-marker')));
  assert.equal(otherworld.children.find(node=>node.classList.contains('otherworld-countdown-badge')).textContent,'4');
  const ascension=at(board,'h6');
  assert.ok(ascension.children.some(node=>node.classList.contains('ascension-landing-marker')));
  assert.equal(ascension.children.find(node=>node.classList.contains('ascension-countdown-badge')).textContent,'2');
  assert.ok(at(board,'c3').children.some(node=>node.classList.contains('pending-scarecrow-preview')));
  const lobster=at(board,'f6').children.find(node=>node.classList.contains('pending-lobster-preview'));
  assert.ok(lobster);
  assert.equal(lobster.children.find(node=>node.classList.contains('pending-lobster-count')).textContent,'3');
});

test('board installations and global rules render original bomb, portal, platform, crown and flag markers',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.board.installations[1][6].push({kind:'rule-bomb',statuses:['active'],installationId:'bomb-1'});
  state.cardState.effects={colors:{white:[],black:[]},global:[
    {kind:'portal-pair',attributes:{cells:['c3','d4']}},
    {kind:'platform-rule',attributes:{cell:{row:4,col:4}}},
    {kind:'crown-rule',attributes:{ground:'b2'}},
    {kind:'capture-the-flag',attributes:{flags:{white:{row:6,col:2},black:{row:1,col:5}}}}
  ]};
  renderBoard(board,state);
  assert.ok(at(board,'g7').children.some(node=>node.classList.contains('rule-bomb-marker')));
  assert.ok(at(board,'c3').children.some(node=>node.classList.contains('portal-marker')));
  assert.ok(at(board,'d4').children.some(node=>node.classList.contains('portal-marker')));
  assert.ok(at(board,'e4').children.some(node=>node.classList.contains('platform-marker')));
  assert.ok(at(board,'b2').children.some(node=>node.classList.contains('crown-ground-marker')));
  const whiteFlag=at(board,'c2').children.find(node=>node.classList.contains('capture-flag-marker'));
  assert.ok(whiteFlag);assert.ok(whiteFlag.classList.contains('flag-black'));
});

test('active scarecrow, football and monster installations render their matching piece sprites, not card art',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.board.installations[2][1].push({kind:'scarecrow',owner:'white',statuses:['active'],installationId:'scarecrow-c3'});
  state.cardState.board.installations[3][2].push({kind:'football',owner:null,statuses:['active'],installationId:'football-d3'});
  state.cardState.board.installations[4][3].push({kind:'monster',owner:'black',statuses:['active'],installationId:'monster-e4'});
  state.cardState.board.installations[5][4].push({kind:'monster',owner:'black',statuses:['destroyed'],installationId:'monster-f5-dead'});
  renderBoard(board,state);
  const scarecrow=at(board,'b6').children.find(node=>node.classList.contains('installation-piece'));
  const football=at(board,'c5').children.find(node=>node.classList.contains('installation-piece'));
  const monster=at(board,'d4').children.find(node=>node.classList.contains('installation-piece'));
  assert.ok(scarecrow);assert.equal(scarecrow.dataset.installationKind,'scarecrow');
  assert.match(scarecrow.children[0].src,/w_scarecrow\.svg$/u);
  assert.ok(football);assert.ok(football.classList.contains('football'));assert.ok(football.children[0].classList.contains('football-token'));
  assert.match(football.children[0].src,/ball\.webp$/u);
  assert.ok(monster);assert.match(monster.children[0].src,/b_monster\.svg$/u);
  assert.equal(at(board,'e3').children.some(node=>node.dataset.installationId==='monster-f5-dead'),false);
});

test('legacy rule-bomb and Gomoku victory cells are projected to square-level markers',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.ruleBombs=[{row:0,col:0},{row:7,col:7}];
  state.gomokuVictoryCells=[{row:0,col:1},{row:0,col:2},{row:0,col:3}];
  renderBoard(board,state);
  assert.ok(at(board,'a8').children.some(node=>node.classList.contains('rule-bomb-marker')));
  assert.ok(at(board,'h1').children.some(node=>node.classList.contains('rule-bomb-marker')));
  assert.ok(at(board,'b8').children.some(node=>node.classList.contains('gomoku-victory-glow')));
  assert.ok(at(board,'d8').children.some(node=>node.classList.contains('gomoku-victory-glow')));
});

test('Beacon activation and blockade counters use the original dedicated counter classes',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'beacon',statuses:[],attributes:{beaconActivation:{remaining:2},blockadeRemaining:3}});
  renderBoard(board,state);
  const square=at(board,'e1');
  const beacon=pieceChildren(square).find(node=>node.classList.contains('oct13-beacon-counter'));
  const blockade=pieceChildren(square).find(node=>node.classList.contains('oct13-blockade-counter'));
  assert.ok(beacon&&blockade);
  assert.equal(beacon.textContent,'2');
  assert.equal(beacon.attributes['aria-label'],'신호기 승리까지 2수');
  assert.equal(blockade.textContent,'3');
  assert.equal(blockade.attributes['aria-label'],'봉쇄 유지 3수');
});


test('Beacon activation transition creates the original 900 ms bloom node with the exact inline source SVG',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'beacon',statuses:[],attributes:{}});
  state.id='beacon-bloom-test-game';
  renderBoard(board,state,{revision:10});
  assert.equal(pieceChildren(at(board,'e1')).some(node=>node.classList.contains('beacon-opening-effect')),false);
  state.cardState.pieces['p-effect'].attributes.beaconActivation={by:'white',duePly:4,remaining:2};
  renderBoard(board,state,{revision:11});
  const square=at(board,'e1');
  const bloom=pieceChildren(square).find(node=>node.classList.contains('beacon-opening-effect'));
  assert.ok(pieceOf(square).classList.contains('beacon-blooming'));
  assert.ok(bloom,'a null-to-active Beacon transition must trigger the bloom');
  assert.match(bloom.innerHTML,/viewBox="0 0 45 45"/u);
  assert.equal((bloom.innerHTML.match(/class="beacon-bloom-petal"/gu)??[]).length,8);
  assert.match(bloom.innerHTML,/class="beacon-bloom-signal"/u);
  assert.match(pieceOf(square).styleValues['--beacon-bloom-delay'],/^-?\d+(?:\.\d+)?ms$/u);
});

test('V19 move resolution controls check highlighting and only the checked royal square receives the source class',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'h5','wQ','p-checker',{color:'white',baseType:'queen',typeOverride:null,statuses:[],attributes:{}});
  renderBoard(board,state,{lastAction:{actor:'white',resolution:{move:{from:'d1',to:'h5',opponentKingAttacked:true}}}});
  assert.ok(at(board,'e8').classList.contains('king-threat-check'),'authoritative V19 check result must highlight the checked royal');
  assert.equal(at(board,'h5').classList.contains('king-threat-check'),false,'ordinary checking attacker is not marked by the original renderer');

  renderBoard(board,state,{lastAction:{actor:'white',resolution:{move:{from:'d1',to:'h5',opponentKingAttacked:false}}}});
  assert.equal(at(board,'e8').classList.contains('king-threat-check'),false,'authoritative false result suppresses stale geometric check guesses');
});


test('source-projected oct13RoyalAttacked attribute marks only the exact royal piece',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{oct13RoyalAttacked:true}});
  placePiece(state,'a7','bK','black-royal-unchecked',{color:'black',baseType:'king',typeOverride:null,statuses:[],attributes:{oct13RoyalAttacked:false}});
  renderBoard(board,state);
  assert.equal(at(board,'e1').classList.contains('king-threat-check'),true,
    'the original V19 public projection flag is rendered on the precise checked royal');
  assert.equal(at(board,'a7').classList.contains('king-threat-check'),false,
    'an unrelated royal with a false projection flag remains unmarked');
});

test('source active king-threat report highlights only royal IDs for check level',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  const checkState=resolveBoardCheckState(state,null,{kingThreatReport:{level:'check',royalIds:['p-king'],entries:[{attackerPieceId:'attacker'}]}});
  assert.deepEqual([...checkState.checkedRoyalIds],['p-king']);
  assert.equal(checkState.blockedThreatPieceIds.size,0);
  const dangerState=resolveBoardCheckState(state,null,{kingThreatReport:{level:'danger',royalIds:['p-king']}});
  assert.equal(dangerState.checkedRoyalIds.has('p-king'),false);
});

test('blocked king-safety report marks royal, attacker identity, and attacker origin only for check level',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'d4','bR','attacker-rook',{color:'black',baseType:'rook',typeOverride:null,statuses:[],attributes:{}});
  const boardEl=new FakeElement(new FakeDocument(),'div');
  renderBoard(boardEl,state,{blockedKingThreatReport:{
    level:'check',royalIds:['p-king'],entries:[{attackerPieceId:'attacker-rook',attackerOriginKey:'4-3'}]
  }});
  assert.equal(at(boardEl,'e8').classList.contains('king-threat-check'),true,'blocked royal target is highlighted');
  assert.equal(at(boardEl,'d4').classList.contains('king-threat-check'),true,'blocked attacker identity/origin is highlighted');
  assert.doesNotMatch(at(boardEl,'e8').getAttribute('aria-label'),/체크/u,'blocked check is not announced as an active check');
  const dangerBoard=new FakeElement(new FakeDocument(),'div');
  renderBoard(dangerBoard,state,{blockedKingThreatReport:{
    level:'danger',royalIds:['p-king'],entries:[{attackerPieceId:'attacker-rook',attackerOriginKey:'4-3'}]
  }});
  assert.equal(at(dangerBoard,'e8').classList.contains('king-threat-check'),false);
  assert.equal(at(dangerBoard,'d4').classList.contains('king-threat-check'),false);
});

test('canonical V19 check entries are ignored unless board stamp matches exact board projection',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.canonicalCheckEntries={white:[{royalId:'p-king'}]};
  state.canonicalCheckBoardStamp='stale-board';
  assert.equal(resolveBoardCheckState(state).checkedRoyalIds.has('p-king'),false);
  state.canonicalCheckBoardStamp=JSON.stringify(state.position.board);
  assert.equal(resolveBoardCheckState(state).checkedRoyalIds.has('p-king'),true);
});

test('authoritative V19 check boolean selects the first v15KingAugmentRole target in source board order',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  // White rook on e2 directly attacks the black king on e8.
  placePiece(state,'e2','wR','attacker',{color:'white',baseType:'rook',typeOverride:null,statuses:[],attributes:{}});
  placePiece(state,'a7','bK','black-king-2',{color:'black',baseType:'king',typeOverride:null,statuses:[],attributes:{}});
  const checkState=resolveBoardCheckState(state,{actor:'white',resolution:{move:{opponentKingAttacked:true}}});
  assert.equal(checkState.checkedRoyalIds.has('p-king'),true);
  assert.equal(checkState.checkedRoyalIds.has('black-king-2'),false,'boolean-only V19 move result must not over-highlight all royal-like targets');
  const noCheck=resolveBoardCheckState(state,{actor:'white',resolution:{move:{opponentKingAttacked:false}}});
  assert.equal(noCheck.checkedRoyalIds.size,0,'authoritative false suppresses geometric fallback');
});

test('V19 boolean check uses September 18 catalog policy for Merchant target eligibility',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  state.cardState.profile={catalogHash:'catalog-without-september18-balance'};
  placePiece(state,'a8','bM','black-merchant',{color:'black',baseType:'merchant',typeOverride:null,statuses:[],attributes:{}});
  const result=resolveBoardCheckState(state,{actor:'white',resolution:{move:{opponentKingAttacked:true}}});
  assert.equal(result.checkedRoyalIds.has('p-king'),true,'the native black king remains the V19 target');
  assert.equal(result.checkedRoyalIds.has('black-merchant'),false,'Merchant is not a V19 target without the September 18 balance policy');
});

test('V19 boolean check recognizes the active regency effect by its exact heirPieceId',()=>{
  const state=createState({color:'white',baseType:'king',statuses:[],attributes:{}});
  placePiece(state,'a8','bP','black-heir',{color:'black',baseType:'pawn',typeOverride:null,statuses:[],attributes:{regencyHeir:true}});
  state.cardState.effects={global:[],pieces:{},timed:[],colors:{white:[],black:[{kind:'regency',attributes:{active:true,heirPieceId:'black-heir'}}]}};
  const result=resolveBoardCheckState(state,{actor:'white',resolution:{move:{opponentKingAttacked:true}}});
  assert.equal(result.checkedRoyalIds.has('black-heir'),true,'active V19 Regency heir is the first king-augment target on the board');
  assert.equal(result.checkedRoyalIds.has('p-king'),false,'the boolean result does not get copied onto every royal-like piece');
});

test('source pseudo-element states are classes on .piece, not fabricated square-level frames',()=>{
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  const state=createState({
    color:'white',baseType:'king',
    statuses:['manner-no-capture','saturation-no-capture','frenzy','inertia','chimera','blood-curse'],
    attributes:{potionSaturation:true,capturesMade:3}
  });
  renderBoard(board,state);
  const square=at(board,'e1'),piece=pieceOf(square);
  assert.ok(piece,'live source piece wrapper exists');
  for(const stateClass of ['cooling','saturation-locked','frenzy-active','inertia-effect','chimera-piece','blood-cursed']){
    assert.ok(piece.classList.contains(stateClass),`${stateClass} must be projected on .piece`);
  }
  assert.equal(effectNodesOf(square).some(node=>/state-frame|blood-curse-aura/u.test(node.className)),false,
    'source CSS owns these decorations through .piece pseudo-elements; no synthetic frames are added');
  assert.equal(square.classList.contains('frenzy-active'),false,'visual state belongs to the piece, not the square');
});

test('source Board Editor preview projects effect properties before invoking the shared piece renderer',()=>{
  const doc=new FakeDocument();
  const preview=(id,options={})=>createPieceEffectPreview(doc,{
    color:'white',type:options.type??'pawn',spriteUrl:'/assets/white-pawn.svg',palette:true,
    effects:[{id,...(options.remaining===undefined?{}:{remaining:options.remaining})}]
  });
  const byClass=(node,className)=>node.children.find(child=>child.classList.contains(className));

  const stealth=preview('stealth');
  assert.ok(stealth.classList.contains('stealthed'));
  assert.equal(stealth.children.some(child=>child.classList.contains('stealth-effect')),false);

  const submerged=preview('submerge');
  assert.ok(submerged.classList.contains('submerged'));
  assert.equal(byClass(submerged,'submerge-smoke')?.children.length,3);

  const sacrifice=preview('sacrificeProtection',{remaining:2});
  assert.ok(sacrifice.classList.contains('sacrifice-protection'));
  assert.ok(byClass(sacrifice,'piece-protection-effect'));
  assert.equal(byClass(sacrifice,'sacrifice-protection-badge')?.textContent,'2');

  const twins=preview('twinsBond');
  const link=byClass(twins,'twins-link-effect');
  assert.ok(twins.classList.contains('twins-linked'));
  assert.equal(link?.children.length,2);

  assert.ok(byClass(preview('wanted'),'wanted-target-effect'));
  assert.ok(byClass(preview('grapplerBound'),'grappler-binding-effect'));
  assert.ok(byClass(preview('grudge'),'piece-grudge-effect'));
  assert.ok(preview('chimera').classList.contains('chimera-piece'));
  assert.ok(byClass(preview('chain'),'simple-editor-chain-preview-effect'));
  assert.ok(byClass(preview('feudalContract'),'feudal-badge'));
});

test('hiddenFrom stealth treatment follows the source viewer-color rule',()=>{
  const state=createState({color:'white',baseType:'pawn',statuses:['stealth'],attributes:{hiddenFrom:'black'}});
  const doc=new FakeDocument(),board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,state,{viewerColor:'white'});
  assert.ok(pieceOf(at(board,'e1')).classList.contains('stealthed'),'owner sees the original stealth opacity treatment');
  renderBoard(board,state,{viewerColor:'black'});
  assert.equal(pieceOf(at(board,'e1')).classList.contains('stealthed'),false,'opponent view must not expose the hidden-status marker');
});

test('piece-effect CSS keeps original source geometry for twins, submerged smoke, feudal badges and countdowns',async()=>{
  const local=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
  const source=await readFile(new URL('../src/original-source-effects.css',import.meta.url),'utf8');
  assert.doesNotMatch(local,/\.piece\s+\.twins-link-effect/u);
  assert.doesNotMatch(local,/\.piece\s+\.submerge-smoke\s+i/u);
  assert.doesNotMatch(local,/\.square\s+\.turn-badge/u);
  assert.doesNotMatch(local,/\.square\s+\.sacrifice-protection-badge/u);
  assert.doesNotMatch(local,/\.square\s+\.feudal-badge/u);
  assert.match(source,/\.twins-link-effect\s*\{/u);
  assert.match(source,/\.submerge-smoke\s+i\s*\{/u);
  assert.match(source,/\.sacrifice-protection-badge\s*\{/u);
  assert.match(source,/\.feudal-badge\s*\{/u);
});

test('original CSS supplies the complete chain, Wanted and Grappler artwork geometry',async()=>{
  const source=await readFile(new URL('../src/original-source-effects.css',import.meta.url),'utf8');
  const local=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
  assert.match(source,/\.chain-bond-link-outline,\s*\.chain-bond-shackle-outline\s*\{[^}]*stroke:\s*var\(--chain-outline\);[^}]*stroke-width:\s*9;/u);
  assert.match(source,/\.chain-bond-link-metal,\s*\.chain-bond-shackle-metal\s*\{[^}]*stroke:\s*var\(--chain-metal\);[^}]*stroke-width:\s*4;/u);
  assert.match(source,/\.wanted-target-effect\s*\{[^}]*inset:\s*-11%;[^}]*z-index:\s*6;/u);
  assert.match(source,/\.wanted-target-effect svg\s*\{[^}]*width:\s*100%;[^}]*height:\s*100%;/u);
  assert.match(source,/\.grappler-binding-effect\s*\{[^}]*inset:\s*-4%;[^}]*z-index:\s*6;/u);
  assert.match(source,/\.grappler-binding-effect svg\s*\{[^}]*width:\s*100%;[^}]*height:\s*100%/u);
  assert.doesNotMatch(local,/\.chain-bond-link-outline|\.chain-bond-link-metal|\.wanted-target-effect|\.grappler-binding-effect/u);
});


test('application click handling filters protection-hit moves before storing selectable destinations',async()=>{
  const app=await readFile(new URL('../src/app.js',import.meta.url),'utf8');
  assert.ok(app.includes("import {selectableMovesFromQuery,moveCoversSquare,findLargePieceAtSquare} from './move-targets.js';"));
  assert.ok(app.includes('selectedMoves=selectableMovesFromQuery(query);'));
});

test('protected V19 targets are not selectable or highlighted as attack destinations',async()=>{
  const session=await createBarrierSession();
  const play=async(actor,from,to)=>{
    const query=session.listMoves(actor,from);
    assert.equal(query.ok,true,`${actor} move query from ${from} must be available`);
    const candidate=query.allowed.find(item=>item.intent.payload.to===to&&item.intent.payload.promotion===null);
    assert.ok(candidate,`${actor} ${from}-${to} must be an authoritative allowed move`);
    const result=await session.dispatch(actor,candidate.intent,{expectedRevision:session.revision,atMs:0});
    assert.equal(result.ok,true,`${actor} ${from}-${to} must be accepted`);
  };
  await play('white','e2','e3');
  await play('black','d7','d5');
  await play('white','f1','b5');
  await play('black','a7','a6');

  const query=session.listMoves('white','b5');
  const protectedTarget=query.allowed.find(item=>item.intent.payload.to==='e8');
  assert.ok(protectedTarget,'V19 still reports the source-defined protection-hit transition');
  assert.equal(protectedTarget.inspection.kind,'protection-hit');
  assert.equal(protectedTarget.presentation.protectionHit,true);

  const selectable=selectableMovesFromQuery(query);
  assert.equal(selectable.some(item=>item.intent.payload.to==='e8'),false,
    'protection-hit must be removed from the board UI selection list');
  assert.ok(selectable.some(item=>item.intent.payload.to==='d7'),
    'ordinary non-capture destinations remain selectable');

  const doc=new FakeDocument();
  const board=new FakeElement(doc,'div');board.isConnected=true;
  renderBoard(board,session.game,{selectedMoves:query.allowed});
  assert.equal(at(board,'e8').classList.contains('capture-target'),false,
    'renderer must not display an attack marker for a protection-hit even if raw query entries are supplied');
  assert.equal(at(board,'d7').classList.contains('move-target'),true,
    'renderer continues to display ordinary legal destinations');
});
