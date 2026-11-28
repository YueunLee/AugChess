import { getPieceImageUrl, getCardImageUrl, getIconUrl } from './asset-resolver.js';
import {largeBodyClipPath} from './large-piece-geometry.js';
import { createPieceEffectPreview } from './board-renderer.js';
import { resolveHighwayVisualConnections, resolveRevolvingDoorMarkersAt, resolveSimpleEditorAuraOverlays } from './board-visuals.js';

const COLORS = ['white', 'black'];
const PIECES = [
  ['monster','괴물 기물'],['king','킹'],['queen','퀸'],['rook','룩'],['bigRook','빅 룩'],['bishop','비숍'],['bigBishop','빅 비숍'],['knight','나이트'],['pawn','폰'],['berolinaPawn','베롤리나 폰'],
  ['chancellor','챈슬러'],['archbishop','아치비숍'],['royalKnight','로얄 나이트'],['killer','킬러'],['bat','박쥐'],['amazon','아마존'],['cardinal','추기경'],['pegasus','유니콘'],['camel','낙타'],['alfil','알필'],['grasshopper','그래스호퍼'],['eagle','알리바바'],['hook','구행'],['man','만'],['cannon','포'],['herald','전령'],['protestant','몬시뇰'],['fanatic','광신도'],['primeMinister','국무총리'],['jester','광대'],['log','통나무'],['merchant','상인'],['offering','제물'],['omegaChesstron','오메가체스트론'],['wanderer','방랑자'],['assassin','암살자'],['guard','근위병'],['reaper','사신'],['wizard','마법사'],['darkWizard','흑마법사'],['dragon','드래곤'],['scarecrow','허수아비'],['windmill','풍차'],['knightmaster','기사단장'],['standardBearer','기수'],['recruiter','징집관'],['squire','종자'],['checker','체커'],['checkerKing','킹 체커'],['idol','아이돌'],['lobster','랍스터'],['babyBear','아기곰'],['bear','곰'],['vip','귀빈'],['crown','왕관'],['missionary','선교사'],['siegeRam','공성추'],['magicGirl','마법소녀'],['berserker','버서커'],['slime','슬라임'],['siren','세이렌'],['trickster','트릭스터'],['undead','언데드'],['thief','도적'],['paladin','팔라딘'],['octopus','문어'],['brutus','브루투스'],['clockwork','태엽인형'],['parrot','앵무새'],['grappler','그래플러'],['revolvingDoor','회전문'],['donQuixote','돈 키호테'],['medium','무덤'],['campfire','캠프파이어'],['hedgehog','고슴도치'],['princess','프린세스'],['beacon','신호기'],['transmissionTower','전송탑'],['barrier','배리어'],['core','코어'],['colossus','거신병']
];
const PIECE_LABELS = new Map(PIECES);
const BASIC_PIECE_ORDER = Object.freeze(['king','queen','rook','bishop','knight','pawn']);
// This is the key insertion order of PIECE_FILES.white in the current site's main bundle.
const SOURCE_PIECE_TYPE_ORDER = Object.freeze([
  'grappler','revolvingDoor','donQuixote','medium','king','queen','rook','bigRook','bigBishop','paladin','octopus','brutus','clockwork','parrot','thief','campfire','hedgehog','princess','bishop','missionary','knight','pawn','berolinaPawn','colossus','omegaChesstron','core','protestant','herald','cannon','fanatic','primeMinister','eagle','chancellor','archbishop','amazon','cardinal','pegasus','jester','camel','log','logRolling','merchant','hook','grasshopper','dragon','royalKnight','man','killer','beacon','beaconActive','transmissionTower','barrier','offering','wanderer','assassin','reaper','knightmaster','standardBearer','guard','recruiter','scarecrow','squire','checker','checkerKing','wizard','darkWizard','monster','alfil','ferz','timeTraveler','vampireLord','bat','coffin','shotgunKing','windmill','windmillBishop','windmillRook','idol','lobster','babyBear','bear','vip','crown','siegeRam','magicGirl','berserker','slime','siren','trickster','undead'
]);
const SOURCE_PIECE_VALUES = Object.freeze({
  berolinaPawn:1,core:0,colossusCore:0,'colossus-core':0,scarecrow:3,monster:4,crown:0,killer:3,beacon:5,
  transmissionTower:5,barrier:5,offering:5,wanderer:5,queen:9,rook:5,bishop:3,missionary:2,knight:3,
  pawn:1,protestant:3,herald:5,cannon:4,fanatic:1,primeMinister:9,eagle:2,amazon:13,chancellor:8,
  archbishop:7,cardinal:7,pegasus:5,jester:9,camel:2,log:2,hook:15,grasshopper:4,dragon:5,man:4,
  assassin:4,reaper:9,knightmaster:3,standardBearer:2,guard:2,recruiter:9,squire:1,checker:1,
  checkerKing:2,wizard:9,alfil:1,windmill:4,idol:9,lobster:2,babyBear:4,bear:17,siegeRam:5,
  magicGirl:6,berserker:7,slime:5,siren:6,trickster:5,undead:9,paladin:4,octopus:5,brutus:10,
  clockwork:5,parrot:5,thief:9,campfire:4,hedgehog:9,princess:6,colossus:12,omegaChesstron:99,
  bigRook:8,bigBishop:8,grappler:13,revolvingDoor:5,donQuixote:7,medium:3,vip:4
});
const TRANSFORMED_PIECE_ALIASES = new Set(['logRolling','windmillBishop','windmillRook','transmission-tower','beaconActive']);
const EXCLUDED_TRANSFORMED_PIECE_TYPES = new Set(['beacon','darkWizard','timeTraveler','vampireLord','ferz','bat','shotgunKing','coffin']);
const EDITOR_PIECE_TAIL_ORDER = Object.freeze(['bear','omegaChesstron','core','scarecrow','monster','crown','vip','king','royalKnight','merchant']);

const NATIVE_EDITOR_TYPE_ALIASES = {
  bigRook:'big-rook', bigBishop:'big-bishop', pegasus:'unicorn', eagle:'alibaba',
  primeMinister:'prime-minister', standardBearer:'standard-bearer', babyBear:'baby-bear',
  magicGirl:'magic-girl', siegeRam:'siege-ram', royalKnight:'royal-knight',
  omegaChesstron:'omega-chesstron', transmissionTower:'transmission-tower',
  revolvingDoor:'revolving-door', donQuixote:'don-quixote', berolinaPawn:'berolina-pawn',
  core:'colossus-core'
};
const NATIVE_EDITOR_TYPES = new Set([
  'pawn','knight','bishop','rook','queen','king','unicorn','assassin','amazon','chancellor','archbishop',
  'alfil','camel','eagle','alibaba','ferz','knightmaster','man','guard','reaper','octopus','recruiter','paladin',
  'wizard','herald','princess','windmill','protestant','big-rook','big-bishop','fanatic','vip','basic-training-status',
  'dragon','cannon','grasshopper','prime-minister','jester','cardinal','log','standard-bearer','baby-bear','bear',
  'lobster','crown','campfire','clockwork','monster','idol','missionary','magic-girl','siege-ram','slime','trickster',
  'parrot','grappler','revolving-door','don-quixote','medium','transmission-tower','barrier','berolina-pawn','berserker',
  'brutus','checker','colossus','colossus-core','hedgehog','hook','killer','merchant','offering','royal-knight','siren',
  'squire','thief','undead','wanderer','omega-chesstron'
]);
function isNativeEditorType(type){return NATIVE_EDITOR_TYPES.has(NATIVE_EDITOR_TYPE_ALIASES[type]??type.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()));}

export function editorPieceBadge(type) {
  return type==='bigRook'||type==='bigBishop'?'BIG':type==='merchant'?'MER':'';
}

/** Reproduce the live site's transformed-piece palette ordering and filtering. */
export function getEditorPiecePaletteEntries(imageResolver=getPieceImageUrl) {
  const seen=new Set();
  const candidates=[...BASIC_PIECE_ORDER,'core','crown','omegaChesstron',...SOURCE_PIECE_TYPE_ORDER]
    .filter(type=>type&&isNativeEditorType(type)&&!TRANSFORMED_PIECE_ALIASES.has(type)&&!EXCLUDED_TRANSFORMED_PIECE_TYPES.has(type))
    .map((type,originalIndex)=>({
      type,
      label:PIECE_LABELS.get(type)??type,
      whiteImage:imageResolver('white',type)??'',
      blackImage:imageResolver('black',type)??'',
      value:Number(SOURCE_PIECE_VALUES[type]??0),
      originalIndex
    }))
    .filter(entry=>{
      const key=`${entry.label}\0${entry.whiteImage}\0${entry.blackImage}`;
      if(!entry.whiteImage||!entry.blackImage||seen.has(key))return false;
      seen.add(key);return true;
    });
  candidates.sort((a,b)=>{
    if(a.type==='merchant'&&b.type!=='merchant')return 1;
    if(b.type==='merchant'&&a.type!=='merchant')return -1;
    return a.value-b.value||Number(BASIC_PIECE_ORDER.includes(b.type))-Number(BASIC_PIECE_ORDER.includes(a.type))||a.originalIndex-b.originalIndex;
  });
  const transformed=[...candidates.filter(entry=>!EDITOR_PIECE_TAIL_ORDER.includes(entry.type)),...EDITOR_PIECE_TAIL_ORDER.flatMap(type=>candidates.filter(entry=>entry.type===type))];
  const basic=BASIC_PIECE_ORDER.map(type=>transformed.find(entry=>entry.type===type)).filter(Boolean);
  return [...basic,...transformed.filter(entry=>!BASIC_PIECE_ORDER.includes(entry.type))];
}
const ROYAL_PIECES = new Set(['king','royalKnight','shotgunKing','darkWizard']);
const LOG_DIRECTIONS = [['-1,0','위'],['-1,1','위·오른쪽'],['0,1','오른쪽'],['1,1','아래·오른쪽'],['1,0','아래'],['1,-1','아래·왼쪽'],['0,-1','왼쪽'],['-1,-1','위·왼쪽']];
const EFFECTS = [
  ['sacrificeProtection','보호(희생/마지막 저항)',2],['coronationProtection','보호(대관식)'],['outpostProtection','보호(전초기지)'],['queensGambitProtection','보호(퀸즈 갬빗)'],['nullification','상쇄'],['recurrence','회귀'],['evasion','회피'],['ghost','고스트'],['chameleon','카멜레온'],['basicTraining','기초 교습'],['stealth','은신'],['loyalist','충신'],['explosive','자폭'],['parry','패링'],['counterattackReady','반격'],['submerge','잠복'],['wanted','수배'],['metalized','금속화'],['grapplerBound','속박'],['grudge','원한'],['frontline','철벽'],['chimera','키메라'],['witchTrial','의심',2],['stake','말뚝',4],['callingCard','예고장'],['emptyLunchbox','빈 찬합',3],['poisonStun','독',2],['freeze','빙결',3],['disarm','무장해제'],['mannerNoCapture','매너: 포획 금지'],['saturationNoCapture','포화: 포획 금지'],['poisonedPawn','독이 듬'],['trojanHorse','트로이 목마'],['severance','절단',2],['inertia','관성'],['spy','스파이']
].map(([id,label,extra])=>({id,label,...(typeof extra==='number'?{remaining:extra}:extra==='link'?{relationship:true}:{})}));
const NATIVE_EFFECT_IDS = new Set(['sacrificeProtection','lastResistance','coronationProtection','outpostProtection','queensGambitProtection','nullification','recurrence','evasion','ghost','chameleon','basicTraining','stealth','loyalist','explosive','parry','counterattackReady','submerge','wanted','metalized','grapplerBound','grudge','frontline','chimera','witchTrial','stake','callingCard','emptyLunchbox','poisonStun','freeze','disarm','mannerNoCapture','saturationNoCapture','poisonedPawn','trojanHorse','severance','inertia','spy']);
function nativeEffectTargetCompatibility(id,entry){
  if(!NATIVE_EFFECT_IDS.has(id))return {allowed:false,reason:'현재 Native GUI의 초기 상태 변환기가 지원하지 않는 효과입니다.'};
  if(!entry||typeof entry!=='object')return {allowed:false,reason:'대상 기물 정보가 없습니다.'};
  return {allowed:true,reason:''};
}

const OBJECTS = [['monster','중립 괴물 설치물']];
const OBJECT_LABELS = new Map(OBJECTS);
const START_BACK = ['rook','knight','bishop','queen','king','bishop','knight','rook'];

export function createDefaultEditorSetup() {
  const board = Array.from({length:8},()=>Array(8).fill(null));
  for (let col=0; col<8; col++) {
    board[0][col] = {color:'black',type:START_BACK[col],moved:false,effects:[]};
    board[1][col] = {color:'black',type:'pawn',moved:false,effects:[]};
    board[6][col] = {color:'white',type:'pawn',moved:false,effects:[]};
    board[7][col] = {color:'white',type:START_BACK[col],moved:false,effects:[]};
  }
  return {
    board, gameStyle:'normal', ruleId:null, ruleApplicationDisabled:false, ruleObjects:[],
    decks:{white:[],black:[]}, details:{turn:'white',enPassantTargets:[]}
  };
}

export function validateEditorSetupShape(value) {
  if (!value || typeof value!=='object' || Array.isArray(value)) return '편집 설정은 JSON 객체여야 합니다.';
  if (!Array.isArray(value.board) || value.board.length!==8 || value.board.some(row=>!Array.isArray(row)||row.length!==8)) return '로컬 게임은 8×8 보드 설정만 지원합니다.';
  if (!['normal','chaos','grand'].includes(value.gameStyle)) return '게임 스타일이 올바르지 않습니다.';
  if (!value.decks || !Array.isArray(value.decks.white) || !Array.isArray(value.decks.black)) return '백·흑 카드 덱이 필요합니다.';
  if (!value.details || !['white','black'].includes(value.details.turn) || !Array.isArray(value.details.enPassantTargets)) return '턴 또는 앙파상 설정이 올바르지 않습니다.';
  if (value.details.enPassantTargets.length > 1) return 'Native GUI는 현재 FEN으로 표현 가능한 앙파상 목표 칸 하나만 지원합니다.';
  if (typeof value.ruleApplicationDisabled !== 'boolean' || !(value.ruleId === null || typeof value.ruleId === 'string')) return 'RULE 카드 설정이 올바르지 않습니다.';
  if (value.decks.white.length>4096 || value.decks.black.length>4096) return '한 진영의 카드 선택이 안전 한도(4096)를 초과했습니다.';
  if (!Array.isArray(value.ruleObjects)) return 'RULE 오브젝트 설정이 올바르지 않습니다.';
  for (let row=0; row<8; row++) for (let col=0; col<8; col++) {
    const entry=value.board[row][col];
    if (!entry || typeof entry!=='object' || Array.isArray(entry)) continue;
    if (entry.effects!==undefined && !Array.isArray(entry.effects)) return `${squareName(row,col)} 기물의 효과 목록이 배열이 아닙니다.`;
    if ((entry.effects?.length??0)>16) return `${squareName(row,col)} 기물의 효과는 최대 16개까지 지정할 수 있습니다.`;
    for (const effect of entry.effects??[]) {
      if (!effect || typeof effect.id!=='string') continue;
      const compatibility=nativeEffectTargetCompatibility(effect.id,entry);
      if (!compatibility.allowed) return `${squareName(row,col)} · ${PIECE_LABELS.get(entry.type)??entry.type} · ${EFFECTS.find(item=>item.id===effect.id)?.label??effect.id}: ${compatibility.reason}`;
    }
  }
  return null;
}

function el(tag, text='', className='') {
  const node=document.createElement(tag);
  if (text!==undefined && text!==null) node.textContent=String(text);
  if (className) node.className=className;
  return node;
}
function button(label, onClick, className='') {
  const b=el('button',label,className); b.type='button'; b.addEventListener('click',onClick); return b;
}
function selectOptions(select, rows, selected) {
  select.replaceChildren();
  for (const [value,label] of rows) { const option=el('option',label); option.value=value; select.append(option); }
  if (selected!==undefined) select.value=selected;
}
function squareName(row,col){return `${'abcdefgh'[col]}${8-row}`;}
const LARGE_PIECE_TYPES = new Set(['bigRook','bigBishop','colossus','omegaChesstron']);
const OCCUPYING_OBJECT_TYPES = new Set(['football','monster','crown','blackHole','collapsed']);
const CONVEYOR_TYPES = new Set(['conveyorUp','conveyorDown','conveyorLeft','conveyorRight']);

export function editorPieceFootprint(entry,row,col){
  if(!LARGE_PIECE_TYPES.has(entry?.type))return [{row,col}];
  const span=entry.type==='omegaChesstron'?3:2;
  // A fractured big rook/bishop is stored at its first surviving cell. When
  // cell 0 is missing, the source shifts the geometric anchor one file left.
  const anchorCol=col-(span===2&&entry.largeMissingCells?.includes(0)?1:0);
  if(!Number.isInteger(row)||!Number.isInteger(anchorCol))return [];
  if(row<0||anchorCol<0||row+span>8||anchorCol+span>8)return [];
  const missing=new Set(span===2?(entry.largeMissingCells??[]):[]);
  return Array.from({length:span*span},(_,index)=>({index,row:row+Math.floor(index/span),col:anchorCol+index%span}))
    .filter(cell=>!missing.has(cell.index))
    .map(({row:cellRow,col:cellCol})=>({row:cellRow,col:cellCol}));
}

export function editorPlacementAnchor(entry,row,col){
  // Site editor hit-tests the visible center cell of an Omega Chesstron;
  // its stored large-body anchor is one row and one file above that cell.
  return entry?.type==='omegaChesstron'?{row:row-1,col:col-1}:{row,col};
}

export function editorLargePieceAnchorAt(board,row,col){
  for(let anchorRow=Math.max(0,row-2);anchorRow<=Math.min(board.length-1,row+1);anchorRow++){
    for(let anchorCol=Math.max(0,col-2);anchorCol<=Math.min((board[0]?.length??0)-1,col+1);anchorCol++){
      const piece=board[anchorRow]?.[anchorCol];
      if(piece&&LARGE_PIECE_TYPES.has(piece.type)&&editorPieceFootprint(piece,anchorRow,anchorCol).some(cell=>cell.row===row&&cell.col===col)){
        return {piece,row:anchorRow,col:anchorCol};
      }
    }
  }
  return null;
}

/** Remove every existing piece touched by a destination footprint, as the site editor does. */
export function clearEditorPieceFootprint(board,cells){
  const removed=new Set();
  for(const cell of cells){
    const owner=editorLargePieceAnchorAt(board,cell.row,cell.col);
    if(owner){removed.add(owner.piece);board[owner.row][owner.col]=null;}
    else if(board[cell.row]?.[cell.col]){removed.add(board[cell.row][cell.col]);board[cell.row][cell.col]=null;}
  }
  return [...removed];
}

export function editorRuleObjectFootprint(object){
  const rowSpan=Number(object?.rowSpan??(object?.type==='blackHole'?2:1));
  const colSpan=Number(object?.colSpan??(object?.type==='blackHole'?2:1));
  if(!Number.isInteger(rowSpan)||!Number.isInteger(colSpan)||rowSpan<1||colSpan<1)return [];
  return Array.from({length:rowSpan},(_,dr)=>Array.from({length:colSpan},(_,dc)=>({row:Number(object.row)+dr,col:Number(object.col)+dc}))).flat();
}

export function createBoardEditor({cards=[],onStart=async()=>false}={}) {
  const catalog=cards.filter(card=>card?.enabled!==false&&card?.draftCategory!=='RULE'&&!card?.hidden&&!card?.deleted);
  const rules=cards.filter(card=>card?.enabled!==false&&card?.draftCategory==='RULE'&&!card?.hidden&&!card?.deleted);
  let setup=createDefaultEditorSetup();
  let libraryPhase='ALL';
  let activeTool='select', pieceColor='white', pieceType='queen', effectId='sacrificeProtection', objectType='portal', selectedSquare=null, relationshipSource=null, activeDeckColor='white', selectedCardId=null, libraryTarget=null, librarySortMode='stars', libraryGroupMode='grouped';
  let root=null, boardNode=null, noticeNode=null, boardFlipped=false;

  function closeEditor(){
    if(!root || root.hidden)return;
    root.hidden=true;
    relationshipSource=null;
    document.body.classList.remove('simple-board-editor-open');
    document.documentElement.classList.remove('simple-board-editor-open');
  }

  function ensureRoot(){
    // A previous initialization may have thrown after assigning `root`. Never
    // treat a partially-built editor as initialized: discard it and rebuild.
    if(root?.dataset.editorInitialized==='true' && root.isConnected)return;
    if(root){root.remove();root=null;}
    root=el('section','','simple-board-editor');
    root.hidden=true;
    root.setAttribute('role','dialog');
    root.setAttribute('aria-modal','true');
    root.setAttribute('aria-label','Augment Chess 보드 편집기');
    root.tabIndex=-1;
    root.dataset.simpleBoardFlipped='false';
    root.dataset.editorInitialized='building';

    // Connect the hidden root before rendering. renderInspector() and some
    // source-compatible helpers resolve elements through document APIs, which
    // cannot find descendants of a detached subtree.
    document.body.append(root);

    const layout=el('div','','simple-editor-layout');
    const left=el('main','','simple-editor-board-column');
    const boardToolbar=el('div','','simple-editor-board-toolbar');
    const backButton=button('돌아가기',closeEditor);backButton.dataset.simpleAction='return';const designButton=button('디자인',toggleBoardDesign);designButton.dataset.simpleAction='design';boardToolbar.append(backButton,designButton);
    const blackPalette=el('div','','simple-editor-palette black');
    blackPalette.dataset.simplePalette='black';
    boardNode=el('div','','simple-editor-board');
    boardNode.style.setProperty('--editor-board-size','8');
    boardNode.setAttribute('role','grid');
    boardNode.setAttribute('aria-label','편집 보드');
    const whitePalette=el('div','','simple-editor-palette white');
    whitePalette.dataset.simplePalette='white';
    left.append(boardToolbar,blackPalette,boardNode,whitePalette);

    const right=el('aside','','simple-editor-config');
    const settings=el('section','','simple-editor-settings');
    const style=el('select');
    selectOptions(style,[['normal','NORMAL (Native)']],setup.gameStyle);style.dataset.simpleMode='true';
    style.addEventListener('change',()=>{setup.gameStyle=style.value;});
    const boardSize=el('select');selectOptions(boardSize,[['8x8','8×8']], '8x8');boardSize.dataset.simpleBoardSize='true';
    boardSize.title='현재 Native OpenSpiel 구현은 8×8 보드만 지원합니다.';
    const rule=el('select');rule.dataset.simpleRule='true';
    selectOptions(rule,[['','RULE 없음']],setup.ruleId??'');
    rule.disabled=true;rule.title='RULE 카드 전역 규칙은 현재 Native GUI 어댑터에서 지원하지 않습니다.';
    settings.append(field('게임 모드',style),field('보드',boardSize),field('RULE',rule));
    const tabs=el('nav','','simple-editor-setup-tabs');
    tabs.setAttribute('aria-label','편집 설정');
    const panelHost=el('div','','simple-editor-tab-panels');
    const tabButtons=new Map(),tabPanels=new Map();
    const tabsSpec=[['cards','카드 설정'],['pieces','기물 설정'],['effects','효과 설정'],['details','세부 설정']];
    for(const [id,label] of tabsSpec){
      const tab=button(label,()=>setTab(id));tab.dataset.editorTab=id;tab.dataset.simpleAction=({cards:'show-card-settings',pieces:'show-piece-settings',effects:'show-effect-settings',details:'show-detail-settings'})[id];tab.setAttribute('aria-controls',`simple-editor-panel-${id}`);
      tabButtons.set(id,tab);tabs.append(tab);
    }
    settings.append(tabs);right.append(settings);

    const noticeNodeLocal=el('p','보드에서 기물을 선택하거나 위·아래 팔레트에서 도구를 고르세요.','editor-notice simple-editor-notice');
    noticeNode=noticeNodeLocal;right.append(noticeNode);

    // Piece settings: the original editor's transform grid plus full selected-piece metadata.
    const piecePanel=el('section','','simple-editor-transform-panel');
    piecePanel.id='simple-editor-panel-pieces';piecePanel.dataset.editorPanel='pieces';
    const pieceHeader=el('header');pieceHeader.append(el('div','기물 선택 및 속성','simple-editor-selection-name'));
    const pieceColorTools=el('div','','simple-editor-transform-colors');
    const transformColorButtons=new Map();
    for(const [value,label] of [['white','백'],['black','흑'],['neutral','기타']]){
      const tab=button(label,()=>{
        pieceColor=value;
        if(value!=='neutral')colorSelect.value=value;
        updatePaletteSelection();
        renderPieceGrid();
      });
      tab.dataset.simpleTransformColor=value;
      if(value==='white')tab.classList.add('selected');
      transformColorButtons.set(value,tab);
      pieceColorTools.append(tab);
    }
    pieceHeader.append(pieceColorTools);piecePanel.append(pieceHeader);
    const pieceGrid=el('div','','simple-editor-transform-grid');pieceGrid.dataset.pieceGrid='true';piecePanel.append(pieceGrid);
    const selectedLabel=el('p','보드에서 기물을 선택하세요.','editor-muted');selectedLabel.id='editor-piece-label';piecePanel.append(selectedLabel);
    const pieceDetails=el('div','','editor-piece-details');pieceDetails.id='editor-piece-details';piecePanel.append(pieceDetails);
    const moved=el('input');moved.type='checkbox';moved.id='editor-piece-moved';
    moved.addEventListener('change',()=>updateSelectedPiece(entry=>entry.moved=moved.checked));
    piecePanel.append(checkboxField('이미 이동한 기물로 설정',moved));
    const advancedPiece=el('details','','editor-advanced-piece');advancedPiece.append(el('summary','고급 기물 상태 JSON'));
    const advancedPieceJson=el('textarea');advancedPieceJson.rows=7;advancedPieceJson.spellcheck=false;advancedPieceJson.setAttribute('aria-label','선택 기물 전체 JSON');
    const advancedPieceActions=el('div','','editor-button-row');
    advancedPieceActions.append(button('JSON 적용',applyAdvancedPieceJson),button('현재 상태 다시 불러오기',()=>syncAdvancedPieceJson()));
    advancedPiece.append(advancedPieceJson,advancedPieceActions);piecePanel.append(advancedPiece);
    piecePanel.append(button('선택 기물 제거',()=>{if(!selectedSquare)return;const [r,c]=coord(selectedSquare);setup.board[r][c]=null;selectedSquare=null;renderAll();},'editor-danger'));

    // Cards panel: card catalogue + unlimited per-side decks.
    const decksPanel=el('section','','simple-editor-decks');
    decksPanel.id='simple-editor-panel-cards';decksPanel.dataset.editorPanel='cards';
    const cardHead=el('header');cardHead.append(el('h2','카드 덱 설정'));
    decksPanel.append(cardHead);
    const deckLists=el('div','','editor-deck-lists');deckLists.id='editor-deck-lists';deckLists.classList.add('simple-editor-deck-list');
    decksPanel.append(deckLists,el('p','카드 장수 제한 없이 백·흑 덱을 구성할 수 있습니다.','editor-muted'));
    const libraryOverlay=el('div','','simple-editor-card-library');libraryOverlay.hidden=true;libraryOverlay.dataset.simpleLibrary='true';
    const libraryDialog=el('section','','simple-editor-library-dialog');libraryDialog.setAttribute('role','dialog');libraryDialog.setAttribute('aria-modal','true');libraryDialog.setAttribute('aria-label','카드 목록');
    const libraryHeader=el('header');const libraryTitle=el('div');libraryTitle.append(el('small','','simple-editor-library-target'),el('h2','카드 목록'));const libraryClose=button('×',closeCardLibrary,'');libraryClose.setAttribute('aria-label','카드 목록 닫기');libraryClose.dataset.simpleLibraryClose='true';libraryHeader.append(libraryTitle,libraryClose);
    const cardSearch=el('input');cardSearch.type='search';cardSearch.maxLength=60;cardSearch.placeholder='카드 이름 검색';cardSearch.dataset.simpleCardSearch='true';cardSearch.addEventListener('input',renderCardChoices);
    const phaseRow=el('div','','simple-editor-library-phase-row');
    for(const [value,label] of [['ALL','전체'],['OPENING','OPENING'],['MIDDLE','MIDDLE'],['PIECE','PIECE'],['END','END']]){const tab=button(label,()=>{libraryPhase=value;renderCardChoices();});tab.dataset.simpleCardPhase=value;phaseRow.append(tab);}
    const sortToolbar=el('div','','simple-editor-library-sort-row');
    const sortGroup=el('div','','simple-editor-library-sort-group');sortGroup.setAttribute('role','group');sortGroup.setAttribute('aria-label','카드 정렬 기준');
    for(const [value,label] of [['stars','희귀도'],['name','가나다순']]){const tab=button(label,()=>{librarySortMode=value;renderCardChoices();});tab.dataset.simpleCardSort=value;sortGroup.append(tab);}
    const groupGroup=el('div','','simple-editor-library-sort-group');groupGroup.setAttribute('role','group');groupGroup.setAttribute('aria-label','카드 단계 배치');
    for(const [value,label] of [['grouped','묶어서'],['mixed','섞어서']]){const tab=button(label,()=>{libraryGroupMode=value;renderCardChoices();});tab.dataset.simpleCardGroup=value;groupGroup.append(tab);}
    sortToolbar.append(sortGroup,groupGroup);
    const libraryFilters=el('div','','simple-editor-library-filters');libraryFilters.append(cardSearch,phaseRow,sortToolbar);
    const cardResults=el('div','','simple-editor-library-grid');cardResults.id='editor-card-results';
    libraryDialog.append(libraryHeader,libraryFilters,cardResults);libraryOverlay.append(libraryDialog);decksPanel.append(libraryOverlay);

    // Effect panel: canonical .piece previews, the very same renderer used by the live board.
    const effectPanel=el('section','','simple-editor-effect-panel');
    effectPanel.id='simple-editor-panel-effects';effectPanel.dataset.editorPanel='effects';
    const effectHeader=el('header','','simple-editor-effect-header');
    const selectedEffectName=el('output',EFFECTS.find(item=>item.id===effectId)?.label??'효과 선택','simple-editor-selection-name');selectedEffectName.dataset.selectedEffectName='true';effectHeader.append(selectedEffectName);
    effectPanel.append(effectHeader);
    const effectGrid=el('div','','simple-editor-effect-grid');effectGrid.dataset.effectGrid='true';
    const effectEraseTool=button('',()=>{activeTool='effectErase';toolSelect.value='effectErase';relationshipSource=null;updateEffectPaletteSelection();setNotice('효과 제거: 보드에서 효과를 지울 기물을 선택하세요.');},'simple-editor-effect-tool erase');effectEraseTool.draggable=true;effectEraseTool.addEventListener('dragstart',event=>{activeTool='effectErase';toolSelect.value='effectErase';event.dataTransfer?.setData('text/plain','effectErase');if(event.dataTransfer)event.dataTransfer.effectAllowed='copy';});effectEraseTool.dataset.effectErase='true';effectEraseTool.title='효과 제거';effectEraseTool.setAttribute('aria-label','효과 제거');const effectErasePreview=el('span','','simple-editor-effect-preview');effectErasePreview.append(createPieceEffectPreview(document,{color:'white',type:'pawn',spriteUrl:getPieceImageUrl('white','pawn')}));const eraseVisual=el('b','×');effectEraseTool.append(effectErasePreview,eraseVisual);effectGrid.append(effectEraseTool);
    for(const effect of EFFECTS){
      const tool=button('',()=>selectEffectTool(effect),'simple-editor-effect-tool');
      tool.draggable=true;tool.addEventListener('dragstart',event=>{selectEffectTool(effect);event.dataTransfer?.setData('text/plain',`effect:${effect.id}`);if(event.dataTransfer)event.dataTransfer.effectAllowed='copy';});
      tool.dataset.effectTool=effect.id;tool.title=effect.label;tool.setAttribute('aria-label',effect.label);
      const preview=el('span','','simple-editor-effect-preview');
      const sampleType=['metalized','frontline','grudge'].includes(effect.id)?'rook':'pawn';
      const visual=createPieceEffectPreview(document,{color:'white',type:sampleType,spriteUrl:getPieceImageUrl('white',sampleType),effects:[{id:effect.id,remaining:effect.remaining,detail:effect.remaining===undefined?undefined:String(effect.remaining),label:effect.label}],palette:true});
      preview.append(visual);tool.append(preview);
      effectGrid.append(tool);
    }
    effectPanel.append(effectGrid);
    const effectCheckDetails=el('details','','editor-effect-direct-settings');
    effectCheckDetails.append(el('summary','선택 기물의 효과 직접 설정'));
    const effectBox=el('div','','editor-effects-grid');
    for(const effect of EFFECTS){
      const cb=el('input');cb.type='checkbox';cb.dataset.effect=effect.id;
      cb.addEventListener('change',()=>toggleSelectedEffect(effect,cb.checked));
      const label=el('label','','editor-effect-option');
      const name=el('span',effect.label,'editor-effect-name');
      const reason=el('small','','editor-effect-compatibility');reason.dataset.effectReason=effect.id;reason.hidden=true;
      label.append(cb,name,reason);effectBox.append(label);
    }
    effectCheckDetails.append(effectBox);
    const activeEffectDetails=el('div','','editor-active-effect-details');activeEffectDetails.id='editor-active-effect-details';effectCheckDetails.append(activeEffectDetails);
    effectPanel.append(effectCheckDetails,button('선택 기물의 모든 효과 제거',()=>{if(!selectedSquare)return;const [r,c]=coord(selectedSquare);const entry=setup.board[r][c];if(!entry)return;entry.effects=[];delete entry.grudgeLoss;renderAll();setNotice(`${selectedSquare}의 효과를 모두 제거했습니다.`);},'editor-small-danger'));

    // Details panel: turn, objects, import/export and advanced options.
    const detailsPanel=el('section','','simple-editor-details-panel');
    detailsPanel.id='simple-editor-panel-details';detailsPanel.dataset.editorPanel='details';
    const detailHeader=el('header');detailHeader.append(el('h2','세부 설정'),el('p','선공, RULE 오브젝트 및 설정 파일을 관리합니다.'));detailsPanel.append(detailHeader);
    const turn=el('select');selectOptions(turn,[['white','백부터 시작'],['black','흑부터 시작']],setup.details.turn);turn.addEventListener('change',()=>{setup.details.turn=turn.value;const expectedRank=turn.value==='white'?'6':'3';if(setup.details.enPassantTargets.some(square=>square[1]!==expectedRank)){setup.details.enPassantTargets=[];setNotice('차례를 변경하여 기존 앙파상 목표를 해제했습니다.');}});
    const ruleDisabled=el('input');ruleDisabled.type='checkbox';ruleDisabled.checked=setup.ruleApplicationDisabled;ruleDisabled.addEventListener('change',()=>setup.ruleApplicationDisabled=ruleDisabled.checked);
    const detailGame=el('div','','editor-panel');detailGame.append(el('h3','게임 세부 설정'),field('첫 턴',turn),checkboxField('RULE 카드 효과 적용 안 함',ruleDisabled));detailsPanel.append(detailGame);
    const objectPanel=el('section','','editor-panel');objectPanel.append(el('h3','RULE 오브젝트'));
    const objectSelect=el('select');selectOptions(objectSelect,OBJECTS,objectType);objectSelect.addEventListener('change',()=>{objectType=objectSelect.value;});
    const objectToolbar=el('div','','editor-button-row');objectToolbar.append(field('오브젝트 종류',objectSelect),button('오브젝트 배치 도구',()=>{setTab('pieces');selectBoardObject(objectType);}));
    objectPanel.append(el('p','포탈은 두 개를 놓아야 연결됩니다. 점유형 오브젝트와 대형 기물의 겹침은 배치 시 검사합니다.','editor-muted'),objectToolbar);
    const objectList=el('div','','editor-object-list');objectList.id='editor-object-list';objectPanel.append(objectList);detailsPanel.append(objectPanel);
    const ioPanel=el('section','','editor-panel');ioPanel.append(el('h3','설정 파일'));
    const importFile=el('input');importFile.type='file';importFile.accept='.json,application/json';importFile.addEventListener('change',async()=>{const file=importFile.files?.[0];if(!file)return;try{const imported=JSON.parse(await file.text());const error=validateEditorSetupShape(imported);if(error)throw new Error(error);setup=structuredClone(imported);selectedSquare=null;relationshipSource=null;syncFields();renderAll();setNotice('설정을 불러왔습니다.');}catch(error){setNotice(`불러오기 실패: ${error.message}`,true);}finally{importFile.value='';}});
    ioPanel.append(field('JSON 설정 불러오기',importFile),button('현재 설정 JSON 내보내기',exportSetup));detailsPanel.append(ioPanel);

    const panelEntries=[['cards',decksPanel],['pieces',piecePanel],['effects',effectPanel],['details',detailsPanel]];
    for(const [id,node] of panelEntries){tabPanelsMapSet(id,node);panelHost.append(node);}
    right.append(panelHost);

    const actionPanel=el('section','','simple-editor-actions');
    const fenWrap=el('div','','simple-editor-fen-output');
    fenWrap.append(el('label','FEN'));
    const fenOutput=el('input');fenOutput.type='text';fenOutput.readOnly=true;fenOutput.spellcheck=false;fenOutput.dataset.simpleFenOutput='true';fenOutput.setAttribute('aria-label','현재 보드 FEN');
    const fenCopy=button('복사',copyFen);fenCopy.dataset.simpleAction='fen-copy';fenWrap.append(fenOutput,fenCopy);
    actionPanel.append(fenWrap,
      button('보드 돌리기',()=>{boardFlipped=!boardFlipped;root.dataset.simpleBoardFlipped=String(boardFlipped);renderBoard();}),
      button('시작 포지션',()=>{setup=createDefaultEditorSetup();selectedSquare=null;relationshipSource=null;renderAll();}),
      button('보드 비우기',()=>{setup.board=Array.from({length:8},()=>Array(8).fill(null));setup.ruleObjects=[];setup.details.enPassantTargets=[];selectedSquare=null;relationshipSource=null;renderAll();}),
      button('FEN 불러오기',openFenModal),
      button('이 배치로 게임 시작',startGame,'primary editor-start-button'));
    right.append(actionPanel);

    const fenModal=el('div','','simple-editor-fen-modal');fenModal.hidden=true;fenModal.dataset.simpleFenModal='true';
    const fenDialog=el('section','','simple-editor-fen-dialog');fenDialog.setAttribute('role','dialog');fenDialog.setAttribute('aria-modal','true');fenDialog.setAttribute('aria-labelledby','simple-editor-fen-title');
    const fenHeader=el('header');fenHeader.append(el('h2','FEN 불러오기'));const fenClose=button('×',closeFenModal);fenClose.setAttribute('aria-label','FEN 불러오기 닫기');fenHeader.append(fenClose);
    const fenHint=el('p','아래에 FEN 코드를 붙여넣으세요.');
    const fenInput=el('input');fenInput.type='text';fenInput.maxLength=4096;fenInput.spellcheck=false;fenInput.autocomplete='off';fenInput.autocapitalize='off';fenInput.dataset.simpleFenInput='true';fenInput.setAttribute('aria-label','불러올 FEN 코드');
    const fenError=el('p','','simple-editor-fen-error');fenError.dataset.simpleFenError='true';fenError.setAttribute('role','alert');fenError.setAttribute('aria-live','polite');
    const fenActions=el('div');fenActions.append(button('취소',closeFenModal),button('불러오기',applyFen,'primary'));
    fenDialog.append(fenHeader,fenHint,fenInput,fenError,fenActions);fenModal.append(fenDialog);root.append(fenModal);
    fenModal.addEventListener('click',event=>{if(event.target===fenModal)closeFenModal();});
    fenInput.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();applyFen();}else if(event.key==='Escape'){event.preventDefault();closeFenModal();}});

    // Internal selects preserve the validated editor state machine while the user interacts through palettes.
    const stateControls=el('div','','editor-state-controls');stateControls.hidden=true;
    const toolSelect=el('select');selectOptions(toolSelect,[['select','칸 선택'],['piece','기물 배치'],['erase','지우개'],['effect','효과 적용'],['effectErase','효과 제거'],['object','RULE 오브젝트 배치'],['enPassant','앙파상 대상 지정']],activeTool);
    toolSelect.addEventListener('change',()=>{activeTool=toolSelect.value;relationshipSource=null;updatePaletteSelection();activeTool==='effect'?updateEffectToolNotice():updateNotice();});
    const colorSelect=el('select');selectOptions(colorSelect,[['white','백'],['black','흑']],pieceColor);
    colorSelect.addEventListener('change',()=>{pieceColor=colorSelect.value;updatePaletteSelection();renderPieceGrid();});
    const pieceSelect=el('select');selectOptions(pieceSelect,PIECES.filter(([id])=>isNativeEditorType(id)).map(([id,label])=>[id,label]),pieceType);
    pieceSelect.addEventListener('change',()=>{pieceType=pieceSelect.value;updatePaletteSelection();});
    const effectSelect=el('select');selectOptions(effectSelect,EFFECTS.map(item=>[item.id,item.label]),effectId);
    effectSelect.addEventListener('change',()=>{effectId=effectSelect.value;relationshipSource=null;updateEffectPaletteSelection();updateEffectToolNotice();});
    const objectSelectState=el('select');selectOptions(objectSelectState,OBJECTS,objectType);objectSelectState.addEventListener('change',()=>objectType=objectSelectState.value);
    // Existing callbacks reference objectSelect; use the visible selector as the shared state control.
    stateControls.append(toolSelect,colorSelect,pieceSelect,effectSelect);
    root.append(layout,stateControls);
    layout.append(left,right);

    const paletteButtons=[];
    function addPiecePalette(color,node){
      const selectTool=button('',()=>selectBoardTool('select',color),'simple-editor-tool move-tool');selectTool.title=`${color==='white'?'백':'흑'} 칸 선택`;
      selectTool.dataset.paletteTool='select';selectTool.dataset.paletteColor=color;const handImage=el('img');handImage.src=getIconUrl('editor-hand')??'';handImage.alt='';selectTool.append(handImage);node.append(selectTool);paletteButtons.push(selectTool);
      const eraseTool=button('',()=>selectBoardTool('erase',color),'simple-editor-tool erase');eraseTool.title='기물·오브젝트 제거';eraseTool.dataset.paletteTool='erase';eraseTool.dataset.paletteColor=color;const eraseImage=el('img');eraseImage.src=getIconUrl('editor-erase')??'';eraseImage.alt='';eraseTool.append(eraseImage);node.append(eraseTool);paletteButtons.push(eraseTool);
      for(const [type,label] of [['king','킹'],['queen','퀸'],['rook','룩'],['bishop','비숍'],['knight','나이트'],['pawn','폰']]){
        const tool=button('',()=>selectBoardPiece(color,type),'simple-editor-tool');
        tool.dataset.palettePiece=type;tool.dataset.paletteColor=color;tool.title=label;tool.setAttribute('aria-label',`${color==='white'?'백':'흑'} ${label} 배치`);tool.draggable=true;tool.addEventListener('dragstart',event=>{selectBoardPiece(color,type);event.dataTransfer?.setData('text/plain',`piece:${color}:${type}`);if(event.dataTransfer)event.dataTransfer.effectAllowed='copy';});
        const imageUrl=getPieceImageUrl(color,type);
        if(imageUrl){const image=el('img');image.src=imageUrl;image.alt='';image.draggable=false;tool.append(image);}else tool.textContent=label;
        node.append(tool);paletteButtons.push(tool);
      }
    }
    addPiecePalette('black',blackPalette);addPiecePalette('white',whitePalette);
    renderPieceGrid();updatePaletteSelection();updateEffectPaletteSelection();
    boardNode.addEventListener('dragover',event=>{if(event.dataTransfer?.types?.length){event.preventDefault();event.dataTransfer.dropEffect='copy';}});
    boardNode.addEventListener('drop',event=>{
      event.preventDefault();
      const target=event.target.closest('[data-simple-square]');if(!target)return;
      const [r,c]=target.dataset.simpleSquare.split(',').map(Number);
      const payload=event.dataTransfer?.getData('text/plain')??'';
      const match=payload.match(/^piece:(white|black):([A-Za-z0-9]+)$/);
      const effectMatch=payload.match(/^effect:([A-Za-z0-9]+)$/);
      const moveMatch=payload.match(/^move:(\d+):(\d+)$/);
      if(moveMatch){
        const sr=Number(moveMatch[1]),sc=Number(moveMatch[2]);
        if(moveEditorPieceTo(sr,sc,r,c))renderAll();
      }else if(match){selectBoardPiece(match[1],match[2]);onSquare(r,c);}
      else if(effectMatch){const effect=EFFECTS.find(item=>item.id===effectMatch[1]);if(effect){selectEffectTool(effect);onSquare(r,c);}}
      else if(payload==='effectErase'){activeTool='effectErase';onSquare(r,c);}
    });
    setTab('cards');
    renderAll();
    root.addEventListener('click',event=>{if(event.target===root)closeEditor();if(event.target===libraryOverlay)closeCardLibrary();});
    root.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();if(!libraryOverlay.hidden)closeCardLibrary();else closeEditor();}});

    function tabPanelsMapSet(id,node){tabPanels.set(id,node);}
    function setTab(id){
      for(const [key,tab] of tabButtons){const selected=key===id;tab.classList.toggle('selected',selected);tab.setAttribute('aria-pressed',String(selected));}
      for(const [key,node] of tabPanels){node.hidden=key!==id;}
      root.dataset.activeEditorTab=id;
    }
    function toggleBoardDesign(){
      const themes=['default','forest','stone'];const current=root.dataset.designTheme??'default';const next=themes[(themes.indexOf(current)+1)%themes.length];
      root.dataset.designTheme=next;setNotice(`보드 디자인: ${{default:'기본',forest:'숲',stone:'회색'}[next]}`);
    }
    function selectBoardTool(tool,color=pieceColor){pieceColor=color;activeTool=tool;toolSelect.value=tool;colorSelect.value=color;relationshipSource=null;updatePaletteSelection();tool==='effect'?updateEffectToolNotice():updateNotice();}
    function selectBoardPiece(color,type){pieceColor=color;pieceType=type;activeTool='piece';colorSelect.value=color;pieceSelect.value=type;toolSelect.value='piece';relationshipSource=null;updatePaletteSelection();setNotice(`${color==='white'?'백':'흑'} ${PIECE_LABELS.get(type)??type} 배치: 보드 칸을 선택하세요.`);}
    function selectBoardObject(type){
      const label=OBJECT_LABELS.get(type)??type;
      pieceColor='neutral';objectType=type;activeTool='object';
      if(objectSelect)objectSelect.value=type;
      if(objectSelectState)objectSelectState.value=type;
      toolSelect.value='object';relationshipSource=null;updatePaletteSelection();
      setNotice(`${label} 배치: 보드 칸을 선택하세요.`);
    }
    function selectEffectTool(effect){effectId=effect.id;activeTool='effect';effectSelect.value=effectId;toolSelect.value='effect';relationshipSource=null;setTab('effects');const output=effectPanel.querySelector('[data-selected-effect-name]');if(output)output.textContent=effect.label;updateEffectPaletteSelection();updateEffectToolNotice();}
    function updatePaletteSelection(){
      for(const node of paletteButtons){const color=node.dataset.paletteColor;const activeColor=color===pieceColor;const tool=node.dataset.paletteTool;const piece=node.dataset.palettePiece;
        node.classList.toggle('selected',activeColor&&(tool?tool===activeTool:activeTool==='piece'&&piece===pieceType));}
      for(const node of pieceGrid.querySelectorAll('[data-simple-piece]'))node.classList.toggle('selected',pieceColor!=='neutral'&&node.dataset.simplePiece===pieceType&&activeTool==='piece');
      for(const node of pieceGrid.querySelectorAll('[data-simple-misc-tool]'))node.classList.toggle('selected',pieceColor==='neutral'&&node.dataset.simpleMiscTool===objectType&&activeTool==='object');
      for(const node of pieceColorTools.querySelectorAll('[data-simple-transform-color]'))node.classList.toggle('selected',node.dataset.simpleTransformColor===pieceColor);
    }
    function renderPieceGrid(){
      pieceGrid.replaceChildren();
      if(pieceColor==='neutral'){
        for(const [id,label] of OBJECTS){
          const choice=button('',()=>selectBoardObject(id),'simple-editor-transform-piece simple-editor-misc-tool');
          choice.dataset.simpleMiscTool=id;choice.title=label;choice.setAttribute('aria-label',label);
          let visual=null;
          if(id==='whiteFlag'||id==='blackFlag'){
            const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 100 100');svg.setAttribute('width','70%');svg.setAttribute('height','70%');svg.setAttribute('aria-hidden','true');
            const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d','M24 88V14H78L66 34L78 54H29V88Z');path.setAttribute('fill',id==='whiteFlag'?'#fff':'#000');path.setAttribute('stroke',id==='whiteFlag'?'#000':'#fff');path.setAttribute('stroke-width','2');path.setAttribute('stroke-linejoin','round');svg.append(path);visual=svg;
          }else if(id==='highGround'||id==='highway'||id==='collapsed'||id.startsWith('conveyor')){
            const className=id==='highGround'?'high-ground':id==='highway'?'highway':id==='collapsed'?'collapsed':'editor-conveyor-icon';
            visual=el('span','',`simple-editor-misc-effect ${className}`);
            if(id.startsWith('conveyor')){
              const direction=id.slice('conveyor'.length).toLowerCase();
              visual.dataset.direction=direction;
              visual.style.transform=`rotate(${{up:0,right:90,down:180,left:270}[direction]??0}deg)`;
            }
          }else{
            const imageUrl=getPieceImageUrl('neutral',id);
            if(imageUrl){visual=el('img');visual.src=imageUrl;visual.alt='';visual.draggable=false;}
            else visual=el('span',label,'simple-editor-misc-effect simple-editor-misc-fallback');
          }
          choice.append(visual);pieceGrid.append(choice);
        }
      }else{
        for(const item of getEditorPiecePaletteEntries()){
          const {type:id,label}=item;
          const choice=button('',()=>selectBoardPiece(pieceColor,id),'simple-editor-transform-piece');choice.dataset.simplePiece=id;choice.title=label;choice.setAttribute('aria-label',`${pieceColor==='white'?'백':'흑'} ${label}`);
          const badgeText=editorPieceBadge(id);
          if(badgeText){const badge=el('b',badgeText,'simple-editor-transform-badge');badge.setAttribute('aria-hidden','true');choice.append(badge);}
          const imageUrl=getPieceImageUrl(pieceColor,id);
          if(imageUrl){const image=el('img');image.src=imageUrl;image.alt='';image.draggable=false;choice.append(image);}else choice.textContent=label;
          pieceGrid.append(choice);
        }
      }
      updatePaletteSelection();
    }
    function updateEffectPaletteSelection(){
      effectEraseTool.classList.toggle('selected',activeTool==='effectErase');
      for(const node of effectGrid.querySelectorAll('[data-effect-tool]')){
        node.classList.toggle('selected',node.dataset.effectTool===effectId);
        node.classList.toggle('awaiting-partner',node.dataset.effectTool===effectId&&Boolean(relationshipSource));
      }
    }
    function generateFen(){
      const map={king:'k',queen:'q',rook:'r',bishop:'b',knight:'n',pawn:'p'};let valid=true;
      const rows=setup.board.map(row=>{let out='',empty=0;for(const entry of row){if(!entry){empty++;continue;}const piece=map[entry.type];if(!piece){valid=false;empty++;continue;}if(empty){out+=String(empty);empty=0;}out+=entry.color==='white'?piece.toUpperCase():piece;}if(empty)out+=String(empty);return out;});
      if(!valid)return null;
      let castling='';
      if(setup.board[7][4]?.type==='king'&&!setup.board[7][4]?.moved){if(setup.board[7][7]?.type==='rook'&&!setup.board[7][7]?.moved)castling+='K';if(setup.board[7][0]?.type==='rook'&&!setup.board[7][0]?.moved)castling+='Q';}
      if(setup.board[0][4]?.type==='king'&&!setup.board[0][4]?.moved){if(setup.board[0][7]?.type==='rook'&&!setup.board[0][7]?.moved)castling+='k';if(setup.board[0][0]?.type==='rook'&&!setup.board[0][0]?.moved)castling+='q';}
      const ep=setup.details.enPassantTargets?.[0]??'-';
      return `${rows.join('/')} ${setup.details.turn==='white'?'w':'b'} ${castling||'-'} ${ep} 0 1`;
    }
    function refreshFenOutput(){const fen=generateFen();fenOutput.value=fen??'변형 기물이 포함되어 표준 FEN으로 변환할 수 없습니다.';fenOutput.dataset.valid=String(Boolean(fen));}
    async function copyFen(){const value=generateFen();if(!value){setNotice('변형 기물이 포함되어 표준 FEN을 복사할 수 없습니다.',true);return;}try{await navigator.clipboard.writeText(value);setNotice('FEN을 클립보드에 복사했습니다.');}catch{fenOutput.focus();fenOutput.select();setNotice('FEN을 선택했습니다. Ctrl+C로 복사하세요.');}}
    function openFenModal(){fenInput.value=fenOutput.value;fenError.textContent='';fenModal.hidden=false;fenInput.focus();fenInput.select();}
    function closeFenModal(){fenModal.hidden=true;fenError.textContent='';}
    function applyFen(){
      const input=fenInput.value;
      try{
        const parts=input.trim().split(/\s+/);if(parts.length<4)throw new Error('FEN은 배치, 선공, 캐슬링, 앙파상 필드가 필요합니다.');
        const ranks=parts[0].split('/');if(ranks.length!==8)throw new Error('FEN은 8개 행이어야 합니다.');
        const chars={k:'king',q:'queen',r:'rook',b:'bishop',n:'knight',p:'pawn'};
        const board=ranks.map(rank=>{const row=[];for(const char of rank){if(/[1-8]/.test(char)){for(let n=0;n<Number(char);n++)row.push(null);}else if(chars[char.toLowerCase()])row.push({color:char===char.toUpperCase()?'white':'black',type:chars[char.toLowerCase()],moved:false,effects:[]});else throw new Error(`지원하지 않는 FEN 기호: ${char}`);}if(row.length!==8)throw new Error('각 FEN 행은 정확히 8칸이어야 합니다.');return row;});
        if(board.flat().filter(piece=>piece?.type==='king'&&piece.color==='white').length!==1||board.flat().filter(piece=>piece?.type==='king'&&piece.color==='black').length!==1)throw new Error('백·흑 킹이 각각 정확히 하나 있어야 합니다.');
        if(!['w','b'].includes(parts[1]))throw new Error('선공 필드가 올바르지 않습니다.');
        for(let r=0;r<8;r++)for(let c=0;c<8;c++){const piece=board[r][c];if(!piece)continue;const rowHome=piece.color==='white'?7:0;if(piece.type==='king'&&(r!==rowHome||c!==4))piece.moved=true;else if(piece.type==='rook'&&(r!==rowHome||![0,7].includes(c)))piece.moved=true;}
        setup.board=board;setup.details.turn=parts[1]==='w'?'white':'black';setup.details.enPassantTargets=/^[a-h][36]$/.test(parts[3])?[parts[3]]:[];selectedSquare=null;closeFenModal();renderAll();setNotice('FEN 배치를 불러왔습니다. 효과·카드·RULE 설정은 유지하지 않습니다.');
      }catch(error){fenError.textContent=error.message;fenInput.focus();}
    }

    function field(label,control){const wrap=el('label','','editor-field');wrap.append(el('span',label),control);return wrap;}
    function checkboxField(label,control){const wrap=el('label',label,'editor-checkbox-field');wrap.prepend(control);return wrap;}
    function panel(title){const section=el('section','','editor-panel');section.append(el('h3',title));return section;}
    function coord(square){return [8-Number(square[1]),'abcdefgh'.indexOf(square[0])];}
    function setNotice(message,isError=false){noticeNode.textContent=message;noticeNode.classList.toggle('is-error',isError);}
    function updateNotice(){setNotice(activeTool==='effect'&&EFFECTS.find(x=>x.id===effectId)?.relationship?'연결 효과: 첫 번째 기물과 두 번째 기물을 차례로 선택하세요.':`현재 도구: ${{select:'칸 선택 / 기물 편집',piece:'기물 배치',erase:'지우개',effect:'효과 적용',effectErase:'효과 제거',object:'RULE 오브젝트 배치',enPassant:'앙파상 대상 지정'}[activeTool]}`);}
    function updateEffectToolNotice(){
      if(activeTool!=='effect'){updateNotice();return;}
      const effect=EFFECTS.find(item=>item.id===effectId);
      if(effect?.relationship){setNotice('연결 효과: 첫 번째 기물과 두 번째 기물을 차례로 선택하세요.');return;}
      if(selectedSquare){const [r,c]=coord(selectedSquare),entry=setup.board[r][c];if(entry){const result=nativeEffectTargetCompatibility(effectId,entry);if(!result.allowed){setNotice(`${selectedSquare} · ${result.reason}`,true);return;}}}
      setNotice(`${effect?.label??effectId}: 적용할 기물을 선택하세요.`);
    }
    function effectReasonFor(effect,entry){
      if(!entry)return '기물을 먼저 선택해야 합니다.';
      const result=nativeEffectTargetCompatibility(effect.id,entry);
      if(!result.allowed)return result.reason;
      const isAlreadyApplied=entry.effects?.some(item=>item.id===effect.id||(effect.id==='sacrificeProtection'&&item.id==='lastResistance'));
      if((entry.effects?.length??0)>=16&&!isAlreadyApplied)return '기물 하나당 효과는 최대 16개까지 지정할 수 있습니다.';
      return '';
    }
    function refreshEffectChoices(entry){
      for(const cb of effectBox.querySelectorAll('input[type=checkbox]')){
        const effect=EFFECTS.find(item=>item.id===cb.dataset.effect);
        const ids=effect?.id==='sacrificeProtection'?['sacrificeProtection','lastResistance']:[cb.dataset.effect];
        const checked=Boolean(entry?.effects?.some(item=>ids.includes(item.id)));
        const reasonNode=effectBox.querySelector(`[data-effect-reason="${cb.dataset.effect}"]`);
        const reason=effect?effectReasonFor(effect,entry):'';
        cb.checked=checked;cb.disabled=Boolean(reason)&&!checked;cb.title=reason;
        if(reasonNode){reasonNode.textContent=reason;reasonNode.hidden=!reason;}
        cb.closest('.editor-effect-option')?.classList.toggle('is-incompatible',Boolean(reason));
      }
    }
    function effectiveEffectId(effect,entry){return effect.id==='sacrificeProtection'&&ROYAL_PIECES.has(entry?.type)&&entry.type!=='vip'?'lastResistance':effect.id;}
    function detailControl(label,value,onChange,options=null){
      const wrap=el('label','','editor-detail-control');wrap.append(el('span',label));let input;
      if(options){input=el('select');selectOptions(input,options,String(value));input.value=String(value);input.addEventListener('change',()=>onChange(input.value));}
      else{input=el('input');input.type='number';input.min='0';input.max='999';input.step='1';input.value=String(value??0);input.addEventListener('change',()=>onChange(Math.max(Number(input.min)||0,Math.min(Number(input.max)||999,Math.floor(Number(input.value)||0)))));}
      wrap.append(input);return wrap;
    }
    function updateSelectedPiece(mutator){if(!selectedSquare)return;const [r,c]=coord(selectedSquare);const entry=setup.board[r][c];if(!entry)return;mutator(entry);renderBoard();renderInspector();}
    function toggleSelectedEffect(effect,checked){
      if(!selectedSquare){setNotice('먼저 보드에서 효과를 적용할 기물을 선택하세요.',true);return;}
      const [r,c]=coord(selectedSquare),entry=setup.board[r][c];if(!entry){setNotice('선택한 칸에 기물이 없습니다.',true);return;}
      if(effect.relationship){activeTool='effect';effectId=effect.id;effectSelect.value=effect.id;toolSelect.value='effect';renderInspector();setNotice('연결 효과 도구를 선택했습니다. 보드에서 첫 번째와 두 번째 기물을 차례로 선택하세요.');return;}
      entry.effects=Array.isArray(entry.effects)?entry.effects:[];
      if(checked){
        const reason=effectReasonFor(effect,entry);if(reason){setNotice(`${selectedSquare} · ${reason}`,true);renderInspector();return;}
        const resolvedId=effectiveEffectId(effect,entry);
        if(effect.id==='sacrificeProtection')entry.effects=entry.effects.filter(x=>!['sacrificeProtection','lastResistance'].includes(x.id));
        else entry.effects=entry.effects.filter(x=>x.id!==resolvedId);
        entry.effects.push({id:resolvedId,...effect.remaining?{remaining:effect.remaining}:{}});
      }else {const resolvedId=effectiveEffectId(effect,entry);const ids=effect.id==='sacrificeProtection'?['sacrificeProtection','lastResistance']:[resolvedId];entry.effects=entry.effects.filter(x=>!ids.includes(x.id));}
      renderInspector();renderBoard();
    }
    function renderInspector(){
      const label=root.querySelector('#editor-piece-label');
      const movedInput=root.querySelector('#editor-piece-moved');
      const checkboxes=[...effectBox.querySelectorAll('input[type=checkbox]')];
      if(!selectedSquare){label.textContent='보드에서 기물을 선택하세요.';movedInput.checked=false;movedInput.disabled=true;refreshEffectChoices(null);pieceDetails.replaceChildren();activeEffectDetails.replaceChildren();advancedPieceJson.value='';return;}
      const [r,c]=coord(selectedSquare),entry=setup.board[r][c];
      if(!entry){label.textContent=`${selectedSquare}: 빈 칸`;movedInput.checked=false;movedInput.disabled=true;refreshEffectChoices(null);pieceDetails.replaceChildren();activeEffectDetails.replaceChildren();advancedPieceJson.value='';return;}
      label.textContent=`${selectedSquare} · ${entry.color==='white'?'백':entry.color==='black'?'흑':'중립'} ${PIECE_LABELS.get(entry.type)??entry.type}`;
      movedInput.disabled=false;movedInput.checked=entry.moved===true;
      refreshEffectChoices(entry);
      renderPieceDetails(entry);renderActiveEffectDetails(entry);syncAdvancedPieceJson();
    }
    function renderPieceDetails(entry){
      pieceDetails.replaceChildren();
      const add=(label,value,change,options=null)=>pieceDetails.append(detailControl(label,value,change,options));
      if(entry.type==='windmill')add('풍차 이동 방식',entry.windmillMode??'bishop',value=>entry.windmillMode=value,[['bishop','비숍 방식'],['rook','룩 방식']]);
      if(entry.type==='wizard')add('마나',entry.mana??0,value=>entry.mana=value);
      if(entry.type==='merchant')add('골드',entry.gold??0,value=>entry.gold=value);
      if(entry.type==='reaper')add('사신 처치 수',entry.reaperCaptures??0,value=>entry.reaperCaptures=value);
      if(entry.type==='babyBear')add('성장까지 남은 턴',entry.babyBearGrowthRemaining??7,value=>entry.babyBearGrowthRemaining=value);
      if(entry.type==='crown')add('왕관 남은 카운트',entry.crownRemaining??10,value=>entry.crownRemaining=value);
      if(entry.type==='beacon'){const check=el('input');check.type='checkbox';check.checked=entry.beaconActive===true;check.addEventListener('change',()=>entry.beaconActive=check.checked);const wrap=el('label','신호기 활성','editor-checkbox-field');wrap.prepend(check);pieceDetails.append(wrap);add('활성 지속 턴',entry.beaconTurnsRemaining??3,value=>entry.beaconTurnsRemaining=value);}
      if(entry.type==='trickster')add('트릭스터 기본 이동',entry.tricksterMoveType??'rook',value=>entry.tricksterMoveType=value,[['queen','퀸'],['rook','룩'],['bishop','비숍'],['knight','나이트']]);
      if(entry.type==='log'){const current=entry.logDir?`${entry.logDir.dr},${entry.logDir.dc}`:'-1,0';add('통나무 방향',current,value=>{const [dr,dc]=value.split(',').map(Number);entry.logDir={dr,dc};},LOG_DIRECTIONS);}
      if(entry.type==='thief')add('도적 변장 남은 턴',entry.thiefTurnsLeft??0,value=>entry.thiefTurnsLeft=value);
      if(['bigRook','bigBishop','colossus'].includes(entry.type)){add('내구도 HP',entry.hp??(entry.type==='colossus'?3:2),value=>entry.hp=value);if(['bigRook','bigBishop'].includes(entry.type))add('대형 기물 손상 셀',entry.largeMissingCells?.[0]??-1,value=>entry.largeMissingCells=value<0?[]:[value],[['-1','손상 없음'],['0','셀 0'],['1','셀 1'],['2','셀 2'],['3','셀 3']]);}
      if(entry.effects?.some(x=>x.id==='saturationNoCapture'))add('포화 포획 수',entry.saturationCount??3,value=>entry.saturationCount=value);
    }
    function renderActiveEffectDetails(entry){
      activeEffectDetails.replaceChildren();
      const timed=(entry.effects??[]).filter(effect=>{const definition=EFFECTS.find(item=>item.id===effect.id||(item.id==='sacrificeProtection'&&effect.id==='lastResistance'));return definition&&Number.isInteger(definition.remaining);});
      if(!timed.length)return;
      activeEffectDetails.append(el('h4','효과 남은 횟수 / 턴'));
      for(const effect of timed){
        const definition=EFFECTS.find(item=>item.id===effect.id||(item.id==='sacrificeProtection'&&effect.id==='lastResistance'));
        const label=effect.id==='lastResistance'?'보호(마지막 저항)':definition.label;
        const input=el('input');input.type='number';input.min='1';input.max=String(definition.remaining);input.step='1';input.value=String(effect.remaining??definition.remaining);
        input.addEventListener('change',()=>{effect.remaining=Math.max(1,Math.min(definition.remaining,Math.floor(Number(input.value)||1)));input.value=String(effect.remaining);syncAdvancedPieceJson();});
        activeEffectDetails.append(field(label,input));
      }
    }
    function syncAdvancedPieceJson(){
      if(!selectedSquare){advancedPieceJson.value='';return;}
      const [r,c]=coord(selectedSquare),entry=setup.board[r][c];
      advancedPieceJson.value=entry?JSON.stringify(entry,null,2):'';
    }
    function applyAdvancedPieceJson(){
      if(!selectedSquare){setNotice('먼저 편집할 기물을 선택하세요.',true);return;}
      const [r,c]=coord(selectedSquare);
      try{
        const parsed=JSON.parse(advancedPieceJson.value);
        if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw new TypeError('기물 JSON은 객체여야 합니다.');
        const effects=parsed.effects??[];
        if(!Array.isArray(effects))throw new TypeError('효과 목록은 배열이어야 합니다.');
        if(effects.length>16)throw new TypeError('기물 하나당 효과는 최대 16개까지 지정할 수 있습니다.');
        for(const effect of effects){if(typeof effect?.id!=='string')continue;const compatibility=nativeEffectTargetCompatibility(effect.id,parsed);if(!compatibility.allowed)throw new TypeError(`${EFFECTS.find(item=>item.id===effect.id)?.label??effect.id}: ${compatibility.reason}`);}
        setup.board[r][c]=parsed;renderAll();setNotice(`${selectedSquare} 기물 JSON을 적용했습니다. 게임 시작 시 Native C++ 엔진이 세부 규칙을 검증합니다.`);
      }catch(error){setNotice(`기물 JSON 적용 실패: ${error.message}`,true);}
    }
    function findLargePieceAt(row,col){return editorLargePieceAnchorAt(setup.board,row,col);}
    function findObjectAt(row,col){
      return setup.ruleObjects.find(object=>editorRuleObjectFootprint(object).some(cell=>cell.row===row&&cell.col===col))??null;
    }
    function isInBounds(cells){return cells.length>0&&cells.every(cell=>cell.row>=0&&cell.row<8&&cell.col>=0&&cell.col<8);}
    function cellHasPiece(row,col,ignoreRow=-1,ignoreCol=-1){
      const direct=setup.board[row]?.[col];if(direct&&(row!==ignoreRow||col!==ignoreCol))return true;
      const owner=findLargePieceAt(row,col);return Boolean(owner&&(owner.row!==ignoreRow||owner.col!==ignoreCol));
    }
    function cellHasOccupyingObject(row,col,ignoreObject=null){
      return setup.ruleObjects.some(object=>object!==ignoreObject&&OCCUPYING_OBJECT_TYPES.has(object.type)&&editorRuleObjectFootprint(object).some(cell=>cell.row===row&&cell.col===col));
    }
    function removeEffectsFromEntry(entry){
      if(!entry)return;
      const relationships=(entry.effects??[]).filter(effect=>EFFECTS.some(definition=>definition.id===effect.id&&definition.relationship));
      for(const effect of relationships){
        if(!effect.linkId)continue;
        for(const row of setup.board)for(const candidate of row){
          if(!candidate?.effects)continue;
          candidate.effects=candidate.effects.filter(other=>!(other.id===effect.id&&other.linkId===effect.linkId));
          if(!candidate.effects.length)delete candidate.effects;
        }
      }
      delete entry.effects;
    }
    function pruneDanglingRelationshipEffects(){
      const counts=new Map();
      for(const row of setup.board)for(const entry of row)for(const effect of entry?.effects??[]){
        if(!EFFECTS.some(definition=>definition.id===effect.id&&definition.relationship)||!effect.linkId)continue;
        const key=`${effect.id}\0${effect.linkId}`;counts.set(key,(counts.get(key)??0)+1);
      }
      for(const row of setup.board)for(const entry of row){
        if(!entry?.effects)continue;
        entry.effects=entry.effects.filter(effect=>!EFFECTS.some(definition=>definition.id===effect.id&&definition.relationship)||counts.get(`${effect.id}\0${effect.linkId}`)===2);
        if(!entry.effects.length)delete entry.effects;
      }
    }
    function removeEditorPieceAt(row,col,{preserveEffects=false}={}){
      const owner=findLargePieceAt(row,col);
      const anchorRow=owner?.row??row,anchorCol=owner?.col??col;
      const entry=owner?.piece??setup.board[row]?.[col];
      if(!entry)return false;
      if(!preserveEffects)removeEffectsFromEntry(entry);
      setup.board[anchorRow][anchorCol]=null;
      if(!preserveEffects)pruneDanglingRelationshipEffects();
      return true;
    }
    function clearEditorPiecesAt(cells){
      const removed=clearEditorPieceFootprint(setup.board,cells);
      for(const entry of removed)removeEffectsFromEntry(entry);
      if(removed.length)pruneDanglingRelationshipEffects();
    }
    function moveEditorPieceTo(sourceRow,sourceCol,targetRow,targetCol){
      const piece=setup.board[sourceRow]?.[sourceCol];if(!piece)return false;
      const anchor=editorPlacementAnchor(piece,targetRow,targetCol);
      const footprint=editorPieceFootprint(piece,anchor.row,anchor.col);
      if(!isInBounds(footprint)||footprint.some(cell=>cellHasOccupyingObject(cell.row,cell.col))){setNotice('해당 위치로 기물을 이동할 수 없습니다.',true);return false;}
      if(anchor.row===sourceRow&&anchor.col===sourceCol)return false;
      // The site removes every piece touched by the destination footprint before placing the mover.
      setup.board[sourceRow][sourceCol]=null;
      clearEditorPiecesAt(footprint);
      setup.board[anchor.row][anchor.col]=piece;
      selectedSquare=squareName(anchor.row,anchor.col);
      return true;
    }
    function renderBoard(){
      boardNode.replaceChildren();
      boardNode.dataset.boardFlipped=String(boardFlipped);
      const visibleEntries=[];
      const terrainState={highway:setup.ruleId==='highway',highwayCells:setup.ruleObjects.filter(object=>object.type==='highway')};
      for(let visualRow=0;visualRow<8;visualRow++)for(let visualCol=0;visualCol<8;visualCol++){
        const r=boardFlipped?7-visualRow:visualRow;
        const c=boardFlipped?7-visualCol:visualCol;
        const entry=setup.board[r][c],name=squareName(r,c),largeOwner=findLargePieceAt(r,c);
        const coveredPiece=largeOwner&&(largeOwner.row!==r||largeOwner.col!==c)?largeOwner:null;
        const logicalPiece=entry??largeOwner?.piece??null;
        const logicalRow=largeOwner?.row??r,logicalCol=largeOwner?.col??c;
        const object=findObjectAt(r,c),objectAnchor=object&&object.row===r&&object.col===c;
        const cell=button('',()=>onSquare(r,c),'simple-editor-square '+((r+c)%2?'dark':'light'));
        cell.style.gridRow=String(visualRow+1);cell.style.gridColumn=String(visualCol+1);
        cell.dataset.square=name;cell.dataset.simpleSquare=`${r},${c}`;
        if(logicalPiece){
          cell.dataset.simpleBoardPiece=`${logicalRow},${logicalCol}`;
          cell.dataset.pieceColor=logicalPiece.color;cell.dataset.pieceType=logicalPiece.type;
          cell.draggable=true;
          cell.addEventListener('dragstart',event=>{event.stopPropagation();event.dataTransfer?.setData('text/plain',`move:${logicalRow}:${logicalCol}`);if(event.dataTransfer)event.dataTransfer.effectAllowed='move';});
        }
        cell.setAttribute('role','gridcell');
        cell.setAttribute('aria-label',`${name} ${logicalPiece?`${logicalPiece.color} ${PIECE_LABELS.get(logicalPiece.type)??logicalPiece.type}${coveredPiece?' · 대형 기물 점유 칸':''}`:'빈 칸'}${object?` · ${OBJECT_LABELS.get(object.type)??object.type}`:''}`);
        if(logicalPiece)cell.classList.add('has-piece');
        if(selectedSquare===name||(coveredPiece&&selectedSquare===squareName(largeOwner.row,largeOwner.col)))cell.classList.add('selected-origin');
        if(object)cell.dataset.ruleObject=object.id??object.type;
        if(object?.type==='highGround')cell.classList.add('high-ground');
        if(object?.type==='highway'||(terrainState.highway&&(c===1||c===6)))cell.classList.add('highway');
        if(object?.type==='collapsed')cell.classList.add('collapsed');
        if(setup.details.enPassantTargets.includes(name))cell.dataset.enPassantTarget='true';
        if(entry){
          if(LARGE_PIECE_TYPES.has(entry.type))cell.classList.add('large-piece-anchor');
          else {
            const preview=el('span','','simple-editor-board-effect-piece');
            const piece=createPieceEffectPreview(document,{color:entry.color,type:entry.type,spriteUrl:getPieceImageUrl(entry.color,entry.type),effects:entry.effects??[],editorBoard:setup.board,row:r,col:c,board:true});
            piece.dataset.pieceType=entry.type;piece.dataset.pieceColor=entry.color;
            if(entry.moved)piece.classList.add('fresh-no-capture');
            preview.append(piece);cell.append(preview);
          }
          if(entry.moved)cell.dataset.pieceMoved='true';
          if(entry.effects?.length)cell.dataset.pieceEffects=entry.effects.map(effect=>effect.id).join(' ');
          if(entry.effects?.length){
            const count=el('span',String(entry.effects.length),'editor-effect-count');
            count.setAttribute('aria-hidden','true');cell.append(count);
          }
          visibleEntries.push({entry,row:r,col:c});
        }
        if(objectAnchor&&!['highGround','highway','collapsed','conveyorUp','conveyorDown','conveyorLeft','conveyorRight'].includes(object.type)){
          const mark=el('span',OBJECT_LABELS.get(object.type)??object.type,'simple-editor-object-mark');
          cell.append(mark);
        }
        if(['conveyorUp','conveyorDown','conveyorLeft','conveyorRight'].includes(object?.type)){
          const direction={conveyorUp:'up',conveyorDown:'down',conveyorLeft:'left',conveyorRight:'right'}[object.type];
          const conveyor=el('span','','conveyor-marker conveyor-'+(boardFlipped?({up:'down',down:'up',left:'right',right:'left'}[direction]):direction));
          conveyor.setAttribute('aria-hidden','true');cell.append(conveyor);
        }
        const highwayConnections=resolveHighwayVisualConnections(terrainState,r,c,8,8,boardFlipped);
        if(highwayConnections!==null){
          cell.classList.add('highway-connected');
          const road=el('span','','highway-network');road.setAttribute('aria-label','고속도로');
          road.append(el('i','','highway-center'));
          for(const direction of highwayConnections)road.append(el('i','',`highway-arm ${direction}`));
          cell.append(road);
        }
        for(const rotation of resolveRevolvingDoorMarkersAt(setup.board,r,c,boardFlipped)){
          const marker=el('span','','conveyor-marker revolving-door-marker');
          marker.style.setProperty('--rotation',`${rotation}deg`);
          marker.setAttribute('aria-label','회전문: 시계방향 회전');
          cell.append(marker);
        }
        if(setup.details.enPassantTargets.includes(name))cell.append(el('span','EP','editor-ep-mark'));
        if((!boardFlipped&&visualCol===0)||(boardFlipped&&visualCol===7))cell.append(el('span',String(8-r),'simple-editor-coordinate rank'));
        if(visualRow===7)cell.append(el('span','abcdefgh'[c],'simple-editor-coordinate file'));
        boardNode.append(cell);
      }
      // Large pieces are independent grid overlays. Omega Chesstron occupies a 3x3 body.
      for(const {entry,row,col} of visibleEntries.filter(({entry})=>LARGE_PIECE_TYPES.has(entry.type))){
        const span=entry.type==='omegaChesstron'?3:2;
        const anchorCol=col-(span===2&&entry.largeMissingCells?.includes(0)?1:0);
        const displayRow=boardFlipped?8-row-span:row;
        const displayCol=boardFlipped?8-anchorCol-span:anchorCol;
        const large=el('span','','simple-editor-large-piece');
        large.style.gridRow=`${displayRow+1} / span ${span}`;large.style.gridColumn=`${displayCol+1} / span ${span}`;
        large.setAttribute('aria-hidden','true');
        large.style.clipPath=largeBodyClipPath(entry,boardFlipped);
        const wrapper=el('span','','simple-editor-board-effect-piece');
        const visual=createPieceEffectPreview(document,{color:entry.color,type:entry.type,spriteUrl:getPieceImageUrl(entry.color,entry.type),effects:entry.effects??[],editorBoard:setup.board,row,col,board:true});
        visual.style.width='88%';visual.style.height='88%';visual.dataset.pieceType=entry.type;
        wrapper.append(visual);large.append(wrapper);
        if(selectedSquare===squareName(row,col))large.classList.add('selected-origin');
        boardNode.append(large);
      }
      // RULE objects are overlaid after squares so their artwork and click target match the original editor.
      for(const object of setup.ruleObjects){
        const rowSpan=Math.max(1,Number(object.rowSpan??(object.type==='blackHole'?2:1))||1);
        const colSpan=Math.max(1,Number(object.colSpan??(object.type==='blackHole'?2:1))||1);
        const displayRow=boardFlipped?8-object.row-rowSpan:object.row;
        const displayCol=boardFlipped?8-object.col-colSpan:object.col;
        const effectOnly=['highGround','highway','collapsed','conveyorUp','conveyorDown','conveyorLeft','conveyorRight'].includes(object.type);
        if(effectOnly)continue;
        const node=button('',()=>onSquare(object.row,object.col),`simple-editor-rule-object ${object.type}${object.movable===false?' locked':''}`);
        node.style.gridRow=`${displayRow+1} / span ${rowSpan}`;node.style.gridColumn=`${displayCol+1} / span ${colSpan}`;
        node.dataset.ruleObject=object.id??object.type;node.dataset.simpleSquare=`${object.row},${object.col}`;
        node.title=`${OBJECT_LABELS.get(object.type)??object.type} · ${squareName(object.row,object.col)}`;
        const imageUrl=getPieceImageUrl('neutral',object.type);
        if(imageUrl){const image=el('img');image.src=imageUrl;image.alt='';image.draggable=false;node.append(image);}
        else node.append(el('span',OBJECT_LABELS.get(object.type)??object.type,'simple-editor-object-fallback'));
        boardNode.append(node);
      }
      // The source editor appends independent 3×3 aura overlays after the
      // square grid and RULE objects, rather than nesting them in the piece.
      for(const aura of resolveSimpleEditorAuraOverlays(setup.board,boardFlipped)){
        const overlay=el('span','',`${aura.className} simple-editor-aura-area`);
        overlay.style.left=`${aura.left}%`;overlay.style.top=`${aura.top}%`;
        overlay.style.width=`${aura.width}%`;overlay.style.height=`${aura.height}%`;
        overlay.setAttribute('aria-hidden','true');
        boardNode.append(overlay);
      }
      renderInspector();refreshFenOutput();
    }
    function onSquare(r,c){
      let name=squareName(r,c),entry=setup.board[r][c];
      const largeOwner=findLargePieceAt(r,c);
      if(largeOwner&&(largeOwner.row!==r||largeOwner.col!==c)&&['select','erase','effect','effectErase'].includes(activeTool)){
        r=largeOwner.row;c=largeOwner.col;name=squareName(r,c);entry=setup.board[r][c];
      }
      if(activeTool==='select'){selectedSquare=name;relationshipSource=null;renderBoard();return;}
      if(activeTool==='piece'){
        const color=pieceColor;
        const nextPiece={color,type:pieceType,moved:false,effects:[]};
        const anchor=editorPlacementAnchor(nextPiece,r,c);
        r=anchor.row;c=anchor.col;name=squareName(r,c);
        const footprint=editorPieceFootprint(nextPiece,r,c);
        const span=pieceType==='omegaChesstron'?3:2;
        if(!isInBounds(footprint)){setNotice(`${span}×${span} 대형 기물은 보드 안에 전체 영역이 들어오도록 배치해야 합니다.`,true);return;}
        if(footprint.some(cell=>cellHasOccupyingObject(cell.row,cell.col))){setNotice('기물이 차지하는 RULE 오브젝트와 겹쳐 배치할 수 없습니다.',true);return;}
        // The source editor overwrites every piece touched by the new footprint.
        clearEditorPiecesAt(footprint);
        setup.board[r][c]=nextPiece;selectedSquare=name;renderAll();return;
      }
      if(activeTool==='erase'){
        removeEditorPieceAt(r,c);setup.ruleObjects=setup.ruleObjects.filter(object=>!editorRuleObjectFootprint(object).some(cell=>cell.row===r&&cell.col===c));
        setup.details.enPassantTargets=setup.details.enPassantTargets.filter(square=>square!==name);if(selectedSquare===name)selectedSquare=null;renderAll();return;
      }
      if(activeTool==='enPassant'){
        const targets=setup.details.enPassantTargets;const found=targets.indexOf(name);if(found>=0)targets.splice(found,1);else {const expectedRank=setup.details.turn==='white'?'6':'3';if(name[1]!==expectedRank){setNotice(`현재 ${setup.details.turn==='white'?'백':'흑'} 차례의 앙파상 목표 칸은 ${expectedRank}번째 랭크여야 합니다.`,true);return;}targets.splice(0,targets.length,name);}renderBoard();setNotice(`${name} 앙파상 대상 ${found>=0?'해제':'지정'}`);return;
      }
      if(activeTool==='effectErase'){
        if(!entry){setNotice(`${name}에는 효과를 제거할 기물이 없습니다.`,true);return;}
        const before=entry.effects?.length??0;entry.effects=[];delete entry.grudgeLoss;selectedSquare=name;renderBoard();renderInspector();setNotice(`${name}의 효과 ${before}개를 제거했습니다.`);return;
      }
      if(activeTool==='effect'){
        if(!entry){setNotice(`${name}에는 기물이 없어 효과를 적용할 수 없습니다.`,true);return;}
        const effect=EFFECTS.find(x=>x.id===effectId);
        if(effect.relationship){
          if(!relationshipSource){relationshipSource={row:r,col:c};setNotice(`${name} 선택됨. 연결할 두 번째 기물을 선택하세요.`);return;}
          if(relationshipSource.row===r&&relationshipSource.col===c){relationshipSource=null;setNotice('연결 효과 선택을 취소했습니다.');return;}
          const [sr,sc]=[relationshipSource.row,relationshipSource.col],source=setup.board[sr][sc];
          if(!source){relationshipSource=null;setNotice('연결 효과의 첫 번째 기물을 찾을 수 없습니다. 다시 선택하세요.',true);return;}
          if(source.color!==entry.color){setNotice('연결 효과는 같은 진영의 기물끼리만 연결할 수 있습니다.',true);return;}
          if((source.effects?.length??0)>=16||(entry.effects?.length??0)>=16){setNotice('연결할 두 기물 모두 효과를 16개 이하로 유지해야 합니다.',true);return;}
          const linkId=`editor-${effect.id}-${crypto.randomUUID()}`;
          source.effects=(source.effects??[]).filter(x=>x.id!==effect.id);entry.effects=(entry.effects??[]).filter(x=>x.id!==effect.id);
          source.effects.push({id:effect.id,linkId,role:'source'});entry.effects.push({id:effect.id,linkId,role:'partner'});
          relationshipSource=null;setNotice(`${squareName(sr,sc)} ↔ ${name}: ${effect.label} 연결 완료.`);renderBoard();return;
        }
        entry.effects=entry.effects??[];
        const resolvedId=effectiveEffectId(effect,entry);const matchingIds=effect.id==='sacrificeProtection'?['sacrificeProtection','lastResistance']:[resolvedId];const found=entry.effects.some(x=>matchingIds.includes(x.id));
        if(found)entry.effects=entry.effects.filter(x=>!matchingIds.includes(x.id));
        else {const reason=effectReasonFor(effect,entry);if(reason){selectedSquare=name;renderBoard();setNotice(`${name} · ${reason}`,true);return;}if(effect.id==='sacrificeProtection')entry.effects=entry.effects.filter(x=>!['sacrificeProtection','lastResistance'].includes(x.id));entry.effects.push({id:resolvedId,...effect.remaining?{remaining:effect.remaining}:{}});}
        selectedSquare=name;renderBoard();setNotice(`${name} · ${effect.label} ${found?'제거':'적용'}`);return;
      }
      if(activeTool==='object'){
        const coveredObject=findObjectAt(r,c);
        const existing=coveredObject?.type===objectType?setup.ruleObjects.indexOf(coveredObject):setup.ruleObjects.findIndex(object=>object.row===r&&object.col===c&&object.type===objectType);
        if(existing>=0){setup.ruleObjects.splice(existing,1);setNotice(`${name}의 ${OBJECT_LABELS.get(objectType)} 제거`);}
        else{
          if((objectType==='portal'&&setup.ruleObjects.filter(object=>object.type==='portal').length>=2)||(['whiteFlag','blackFlag'].includes(objectType)&&setup.ruleObjects.some(object=>object.type===objectType))){setNotice(`${OBJECT_LABELS.get(objectType)} 배치 한도에 도달했습니다.`,true);return;}
          const object={id:`${objectType}-${crypto.randomUUID()}`,type:objectType,row:r,col:c,movable:!['blackHole','collapsed'].includes(objectType),...(OCCUPYING_OBJECT_TYPES.has(objectType)?{occupiesSquare:true}:{}),...(objectType==='blackHole'?{rowSpan:2,colSpan:2}:{})};
          const footprint=editorRuleObjectFootprint(object);
          if(!isInBounds(footprint)){setNotice('블랙홀은 2×2 영역이 보드 안에 들어오는 위치에만 배치할 수 있습니다.',true);return;}
          if(footprint.some(cell=>setup.details.enPassantTargets.includes(squareName(cell.row,cell.col))&&objectType==='collapsed')){setNotice('앙파상 대상 칸에는 붕괴 효과를 겹칠 수 없습니다.',true);return;}
          const overlapsCollapsed=setup.ruleObjects.some(other=>other.type==='collapsed'&&editorRuleObjectFootprint(other).some(a=>footprint.some(b=>a.row===b.row&&a.col===b.col)));
          const newCollapsedOverlap=objectType==='collapsed'&&setup.ruleObjects.some(other=>editorRuleObjectFootprint(other).some(a=>footprint.some(b=>a.row===b.row&&a.col===b.col)));
          if(overlapsCollapsed||newCollapsedOverlap){setNotice('붕괴된 칸에는 다른 RULE 오브젝트를 겹칠 수 없습니다.',true);return;}
          if(CONVEYOR_TYPES.has(objectType)&&setup.ruleObjects.some(other=>CONVEYOR_TYPES.has(other.type)&&other.row===r&&other.col===c)){setNotice('한 칸에는 한 방향의 컨베이어만 설치할 수 있습니다.',true);return;}
          if(object.occupiesSquare&&(footprint.some(cell=>cellHasPiece(cell.row,cell.col)||cellHasOccupyingObject(cell.row,cell.col)))){setNotice('칸을 점유하는 RULE 오브젝트는 기물 또는 다른 점유 오브젝트와 겹칠 수 없습니다.',true);return;}
          setup.ruleObjects.push(object);setNotice(`${name}에 ${OBJECT_LABELS.get(objectType)} 배치`);
        }
        renderBoard();renderObjectList();
      }
    }
    function openCardLibrary(color,index){
      activeDeckColor=color;
      libraryTarget={color,index};
      libraryPhase='ALL';
      cardSearch.value='';
      const target=libraryDialog.querySelector('.simple-editor-library-target');
      if(target)target.textContent=`${color==='white'?'백':'흑'} 덱 · ${index+1}번 카드`;
      libraryOverlay.hidden=false;
      renderCardChoices();
      cardSearch.focus();
    }
    function closeCardLibrary(){
      libraryOverlay.hidden=true;
      libraryTarget=null;
    }
    function renderCardChoices(){
      if(!libraryOverlay||libraryOverlay.hidden)return;
      const query=cardSearch.value.trim().toLocaleLowerCase('ko-KR');
      let filtered=catalog.filter(card=>(libraryPhase==='ALL'||card.draftCategory===libraryPhase)&&(!query||`${card.id} ${card.name} ${card.description??''}`.toLocaleLowerCase('ko-KR').includes(query)));
      const phaseOrder={OPENING:0,MIDDLE:1,PIECE:2,END:3};
      if(librarySortMode==='name')filtered.sort((a,b)=>String(a.name).localeCompare(String(b.name),'ko-KR'));
      else filtered.sort((a,b)=>Number(b.rarity??b.rarityStars??0)-Number(a.rarity??a.rarityStars??0));
      if(libraryGroupMode==='grouped')filtered.sort((a,b)=>(phaseOrder[a.draftCategory]??4)-(phaseOrder[b.draftCategory]??4));
      cardResults.replaceChildren();
      for(const [value] of [['ALL'],['OPENING'],['MIDDLE'],['PIECE'],['END']]){const tab=libraryOverlay.querySelector(`[data-simple-card-phase="${value}"]`);if(tab){tab.classList.toggle('selected',libraryPhase===value);tab.setAttribute('aria-pressed',String(libraryPhase===value));}}
      for(const [value] of [['stars'],['name']]){const tab=libraryOverlay.querySelector(`[data-simple-card-sort="${value}"]`);if(tab){tab.classList.toggle('selected',librarySortMode===value);tab.setAttribute('aria-pressed',String(librarySortMode===value));}}
      for(const [value] of [['grouped'],['mixed']]){const tab=libraryOverlay.querySelector(`[data-simple-card-group="${value}"]`);if(tab){tab.classList.toggle('selected',libraryGroupMode===value);tab.setAttribute('aria-pressed',String(libraryGroupMode===value));}}
      if(!filtered.length){cardResults.append(el('p','검색 결과 없음','editor-muted'));return;}
      for(const card of filtered){
        const article=el('article','','simple-editor-library-card');
        const add=button('',()=>{
          if(!libraryTarget)return;
          const {color,index}=libraryTarget;
          const deck=setup.decks[color];
          if(index<deck.length)deck[index]=card.id;else deck.push(card.id);
          closeCardLibrary();renderDecks();setNotice(`${color==='white'?'백':'흑'} 덱에 ${card.name} 추가`);
        });
        add.dataset.simpleLibraryCard=card.id;
        const art=el('span');const image=getCardImageUrl(card.id);if(image)art.style.backgroundImage=`url("${image.replaceAll('"','%22')}")`;
        add.append(art,el('b',card.name),el('small',card.draftCategory??''),el('em',card.rarityLabel??card.rarity??''));
        const info=button('i',event=>{event.stopPropagation();setNotice(`${card.name} · ${card.description??card.draftCategory??'카드 설명 없음'}`);},'simple-editor-card-info-button');info.setAttribute('aria-label',`${card.name} 설명`);
        article.append(add,info);cardResults.append(article);
      }
    }
    function renderDecks(){
      deckLists.replaceChildren();
      for(const color of COLORS){
        const group=el('section','',`simple-editor-deck ${color}`);
        const header=el('header');const title=el('span');
        const king=el('img');king.src=getPieceImageUrl(color,'king')??'';king.alt='';title.append(king,document.createTextNode(`${color==='white'?'백':'흑'} 덱`));
        header.append(title,el('b',`${setup.decks[color].length}장`));group.append(header);
        const slots=el('div','','simple-editor-deck-slots');
        setup.decks[color].forEach((id,index)=>{
          const card=catalog.find(x=>x.id===id);const article=el('article','','simple-editor-deck-card');
          const add=button('',()=>openCardLibrary(color,index),'');
          add.dataset.simpleCardSlot=`${color},${index}`;
          const art=el('span');const image=card?getCardImageUrl(card.id):'';if(image)art.style.backgroundImage=`url("${image.replaceAll('"','%22')}")`;
          add.append(art,el('b',card?.name??id),el('small',card?.draftCategory??''),el('em',card?.rarityLabel??card?.rarity??''));
          const remove=button('×',()=>{setup.decks[color].splice(index,1);renderDecks();},'simple-editor-deck-remove');remove.setAttribute('aria-label',`${card?.name??id} 제거`);
          const info=button('i',()=>setNotice(`${card?.name??id} · ${card?.description??'카드 설명 없음'}`),'simple-editor-card-info-button');info.setAttribute('aria-label',`${card?.name??id} 설명`);
          article.append(add,remove,info);slots.append(article);
        });
        const addCard=button('＋ 카드 추가',()=>openCardLibrary(color,setup.decks[color].length),'simple-editor-empty-card');addCard.dataset.simpleCardSlot=`${color},${setup.decks[color].length}`;slots.append(addCard);
        group.append(slots);deckLists.append(group);
      }
    }
    function renderObjectList(){
      objectList.replaceChildren();
      if(!setup.ruleObjects.length){objectList.append(el('p','배치된 오브젝트가 없습니다.','editor-muted'));return;}
      setup.ruleObjects.forEach((object,index)=>{const row=el('div','','editor-object-entry');row.append(el('span',`${OBJECT_LABELS.get(object.type)??object.type} · ${squareName(object.row,object.col)}`),button('삭제',()=>{setup.ruleObjects.splice(index,1);renderAll();},'editor-small-danger'));objectList.append(row);});
    }
    function renderAll(){renderBoard();renderCardChoices();renderDecks();renderObjectList();syncFields();updateEffectPaletteSelection();updateNotice();}
    function syncFields(){style.value='normal';setup.gameStyle='normal';turn.value=setup.details.turn;rule.value=setup.ruleId??'';ruleDisabled.checked=setup.ruleApplicationDisabled;}
    function exportSetup(){
      const blob=new Blob([JSON.stringify(setup,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),link=el('a');link.href=url;link.download='augmentchess-editor-setup.json';link.hidden=true;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
    }
    async function startGame(){
      const error=validateEditorSetupShape(setup);if(error){setNotice(error,true);return;}
      const buttonNode=root.querySelector('.editor-start-button');buttonNode.disabled=true;buttonNode.textContent='Native 게임 상태 생성 중…';
      try{const result=await onStart(structuredClone(setup));if(result!==false)closeEditor();}
      catch(error){setNotice(`시작 실패: ${error.message}`,true);}
      finally{buttonNode.disabled=false;buttonNode.textContent='이 배치로 게임 시작';}
    }

    root.dataset.editorInitialized='true';
  }
  return Object.freeze({
    open(){
      try{
        ensureRoot();
        if(!root.isConnected)document.body.append(root);
        root.hidden=false;
        document.body.classList.add('simple-board-editor-open');
        document.documentElement.classList.add('simple-board-editor-open');
        root.focus({preventScroll:true});
      }catch(error){
        if(root)root.hidden=true;
        document.body.classList.remove('simple-board-editor-open');
        document.documentElement.classList.remove('simple-board-editor-open');
        throw error;
      }
    },
    close(){closeEditor();},
    setSetup(value){const error=validateEditorSetupShape(value);if(error)throw new TypeError(error);setup=structuredClone(value);selectedSquare=null;ensureRoot();renderAll();},
    getSetup(){return structuredClone(setup);}
  });
}
