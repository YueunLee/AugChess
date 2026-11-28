import {squareName} from './coordinates.js';
import {largeBodyClipPath} from './large-piece-geometry.js';
import {getPieceImageUrl} from './asset-resolver.js';
import {resolvePieceSprite} from './piece-sprite.js';
import {isAttacked} from './engine.js';
import {isSelectableMove,moveCoversSquare,moveCapturesSquare} from './move-targets.js';
import {resolveExpansionSquareEffects,resolvePieceDisplayState,resolvePieceEffects,usesSeptember18LocustPolicy} from './piece-effects.js';
import {BEACON_BLOOM_DURATION_MS,BEACON_BLOOM_SVG} from './beacon-bloom.js';

const PIECE_SYMBOLS={
  white:{king:'♔',queen:'♕',rook:'♖',bishop:'♗',knight:'♘',pawn:'♙'},
  black:{king:'♚',queen:'♛',rook:'♜',bishop:'♝',knight:'♞',pawn:'♟'}
};
const SVG_NS='http://www.w3.org/2000/svg';
const ORIGINAL_GRAPPLER_BINDING_SVG='<svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="none" stroke-linecap="round" stroke-linejoin="round"><g stroke="#dce1db" stroke-width="7"><rect x="10" y="10" width="80" height="80" rx="12" fill="#354958" fill-opacity=".20" stroke="none"/><g transform="rotate(45 50 50)"><rect x="6" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="23" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="40" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="57" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="74" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/></g><g transform="rotate(-45 50 50)"><rect x="6" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="23" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="40" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="57" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="74" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/></g><path d="M40 48V39A10 10 0 0 1 60 39V48" stroke-width="5"/><rect x="34" y="46" width="32" height="28" rx="5" fill="#566b78"/><circle cx="50" cy="58" r="3" fill="#e5e8df" stroke="none"/><path d="M50 60V66" stroke="#e5e8df" stroke-width="3"/></g><g stroke="#354b58" stroke-width="3.6"><rect x="10" y="10" width="80" height="80" rx="12" fill="#354958" fill-opacity=".20" stroke="none"/><g transform="rotate(45 50 50)"><rect x="6" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="23" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="40" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="57" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="74" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/></g><g transform="rotate(-45 50 50)"><rect x="6" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="23" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="40" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="57" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/><rect x="74" y="42" width="24" height="16" rx="7" fill="#83949b" fill-opacity=".65"/></g><path d="M40 48V39A10 10 0 0 1 60 39V48" stroke-width="5"/><rect x="34" y="46" width="32" height="28" rx="5" fill="#566b78"/><circle cx="50" cy="58" r="3" fill="#e5e8df" stroke="none"/><path d="M50 60V66" stroke="#e5e8df" stroke-width="3"/></g></svg>';

// Source-equivalent transient state tracker for the original 900 ms Beacon bloom.
const beaconBloomAnimations=new Map();
let beaconBloomSource=null;
let beaconBloomCursor=null;
let beaconBloomPrevious=new Map();
function beaconActivationKey(piece){
  const attrs={...piece,...(piece?.attributes&&typeof piece.attributes==='object'?piece.attributes:{})};
  const activation=attrs.beaconActivation;
  const type=piece?.engineType??canonicalPieceType(piece);
  if(type!=='beacon'||!activation||!['white','black'].includes(piece?.color))return null;
  return JSON.stringify([piece.color,activation.by??null,activation.duePly??null]);
}
function updateBeaconBloomTracker(game,cursor=game?.moveCount??0){
  const now=globalThis.performance?.now?.()??Date.now();
  const source=game?.id??game?.gameId??game;
  const next=new Map();
  const identities=game?.pieceIdentity?.board??[];
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identities[row]?.[col]?.instanceId;
    if(!id)continue;
    const metadata=game?.cardState?.pieces?.[id];
    if(metadata&&canonicalPieceType(metadata)==='beacon')next.set(String(id),beaconActivationKey(metadata));
  }
  const reset=source!==beaconBloomSource||Number.isFinite(cursor)&&Number.isFinite(beaconBloomCursor)&&cursor<beaconBloomCursor;
  if(reset)beaconBloomAnimations.clear();
  else for(const [id,key] of next){
    if(beaconBloomPrevious.has(id)&&beaconBloomPrevious.get(id)!==key)beaconBloomAnimations.set(id,{key,start:now});
  }
  for(const [id,animation] of beaconBloomAnimations){
    if(next.get(id)!==animation.key||now-animation.start>=BEACON_BLOOM_DURATION_MS)beaconBloomAnimations.delete(id);
  }
  beaconBloomSource=source;
  beaconBloomCursor=Number.isFinite(cursor)?cursor:null;
  beaconBloomPrevious=next;
}
function appendBeaconBloom(doc,square,piece,pieceNode=square){
  const animation=beaconBloomAnimations.get(String(piece?.instanceId??''));
  const key=beaconActivationKey(piece);
  const elapsed=animation?((globalThis.performance?.now?.()??Date.now())-animation.start):Infinity;
  if(!animation||animation.key!==key||elapsed<0||elapsed>=BEACON_BLOOM_DURATION_MS)return;
  pieceNode.classList.add('beacon-blooming');
  pieceNode.style.setProperty('--beacon-bloom-delay',`-${Math.min(elapsed,BEACON_BLOOM_DURATION_MS)}ms`);
  const effect=doc.createElement('span');
  effect.className='beacon-opening-effect';
  effect.setAttribute('aria-hidden','true');
  effect.innerHTML=BEACON_BLOOM_SVG[piece.color];
  pieceNode.append(effect);
}
function hasAppliedCardForColor(game,color,cardId){
  const cardState=game?.cardState??{};
  if((cardState.inventories?.[color]??[]).some(owned=>owned?.cardId===cardId&&owned.status==='APPLIED'))return true;
  return (cardState.effects?.colors?.[color]??[]).some(effect=>
    ['clone-passives','white-box-passive'].includes(effect?.kind)&&
    Array.isArray(effect?.attributes?.grantedCardIds)&&effect.attributes.grantedCardIds.includes(cardId)
  );
}
function regencyEffectForPiece(game,piece){
  return (game?.cardState?.effects?.colors?.[piece?.color]??[]).find(effect=>
    effect?.kind==='regency'&&effect.attributes?.active===true&&effect.attributes?.heirPieceId===piece?.instanceId
  )??null;
}
function isRoyalThreatRecipient(piece,game){
  if(!piece)return false;
  const type=piece.engineType??canonicalPieceType(piece);
  const attrs=piece.attributes??{};
  const color=piece.color;
  const democracy=Boolean(game?.cardState?.democracy?.[color]||hasAppliedCardForColor(game,color,'democracy'));
  const democracyProtected=Boolean(democracy&&(
    attrs.regencyHeir||attrs.crownRoyal||['king','royalKnight','shotgunKing'].includes(type)
  ));
  const colorEffects=game?.cardState?.effects?.colors?.[color]??[];
  const regencyActive=Boolean(game?.cardState?.regency?.[color]||colorEffects.some(effect=>effect?.kind==='regency'&&effect.attributes?.active===true));
  const kingDead=Boolean(game?.cardState?.kingDead?.[color]||!(game?.position?.board??[]).some(row=>row?.includes(color==='white'?'wK':'bK')));
  const queenAlive=(()=>{
    const board=game?.position?.board??[];
    const identities=game?.pieceIdentity?.board??[];
    for(let row=0;row<8;row++)for(let col=0;col<8;col++){
      if(!board[row]?.[col]||board[row][col][0]!== (color==='white'?'w':'b'))continue;
      const id=identities[row]?.[col]?.instanceId;
      const metadata=id?game?.cardState?.pieces?.[id]:null;
      const override=metadata?.typeOverride;
      const queenType=typeof override==='string'?override:override?.type??metadata?.baseType;
      if(queenType==='queen'||board[row][col]?.[1]==='Q')return true;
    }
    return false;
  })();
  const nativeRoyal=['king','royalKnight','shotgunKing','darkWizard'].includes(type)||attrs.crownRoyal===true||attrs.editorRoyal===true;
  const ruleRoyal=!democracyProtected&&(
    !regencyActive?nativeRoyal:
    attrs.regencyHeir===true?kingDead:
    nativeRoyal&&!queenAlive
  );
  // The original UI check-report renderer includes merchant, time-traveller,
  // and vampire-lord as extra report recipients, independently of isRuleRoyalKing.
  return type==='vip'||ruleRoyal||['merchant','timeTraveler','vampireLord'].includes(type);
}
function isV19OpponentKingRecipient(piece,game){
  if(!piece)return false;
  const type=piece.engineType??canonicalPieceType(piece);
  const attrs=piece.attributes??{};
  // v15KingAugmentRole is the authoritative target selector used by
  // v6OpponentKingAttacked in the bundled V19 engine.
  if(usesSeptember18LocustPolicy(game)&&type==='merchant')return true;
  if(attrs.editorRoyal===true)return true;
  if(type==='crown'&&attrs.crownRoyal===true)return true;
  if(['king','royal-knight','royalKnight','shotgun-king','shotgunKing','dark-wizard','darkWizard'].includes(type))return true;
  return Boolean(attrs.regencyHeir===true&&regencyEffectForPiece(game,piece));
}

function normalizeThreatOriginKey(value){
  if(typeof value==='string'){
    if(/^\d+-\d+$/.test(value))return value;
    if(/^\d+,\d+$/.test(value))return value.replace(',', '-');
    const square=parseBoardSquare(value);
    return square?`${square.row}-${square.col}`:null;
  }
  if(value&&Number.isInteger(Number(value.row))&&Number.isInteger(Number(value.col)))return `${Number(value.row)}-${Number(value.col)}`;
  return null;
}
export function resolveBoardCheckState(game,lastAction=null,{kingThreatReport=null,blockedKingThreatReport=null}={}){
  const checkedRoyalIds=new Set();
  const blockedThreatPieceIds=new Set();
  const blockedThreatOriginKeys=new Set();
  const pieces=game?.cardState?.pieces??{},board=game?.position?.board??[],identities=game?.pieceIdentity?.board??[];
  const candidates=[];
  const v19Candidates=[];
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identities[row]?.[col]?.instanceId;
    if(!id||!board[row]?.[col])continue;
    const metadata=pieces[id];if(!metadata)continue;
    const piece=pieceDescription(game,row,col);
    if(isRoyalThreatRecipient(piece,game))candidates.push({id:String(id),row,col,piece});
    if(isV19OpponentKingRecipient(piece,game))v19Candidates.push({id:String(id),row,col,piece});
    const attributes={...metadata,...(metadata.attributes??{})};
    if(attributes.oct13RoyalAttacked===true)checkedRoyalIds.add(String(id));
  }

  // The source creates this report by simulating all royal-recipient capture
  // paths. Its checked IDs are intentionally independent from attackers.
  const activeReport=kingThreatReport??game?.kingThreatReport??game?.activeBoardKingThreatReport??null;
  if(activeReport?.level==='check'){
    for(const id of Array.isArray(activeReport.royalIds)?activeReport.royalIds:[])if(id!=null)checkedRoyalIds.add(String(id));
  }

  // Original canonical V19 check entries are only valid for the exact board
  // projection from which they were computed; reject stale entries.
  const reports=game?.canonicalCheckEntries??game?.cardState?.canonicalCheckEntries??null;
  const expectedStamp=JSON.stringify(board);
  const actualStamp=game?.canonicalCheckBoardStamp??game?.cardState?.canonicalCheckBoardStamp;
  if(reports&&actualStamp===expectedStamp){
    for(const entries of Object.values(reports))for(const entry of Array.isArray(entries)?entries:[]){
      if(entry?.royalId)checkedRoyalIds.add(String(entry.royalId));
    }
  }

  const blockedReport=blockedKingThreatReport??game?.blockedKingThreatReport??game?.kingSafetyBlockedReport??null;
  if(blockedReport?.level==='check'){
    for(const id of Array.isArray(blockedReport.royalIds)?blockedReport.royalIds:[])if(id!=null)blockedThreatPieceIds.add(String(id));
    for(const entry of Array.isArray(blockedReport.entries)?blockedReport.entries:[]){
      if(entry?.attackerPieceId)blockedThreatPieceIds.add(String(entry.attackerPieceId));
      const key=normalizeThreatOriginKey(entry?.attackerOriginKey);
      if(key)blockedThreatOriginKeys.add(key);
    }
  }

  const resolution=lastAction?.resolution??lastAction?.recordEvent?.resolution??null;
  const move=resolution?.move??lastAction?.move??null;
  const actor=lastAction?.actor??lastAction?.recordEvent?.actor??move?.actor??null;
  const engineCheck=typeof move?.opponentKingAttacked==='boolean'?move.opponentKingAttacked:null;
  if(engineCheck===true&&['white','black'].includes(actor)&&checkedRoyalIds.size===0){
    const checkedColor=actor==='white'?'black':'white';
    // v6OpponentKingAttacked selects the first v15KingAugmentRole piece in
    // source board iteration order, then asks whether any opposing piece
    // attacks that target. The result is a boolean, not a list of all targets.
    const target=v19Candidates.find(entry=>entry.piece.color===checkedColor);
    if(target)checkedRoyalIds.add(target.id);
  }else if(engineCheck===null&&checkedRoyalIds.size===0){
    for(const entry of candidates){
      const enemy=entry.piece.color==='white'?'black':'white';
      if(isAttacked({board},entry.row,entry.col,enemy))checkedRoyalIds.add(entry.id);
    }
  }
  return {checkedRoyalIds,blockedThreatPieceIds,blockedThreatOriginKeys,engineCheck,activeReportLevel:activeReport?.level??null,blockedReportLevel:blockedReport?.level??null};
}

function colorName(color){return color==='white'?'백':'흑';}
function textNode(doc,tag,text,className=''){
  const node=doc.createElement(tag);node.textContent=text;if(className)node.className=className;return node;
}

function pieceDescription(game,row,col,{flipped=false,viewerColor='white'}={}){
  const code=game.position.board[row][col];
  if(!code)return null;
  const identity=game.pieceIdentity?.board?.[row]?.[col]?.instanceId;
  const piece=identity?game.cardState?.pieces?.[identity]:null;
  const color=piece?.color??(code[0]==='w'?'white':'black');
  const override=piece?.typeOverride;
  const overrideName=typeof override==='string'?override:(override?.displayName??override?.name??override?.type);
  const canonicalType=typeof override==='string'&&override?override:(override&&typeof override==='object'?(override.type??override.id??piece?.baseType):piece?.baseType)??({K:'king',Q:'queen',R:'rook',B:'bishop',N:'knight',P:'pawn'}[code[1]]??code[1]);
  const type=overrideName??canonicalType;
  const normalized=String(canonicalType).toLowerCase();
  const symbol=PIECE_SYMBOLS[color]?.[normalized];
  const label=symbol??String(type).slice(0,3);
  const {spriteType,spriteUrl}=resolvePieceSprite(piece,code,color);
  const statuses=Array.isArray(piece?.statuses)?piece.statuses.join(', '):'';
  const effects=resolvePieceEffects(piece,identity??null,{game,row,col});
  const visualState=piece?resolvePieceDisplayState(piece,identity??null,game,{flipped,row,col,viewerColor}):{classes:[],overlays:[],logRotation:0,logDirection:null,facing:null};
  const installations=game.cardState?.board?.installations?.[row]?.[col]??[];
  const instanceId=identity??null;
  const attributes=piece&&typeof piece==='object'?{...piece,...(piece.attributes&&typeof piece.attributes==='object'?piece.attributes:{})}:{};
  const largeFootprint=Array.isArray(attributes.largeFootprint)?attributes.largeFootprint.filter(value=>typeof value==='string'):[];
  const largeMissingCells=Array.isArray(attributes.largeMissingCells)?attributes.largeMissingCells.filter(Number.isInteger):[];
  const largeAnchor=typeof attributes.largeAnchor==='string'?attributes.largeAnchor:null;
  const effectTitle=effects.map(effect=>effect.detail?`${effect.label} (${effect.detail})`:effect.label).join(', ');
  const title=[`${colorName(color)} ${type}`,statuses,installations.map(x=>x?.kind??x?.id??'').filter(Boolean).join(', '),effectTitle].filter(Boolean).join(' · ');
  return {color,label,title,instanceId,type:String(type),engineType:String(canonicalType),spriteType,spriteUrl,statuses,effects,visualState,installations,attributes,baseType:piece?.baseType??null,moved:piece?.attributes?.moved??game.pieceIdentity?.board?.[row]?.[col]?.moved??false,largeFootprint,largeMissingCells,largeAnchor};
}

function parseBoardSquare(value){
  if(typeof value!=='string')return null;
  const match=/^([a-h])([1-8])$/.exec(value);
  if(!match)return null;
  return {row:8-Number(match[2]),col:match[1].charCodeAt(0)-97};
}
function boardSquareAt(row,col){return row>=0&&row<8&&col>=0&&col<8?`${String.fromCharCode(97+col)}${8-row}`:null;}
function buildLargeFootprintOwners(game){
  const owners=new Map();
  const identityBoard=game.pieceIdentity?.board??[];
  const pieceLocations=new Map();
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const instanceId=identityBoard[row]?.[col]?.instanceId;
    if(instanceId&&game.position.board[row]?.[col])pieceLocations.set(instanceId,boardSquareAt(row,col));
  }
  for(const [instanceId,piece] of Object.entries(game.cardState?.pieces??{})){
    const attributes=piece?.attributes??{};
    if(!Array.isArray(attributes.largeFootprint)||attributes.largeFootprint.length===0)continue;
    const anchor=attributes.largeAnchor??pieceLocations.get(instanceId)??attributes.largeFootprint[0];
    const origin=parseBoardSquare(anchor);
    if(!origin)continue;
    const missing=new Set(Array.isArray(attributes.largeMissingCells)?attributes.largeMissingCells:[]);
    const actual=new Set(attributes.largeFootprint);
    const span=attributes.omegaChesstron===true||piece?.omegaChesstron===true?3:2;
    const slots=Array.from({length:span*span},(_,index)=>({
      index,row:origin.row+Math.floor(index/span),col:origin.col+index%span
    }));
    const location=pieceLocations.get(instanceId);
    const locationPoint=parseBoardSquare(location);
    if(!locationPoint)continue;
    for(const slot of slots){
      const square=boardSquareAt(slot.row,slot.col);
      if(!square)continue;
      const ownersHere=owners.get(square)??[];
      ownersHere.push({instanceId,anchor,type:String(piece.typeOverride??piece.baseType??'variant-piece'),missing:missing.has(slot.index),present:actual.has(square),location,offsetX:origin.col-locationPoint.col,offsetY:origin.row-locationPoint.row});
      owners.set(square,ownersHere);
    }
  }
  return owners;
}

function effectNode(doc,layer,effect,className,label=effect.label){
  const node=doc.createElement('span');
  node.className=className;
  node.dataset.pieceEffect=effect.id;
  node.setAttribute('role','img');
  node.setAttribute('aria-label',effect.detail?`${label}: ${effect.detail}`:label);
  node.title=effect.detail?`${label} (${effect.detail})`:label;
  layer.append(node);
  return node;
}
function effectImage(doc,parent,url,className,alt=''){
  if(!url)return null;
  const image=doc.createElement('img');
  image.className=className;
  image.src=url;
  image.alt=alt;
  image.draggable=false;
  image.decoding='async';
  image.setAttribute('aria-hidden','true');
  parent.append(image);
  return image;
}
function effectCounter(doc,layer,effect,className,value=effect.detail,label=effect.label){
  if(value===null||value===undefined||value==='')return null;
  const node=effectNode(doc,layer,effect,className,label);
  node.textContent=String(value);
  node.setAttribute('aria-label',`${label} ${value}`);
  return node;
}
function setCounterAccessibility(node,label){
  if(!node)return node;
  node.setAttribute('aria-label',label);
  node.title=label;
  return node;
}
function usesOctober27Balance(game){
  const state=game?.cardState??game;
  const hash=state?.profile?.catalogHash;
  return hash ? hash==='eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8' : state?.october27BalancePolicy===1;
}
function svgNode(doc,layer,effect,className,label,paths){
  const host=effectNode(doc,layer,effect,className,label);
  const svg=typeof doc.createElementNS==='function'?doc.createElementNS(SVG_NS,'svg'):doc.createElement('svg');
  svg.setAttribute('viewBox','0 0 100 100');
  svg.setAttribute('fill','none');
  svg.setAttribute('stroke','currentColor');
  svg.setAttribute('stroke-width','3');
  svg.setAttribute('stroke-linecap','round');
  svg.setAttribute('stroke-linejoin','round');
  svg.setAttribute('aria-hidden','true');
  svg.setAttribute('focusable','false');
  for(const item of paths){
    const child=typeof doc.createElementNS==='function'?doc.createElementNS(SVG_NS,item.tag??'path'):doc.createElement(item.tag??'path');
    for(const [key,value] of Object.entries(item.attrs??{}))child.setAttribute(key,String(value));
    if(item.text)child.textContent=item.text;
    svg.append(child);
  }
  host.append(svg);
  return host;
}
function addClassEffect(square,effect,suffix){
  square.classList.add(`piece-status-host-${suffix}`);
  square.dataset[`effect${suffix.replace(/(^|-)([a-z])/gu,(_,a,b)=>b.toUpperCase())}`]=effect.id;
}

// Exact source-client grudge icon placement: the four status icons are packed
// around all other badges/labels rather than left at the CSS-hidden defaults.
const GRUDGE_OCCUPIED_SELECTOR='[class*="-badge"],[class*="-count"],.hp-bar,.chaos-piece-info-button';
const GRUDGE_COMPACT_LABEL=/(?:-badge|-count|-counter)$/;
const grudgeReflowedStyles=new WeakMap();
const grudgePending=new Set();
const grudgeObservedBoards=new WeakSet();
let grudgeQueued=false;
let grudgeResizeObserver=null;
const grudgeOverlaps=(a,b,gap=.012)=>a.x<b.x+b.sizeX+gap&&a.x+a.sizeX>b.x-gap&&a.y<b.y+b.sizeY+gap&&a.y+a.sizeY>b.y-gap;
function planGrudgeBadges(count,occupied=[]){
  if(!Number.isInteger(count)||count<1||count>4)return [];
  for(const size of [.34,.3,.26,.22,.18,.14]){
    const candidates=[];
    const xs=[...new Set([-.055,.5-size,.1])];
    const ys=[...new Set([.38,1.055-size,-.055,...Array.from({length:28},(_,i)=>-.055+i*.04)])];
    for(const x of xs)for(const y of ys){
      const rect={x,y,sizeX:size,sizeY:size};
      if(x<-.055||x+size>.5||y<-.055||y+size>1.055)continue;
      if(!occupied.some(other=>grudgeOverlaps(rect,other)))candidates.push(rect);
    }
    let budget=6000;
    const pick=(chosen,start)=>{
      if(chosen.length===count)return chosen;
      if(--budget<0)return null;
      for(let i=start;i<=candidates.length-(count-chosen.length);i++){
        const next=candidates[i];
        if(chosen.some(other=>grudgeOverlaps(next,other)))continue;
        const result=pick([...chosen,next],i+1);
        if(result)return result;
      }
      return null;
    };
    const result=pick([],0);
    if(result)return result;
  }
  return null;
}
function layoutGrudgeBadges(wrap){
  const badges=[...wrap.querySelectorAll('.grudge-loss-badge')];
  if(!badges.length)return;
  const bounds=wrap.getBoundingClientRect();
  if(!bounds.width||!bounds.height)return;
  const rotated=wrap.ownerDocument.body.classList.contains('opponent-view');
  for(const [element,style] of grudgeReflowedStyles.get(wrap)??[])element.style.cssText=style;
  grudgeReflowedStyles.delete(wrap);
  wrap.classList.remove('grudge-reflow-labels');
  const labels=[...wrap.querySelectorAll(GRUDGE_OCCUPIED_SELECTOR)].filter(element=>!element.closest('.grudge-loss-badge')&&element.getClientRects().length&&[...element.classList].some(name=>GRUDGE_COMPACT_LABEL.test(name)||name==='hp-bar'||name==='chaos-piece-info-button'));
  const obstacles=()=>labels.map(element=>{
    const rect=element.getBoundingClientRect();
    return {x:(rect.left-bounds.left)/bounds.width,y:(rect.top-bounds.top)/bounds.height,sizeX:rect.width/bounds.width,sizeY:rect.height/bounds.height};
  });
  wrap.classList.remove('grudge-compact-study');
  let slots=planGrudgeBadges(badges.length,obstacles());
  if(!slots){
    wrap.classList.add('grudge-compact-study');
    slots=planGrudgeBadges(badges.length,obstacles());
  }
  if(!slots){
    grudgeReflowedStyles.set(wrap,new Map(labels.map(element=>[element,element.style.cssText])));
    wrap.classList.add('grudge-reflow-labels');
    const hp=labels.filter(element=>element.classList.contains('hp-bar'));
    const others=labels.filter(element=>!hp.includes(element));
    const availableHeight=1.11-hp.length*.13;
    const columns=Math.max(1,Math.ceil(Math.sqrt(others.length*.535/availableHeight)));
    const rows=Math.max(1,Math.ceil(others.length/columns));
    const size=Math.min(.535/columns,availableHeight/rows)-.018;
    const place=(element,x,y,width,height)=>{
      const values={left:`${(rotated?1-x-width:x)*100}%`,top:`${(rotated?1-y-height:y)*100}%`,right:'auto',bottom:'auto',width:`${width*100}%`,height:`${height*100}%`,'min-width':'0','min-height':'0','max-width':'none','max-height':'none','box-sizing':'border-box','font-size':`${Math.min(parseFloat(wrap.ownerDocument.defaultView.getComputedStyle(element).fontSize)||12,height*bounds.height*.65)}px`};
      for(const [key,value] of Object.entries(values))element.style.setProperty(key,value,'important');
    };
    others.forEach((element,index)=>place(element,.52+index%columns*(size+.018),-.055+Math.floor(index/columns)*(size+.018),size,size));
    hp.forEach((element,index)=>place(element,.52,1.055-(index+1)*.13,.535,.1));
    slots=planGrudgeBadges(badges.length,obstacles());
  }
  if(!slots)slots=planGrudgeBadges(badges.length);
  badges.forEach((badge,index)=>{
    const slot=slots[index];
    badge.style.left=`${(rotated?1-slot.x-slot.sizeX:slot.x)*100}%`;
    badge.style.top=`${(rotated?1-slot.y-slot.sizeX:slot.y)*100}%`;
    badge.style.width=badge.style.height=`${slot.sizeX*100}%`;
    badge.style.visibility='visible';
  });
}
function enqueueGrudgeLayout(wrap){
  const view=wrap.ownerDocument.defaultView;
  if(!view?.requestAnimationFrame)return;
  grudgePending.add(wrap);
  if(grudgeQueued)return;
  grudgeQueued=true;
  view.requestAnimationFrame(()=>{
    grudgeQueued=false;
    for(const element of grudgePending){
      if(!element.isConnected)continue;
      layoutGrudgeBadges(element);
      const board=element.closest('.board');
      if(board&&grudgeResizeObserver&&!grudgeObservedBoards.has(board)){
        grudgeObservedBoards.add(board);
        grudgeResizeObserver.observe(board);
      }
    }
    grudgePending.clear();
  });
}
function registerGrudgeLayout(wrap){
  wrap.classList.add('has-grudge-loss');
  const view=wrap.ownerDocument.defaultView;
  if(view&&!grudgeResizeObserver&&view.ResizeObserver){
    grudgeResizeObserver=new view.ResizeObserver(()=>{
      wrap.ownerDocument.querySelectorAll('.has-grudge-loss').forEach(enqueueGrudgeLayout);
    });
    grudgeResizeObserver.observe(wrap.ownerDocument.documentElement);
    view.addEventListener('resize',()=>wrap.ownerDocument.querySelectorAll('.has-grudge-loss').forEach(enqueueGrudgeLayout));
  }
  enqueueGrudgeLayout(wrap);
}

/**
 * Draw effect overlays using the same per-effect visual vocabulary as the
 * original V19 board renderer. The original site uses CSS/inline-SVG overlays
 * for most statuses, and real local SVG/piece artwork for selected effects.
 */
function renderOriginalPieceEffects(doc,square,effects,piece,game=null,pieceNode=square){
  if(!effects.length)return;
  square.dataset.pieceEffects=effects.map(effect=>effect.id).join(' ');
  square.dataset.pieceEffectCount=String(effects.length);
  square.classList.add('piece-has-effects');
  const originalStateClasses={
    shielded:'shielded',protection:'protected','permanent-protection':'protected','sacrifice-protection':'sacrifice-protection',
    'last-resistance':'sacrifice-protection','coronation-protected':'protected','outpost-protected':'protected',
    chameleon:'chameleon',chimera:'chimera-piece',staked:'staked-piece','manner-no-capture':'cooling',
    explosive:'explosive','witch-trial':'witch-trial',disarmed:'disarmed',severed:'severed',inertia:'inertia-effect',
    frenzy:'frenzy-active','crown-bearer':'crown-bearer','ice-sheet':'ice-sheeted',frozen:'frozen','winter-frozen':'frozen',
    'blood-curse':'blood-cursed','poisoned-pawn':'poisoned-pawn','poison-stun':'poison-stunned',evasion:'evasion-ready',
    ghost:'ghosted',submerged:'submerged',metalized:'metalized', 'twin-bond':'twins-linked',loyalist:'loyalist-active',
    parry:'parry-ready','parry-ready':'parry-ready','empty-lunchbox':'empty-lunchbox-target'
  };
  for(const effect of effects){
    const originalClass=originalStateClasses[effect.id];
    if(originalClass)pieceNode.classList.add(originalClass);
  }
  // The original client renders every status node as a direct child of `.piece`.
  // Keeping a wrapper here changes both selector matching and overlay geometry.
  const layer=pieceNode;
  const byId=new Map(effects.map(effect=>[effect.id,effect]));
  const has=(...ids)=>ids.some(id=>byId.has(id));
  const get=(...ids)=>ids.map(id=>byId.get(id)).find(Boolean);
  const attrs=piece?.attributes??{};

  // Original protection visuals are distinct overlays, not text badges.
  const shield=get('shielded');
  if(shield)effectNode(doc,layer,shield,'piece-shield-effect','가호');
  const protection=get('protection','permanent-protection','sacrifice-protection','last-resistance','coronation-protected','outpost-protected');
  if(protection)effectNode(doc,layer,protection,'piece-protection-effect',protection.label);
  const barrier=get('barrier');
  if(barrier)effectNode(doc,layer,barrier,'piece-barrier-effect','배리어');
  const frontline=get('frontline');
  if(frontline){
    const node=effectNode(doc,layer,frontline,'piece-frontline-effect','철벽');
    if(frontline.detail==='현재 비활성')node.style.setProperty('opacity','.35');
  }
  const grudge=get('grudge');
  if(grudge)effectNode(doc,layer,grudge,'piece-grudge-effect','원한');
  const counter=get('counterattack-ready');
  if(counter)effectNode(doc,layer,counter,'piece-counterattack-effect','반격 대기');

  // Original grudge losses display the affected movement icons (local piece art).
  const grudgeLossTypes=['rook','bishop','knight','camel'];
  const grudgeLosses=grudgeLossTypes.map(type=>get(`grudge-loss-${type}`)).filter(Boolean);
  if(grudgeLosses.length){
    pieceNode.title=[pieceNode.title,...grudgeLosses.map(effect=>effect.label)].filter(Boolean).join('\n');
  }
  for(const type of grudgeLossTypes){
    const effect=get(`grudge-loss-${type}`);
    if(!effect)continue;
    const node=effectNode(doc,layer,effect,'grudge-loss-badge',effect.label);
    node.dataset.grudgePieceType=type;
    const icon=doc.createElement('span');
    icon.className='grudge-loss-icon';
    icon.setAttribute('aria-hidden','true');
    if(effect.pieceIconUrl)icon.style.setProperty('background-image',`url("${effect.pieceIconUrl}")`);
    node.append(icon);
  }

  // Status effects use the original names and their characteristic visual layers.
  for(const effect of effects){
    const id=effect.id;
    if(['shielded','protection','permanent-protection','sacrifice-protection','last-resistance','coronation-protected','outpost-protected','barrier','frontline','grudge','counterattack-ready',
      'grudge-loss-rook','grudge-loss-bishop','grudge-loss-knight','grudge-loss-camel'].includes(id))continue;
    switch(id){
      case 'nullification':
        svgNode(doc,layer,effect,'piece-status-effect piece-status-nullification','상쇄',[
          {tag:'path',attrs:{d:'M24 29Q8 50 24 71M31 35Q20 50 31 65M76 29Q92 50 76 71M69 35Q80 50 69 65'}}
        ]);break;
      case 'recurrence':
        svgNode(doc,layer,effect,'piece-status-effect piece-status-recurrence','회귀',[
          {tag:'circle',attrs:{cx:50,cy:50,r:37,'stroke-width':1.5}},
          ...Array.from({length:12},(_,index)=>({tag:'path',attrs:{d:'M50 13V17',transform:`rotate(${index*30} 50 50)`}})),
          {tag:'path',attrs:{d:'M50 50L63 24M50 50L62 65','stroke-width':2.5}},
          {tag:'circle',attrs:{cx:50,cy:50,r:2,fill:'currentColor',stroke:'none'}}
        ]);break;
      case 'evasion':
        effectNode(doc,layer,effect,'evasion-badge','회피');break;
      case 'parry':case 'parry-ready':
        effectNode(doc,layer,effect,'parry-effect','패링 준비');break;
      case 'frozen':case 'winter-frozen':{
        effectNode(doc,layer,effect,'frozen-overlay',effect.label);
        const counter=effectCounter(doc,layer,effect,'frozen-count-badge',effect.detail,'빙결');
        setCounterAccessibility(counter,`빙결 ${effect.detail}수 남음`);
        break;
      }
      case 'staked':{
        const remaining=Math.max(0,Number(effect.detail)||0);
        if(remaining>0){
          effectNode(doc,layer,effect,'staked-overlay','말뚝');
          const badge=effectNode(doc,layer,effect,'staked-badge',`말뚝 해제까지 ${remaining}수`);
          badge.textContent=String(Math.min(9,remaining));
        }
        break;
      }
      case 'poison-stun':{
        effectNode(doc,layer,effect,'poison-stun-effect','중독 마비');
        const remaining=Math.max(1,Math.min(9,Number(effect.detail)||1));
        const label=usesOctober27Balance(game)?`독: 다른 아군 이동 ${remaining}회 남음`:`독으로 ${remaining}수 이동 불가`;
        setCounterAccessibility(effectCounter(doc,layer,effect,'poison-stun-count',remaining,'독'),label);
        break;
      }
      case 'severed':
        if(Number(effect.detail)>0){
          effectNode(doc,layer,effect,'severance-aura','절단');
          effectNode(doc,layer,effect,'severance-overlay','절단');
          setCounterAccessibility(effectCounter(doc,layer,effect,'severance-badge',effect.detail,'절단'),'절단');
        }
        break;
      case 'inertia':
        effectNode(doc,layer,effect,'inertia-badge','관성');break;
      case 'frenzy':
        effectNode(doc,layer,effect,'frenzy-badge','광란');break;
      case 'disarmed':
        if(Number(effect.detail)>0)effectNode(doc,layer,effect,'disarm-overlay','무장 해제');
        break;
      case 'manner-no-capture':case 'fresh-no-capture':case 'pawn-storm-no-capture':
        // The source renderer uses the cooling class for temporary capture locks;
        // only explicit captureRestriction metadata receives the ⊘ frenzy badge.
        pieceNode.classList.add('cooling');
        break;
      case 'capture-restriction': {
        const badge=effectNode(doc,layer,effect,'frenzy-badge',effect.label);
        badge.textContent='⊘';
        badge.title=id==='fresh-no-capture'?`${effect.label} · ${effect.detail||'현재 포획 불가'}`:(effect.detail||effect.label);
        badge.setAttribute('aria-label',badge.title);
        break;
      }
      case 'saturation-no-capture': {
        pieceNode.classList.add('saturation-locked');
        effectCounter(doc,layer,effect,'saturation-badge',effect.detail||String(attrs.capturesMade??'3'),'포화, 더 이상 기물을 잡을 수 없음');
        break;
      }
      case 'saturation':
        effectCounter(doc,layer,effect,'saturation-badge',effect.detail||String(attrs.capturesMade??''),'포화 포획 수');break;
      case 'metalized':{
        effectNode(doc,layer,effect,'metal-armor-overlay','금속화');
        const remaining=Math.max(0,Number(effect.detail)||0);
        if(remaining>0){
          const label=usesOctober27Balance(game)?`금속화: 시전자 턴 시작 ${remaining}번 뒤 이동 가능`:`금속화: 내 턴 종료 ${remaining}번 뒤 이동 가능`;
          const badge=effectNode(doc,layer,effect,'metal-cooldown-badge',label);
          const svg=doc.createElementNS('http://www.w3.org/2000/svg','svg');
          svg.setAttribute('viewBox','0 0 32 32');svg.setAttribute('aria-hidden','true');svg.setAttribute('focusable','false');
          const text=doc.createElementNS('http://www.w3.org/2000/svg','text');
          text.setAttribute('x','16');text.setAttribute('y','16');text.setAttribute('dy','.35em');text.setAttribute('text-anchor','middle');
          text.textContent=String(remaining);svg.append(text);badge.append(svg);
        }
        break;
      }
      case 'calling-card':{
        const badge=effectNode(doc,layer,effect,'calling-card-badge','예고장');
        badge.textContent='✉';
        break;
      }
      case 'empty-lunchbox':
        effectNode(doc,layer,effect,'empty-lunchbox-panic-effect','빈 찬합');
        setCounterAccessibility(effectCounter(doc,layer,effect,'empty-lunchbox-count',effect.detail,'빈 찬합'),`빈 찬합 자결까지 ${effect.detail}수`);break;
      case 'poisoned-pawn':{
        const badge=effectNode(doc,layer,effect,'poisoned-pawn-badge','독이 든 폰');
        badge.textContent='☠';
        break;
      }
      case 'chameleon':{
        const node=effectNode(doc,layer,effect,'chameleon-eye','카멜레온');
        effectImage(doc,node,effect.iconUrl,'original-effect-image','');break;
      }
      case 'witch-trial':{
        const node=effectNode(doc,layer,effect,'suspect-badge','마녀 재판');
        effectImage(doc,node,effect.iconUrl,'original-effect-image','');
        setCounterAccessibility(effectCounter(doc,layer,effect,'suspect-count',effect.detail,'의심 대상'),`의심 대상, 남은 ${effect.detail}수`);break;
      }
      case 'basic-training':
      case 'trojan-horse':
        // The source board renderer does not append generic child nodes for
        // these two statuses. Trojan identity is editor-preview-only.
        break;
      case 'submerged':{
        const smoke=effectNode(doc,layer,effect,'submerge-smoke','잠복');
        smoke.setAttribute('aria-hidden','true');
        for(let index=0;index<3;index++)smoke.append(doc.createElement('i'));
        break;
      }
      case 'loyalist':
        effectNode(doc,layer,effect,'loyalist-effect','충신');break;
      case 'explosive':case 'ghost':case 'stealth':case 'chimera':
        // The source client expresses these through .piece state classes and
        // the source CSS pseudo-elements; it does not append separate nodes.
        break;
      case 'wanted': {
        const node=effectNode(doc,layer,effect,'wanted-target-effect','현상 수배');
        node.innerHTML='<svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" aria-hidden="true"><circle cx="50" cy="50" r="29"/><circle cx="50" cy="50" r="21"/><path d="M50 6V24M50 76V94M6 50H24M76 50H94"/></svg>';
        break;
      }
      case 'grappler-bound': {
        const node=effectNode(doc,layer,effect,'grappler-binding-effect','그래플러 속박');
        node.setAttribute('aria-label','속박: 움직일 수 없습니다. 다른 아군 기물이 움직일 경우 해제됩니다.');
        node.innerHTML=ORIGINAL_GRAPPLER_BINDING_SVG;
        break;
      }
      case 'seal-pending':
        {const node=effectNode(doc,layer,effect,'siren-conversion-warning seal-pending-warning','봉인 예정');for(let i=0;i<4;i++){const mark=doc.createElement('i');mark.setAttribute('aria-hidden','true');node.append(mark);}break;}
      case 'regency-heir':{
        const cardState=game?.cardState??game??{};
        const activeRoyal=attrs.regencyHeir===true&&Boolean(cardState.kingDead?.[piece.color]&&cardState.regency?.[piece.color]);
        const node=effectNode(doc,layer,effect,activeRoyal?'regency-king-badge':'regency-badge',activeRoyal?'왕위를 찬탈한 퀸':'왕위 찬탈');
        if(activeRoyal&&piece.color){
          const icon=doc.createElement('span');
          icon.className='regency-king-icon';
          const kingImage=getPieceImageUrl(piece.color,'king');
          if(kingImage)icon.style.setProperty('background-image',`url("${kingImage}")`);
          icon.setAttribute('aria-hidden','true');
          node.append(icon);
        }else node.textContent='R';
        break;
      }
      case 'crown-bearer':
        // The live source adds this icon only when the active crown-rule state
        // is present; renderPieceDisplayOverlays owns that stateful branch.
        break;
      case 'twin-bond':{
        const link=effectNode(doc,layer,effect,'twins-link-effect','쌍둥이로 연결됨');
        link.setAttribute('aria-label','쌍둥이로 연결됨');
        link.append(doc.createElement('i'),doc.createElement('i'));
        break;
      }
      case 'ice-sheet':
        // Affected pieces receive the ice-sheeted class. The countdown badge is
        // rendered on eligible royal pieces from the shared board state below.
        break;
      case 'hit-points':case 'mana':case 'ammo':case 'gold':case 'reaper-souls':case 'necromancy':case 'bribed':case 'vip-invitation':case 'holdout-promotion':case 'baby-bear-growth':case 'beacon-activation':case 'quantum-location':case 'promotion-rush':case 'blood-curse':case 'spy':case 'brutal-knight':case 'quantum':case 'underground-bunker':
        // These are not a generic icon rail in the source site. Their dedicated
        // piece-type / game-state branches are rendered by renderPieceDisplayOverlays.
        break;
      default:
        // Preserve the canonical state and accessible label without inventing a
        // generic badge that the original renderer does not actually display.
        break;
    }
  }

  if(grudgeLosses.length)registerGrudgeLayout(pieceNode);

  // The original state classes now live on the .piece wrapper, so the exact
  // source ::before/::after frames can render without synthetic replacement nodes.
  const currentLabel=square.getAttribute?.('aria-label')??square.attributes?.['aria-label']??'';
  square.setAttribute('aria-label',`${currentLabel} · 효과 ${effects.length}개`);
}

function appendOverlay(doc,square,className,label,text=null){
  const node=doc.createElement('span');
  node.className=className;
  if(text!==null)node.textContent=String(text);
  if(label){node.setAttribute('role','img');node.setAttribute('aria-label',label);node.title=label;}
  square.append(node);
  return node;
}
function imperialStudyBadgePosition(index,total){
  if(index>=9)return {row:2,col:0,overflow:true};
  const rows=total<=1?[[0]]:total<=2?[[0,1].slice(0,total)]:total<=4?[[0,1],[2,3].filter(value=>value<total)]:total<=6?[[0,1,4].filter(value=>value<total),[2,3,5].filter(value=>value<total)]:[[0,1,4],[2,3,5],[6,7,8].filter(value=>value<total)];
  for(let row=0;row<rows.length;row++){
    const column=rows[row].indexOf(index);
    if(column>=0)return {row,col:rows[row].length-1-column,overflow:false};
  }
  return {row:2,col:0,overflow:true};
}
function imperialStudyBadgePositions(count,reserveTopRight=false){
  if(!reserveTopRight)return Array.from({length:count},(_,index)=>imperialStudyBadgePosition(index,count));
  const positions=[],totalSlots=count+1;
  for(let slot=0;positions.length<count&&slot<totalSlots+12;slot++){
    const position=imperialStudyBadgePosition(slot,totalSlots);
    if(!position.overflow&&position.row===0&&position.col===0)continue;
    positions.push(position);
  }
  return positions;
}
function royalAnchorSquare(game,color){
  const board=game?.position?.board??[];
  const identity=game?.pieceIdentity?.board??[];
  const pieces=game?.cardState?.pieces??{};
  const candidates=[];
  const v19Candidates=[];
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identity[row]?.[col]?.instanceId;
    if(!id||!board[row]?.[col])continue;
    const piece=pieces[id];
    if(piece?.color!==color)continue;
    const type=String(piece.typeOverride??piece.baseType??'').replace(/-([a-z])/gu,(_,c)=>c.toUpperCase());
    const attributes={...piece,...(piece.attributes&&typeof piece.attributes==='object'?piece.attributes:{})};
    const activeRegency=attributes.regencyHeir===true&&Boolean(game?.cardState?.kingDead?.[color]&&game?.cardState?.regency?.[color]);
    if(['king','royalKnight','shotgunKing','darkWizard'].includes(type)||attributes.crownRoyal===true||attributes.editorRoyal===true||activeRegency){
      candidates.push({id,row,col,type});
    }
  }
  return candidates.find(item=>item.type==='king')??candidates[0]??null;
}
function crownCountCornerFor(pieceNode){
  const slots=[
    ['bottom-left','.thief-arrest-badge, .frenzy-badge, .prophecy-badge, .holdout-badge, .gold-badge'],
    ['bottom-right','.poison-stun-count, .poisoned-pawn-badge, .ultimatum-badge, .regency-badge, .necromancy-badge, .suspect-count'],
    ['top-left','.calling-card-badge, .severance-badge, .staked-badge, .sacrifice-protection-badge, .turn-badge, .mana-badge']
  ];
  return slots.find(([,selector])=>!pieceNode.querySelector(selector))?.[0]??'left-middle';
}
function renderPieceDisplayOverlays(doc,square,piece,game,flipped,pieceNode=square){
  const overlayTarget=pieceNode;
  const state=piece?.visualState;
  if(!piece||!state)return;
  const attrs=piece.attributes??{};
  for(const className of state.classes??[])pieceNode.classList.add(className);
  // These counters are emitted by the original board renderer, not by a
  // generic effect badge rail.
  if(piece.engineType==='beacon'&&attrs.beaconActivation&&Number.isFinite(Number(attrs.beaconActivation.remaining))){
    const value=Number(attrs.beaconActivation.remaining);
    const badge=appendOverlay(doc,overlayTarget,'frozen-count-badge oct13-beacon-counter',`신호기 승리까지 ${value}수`,value);
  }
  if(Number(attrs.blockadeRemaining)>0){
    const value=Number(attrs.blockadeRemaining);
    appendOverlay(doc,overlayTarget,'frozen-count-badge oct13-blockade-counter',`봉쇄 유지 ${value}수`,value);
  }
  if(state.classes?.includes('rolling')){
    pieceNode.style.setProperty('--log-rotate',`${state.logRotation}deg`);
    if(state.logDirection){
      const dr=Math.sign(Number(state.logDirection.dr)||0),dc=Math.sign(Number(state.logDirection.dc)||0);
      if(dr||dc){
        const indicator=appendOverlay(doc,overlayTarget,'log-direction-indicator','통나무 진행 방향');
        const orientedDr=flipped&&dr?-dr:dr,orientedDc=flipped&&dc?-dc:dc;
        indicator.style.setProperty('--log-direction-x',`${50+orientedDc*37}%`);
        indicator.style.setProperty('--log-direction-y',`${50+orientedDr*37}%`);
        indicator.style.setProperty('--log-direction-angle',`${Math.atan2(orientedDr,orientedDc)*180/Math.PI}deg`);
      }
    }
  }
  if(state.facing){square.dataset.pieceFacing=state.facing;pieceNode.classList.add(`facing-${state.facing}`);}

  for(const overlay of state.overlays??[]){
    switch(overlay.kind){
      case 'exhaustion':
        appendOverlay(doc,overlayTarget,'exhaustion-effect',overlay.label);
        break;
      case 'dice-lock':
        appendOverlay(doc,overlayTarget,'dice-lock-badge','주사위 봉인');
        break;
      case 'magic-girl-awakening':{
        const awakening=appendOverlay(doc,overlayTarget,'magic-girl-awakening-effect',null);
        awakening.setAttribute('aria-hidden','true');
        break;
      }
      case 'siren-warning':{
        const warning=appendOverlay(doc,overlayTarget,'siren-conversion-warning',overlay.label);
        for(let index=0;index<4;index++)warning.append(doc.createElement('i'));
        break;
      }
      case 'field-promotion-capture':
        appendOverlay(doc,overlayTarget,'saturation-badge field-promotion-capture-badge',overlay.label,'★');
        break;
      case 'reaper-souls':
        appendOverlay(doc,overlayTarget,'turn-badge reaper-soul-count',overlay.label,overlay.value);
        break;
      case 'necromancy-count':
        appendOverlay(doc,overlayTarget,'necromancy-badge',overlay.label,overlay.value);
        break;
      case 'bribed-count':
        appendOverlay(doc,overlayTarget,'turn-badge bribed-count-badge',overlay.label,overlay.value);
        break;
      case 'merchant-gold':
        appendOverlay(doc,overlayTarget,'gold-badge',overlay.label,overlay.value);
        break;
      case 'wizard-mana':
        appendOverlay(doc,overlayTarget,'mana-badge',overlay.label,overlay.value);
        break;
      case 'locust-jump': {
        const badge=appendOverlay(doc,overlayTarget,'feudal-badge locust-jump-badge',overlay.label);
        const image=getPieceImageUrl(piece.color,'grasshopper');
        if(image)badge.style.setProperty('background-image',`url("${image}")`);
        break;
      }
      case 'rocket-jump': {
        const badge=appendOverlay(doc,overlayTarget,'feudal-badge locust-jump-badge',overlay.label);
        const image=getPieceImageUrl(piece.color,'amazon');
        if(image){const art=doc.createElement('img');art.src=image;art.alt='';art.setAttribute('aria-hidden','true');badge.append(art);}
        break;
      }
      case 'calling-card':
        appendOverlay(doc,overlayTarget,'calling-card-badge',overlay.label,'✉');
        break;
      case 'basic-training': {
        const badge=appendOverlay(doc,overlayTarget,'basic-training-badge',overlay.label);
        const pawnImage=getPieceImageUrl(piece.color,'pawn');
        if(pawnImage)badge.style.setProperty('background-image',`url("${pawnImage}")`);
        break;
      }
      case 'empty-lunchbox-count':
        appendOverlay(doc,overlayTarget,'empty-lunchbox-count',overlay.label,overlay.value);
        break;
      case 'poison-stun-count':
        appendOverlay(doc,overlayTarget,'poison-stun-count',overlay.label,overlay.value);
        break;
      case 'holdout-count':
        appendOverlay(doc,overlayTarget,'holdout-badge',overlay.label,overlay.value);
        break;
      case 'bear-retaliations':
        appendOverlay(doc,overlayTarget,'turn-badge bear-retaliations-badge',overlay.label,overlay.value);
        break;
      case 'wizard-protection':
        appendOverlay(doc,overlayTarget,'sacrifice-protection-badge wizard-protection-badge',overlay.label,overlay.value);
        break;
      case 'last-resistance':
        appendOverlay(doc,overlayTarget,'sacrifice-protection-badge last-resistance-badge',overlay.label,overlay.value);
        break;
      case 'sacrifice-protection-count':
        appendOverlay(doc,overlayTarget,'sacrifice-protection-badge',overlay.label,overlay.value);
        break;
      case 'metal-cooldown':
        appendOverlay(doc,overlayTarget,'metal-cooldown-badge',overlay.label,overlay.value);
        break;
      case 'ice-sheet-king-count':
        appendOverlay(doc,overlayTarget,'ice-sheet-badge ice-sheet-king-badge',overlay.label,overlay.value);
        break;
      case 'bombardment-countdown':
        appendOverlay(doc,overlayTarget,'ice-sheet-badge bombardment-countdown-badge',overlay.label,overlay.value);
        break;
      case 'armistice-countdown':
        appendOverlay(doc,overlayTarget,'armistice-king-badge',overlay.label,overlay.value);
        break;
      case 'gale-countdown':
        appendOverlay(doc,overlayTarget,'gale-king-badge',overlay.label,overlay.value);
        break;
      case 'socialism-countdown':
        appendOverlay(doc,overlayTarget,'armistice-king-badge socialism-king-badge',overlay.label,overlay.value);
        break;
      case 'blood-veil-countdown':
        appendOverlay(doc,overlayTarget,'armistice-king-badge blood-veil-countdown-badge',overlay.label,overlay.value);
        break;
      case 'royal-command-countdown':
        appendOverlay(doc,overlayTarget,'royal-command-badge',overlay.label,overlay.value);
        break;
      case 'pawn-reverse-countdown':
        appendOverlay(doc,overlayTarget,'royal-command-badge reverse-pawns-king-badge',overlay.label,overlay.value);
        break;
      case 'ultimatum-countdown':
        appendOverlay(doc,overlayTarget,'ultimatum-badge',overlay.label,overlay.value);
        break;
      case 'prophecy-countdown':
        appendOverlay(doc,overlayTarget,'prophecy-badge',overlay.label,overlay.value);
        break;
      case 'trickster-movement':
      case 'parrot-movement':
      case 'horse-riding':
      case 'imperial-study': {
        const className=overlay.kind==='trickster-movement'?'feudal-badge trickster-movement-badge':overlay.kind==='parrot-movement'?'feudal-badge parrot-movement-badge':overlay.kind==='horse-riding'?'horse-riding-badge':'imperial-study-badge';
        const badge=appendOverlay(doc,overlayTarget,className,overlay.label);
        const image=getPieceImageUrl(piece.color,overlay.pieceType);
        if(image){badge.style.setProperty('background-image',`url("${image}")`);}
        if(overlay.kind==='imperial-study'){badge.style.setProperty('--imperial-row',String(overlay.row));badge.style.setProperty('--imperial-col',String(overlay.col));badge.style.setProperty('--imperial-index',String(overlay.index));}
        break;
      }
      default: break;
    }
  }

  // Original piece-specific state badges.
  const type=String(piece.engineType??piece.baseType??piece.type).replace(/-([a-z])/gu,(_,c)=>c.toUpperCase());
  if(type==='pawn'&&attrs.vipInvitation){
    const turnsTaken=game?.cardState?.turnsTaken??game?.turnsTaken??{};
    const triggerTurn=Number(attrs.vipInvitation.triggerTurn)||0;
    const remaining=Math.max(1,Math.min(3,triggerTurn-(Number(turnsTaken[piece.color])||0)));
    appendOverlay(doc,overlayTarget,'turn-badge vip-invitation-badge',`귀빈 초대 ${remaining}수 남음`,remaining);
  }
  if(type==='babyBear'){
    let remaining=Number(attrs.babyBearRemaining);
    if(!Number.isFinite(remaining)){
      const shared=game?.cardState?.turnsTaken??game?.turnsTaken??{};
      const sharedTurn=Math.min(Number(shared.white)||0,Number(shared.black)||0);
      if(Number.isFinite(Number(attrs.babyBearGrowAtTurn)))remaining=Number(attrs.babyBearGrowAtTurn)-sharedTurn;
      else if(Number.isFinite(Number(attrs.babyBearGrowAtMove)))remaining=Math.ceil((Number(attrs.babyBearGrowAtMove)-Number(game?.moveCount??0))/2);
    }
    if(Number.isFinite(remaining)&&remaining>0)appendOverlay(doc,overlayTarget,'turn-badge baby-bear-growth-badge',`아기 곰 성장까지 ${Math.ceil(remaining)}수`,Math.ceil(remaining));
  }
  if(piece.color==='white'||piece.color==='black'){
    const global=game?.cardState?.effects?.global??[];
    const resurrection=global.filter(effect=>effect?.kind==='undead-resurrection'&&effect.attributes?.color===piece.color);
    const anchor=royalAnchorSquare(game,piece.color);
    if(anchor?.id===piece.instanceId&&resurrection.length){
      const moveCount=Number(game?.moveCount??Math.max(0,(Number(game?.position?.fullmoveNumber??1)-1)*2+(game?.position?.turn==='black'?1:0)));
      const due=resurrection.map(effect=>Number(effect.attributes?.duePly)-moveCount).filter(value=>Number.isFinite(value)&&value>0);
      if(due.length){const remaining=Math.ceil(Math.min(...due)/2);appendOverlay(doc,overlayTarget,'turn-badge undead-resurrection-badge',`언데드 부활까지 ${remaining}수`,remaining);}
    }
  }
  if(attrs.crownBearer===true){
    const crown=game?.cardState?.effects?.global?.find(effect=>effect?.kind==='crown-rule'&&!effect.attributes?.removed&&(effect.attributes?.holderId===piece.instanceId||(attrs.crownTokenIds??[]).includes(effect.id)));
    const held=Math.max(0,Number(crown?.attributes?.heldMoves?.[piece.color]??crown?.attributes?.[`${piece.color}HeldMoves`])||0);
    const countdown=Boolean(game?.cardState?.october27Balance===true||game?.cardState?.october27BalancePolicy===1||game?.cardState?.profile?.catalogHash==='eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8');
    const value=countdown?Math.max(0,10-held):held;
    if(type!=='crown'){
      const badge=appendOverlay(doc,overlayTarget,'crown-bearer-badge',countdown?`왕관 카운트다운 ${value}`:`왕관 보유 ${value}/10수`);
      const icon=getPieceImageUrl('neutral','crown');
      if(icon)badge.style.setProperty('background-image',`url("${icon}")`);
    }
    appendOverlay(doc,overlayTarget,`crown-bearer-count crown-count-${crownCountCornerFor(pieceNode)}`,countdown?`왕관 카운트다운 ${value}`:`왕관 보유 ${value}/10수`,value);
  }
  if(type==='bishop'){
    const infiltration=(game?.cardState?.effects?.colors?.[piece.color]??[]).find(effect=>effect?.kind==='bishop-infiltration');
    const remaining=Math.max(0,Number(infiltration?.attributes?.remaining)||0);
    if(remaining>0)appendOverlay(doc,overlayTarget,'turn-badge ghillie-suit-badge',`길리 슈트 ${remaining}수 남음`,remaining);
  }

  const turnsTaken=game?.cardState?.turnsTaken??game?.turnsTaken??{};
  const ownTurns=Math.max(0,Number(turnsTaken[piece.color])||0);
  const sharedTurns=Math.min(Math.max(0,Number(turnsTaken.white)||0),Math.max(0,Number(turnsTaken.black)||0));
  const hasEffect=(...ids)=>(piece.effects??[]).some(effect=>ids.includes(effect.id));
  if(attrs.callingCard&&!hasEffect('calling-card'))appendOverlay(doc,overlayTarget,'calling-card-badge','예고장 표적','✉');
  if(attrs.emptyLunchbox&&!hasEffect('empty-lunchbox')){
    const object=typeof attrs.emptyLunchbox==='object'?attrs.emptyLunchbox:{};
    const raw=Number.isFinite(Number(object.remaining))?Number(object.remaining):Number(object.deadlineTurn)-ownTurns;
    const remaining=Math.max(0,Math.min(9,Number.isFinite(raw)?Math.floor(raw):0));
    const badge=appendOverlay(doc,overlayTarget,'empty-lunchbox-count',`빈 찬합 자결까지 ${remaining}수`,remaining);
    badge?.setAttribute('aria-label',`빈 찬합 자결까지 ${remaining}수`);
  }
  if(Number(attrs.poisonStunTurns)>0&&!hasEffect('poison-stun')){
    const remaining=Math.max(1,Math.min(9,Math.floor(Number(attrs.poisonStunTurns))));
    const label=usesOctober27Balance(game)?`독: 다른 아군 이동 ${remaining}회 남음`:`독으로 ${remaining}수 이동 불가`;
    const badge=appendOverlay(doc,overlayTarget,'poison-stun-count',label,remaining);
    badge?.setAttribute('aria-label',label);
  }
  if(type==='pawn'&&attrs.holdoutPromotion){
    const holdout=typeof attrs.holdoutPromotion==='object'?attrs.holdoutPromotion:{};
    const readyTurn=Number(holdout.readyTurn??attrs.holdoutReadyTurn);
    const readyMove=Number(holdout.readyMove??attrs.holdoutDuePly);
    const remaining=Number.isFinite(readyTurn)?Math.max(0,readyTurn-sharedTurns):Number.isFinite(readyMove)?Math.max(0,Math.ceil((readyMove-Number(game?.moveCount??0))/2)):0;
    if(remaining>0)appendOverlay(doc,overlayTarget,'holdout-badge',`존버 프로모션까지 ${remaining}수`,Math.min(99,remaining));
  }
  if(['bear','hedgehog'].includes(type)&&Number(attrs.bearRetaliationsRemaining)>0){
    const remaining=Math.max(1,Math.min(type==='bear'?2:3,Math.floor(Number(attrs.bearRetaliationsRemaining))));
    appendOverlay(doc,overlayTarget,'bear-retaliations-badge',`${type==='bear'?'곰':'고슴도치'} 역습 ${remaining}회 남음`,remaining);
  }
  if(Number(attrs.wizardProtection?.remaining)>0)appendOverlay(doc,overlayTarget,'wizard-protection',`마법사 보호 ${attrs.wizardProtection.remaining}`,Math.min(9,Math.floor(Number(attrs.wizardProtection.remaining))));
  if(Number(attrs.lastResistance?.remaining??attrs.lastResistanceRemaining)>0)appendOverlay(doc,overlayTarget,'last-resistance',`마지막 저항 ${attrs.lastResistance?.remaining??attrs.lastResistanceRemaining}`,Math.min(9,Math.floor(Number(attrs.lastResistance?.remaining??attrs.lastResistanceRemaining))));
  if(Number(attrs.sacrificeProtection?.remaining??attrs.sacrificeProtectionRemaining)>0)appendOverlay(doc,overlayTarget,'sacrifice-protection-badge',`희생 보호 ${attrs.sacrificeProtection?.remaining??attrs.sacrificeProtectionRemaining}`,Math.min(9,Math.floor(Number(attrs.sacrificeProtection?.remaining??attrs.sacrificeProtectionRemaining))));
  if(Number(attrs.metalCooldown)>0&&!hasEffect('metalized'))appendOverlay(doc,overlayTarget,'metal-cooldown',`금속화 재사용 대기 ${attrs.metalCooldown}`,Math.min(9,Math.floor(Number(attrs.metalCooldown))));

  // State-level countdowns are shown only on the same recipients as the original renderer.
  const global=game?.cardState?.effects?.global??[];
  const royalTypes=new Set(['king','royalKnight','shotgunKing','darkWizard','merchant','timeTraveler','vampireLord']);
  const cardState=game?.cardState??game??{};
  const isRoyal=royalTypes.has(type)||attrs.crownRoyal===true||attrs.editorRoyal===true||
    attrs.regencyHeir===true&&Boolean(cardState.kingDead?.[piece.color]&&cardState.regency?.[piece.color]);
  const isKingAugmentRecipient=['king','royalKnight','shotgunKing','darkWizard'].includes(type)||attrs.crownRoyal===true||attrs.editorRoyal===true||
    attrs.regencyHeir===true&&Boolean(cardState.kingDead?.[piece.color]&&cardState.regency?.[piece.color]);
  // The source board renderer puts the opponent's penta-check progress around
  // each royal-recipient square. V19's board projection already exposes both
  // october13Cards and pentaCheck; do not infer this from a generic check mark.
  if(isKingAugmentRecipient&&piece.color){
    const actor=piece.color==='white'?'black':'white';
    const pentaEffect=(cardState.effects?.colors?.[actor]??[]).find(effect=>effect?.kind==='penta-check');
    const rawCount=game?.pentaCheck?.[actor]??pentaEffect?.attributes?.count;
    if(pentaEffect&&Number.isFinite(rawCount)){
      const count=Math.max(0,Math.min(5,Math.floor(rawCount)));
      const marker=doc.createElement('span');
      marker.className='oct13-progress oct13-penta-progress';
      const label=`펜타 체크 ${count}/5`;
      marker.setAttribute('role','img');
      marker.setAttribute('aria-label',label);
      marker.title=label;
      const svg=doc.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','-3 -4 106 106');
      svg.setAttribute('aria-hidden','true');
      const arc=doc.createElementNS('http://www.w3.org/2000/svg','path');
      arc.classList.add('penta-arc');
      arc.setAttribute('d','M8 44A42 38 0 0 1 92 44');
      svg.append(arc);
      for(const [index,[cx,cy]] of [[8,44],[20.3,17.1],[50,6],[79.7,17.1],[92,44]].entries()){
        const dot=doc.createElementNS('http://www.w3.org/2000/svg','circle');
        dot.classList.add(index<count?'filled':'empty');
        dot.setAttribute('cx',String(cx));
        dot.setAttribute('cy',String(cy));
        dot.setAttribute('r','8.5');
        svg.append(dot);
      }
      marker.append(svg);
      overlayTarget.append(marker);
    }
  }
  if(isRoyal&&piece.color){
    const pendingIce=[];
    const pieces=cardState.pieces??{};
    const identity=game?.pieceIdentity?.board??[];
    const iceTargets=new Set(['magicGirl','berserker','trickster','brutus','bigBishop','rook','bishop','queen','bear','amazon','cardinal','hook','windmill','windmillBishop','windmillRook','bigRook','jester','idol','chancellor','archbishop','grappler','revolvingDoor']);
    for(let row=0;row<8;row++)for(let col=0;col<8;col++){
      const id=identity[row]?.[col]?.instanceId;
      const other=pieces[id];
      const otherAttrs=other&&typeof other==='object'?{...other,...(other.attributes&&typeof other.attributes==='object'?other.attributes:{})}:{};
      if(other?.color!==piece.color||!otherAttrs.iceSheet)continue;
      const rawType=other.typeOverride??other.baseType??other.type??'';
      const targetType=typeof rawType==='object'&&rawType?(rawType.type??rawType.id??rawType.name??''):rawType;
      const normalizedTargetType=String(targetType).replace(/-([a-z])/gu,(_,c)=>c.toUpperCase());
      if(iceTargets.has(normalizedTargetType)){
        const remain=Number(otherAttrs.iceSheet?.remaining)||0;if(remain>0)pendingIce.push(remain);
      }
    }
    if(pendingIce.length){
      const value=Math.max(1,Math.min(9,Math.max(...pendingIce)));
      appendOverlay(doc,overlayTarget,'ice-sheet-badge ice-sheet-king-badge','빙판',value);
    }
    const pendingBombardments=cardState.pendingBombardments??game?.pendingBombardments??global.filter(item=>item?.kind==='pending-bombardment').map(item=>item.attributes??{});
    pendingBombardments.filter(item=>item?.by===piece.color).forEach((item,index)=>{
      const remaining=Math.max(1,Number(item.remaining??1));
      const badge=appendOverlay(doc,overlayTarget,'ice-sheet-badge bombardment-countdown-badge',`폭격 ${String.fromCharCode(97+Number(item.col??0))}파일: ${remaining}수`,remaining);
      badge.style.setProperty('--bombardment-index',String(index));
    });
    const armisticeState=cardState.armistice??game?.armistice??global.find(effect=>effect?.kind==='armistice')?.attributes;
    const armisticeRemaining=Math.max(0,Math.floor(Number(armisticeState?.remaining??armisticeState)||0));
    if(armisticeRemaining){
      const value=Math.max(1,Math.min(9,armisticeRemaining));
      appendOverlay(doc,overlayTarget,'armistice-king-badge',`휴전 ${value}수 남음`,value);
    }
    const turnsTakenState=cardState.turnsTaken??game?.turnsTaken??{};
    const pendingGales=cardState.pendingGales??game?.pendingGales??global.filter(effect=>effect?.kind==='gale').map(effect=>({color:effect.attributes?.owner,...effect.attributes}));
    const galeRemaining=pendingGales.map(entry=>Number.isFinite(Number(entry?.remainingOwnTurns??entry?.remaining))
      ?Math.max(0,Math.floor(Number(entry.remainingOwnTurns??entry.remaining)))
      :Math.max(0,(Number(entry?.triggerTurn)||0)-(Number(turnsTakenState?.[entry?.color])||0))).filter(value=>value>0);
    if(galeRemaining.length){
      const value=Math.max(1,Math.min(9,Math.min(...galeRemaining)));
      appendOverlay(doc,overlayTarget,'gale-king-badge',`강풍 ${value}수 남음`,value);
    }
    const socialism=game?.cardState?.socialism?.[piece.color]??game?.socialism?.[piece.color];
    if(isKingAugmentRecipient&&Number(socialism)>0)appendOverlay(doc,overlayTarget,'armistice-king-badge socialism-king-badge',`사회주의 카운트다운 ${socialism}`,Math.min(9,Number(socialism)));
    if(type==='vampireLord'&&cardState.profile?.catalogHash==='eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8'&&Number((cardState.campaign??game?.campaign)?.bloodMoon?.veilRemaining)>0)appendOverlay(doc,overlayTarget,'armistice-king-badge blood-veil-countdown-badge',`핏빛 망토 카운트다운 ${(cardState.campaign??game?.campaign).bloodMoon.veilRemaining}`,(cardState.campaign??game?.campaign).bloodMoon.veilRemaining);
    const royalCommand=cardState.royalCommand?.[piece.color]??game?.royalCommand?.[piece.color];
    const activeCommandTurn=Math.max(0,Math.floor(Number(royalCommand?.activeTurn)||0));
    const expiresCommandTurn=Number(royalCommand?.expiresTurn);
    const commandTurns=Math.max(0,Math.floor(Number(turnsTakenState?.[piece.color])||0));
    const royalCommandRemaining=Number.isFinite(expiresCommandTurn)&&expiresCommandTurn>activeCommandTurn
      ?Math.max(0,expiresCommandTurn-Math.max(commandTurns,activeCommandTurn))
      :Math.max(0,Number(royalCommand?.remaining??royalCommand?.remainingMoves)||0);
    if(isKingAugmentRecipient&&royalCommandRemaining)appendOverlay(doc,overlayTarget,'royal-command-badge',`왕명 ${royalCommandRemaining}수 남음`,Math.min(9,royalCommandRemaining));
    const pawnReverse=cardState.effects?.pawnReverse?.[piece.color]??game?.effects?.pawnReverse?.[piece.color];
    if(isKingAugmentRecipient&&Number(pawnReverse)>0)appendOverlay(doc,overlayTarget,'pawn-reverse-countdown',`폰 방향 반전 ${pawnReverse}회 남음`,Math.min(9,Number(pawnReverse)));
    const ultimatumState=cardState.ultimatum??game?.ultimatum??global.find(effect=>effect?.kind==='ultimatum')?.attributes;
    if(ultimatumState&&(isKingAugmentRecipient||type==='merchant')){
      const halfTurns=Number(ultimatumState.remainingHalfTurns);
      const expiresFullMove=Number(ultimatumState.expiresFullMove);
      const fullMove=Number(game?.position?.fullmoveNumber??game?.fullMove??1)||1;
      const remaining=Number.isSafeInteger(halfTurns)?Math.max(0,Math.min(4,Math.ceil(halfTurns/2))):Number.isFinite(expiresFullMove)?Math.max(0,Math.min(4,expiresFullMove-fullMove)):Math.max(0,Math.min(4,Number(ultimatumState.remaining)||0));
      if(remaining&&!((ultimatumState.movedIds??ultimatumState.moved??[]).includes(piece.instanceId)))appendOverlay(doc,overlayTarget,'ultimatum-badge',`최후 통첩 ${remaining}수`,remaining);
    }
    const prophecy=cardState.prophecy?.[piece.color]??game?.prophecy?.[piece.color];
    const prophecyRemaining=Math.max(0,Number(prophecy?.remainingHalfTurns)>0?Math.ceil(Number(prophecy.remainingHalfTurns)/2):Number(prophecy?.remaining)||0);
    if(isKingAugmentRecipient&&prophecyRemaining)appendOverlay(doc,overlayTarget,'prophecy-badge',`종전 ${prophecyRemaining}수`,Math.min(3,prophecyRemaining));
  }
  if(type==='trickster'){
    const movement=attrs.tricksterMoveType;
    if(movement){const display=movement==='alibaba'?'eagle':movement;const imageType=display==='windmill'?(attrs.windmillMode==='rook'?'windmillRook':'windmillBishop'):display;const image=getPieceImageUrl(piece.color,imageType);const badge=appendOverlay(doc,overlayTarget,'feudal-badge trickster-movement-badge',`현재 행마: ${display}`);if(image)badge.style.setProperty('background-image',`url("${image}")`);}
  }
  const abilityValues=Array.isArray(attrs.abilities)?attrs.abilities:Object.entries(attrs.abilities??{}).filter(([,enabled])=>enabled===true).map(([name])=>name);
  const hasAbility=(name)=>type===name||abilityValues.includes(name);
  if(hasAbility('parrot')||hasAbility('medium')){
    const medium=hasAbility('medium');
    const movement=medium
      ?global.find(effect=>effect?.kind==='medium-last-capture')?.attributes?.movement
      :(game?.cardState?.effects?.colors?.[piece.color]??[]).find(effect=>effect?.kind==='internal-last-movement')?.attributes?.movement;
    const rawType=String(movement?.type??'');
    const display=rawType==='alibaba'?'eagle':rawType==='windmill'?(movement.windmillMode==='rook'?'windmillRook':'windmillBishop'):rawType;
    const label=medium
      ?(rawType?`최근 잡힌 기물: ${rawType} · 현재 행마: ${display}`:'잡힌 기물 없음 · 무덤 이동 불가')
      :(rawType?`최근 아군 이동: ${rawType} · 현재 행마: ${display}`:'최근 아군 이동 기록 없음 · 앵무새 이동 불가');
    const node=appendOverlay(doc,overlayTarget,'feudal-badge parrot-movement-badge',label);
    const image=display?getPieceImageUrl(piece.color,display):null;
    if(image)node.style.setProperty('background-image',`url("${image}")`);
    else node.textContent='–';
  }
  const contracts=cardState.feudalContracts??game?.feudalContracts??[];
  const contract=contracts.find(entry=>entry?.id===attrs.feudalContractId&&entry?.pawnId===piece.instanceId);
  if(contract?.guardianId){
    const identity=game?.pieceIdentity?.board??[];
    const pieces=cardState.pieces??{};
    let guardian=null;
    for(let row=0;row<8&&!guardian;row++)for(let col=0;col<8&&!guardian;col++){
      if(identity[row]?.[col]?.instanceId===contract.guardianId&&game?.position?.board?.[row]?.[col])guardian=pieces[contract.guardianId];
    }
    if(guardian){
      const guardianType=guardian.typeOverride??guardian.baseType??guardian.type;
      const normalizedGuardianType=typeof guardianType==='object'&&guardianType?(guardianType.type??guardianType.id??guardianType.name):guardianType;
      const image=getPieceImageUrl(guardian.color,String(normalizedGuardianType??''));
      if(image){const badge=appendOverlay(doc,overlayTarget,'feudal-badge feudal-guardian-badge',`계약 기물: ${normalizedGuardianType}`);badge.style.setProperty('background-image',`url("${image}")`);}
    }
  }
  const horseRiding=Boolean(cardState.kingKnight?.[piece.color]??game?.kingKnight?.[piece.color]);
  if(horseRiding&&isKingAugmentRecipient){const node=appendOverlay(doc,overlayTarget,'horse-riding-badge','horse riding: knight');const image=getPieceImageUrl(piece.color,'knight');if(image)node.style.setProperty('background-image',`url("${image}")`);}
  const imperialActive=Boolean(cardState.imperialStudies?.[piece.color]??game?.imperialStudies?.[piece.color]);
  if(isKingAugmentRecipient&&imperialActive&&Array.isArray(attrs.imperialMoves)){
    const learned=[...new Set(attrs.imperialMoves.map(String).filter(Boolean))].filter(type=>!['king','trickster','parrot','medium'].includes(type));
    const positions=imperialStudyBadgePositions(learned.length,horseRiding);
    learned.forEach((learnedType,index)=>{
      const display=learnedType==='windmill'?(attrs.windmillMode==='rook'?'windmillRook':'windmillBishop'):learnedType;
      const image=getPieceImageUrl(piece.color,display);
      const node=appendOverlay(doc,overlayTarget,'imperial-study-badge',`제왕학: ${learnedType}`,null);
      if(image)node.style.setProperty('background-image',`url("${image}")`);
      const position=positions[index]??imperialStudyBadgePosition(index,learned.length);
      if(position.overflow)node.classList.add('imperial-study-overflow');
      node.style.setProperty('--imperial-row',String(position.row));
      node.style.setProperty('--imperial-col',String(position.col));
      node.style.setProperty('--imperial-index',String(Math.max(0,index-9)));
      node.style.setProperty('z-index',String(7+Math.min(index,11)));
    });
  }

  const hpTypes=new Set(['bigRook','bigBishop','colossus','shotgunKing']);
  const rawHp=Number(attrs.hp),rawMaxHp=Number(attrs.maxHp);
  const maxHp=Math.max(1,Number.isFinite(rawMaxHp)&&rawMaxHp>0?rawMaxHp:Number.isFinite(rawHp)&&rawHp>0?rawHp:1);
  const hp=Number.isFinite(rawHp)?Math.max(0,Math.min(maxHp,rawHp)):maxHp;
  const isBunkerKingRecipient=['king','royalKnight','shotgunKing','darkWizard'].includes(type)||attrs.crownRoyal===true||attrs.editorRoyal===true||attrs.regencyHeir===true;
  const hasUndergroundStatus=(piece.effects??[]).some(effect=>effect.id==='underground-bunker');
  const isUndergroundRoyal=Boolean((attrs.undergroundBunker||hasUndergroundStatus)&&isBunkerKingRecipient&&Number.isFinite(rawHp));
  const fractured=(Array.isArray(attrs.largeMissingCells)&&attrs.largeMissingCells.length>0)||Boolean(attrs.largeBodyFracture)||Boolean(game?.cardState?.profile?.catalogHash&&['eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8'].includes(game.cardState.profile.catalogHash));
  const colossusCore=Array.isArray(attrs.colossusCoreIds)||attrs.colossusInvincible===true||Boolean(game?.cardState?.profile?.colossusCorePolicy);
  const isHpPiece=(hpTypes.has(type)&&!(fractured&&(type==='bigRook'||type==='bigBishop'))&&!(type==='colossus'&&colossusCore))||isUndergroundRoyal;
  if(isHpPiece&&(attrs.hp!==undefined||attrs.maxHp!==undefined)){
    const bar=appendOverlay(doc,overlayTarget,'hp-bar',`생명력 ${hp}/${maxHp}`);
    const fill=doc.createElement('span');fill.style.setProperty('width',`${Math.max(0,Math.min(1,hp/maxHp))*100}%`);bar.append(fill);
    bar.append(textNode(doc,'b',String(hp)));
  }
}
function renderExpansionSquareOverlay(doc,square,game,row,col,{viewerColor='white',flipped=false}={}){
  const overlayTarget=square;
  const marks=resolveExpansionSquareEffects(game,row,col,{viewerColor,flipped});
  for(const mark of marks){
    if(mark.kind==='highway'){
      square.classList.add('highway-connected');
      const network=appendOverlay(doc,overlayTarget,'highway-network','고속도로');
      const center=doc.createElement('i');center.className='highway-center';network.append(center);
      for(const direction of mark.directions??[]){const arm=doc.createElement('i');arm.className=`highway-arm ${direction}`;network.append(arm);}
      continue;
    }
    if(mark.kind==='revolving-door'){
      const marker=appendOverlay(doc,overlayTarget,'conveyor-marker revolving-door-marker',mark.label);
      marker.style.setProperty('--rotation',`${mark.rotation}deg`);
      continue;
    }
    appendOverlay(doc,overlayTarget,`expansion-square-effect expansion-${mark.kind}`,mark.label,mark.text);
  }
}

function installationIsActive(item){
  if(!item)return false;
  const statuses=Array.isArray(item.statuses)?item.statuses:[];
  return !statuses.some(status=>['inactive','removed','destroyed','expired'].includes(status)) &&
    (statuses.length===0||statuses.includes('active'));
}
function activeWallInstallations(value){
  if(!Array.isArray(value))return [];
  return value.filter(item=>item?.kind==='wall'&&installationIsActive(item));
}

function renderBoardInstallations(doc,square,installations){
  const active=(Array.isArray(installations)?installations:[]).filter(installationIsActive);
  const walls=active.filter(item=>item.kind==='wall');
  if(walls.length){
    square.classList.add('has-barricade-installation');
    const existing=square.getAttribute?.('aria-label')??'';
    square.setAttribute('aria-label',[existing,`바리케이드 엄폐물 ${walls.length}개`].filter(Boolean).join(' · '));
    for(let index=0;index<walls.length;index++){
      const installation=walls[index];
      const direction=installation.attributes?.direction??installation.direction??'horizontal';
      const orientation=direction==='vertical'?'vertical':'horizontal';
      const node=doc.createElement('span');
      node.className='blocker';
      node.dataset.installationKind='wall';
      node.dataset.installationDirection=orientation;
      node.dataset.installationIndex=String(index);
      if(installation.installationId)node.dataset.installationId=String(installation.installationId);
      if(installation.sourceCardInstanceId)node.dataset.sourceCardInstanceId=String(installation.sourceCardInstanceId);
      node.setAttribute('role','img');
      node.setAttribute('aria-label','엄폐물');
      node.title=`바리케이드 · ${orientation==='horizontal'?'가로':'세로'} 엄폐물`;
      node.style.setProperty('--barricade-index',String(index));
      square.append(node);
    }
  }
  // V19 installations that occupy a square are rendered as source piece tokens,
  // not as card artwork or generic status badges.
  for(const installation of active.filter(item=>['scarecrow','football','monster'].includes(item.kind))){
    const owner=installation.owner==='white'||installation.owner==='black'?installation.owner:'neutral';
    const type=installation.kind;
    const imageUrl=type==='football'?getPieceImageUrl('neutral','football'):getPieceImageUrl(owner,type);
    const wrap=doc.createElement('span');
    wrap.className=`piece installation-piece ${type}${type==='football'?' football':''}`;
    wrap.dataset.installationKind=type;
    if(installation.installationId)wrap.dataset.installationId=String(installation.installationId);
    if(installation.sourceCardInstanceId)wrap.dataset.sourceCardInstanceId=String(installation.sourceCardInstanceId);
    wrap.setAttribute('role','img');
    wrap.setAttribute('aria-label',type==='football'?'축구공 장애물':type==='monster'?'괴물 장애물':'허수아비 장애물');
    const token=doc.createElement('img');token.className=`piece-token${type==='football'?' football-token':''}`;
    token.alt='';token.setAttribute('aria-hidden','true');
    if(imageUrl)token.src=imageUrl;
    wrap.append(token);square.append(wrap);
  }
}


function canonicalPieceType(piece){
  const raw=piece?.typeOverride??piece?.baseType??piece?.type;
  const value=raw&&typeof raw==='object'?(raw.type??raw.id??raw.name):raw;
  return typeof value==='string'?value.replace(/-([a-z])/gu,(_,letter)=>letter.toUpperCase()):'';
}
function pieceHasVisualAbility(piece,ability){
  const attrs={...piece,...(piece?.attributes&&typeof piece.attributes==='object'?piece.attributes:{})};
  const abilities=Array.isArray(attrs.abilities)?attrs.abilities:Object.entries(attrs.abilities??{}).filter(([,enabled])=>enabled===true).map(([name])=>name);
  return canonicalPieceType(piece)===ability||attrs.tricksterMoveType===ability||abilities.includes(ability)||attrs[ability]===true;
}
function isHiddenFromViewer(piece,viewerColor){
  const attrs=piece?.attributes??{};
  const hiddenFrom=attrs.hiddenFrom??piece?.hiddenFrom;
  return Boolean(hiddenFrom&&hiddenFrom===viewerColor);
}
function renderBoardAuraOverlays(doc,boardEl,game,viewerColor='white'){
  const pieces=game.cardState?.pieces??{};
  const identities=game.pieceIdentity?.board??[];
  const board=game.position?.board??[];
  const allPaladinSquares=usesSeptember18LocustPolicy(game);
  const auraTypes=[
    ['knightmaster','knightmaster-aura-area'],['clockwork','clockwork-aura-area'],
    ['paladin','paladin-aura-area'],['idol','idol-aura-area'],
    ['siren','siren-aura-area'],['reaper','reaper-aura-area']
  ];
  const cellW=100/8,cellH=100/8;
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identities[row]?.[col]?.instanceId;
    if(!id||!board[row]?.[col])continue;
    const piece=pieces[id];
    if(!piece||isHiddenFromViewer(piece,viewerColor))continue;
    for(const [ability,className] of auraTypes){
      if(!pieceHasVisualAbility(piece,ability))continue;
      if(ability==='paladin'&&!allPaladinSquares&&(row+col)%2!==0)continue;
      const minRow=Math.max(0,row-1),maxRow=Math.min(7,row+1);
      const minCol=Math.max(0,col-1),maxCol=Math.min(7,col+1);
      const overlay=doc.createElement('span');
      overlay.className=className;
      overlay.dataset.auraSourcePieceId=id;
      overlay.dataset.auraType=ability;
      overlay.style.setProperty('left',`${minCol*cellW}%`);
      overlay.style.setProperty('top',`${minRow*cellH}%`);
      overlay.style.setProperty('width',`${(maxCol-minCol+1)*cellW}%`);
      overlay.style.setProperty('height',`${(maxRow-minRow+1)*cellH}%`);
      overlay.setAttribute('aria-hidden','true');
      boardEl.append(overlay);
    }
  }
}
function svgRect(doc,parent,className,width,height,radius){
  const rect=doc.createElementNS(SVG_NS,'rect');
  rect.classList.add(className);
  rect.setAttribute('x',String(-width/2));rect.setAttribute('y',String(-height/2));
  rect.setAttribute('width',String(width));rect.setAttribute('height',String(height));rect.setAttribute('rx',String(radius));
  parent.append(rect);return rect;
}
function renderChainBondOverlay(doc,boardEl,game,viewerColor='white'){
  const globalBonds=(game.cardState?.effects?.global??[]).filter(effect=>effect?.kind==='chain-bond').map(effect=>({
    id:effect.effectId,aId:effect.attributes?.aId,bId:effect.attributes?.bId,by:effect.attributes?.by
  }));
  const storedBonds=Array.isArray(game.cardState?.chainBonds)?game.cardState.chainBonds:Array.isArray(game.chainBonds)?game.chainBonds:[];
  const seenBonds=new Set();
  const bonds=[...globalBonds,...storedBonds].filter(bond=>{
    if(!bond?.aId||!bond?.bId||bond.aId===bond.bId)return false;
    const key=[String(bond.aId),String(bond.bId)].sort().join('\0');
    if(seenBonds.has(key))return false;
    seenBonds.add(key);return true;
  }).slice(0,64);
  if(!bonds.length)return;
  const locations=new Map();
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=game.pieceIdentity?.board?.[row]?.[col]?.instanceId;
    if(id&&game.position.board[row]?.[col])locations.set(id,{row,col,piece:game.cardState?.pieces?.[id]});
  }
  const svg=doc.createElementNS(SVG_NS,'svg');
  svg.classList.add('chain-bond-layer');svg.setAttribute('viewBox','0 0 800 800');svg.setAttribute('aria-hidden','true');
  // Positioning and z-order are source-CSS properties (z-index: 8), not inline
  // overrides; keeping them in CSS preserves ordering against other overlays.
  const profileFor=(a,b)=>{
    const dr=Math.abs(a.row-b.row),dc=Math.abs(a.col-b.col),major=Math.max(dr,dc),minor=Math.min(dr,dc);
    return ({'1:0':['one',4],'1:1':['sqrt2',5],'2:0':['two',8],'2:1':['sqrt5',9],'2:2':['two-sqrt2',11]})[`${major}:${minor}`]??['offset',9];
  };
  for(const bond of bonds){
    const first=locations.get(bond.aId),second=locations.get(bond.bId);
    if(!first||!second||isHiddenFromViewer(first.piece,viewerColor)||isHiddenFromViewer(second.piece,viewerColor))continue;
    const largeSpan=piece=>piece?.attributes?.omegaChesstron===true||piece?.omegaChesstron===true?3:(Array.isArray(piece?.attributes?.largeFootprint)&&piece.attributes.largeFootprint.length>1||['colossus','bigRook','bigBishop'].includes(canonicalPieceType(piece))?2:1);
    const startSpan=largeSpan(first.piece),endSpan=largeSpan(second.piece);
    const start={x:(first.col+.5)*100+(startSpan-1)*50,y:(first.row+.5)*100+(startSpan-1)*50};
    const end={x:(second.col+.5)*100+(endSpan-1)*50,y:(second.row+.5)*100+(endSpan-1)*50};
    const dx=end.x-start.x,dy=end.y-start.y,distance=Math.hypot(dx,dy);
    if(!distance)continue;
    const angle=Math.atan2(dy,dx)*180/Math.PI,ux=dx/distance,uy=dy/distance;
    const inset=Math.min(24,distance*.18),[lengthKind,linkCount]=profileFor(first,second);
    const group=doc.createElementNS(SVG_NS,'g');
    const owner=bond.by==='black'?'black':'white';
    group.classList.add('chain-bond',`chain-owner-${owner}`,`chain-length-${lengthKind}`);
    group.dataset.chainOwner=owner;group.dataset.chainLength=lengthKind;group.dataset.chainBondId=String(bond.id??'');
    const appendShackle=point=>{
      const shackle=doc.createElementNS(SVG_NS,'g');shackle.classList.add('chain-bond-shackle');
      shackle.setAttribute('transform',`translate(${point.x} ${point.y}) rotate(${angle})`);
      svgRect(doc,shackle,'chain-bond-shackle-outline',42,27,13.5);svgRect(doc,shackle,'chain-bond-shackle-metal',42,27,13.5);group.append(shackle);
    };
    appendShackle(start);
    for(let index=0;index<linkCount;index++){
      const ratio=linkCount===1?.5:index/(linkCount-1),along=inset+(distance-inset*2)*ratio;
      const link=doc.createElementNS(SVG_NS,'g'),crossed=index%2===1;
      link.classList.add('chain-bond-link',crossed?'crossed':'flat');
      link.setAttribute('transform',`translate(${start.x+ux*along} ${start.y+uy*along}) rotate(${angle+(crossed?90:0)})`);
      svgRect(doc,link,'chain-bond-link-outline',30,18,9);svgRect(doc,link,'chain-bond-link-metal',30,18,9);group.append(link);
    }
    appendShackle(end);svg.append(group);
  }
  if(svg.children.length)boardEl.append(svg);
}
function normalizedBoardCells(value){
  if(!Array.isArray(value))return [];
  const found=new Map();
  for(const item of value){
    let row=Number(item?.row),col=Number(item?.col);
    if(typeof item==='string'){
      const match=/^([a-h])([1-8])$/u.exec(item);
      if(match){row=8-Number(match[2]);col=match[1].charCodeAt(0)-97;}
    }
    if(Number.isInteger(row)&&Number.isInteger(col)&&row>=0&&row<8&&col>=0&&col<8)found.set(`${row},${col}`,{row,col});
  }
  return [...found.values()];
}
function renderDarkMagicCircleOverlays(doc,boardEl,game,viewerColor='white'){
  const identities=game.pieceIdentity?.board??[],pieces=game.cardState?.pieces??{},board=game.position?.board??[];
  // Element.children is an HTMLCollection in browsers, not an Array.
  const boardSquares=Array.from(boardEl.children??[]);
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identities[row]?.[col]?.instanceId,piece=id?pieces[id]:null;
    if(!piece||canonicalPieceType(piece)!=='darkWizard')continue;
    const attrs={...piece,...(piece.attributes&&typeof piece.attributes==='object'?piece.attributes:{})};
    const status=attrs.darkMagicCircle;
    if(!status||isHiddenFromViewer(piece,viewerColor))continue;
    const centerRow=Number.isInteger(status.centerRow)?status.centerRow:row;
    const centerCol=Number.isInteger(status.centerCol)?status.centerCol:col;
    const cells=[];
    for(let targetRow=centerRow-1;targetRow<=centerRow+1;targetRow++)for(let targetCol=centerCol-1;targetCol<=centerCol+1;targetCol++)if(targetRow>=0&&targetRow<8&&targetCol>=0&&targetCol<8)cells.push({row:targetRow,col:targetCol});
    const rows=cells.map(cell=>cell.row),cols=cells.map(cell=>cell.col);
    const minRow=Math.min(...rows),maxRow=Math.max(...rows),minCol=Math.min(...cols),maxCol=Math.max(...cols);
    for(const cell of cells){
      const square=boardSquares.find(node=>Number(node.dataset?.row)===cell.row&&Number(node.dataset?.col)===cell.col);
      if(!square)continue;
      const domain=doc.createElement('span');domain.className='dark-magic-domain-cell';
      if(cell.row===minRow)domain.classList.add('dark-magic-domain-top');
      if(cell.row===maxRow)domain.classList.add('dark-magic-domain-bottom');
      if(cell.col===minCol)domain.classList.add('dark-magic-domain-left');
      if(cell.col===maxCol)domain.classList.add('dark-magic-domain-right');
      domain.setAttribute('aria-hidden','true');
      const circle=doc.createElement('span');circle.className='dark-magic-circle-cell';
      circle.style.setProperty('--dark-magic-x',`${(cell.col-centerCol+1)*50}%`);
      circle.style.setProperty('--dark-magic-y',`${(cell.row-centerRow+1)*50}%`);
      circle.setAttribute('aria-hidden','true');square.append(domain,circle);
    }
  }
}
function renderBlackHoleOverlay(doc,boardEl,game){
  const global=game.cardState?.effects?.global??[];
  const installed=[];
  const installations=game.cardState?.board?.installations??[];
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    if((installations[row]?.[col]??[]).some(item=>item?.kind==='black-hole'&&installationIsActive(item)))installed.push({row,col});
  }
  const raw=game.blackHole??game.cardState?.blackHole??global.find(effect=>effect?.kind==='black-hole')?.attributes?.cells;
  const cells=normalizedBoardCells([...(Array.isArray(raw)?raw:[]),...installed]);
  if(!cells.length)return;
  const minRow=Math.min(...cells.map(cell=>cell.row)),maxRow=Math.max(...cells.map(cell=>cell.row));
  const minCol=Math.min(...cells.map(cell=>cell.col)),maxCol=Math.max(...cells.map(cell=>cell.col));
  const overlay=doc.createElement('span');overlay.className='black-hole-overlay';
  overlay.style.setProperty('left',`${minCol*12.5}%`);overlay.style.setProperty('top',`${minRow*12.5}%`);
  overlay.style.setProperty('width',`${(maxCol-minCol+1)*12.5}%`);overlay.style.setProperty('height',`${(maxRow-minRow+1)*12.5}%`);
  const image=getPieceImageUrl('neutral','blackHole');if(image)overlay.style.setProperty('background-image',`url("${image}")`);
  overlay.setAttribute('aria-hidden','true');boardEl.append(overlay);
}
function renderQuantumGhosts(doc,boardEl,game,viewerColor='white'){
  const identities=game.pieceIdentity?.board??[],pieces=game.cardState?.pieces??{},board=game.position?.board??[],seen=new Set();
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const id=identities[row]?.[col]?.instanceId,piece=id?pieces[id]:null;
    if(!piece||seen.has(id)||isHiddenFromViewer(piece,viewerColor))continue;
    const attrs={...piece,...(piece.attributes&&typeof piece.attributes==='object'?piece.attributes:{})};
    const quantum=attrs.quantum&&typeof attrs.quantum==='object'?attrs.quantum:null;
    const square=typeof attrs.quantumSquare==='string'?parseBoardSquare(attrs.quantumSquare):null;
    const origin=quantum&&Number.isInteger(Number(quantum.row))&&Number.isInteger(Number(quantum.col))?{row:Number(quantum.row),col:Number(quantum.col)}:square;
    if(!origin)continue;
    seen.add(id);
    const targetRow=origin.row,targetCol=origin.col;
    if(targetRow<0||targetRow>7||targetCol<0||targetCol>7)continue;
    const span=attrs.omegaChesstron===true||piece.omegaChesstron===true?3:['colossus','bigRook','bigBishop'].includes(canonicalPieceType(piece))?2:1;
    const large=span>1;
    const ghost=doc.createElement('span');ghost.className=`piece quantum-ghost quantum-unobserved ${large?'colossus-overlay':''}`;
    ghost.dataset.quantumPieceId=id;ghost.style.setProperty('position','absolute');
    ghost.style.setProperty('left',`${targetCol*12.5}%`);ghost.style.setProperty('top',`${targetRow*12.5}%`);
    ghost.style.setProperty('width',`${span*12.5}%`);ghost.style.setProperty('height',`${span*12.5}%`);
    const imageUrl=getPieceImageUrl(piece.color,span===3?'omegaChesstron':canonicalPieceType(piece));
    if(imageUrl){const image=doc.createElement('img');image.className='piece-token';image.src=imageUrl;image.alt='';image.setAttribute('aria-hidden','true');ghost.append(image);}
    ghost.setAttribute('aria-hidden','true');boardEl.append(ghost);
  }
}

function sourceEffectCells(game,kind,field='cells'){
  const global=game.cardState?.effects?.global??[];
  const effect=global.find(item=>item?.kind===kind);
  return normalizedBoardCells(effect?.attributes?.[field]??[]);
}
function markerImage(doc,square,className,assetRole,ariaLabel=null){
  const node=doc.createElement('span');node.className=className;
  const image=assetRole==='bomb'?getPieceImageUrl('neutral','bomb'):assetRole==='portal'?getPieceImageUrl('neutral','portal'):assetRole==='platform'?getPieceImageUrl('neutral','platform'):assetRole==='crown'?getPieceImageUrl('neutral','crown'):null;
  if(image)node.style.setProperty('background-image',`url("${image}")`);
  if(ariaLabel)node.setAttribute('aria-label',ariaLabel);else node.setAttribute('aria-hidden','true');
  square.append(node);return node;
}
function triggerSquare(trigger){
  const payload=trigger?.payload??{};
  return parseBoardSquare(payload.square)??(Number.isInteger(Number(payload.row))&&Number.isInteger(Number(payload.col))?{row:Number(payload.row),col:Number(payload.col)}:null);
}
function pendingOtherworldAt(game,row,col){
  const entries=Array.isArray(game.pendingOtherworld)?game.pendingOtherworld:[];
  const triggers=game.cardState?.pending?.triggers??[];
  const combined=[...entries];
  for(const trigger of triggers){
    if(!['otherworld-return','ascension-return'].includes(trigger?.kind))continue;
    const cell=triggerSquare(trigger);if(!cell)continue;
    const payload=trigger.payload??{};
    combined.push({id:trigger.triggerId,color:payload.color??trigger.actor,row:cell.row,col:cell.col,ascension:trigger.kind==='ascension-return',remaining:payload.remaining,remainingMoves:payload.remainingMoves,dueMoveCount:payload.remainingMoves});
  }
  return combined.find(entry=>Number(entry.row)===row&&Number(entry.col)===col)??null;
}
function appendSourceSvg(doc,parent,tag,attrs={},className=''){
  const node=doc.createElementNS(SVG_NS,tag);if(className)node.classList.add(className);
  for(const [key,value] of Object.entries(attrs))node.setAttribute(key,String(value));parent.append(node);return node;
}
function renderAscensionLanding(doc,square,remaining){
  const marker=doc.createElement('span');marker.className='ascension-landing-marker';
  marker.setAttribute('role','img');marker.setAttribute('aria-label',`강림 착지까지 ${remaining}수`);marker.title=`강림 착지까지 ${remaining}수`;
  const svg=appendSourceSvg(doc,marker,'svg',{viewBox:'0 0 100 100','aria-hidden':'true'});
  appendSourceSvg(doc,svg,'ellipse',{cx:50,cy:78,rx:32,ry:11},'landing-ring');
  appendSourceSvg(doc,svg,'path',{d:'M30 20l10 9l10-16l10 16l10-9l-5 27H35z'},'falling-crown');
  appendSourceSvg(doc,svg,'path',{d:'M50 51v16m-9-8l9 9l9-9'},'landing-arrow');
  square.append(marker);
  const countdown=doc.createElement('span');countdown.className='turn-badge otherworld-countdown-badge ascension-countdown-badge';countdown.textContent=String(remaining);countdown.setAttribute('aria-label',`강림 착지까지 ${remaining}수`);square.append(countdown);
}
function renderOtherworldMarker(doc,square,entry,game){
  const rawRemaining=Number.isFinite(Number(entry.remainingMoves))?Number(entry.remainingMoves):Math.max(0,Number(entry.dueMoveCount??0)-Number(game.moveCount??0));
  const moves=entry.ascension?Math.max(0,Number(entry.remaining)||0):Math.max(0,Math.ceil(rawRemaining/2));
  if(entry.ascension){renderAscensionLanding(doc,square,moves);return;}
  const marker=doc.createElement('span');marker.className='otherworld-origin-marker';marker.setAttribute('aria-hidden','true');square.append(marker);
  const countdown=doc.createElement('span');countdown.className='turn-badge otherworld-countdown-badge';countdown.textContent=String(moves);countdown.setAttribute('aria-label',`이세계 귀환까지 ${moves}수`);square.append(countdown);
}
function renderPendingPieceMarker(doc,square,trigger,kind,game){
  const cell=triggerSquare(trigger);if(!cell)return;
  const payload=trigger.payload??{};const color=trigger.actor==='black'?'black':'white';
  const preview=doc.createElement('span');
  preview.className=kind==='lobster'?'piece pending-scarecrow-preview pending-lobster-preview':'piece pending-scarecrow-preview';
  const image=doc.createElement('img');image.className='piece-token';image.src=getPieceImageUrl(color,kind==='lobster'?'lobster':'scarecrow')??'';image.alt='';image.setAttribute('aria-hidden','true');preview.append(image);
  const count=doc.createElement('span');count.className=kind==='lobster'?'pending-scarecrow-count pending-lobster-count':'pending-scarecrow-count';
  const current=Math.max(0,Number(game.moveCount??0));
  const due=Number(payload.duePly);
  const turns=kind==='scarecrow'?Math.max(1,Math.min(9,Math.floor(Number(payload.remainingOwnTurns??3)||1))):Math.max(1,Math.min(9,Number.isFinite(due)?Math.ceil(Math.max(1,due-current)/2):1));
  count.textContent=String(turns);
  count.setAttribute('aria-label',kind==='lobster'?`랍스터 소환까지 ${turns}수`:payload.pieceId?`내 차례 종료 ${turns}회 뒤 허수아비로 변경`:`허수아비 설치까지 ${turns}수`);
  preview.append(count);square.append(preview);
}
function renderSourceSquareMarkers(doc,square,game,row,col){
  const installations=game.cardState?.board?.installations?.[row]?.[col]??[];
  const installedBomb=installations.some(item=>item?.kind==='rule-bomb'&&installationIsActive(item));
  const legacyBombs=normalizedBoardCells(game.ruleBombs??[]);
  if(installedBomb||legacyBombs.some(cell=>cell.row===row&&cell.col===col))markerImage(doc,square,'rule-bomb-marker','bomb');
  const key=`${row},${col}`;
  const portalPairs=sourceEffectCells(game,'portal-pair');
  const pendingPortal=(game.pendingPortals??[]).some(entry=>(entry.cells??[]).some(cell=>Number(cell.row)===row&&Number(cell.col)===col));
  if(portalPairs.some(cell=>`${cell.row},${cell.col}`===key))markerImage(doc,square,'portal-marker','portal');
  else if(pendingPortal)markerImage(doc,square,'pending-portal-preview','portal','다음 자기 턴 포탈 설치 예정');
  const global=game.cardState?.effects?.global??[];
  const platform=game.platformRule??global.find(effect=>effect?.kind==='platform-rule')?.attributes;
  const platformCells=normalizedBoardCells(platform?.cells??(platform?.cell?[platform.cell]:[]));
  if(platformCells.some(cell=>cell.row===row&&cell.col===col))markerImage(doc,square,'platform-marker','platform');
  const crown=game.crownRule??global.find(effect=>effect?.kind==='crown-rule')?.attributes;
  const crownGround=parseBoardSquare(crown?.ground);
  if(crownGround?.row===row&&crownGround?.col===col)markerImage(doc,square,'crown-ground-marker','crown');
  const flag=game.captureTheFlag??global.find(effect=>effect?.kind==='capture-the-flag')?.attributes;
  for(const owner of ['white','black']){
    const target=flag?.flags?.[owner];
    if(Number(target?.row)===row&&Number(target?.col)===col){
      const targetColor=owner==='white'?'black':'white';const node=doc.createElement('span');node.className=`capture-flag-marker flag-${targetColor}`;node.textContent='⚑';node.setAttribute('aria-label',`${targetColor==='white'?'백':'흑'} 도달 목표 깃발`);square.append(node);
    }
  }
  const otherworld=pendingOtherworldAt(game,row,col);if(otherworld)renderOtherworldMarker(doc,square,otherworld,game);
  const triggers=game.cardState?.pending?.triggers??[];
  for(const trigger of triggers){
    const cell=triggerSquare(trigger);if(!cell||cell.row!==row||cell.col!==col)continue;
    if(trigger.kind==='scarecrow-installation'){
      const occupant=game.position?.board?.[row]?.[col];
      const assigned=Boolean(trigger.payload?.pieceId),show=assigned?Boolean(occupant):!occupant;
      if(show)renderPendingPieceMarker(doc,square,trigger,'scarecrow',game);
    }else if(trigger.kind==='lobster-summon'&&!game.position?.board?.[row]?.[col])renderPendingPieceMarker(doc,square,trigger,'lobster',game);
  }
  const victory=normalizedBoardCells(game.gomokuVictoryCells??game.cardState?.gomokuVictoryCells??[]);
  const victoryIndex=victory.findIndex(cell=>cell.row===row&&cell.col===col);
  if(victoryIndex>=0){const glow=doc.createElement('span');glow.className='gomoku-victory-glow';glow.style.setProperty('--gomoku-victory-delay',`${victoryIndex*70}ms`);glow.setAttribute('aria-hidden','true');square.append(glow);}
  const colossusThreats=normalizedBoardCells(game.opponentColossusThreatCells??game.cardState?.opponentColossusThreatCells??[]);
  if(colossusThreats.some(cell=>cell.row===row&&cell.col===col)){const threat=doc.createElement('span');threat.className='colossus-threat-marker';threat.setAttribute('aria-hidden','true');square.append(threat);}
}

function conveyorDirectionAt(row,col,board){
  const rows=board?.length??8,cols=board?.[0]?.length??8;
  if(rows<2||cols<2)return '';
  if(row===0&&col<cols-1)return 'right';
  if(col===cols-1&&row<rows-1)return 'down';
  if(row===rows-1&&col>0)return 'left';
  if(col===0&&row>0)return 'up';
  return '';
}
function conveyorFactoryRings(board){
  const rows=board.length,cols=board[0]?.length??0,rings=[];
  for(let inset=0;inset<Math.floor(Math.min(rows,cols)/2);inset++){
    const top=inset,left=inset,bottom=rows-1-inset,right=cols-1-inset,ring=[];
    for(let col=left;col<=right;col++)ring.push({row:top,col});
    for(let row=top+1;row<=bottom;row++)ring.push({row,col:right});
    for(let col=right-1;col>=left;col--)ring.push({row:bottom,col});
    for(let row=bottom-1;row>top;row--)ring.push({row,col:left});
    rings.push(inset%2?ring.reverse():ring);
  }
  return rings;
}
function conveyorFactoryDirectionAt(board,row,col){
  for(const ring of conveyorFactoryRings(board)){
    const index=ring.findIndex(cell=>cell.row===row&&cell.col===col);
    if(index<0)continue;
    const next=ring[(index+1)%ring.length];
    return next.col>col?'right':next.col<col?'left':next.row>row?'down':'up';
  }
  return '';
}
function rotateConveyorDirection(direction,flipped){
  if(!flipped)return direction;
  return ({right:'left',down:'up',left:'right',up:'down'})[direction]??direction;
}
function resolveConveyorDirection(game,row,col,flipped){
  const global=game.cardState?.effects?.global??[];
  const individual=global.find(effect=>effect?.kind==='individual-conveyors')?.attributes?.cells??game.individualConveyors??[];
  const entry=individual.find(cell=>cell?.row===row&&cell?.col===col);
  if(entry?.direction)return rotateConveyorDirection(entry.direction,flipped);
  const campaign=game.campaign??game.configuration?.campaign??game.cardState?.campaign??null;
  if(campaign?.setup==='conveyorFactory')return rotateConveyorDirection(conveyorFactoryDirectionAt(game.position?.board??[],row,col),flipped);
  const conveyorRule=global.some(effect=>effect?.kind==='conveyor-rule')||Boolean(game.conveyorRule);
  return conveyorRule?rotateConveyorDirection(conveyorDirectionAt(row,col,game.position?.board),flipped):'';
}
function renderFileConveyorMarkers(doc,square,game,row,col,flipped){
  const source=game.cardState?.effects?.global??[];
  const fileConveyors=[...source.filter(effect=>effect?.kind==='file-conveyor').map(effect=>effect.attributes??{}),...(game.fileConveyors??[])];
  for(const effect of fileConveyors){
    if(Number(effect.col)!==col)continue;
    const direction=Number(effect.direction)===-1?'up':'down';
    const marker=doc.createElement('span');marker.className=`conveyor-marker conveyor-${direction}`;
    if(source.some(item=>item?.kind==='conveyor-rule'))marker.classList.add('oct13-conveyor-overlap');
    if(!effect.active)marker.style.setProperty('opacity','.32');
    if(flipped)marker.style.setProperty('transform','rotate(180deg)');
    marker.setAttribute('aria-hidden','true');square.append(marker);
  }
}
function renderCheckedRoyal(square,piece,checkState,row,col){
  if(!piece)return;
  const id=String(piece.instanceId??'');
  const actualCheck=checkState?.checkedRoyalIds?.has(id)??false;
  const blockedCheck=checkState?.blockedThreatPieceIds?.has(id)||checkState?.blockedThreatOriginKeys?.has(`${row}-${col}`);
  if(actualCheck||blockedCheck){
    square.classList.add('king-threat-check');
    // The source labels only the actual checked royal as 체크. Attacker pieces
    // marked by a rejected safety move receive the visual class without label.
    if(actualCheck){
      const current=square.getAttribute('aria-label')??'';
      if(!current.includes('체크'))square.setAttribute('aria-label',`${current} · 체크`);
    }
  }
}

const EDITOR_EFFECT_SOURCE_IDS = Object.freeze({
  sacrificeProtection:'sacrifice-protection', coronationProtection:'coronation-protected',
  outpostProtection:'outpost-protected', queensGambitProtection:'permanent-protection',
  nullification:'nullification', recurrence:'recurrence', evasion:'evasion', ghost:'ghost',
  chameleon:'chameleon', basicTraining:'basic-training', stealth:'stealth', loyalist:'loyalist',
  explosive:'explosive', parry:'parry-ready', counterattackReady:'counterattack-ready',
  submerge:'submerged', wanted:'wanted', metalized:'metalized', grapplerBound:'grappler-bound',
  grudge:'grudge', frontline:'frontline', chimera:'chimera', witchTrial:'witch-trial',
  stake:'staked', callingCard:'calling-card', emptyLunchbox:'empty-lunchbox', poisonStun:'poison-stun',
  freeze:'frozen', disarm:'disarmed', mannerNoCapture:'manner-no-capture',
  saturationNoCapture:'saturation-no-capture', poisonedPawn:'poisoned-pawn', trojanHorse:'trojan-horse',
  severance:'severed', inertia:'inertia', spy:'spy', chain:'chain', twinsBond:'twin-bond',
  feudalContract:'feudal-contract', lastResistance:'last-resistance'
});

/** Create a piece DOM subtree using the same .piece/.piece-token/effect markup as the live board. */
export function createPieceEffectPreview(doc,{color='white',type='pawn',spriteUrl='',effects=[],editorBoard=null,row=6,col=0,palette=false,board=false}={}){
  const hostileColor=color==='white'?'black':'white';
  const normalized=(effects??[]).map(effect=>({
    ...effect,
    id:EDITOR_EFFECT_SOURCE_IDS[effect.id]??effect.id,
    detail:effect.detail??(effect.remaining!==undefined?String(effect.remaining):undefined),
    label:effect.label??effect.id
  }));
  const attributes={};
  const statuses=new Set(normalized.map(effect=>effect.id).filter(id=>!['chain','spy','feudal-contract'].includes(id)));
  const has=(id)=>normalized.some(effect=>effect.id===id);
  const sourceEffect=(id)=>normalized.find(effect=>effect.id===id);

  // Reproduce the state produced by simpleBoardEditorEffectPreview() and
  // applySimpleBoardEditorEffectProperties(), instead of drawing a second,
  // editor-only approximation of each piece effect.
  if(has('sacrifice-protection')){
    const effect=sourceEffect('sacrifice-protection');
    const raw=Number(effect?.remaining??effect?.detail??3);
    const remaining=Number.isFinite(raw)?Math.max(1,Math.min(9,Math.floor(raw))):3;
    attributes.sacrificeProtection={by:color,remaining,previousProtected:false};
    attributes.sacrificeProtectionRemaining=remaining;
    attributes.protected=true;
  }
  if(has('stealth'))attributes.hiddenFrom=hostileColor;
  if(has('basic-training'))attributes.basicTraining=true;
  if(has('submerged'))attributes.submerged=true;
  if(has('wanted'))attributes.wanted={by:hostileColor};
  if(has('grappler-bound'))attributes.grapplerBound={untilColor:color};
  if(has('grudge'))attributes.grudge=true;
  if(has('chimera'))attributes.chimera=true;
  if(has('twin-bond')){
    attributes.twinBondId='simple-editor-preview-twins';
    attributes.twinPartnerId='simple-editor-preview-partner';
  }

  const previewPiece={
    id:`simple-editor-effect-preview-${normalized.map(effect=>effect.id).join('-')||'empty'}`,
    instanceId:`simple-editor-effect-preview-${normalized.map(effect=>effect.id).join('-')||'empty'}`,
    color,type,baseType:type,typeOverride:null,engineType:type,spriteType:type,
    statuses:[...statuses],attributes,visualState:null
  };
  const previewGame={
    position:{board:Array.from({length:8},()=>Array(8).fill(null)),turn:'white',fullmoveNumber:1},
    cardState:{pieces:{},turnsTaken:{white:0,black:0},effects:{global:[]}},
    moveCount:0,viewerColor:color
  };
  previewPiece.visualState=resolvePieceDisplayState(previewPiece,previewPiece.id,previewGame,{row,col,viewerColor:color});
  // Editor effects are stored as compact setup records (id/remaining/label),
  // whereas the live board passes source-resolved rendering metadata such as
  // the Witch Trial suspect SVG URL. Enrich only the selected preview effects
  // through the same resolver used by the live board; do not invent a separate
  // editor asset mapping or add effects that are not present in the setup.
  const resolvedPreviewEffects=new Map(
    resolvePieceEffects(previewPiece,previewPiece.id,{game:previewGame}).map(effect=>[effect.id,effect])
  );
  const renderEffects=normalized.map(effect=>{
    const resolved=resolvedPreviewEffects.get(effect.id);
    if(!resolved)return effect;
    return {
      ...resolved,
      ...effect,
      detail:effect.detail??resolved.detail,
      iconUrl:effect.iconUrl??resolved.iconUrl,
      pieceIconUrl:effect.pieceIconUrl??resolved.pieceIconUrl
    };
  });

  const pieceNode=doc.createElement('span');
  const classes=['piece',color,type,...(previewPiece.visualState.classes??[])];
  pieceNode.className=classes.join(' ');
  pieceNode.dataset.piecePreview='true';
  const token=doc.createElement('span');
  token.className='piece-token';
  token.setAttribute('aria-hidden','true');
  if(spriteUrl)token.style.setProperty('background-image',`url("${String(spriteUrl).replaceAll('"','%22')}")`);
  else token.textContent=PIECE_SYMBOLS[color]?.[type]??type.slice(0,2);
  pieceNode.append(token);

  renderOriginalPieceEffects(doc,pieceNode,renderEffects,previewPiece,previewGame,pieceNode);
  renderPieceDisplayOverlays(doc,pieceNode,previewPiece,previewGame,false,pieceNode);

  // Relationship and identity markers are appended by the source editor after
  // createPieceElement(); they are not ordinary in-game status badges.
  if(has('chain')){
    const chain=doc.createElement('span');
    chain.className='simple-editor-chain-preview-effect';
    chain.setAttribute('aria-hidden','true');
    pieceNode.append(chain);
  }
  if(has('spy')){
    const spy=doc.createElement('span');
    spy.className='simple-editor-spy-preview-effect';
    spy.textContent='?';
    spy.setAttribute('aria-hidden','true');
    pieceNode.append(spy);
  }
  if(has('basic-training')&&!Array.from(pieceNode.children??[]).some(node=>node.classList?.contains('basic-training-badge'))){
    const badge=doc.createElement('span');
    badge.className='basic-training-badge';
    const pawnImage=getPieceImageUrl(color,'pawn');
    if(pawnImage)badge.style.setProperty('background-image',`url("${pawnImage}")`);
    badge.setAttribute('aria-label','기초 교습');
    pieceNode.append(badge);
  }
  if(has('trojan-horse')){
    const trojan=doc.createElement('span');
    trojan.className='simple-editor-trojan-preview-effect';
    const icon=getPieceImageUrl('black','knight');
    if(icon)trojan.style.setProperty('--simple-editor-trojan-icon',`url("${icon}")`);
    trojan.setAttribute('aria-hidden','true');
    pieceNode.append(trojan);
  }
  const contract=normalized.find(effect=>effect.id==='feudal-contract');
  if(contract){
    if(contract.role==='partner'){
      if(board){
        const check=doc.createElement('span');
        check.className='simple-editor-feudal-link-check';
        check.setAttribute('aria-hidden','true');
        pieceNode.append(check);
      }
    }else{
      let guardianType='queen';
      if(!palette&&contract.linkId&&Array.isArray(editorBoard)){
        const partner=editorBoard.flat().find(candidate=>candidate&&candidate!==editorBoard[row]?.[col]&&
          candidate.effects?.some(effect=>effect.id==='feudalContract'&&effect.linkId===contract.linkId&&effect.role==='partner'));
        if(partner?.type)guardianType=partner.type;
      }
      const badge=doc.createElement('span');
      badge.className='feudal-badge';
      badge.style.setProperty('background-image',`url("${getPieceImageUrl(color,guardianType)}")`);
      badge.setAttribute('aria-label',`계약 기물: ${guardianType}`);
      pieceNode.append(badge);
    }
  }
  return pieceNode;
}

export function renderBoard(boardEl,game,{selectedSquare=null,selectedMoves=[],selectedCardUse=null,onSquare=()=>{},flipped=undefined,viewerColor=null,lastAction=null,kingThreatReport=null,blockedKingThreatReport=null,revision=undefined}={}){
  const doc=boardEl.ownerDocument??document;
  const boardFlipped=flipped===undefined?Boolean(boardEl.classList?.contains('flipped')):Boolean(flipped);
  const visibleColor=viewerColor??game.viewerColor??'white';
  updateBeaconBloomTracker(game,revision??game?.moveCount??0);
  const checkState=resolveBoardCheckState(game,lastAction,{kingThreatReport,blockedKingThreatReport});
  boardEl.replaceChildren();
  const largeFootprintOwners=buildLargeFootprintOwners(game);
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const square=doc.createElement('button'); square.type='button';
    const name=squareName(row,col);
    square.className=`square ${(row+col)%2?'dark':'light'}`;
    square.dataset.square=name;
    square.dataset.row=String(row);square.dataset.col=String(col);
    square.setAttribute('role','gridcell');
    const piece=pieceDescription(game,row,col,{flipped:boardFlipped,viewerColor:visibleColor});
    const footprintOwners=largeFootprintOwners.get(name)??[];
    if(footprintOwners.length){
      square.dataset.largeFootprintOwnerPieceIds=footprintOwners.map(owner=>owner.instanceId).join(' ');
      square.dataset.largeFootprintAnchors=footprintOwners.map(owner=>owner.anchor).join(' ');
      if(footprintOwners.some(owner=>owner.missing)){
        square.dataset.largeFootprintMissingFor=footprintOwners.filter(owner=>owner.missing).map(owner=>owner.instanceId).join(' ');
      }
    }
    if(piece){
      square.dataset.pieceId=piece.instanceId??'';
      square.dataset.pieceColor=piece.color;
      square.dataset.pieceType=piece.type;
      square.dataset.pieceSpriteType=piece.spriteType??'';
      square.dataset.baseType=piece.baseType??'';
      square.dataset.pieceMoved=String(piece.moved);
      square.dataset.pieceStatuses=piece.statuses;
      square.setAttribute('aria-label',`${name} · ${piece.title} · 기물 ID ${piece.instanceId??'없음'}`);
      square.title=piece.title;
      const makePieceNode=({large=false}={})=>{
        const typeClass=String(piece.engineType??piece.type).replace(/-([a-z])/gu,(_,letter)=>letter.toUpperCase()).replace(/[^a-zA-Z0-9_-]/gu,'');
        const node=doc.createElement('span');
        node.className=`piece ${piece.color} ${typeClass}${piece.visualState?.classes?.length?` ${piece.visualState.classes.join(' ')}`:''}`;
        node.dataset.pieceId=piece.instanceId??'';
        node.dataset.pieceType=piece.type;
        if(piece.visualState?.isLog){node.classList.add('log');node.classList.toggle('rolling',Boolean(piece.visualState.logDirection));node.style.setProperty('--log-rotate',`${piece.visualState.logRotation}deg`);}
        const token=doc.createElement('span');
        token.className=`piece-token${piece.engineType==='football'?' football-token':''}`;
        token.setAttribute('aria-hidden','true');
        if(piece.spriteUrl)token.style.setProperty('background-image',`url("${String(piece.spriteUrl).replaceAll('"','%22')}")`);
        else {token.textContent=piece.label;token.classList.add(piece.color==='white'?'white-piece':'black-piece');}
        node.append(token);
        return node;
      };
      const renderPieceInto=(parent,{large=false}={})=>{
        const pieceNode=makePieceNode({large});
        if(large){pieceNode.style.width='88%';pieceNode.style.height='88%';}
        parent.append(pieceNode);
        renderOriginalPieceEffects(doc,square,piece.effects,piece,game,pieceNode);
        renderPieceDisplayOverlays(doc,square,piece,game,boardFlipped,pieceNode);
        appendBeaconBloom(doc,square,piece,pieceNode);
        return pieceNode;
      };
      let renderedLargePiece=false;
      if(piece.largeFootprint.length&&piece.largeAnchor){
        const origin=parseBoardSquare(piece.largeAnchor),anchorPoint=parseBoardSquare(name);
        if(origin&&anchorPoint&&name===piece.largeAnchor){
          square.classList.add('large-piece-anchor');
          square.dataset.largePiece='true';
          square.dataset.largePieceAnchor=piece.largeAnchor;
          square.dataset.largePieceFootprint=piece.largeFootprint.join(' ');
          square.dataset.largePieceMissingCells=piece.largeMissingCells.join(' ');
          const overlay=doc.createElement('span');
          overlay.className='piece-large-overlay';
          const largeSpan=piece.largeFootprint.length===9?3:2;
          overlay.style.setProperty('--large-piece-span',String(largeSpan));
          overlay.style.setProperty('--large-piece-offset-x','0%');
          overlay.style.setProperty('--large-piece-offset-y','0%');
          overlay.style.clipPath=largeBodyClipPath({largeMissingCells:piece.largeMissingCells},boardFlipped);
          overlay.dataset.largePieceOverlay='true';
          overlay.setAttribute('aria-hidden','true');
          overlay.title=`${piece.title} · ${piece.largeFootprint.join(', ')}`;
          renderPieceInto(overlay,{large:true});
          square.append(overlay);
          square.setAttribute('aria-label',`${name} · ${piece.title} · ${piece.largeFootprint.length}칸 차지 · ${piece.largeFootprint.join(', ')} · 기물 ID ${piece.instanceId??'없음'}`);
          renderedLargePiece=true;
        } else if(origin&&anchorPoint) {
          renderedLargePiece=true; // The anchored 2x2 wrapper spans these cells.
        }
      }
      if(!renderedLargePiece)renderPieceInto(square);
      renderCheckedRoyal(square,piece,checkState,row,col);
    }else{
      const ownersText=footprintOwners.map(owner=>`${owner.type} (${owner.anchor}, 기물 ID ${owner.instanceId})`).join(', ');
      square.setAttribute('aria-label',footprintOwners.length?`${name} · ${footprintOwners.some(owner=>owner.missing)?'큰 기물의 손상된 영역':'큰 기물의 점유 영역'} · ${ownersText}`:name);
    }
    renderBoardInstallations(doc,square,game.cardState?.board?.installations?.[row]?.[col]??[]);
    renderSourceSquareMarkers(doc,square,game,row,col);
    renderExpansionSquareOverlay(doc,square,game,row,col,{viewerColor:visibleColor,flipped:boardFlipped});
    const conveyorDirection=resolveConveyorDirection(game,row,col,boardFlipped);
    if(conveyorDirection){const marker=doc.createElement('span');marker.className=`conveyor-marker conveyor-${conveyorDirection}`;marker.setAttribute('aria-hidden','true');square.append(marker);}
    renderFileConveyorMarkers(doc,square,game,row,col,boardFlipped);
    if(selectedSquare===name)square.classList.add('selected');
    const targetingMoves=selectedMoves.filter(move=>isSelectableMove(move)&&moveCoversSquare(move,name));
    if(targetingMoves.length){
      square.classList.add(targetingMoves.some(move=>moveCapturesSquare(move,name))?'capture-target':'move-target');
    }
    if(selectedCardUse?.mode==='targets'&&selectedCardUse.targetQuery?.squares?.includes(name))square.classList.add('card-target');
    if(selectedCardUse?.squares?.includes(name))square.classList.add('card-selected');
    square.addEventListener('click',()=>onSquare(name));
    boardEl.append(square);
  }
  boardEl.style?.setProperty?.('position','relative');
  renderBoardAuraOverlays(doc,boardEl,game,visibleColor);
  renderDarkMagicCircleOverlays(doc,boardEl,game,visibleColor);
  renderBlackHoleOverlay(doc,boardEl,game);
  renderQuantumGhosts(doc,boardEl,game,visibleColor);
  renderChainBondOverlay(doc,boardEl,game,visibleColor);
  return boardEl;
}
