import {CARD_CATALOG_V19, CARD_CATALOG_V19_METADATA, searchCards} from './catalog.js';
import {createV19LocalSession, createGameConfiguration, restoreV19LocalSession} from './v19-session.js';
import {nextV19SessionDeadline, advanceV19SessionDeadlines} from './session-deadlines.js';
import {projectInventory} from './inventory-projection.js';
import {createLocalSaveExport} from './local-save.js';
import {renderBoard} from './board-renderer.js';
import {selectableMovesFromQuery,moveCoversSquare,findLargePieceAtSquare} from './move-targets.js';
import {updateClockElements, updateTerminalElements} from './game-ui.js';
import {createCatalogCardButton, createDraftChoiceButton, createInventoryCardButton, renderCardIdentity, createCardActionChoiceButton, createResponseItem, renderCardDetail as renderCardDetailView} from './card-ui.js';
import {createBoardEditor} from './board-editor.js';

const $=id=>document.getElementById(id);
const boardEl=$('board');
let session=null;
let selectedSquare=null;
let selectedMoves=[];
let pendingMoveResolve=null;
let selectedCardUse=null;
let busy=false;
let sessionDeadlineTimer=null;
let clockDisplayTimer=null;
let deadlineMaintenanceBusy=false;
let selectedCatalogCardId=null;
const cardById=new Map(CARD_CATALOG_V19.map(card=>[card.id,card]));

function randomSeed(){
  const bytes=crypto.getRandomValues(new Uint8Array(32));
  let binary=''; for(const byte of bytes) binary+=String.fromCharCode(byte);
  return btoa(binary).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
}
function colorName(color){return color==='white'?'백':'흑';}
function cardName(id){return cardById.get(id)?.name??id;}
function currentGame(){return session?.game??null;}
function setBusy(value){busy=value; $('open-board-editor').disabled=value; $('new-game').disabled=value; $('terminal-new-game').disabled=value; $('save-export').disabled=value||!session; $('undo').disabled=value||!session; $('game-mode').disabled=value; for(const button of document.querySelectorAll('.inventory-card-use'))button.disabled=value||button.dataset.turnLegal!=='true';}
function textNode(tag,text,className=''){
  const node=document.createElement(tag); node.textContent=text; if(className)node.className=className; return node;
}

function renderClockPanels(){
  if(clockDisplayTimer!==null){clearTimeout(clockDisplayTimer);clockDisplayTimer=null;}
  if(!session){
    for(const color of ['white','black']){
      $(`${color}-clock`).textContent='시간 제한 없음';
      $(`${color}-first-move-clock`).hidden=true;
    }
    return;
  }
  const info=updateClockElements(document,session,Date.now());
  const shouldRefresh=info?.clock?.phase==='RUNNING'||info?.firstMoveClock?.runningColor!==null&&info?.firstMoveClock?.runningColor!==undefined;
  if(shouldRefresh){
    clockDisplayTimer=setTimeout(()=>{clockDisplayTimer=null;renderClockPanels();},1000);
  }
}

function scheduleSessionDeadlines(){
  if(sessionDeadlineTimer!==null){clearTimeout(sessionDeadlineTimer);sessionDeadlineTimer=null;}
  if(!session)return;
  const deadline=nextV19SessionDeadline(session);
  if(deadline===null)return;
  const delay=Math.max(0,Math.min(2147483647,deadline-Date.now()+25));
  sessionDeadlineTimer=setTimeout(async()=>{
    sessionDeadlineTimer=null;
    if(!session)return;
    if(busy||deadlineMaintenanceBusy){scheduleSessionDeadlines();return;}
    deadlineMaintenanceBusy=true;
    try{
      const result=await advanceV19SessionDeadlines(session,Date.now());
      if(result.changed){clearCardUse();selectedSquare=null;selectedMoves=[];render();}
    }catch(error){console.error('Automatic local deadline transition failed',error);}
    finally{deadlineMaintenanceBusy=false;scheduleSessionDeadlines();}
  },delay);
}

async function exportCurrentSave(){
  if(!session||busy)return;
  setBusy(true);
  let resultMessage='';
  try{
    const now=new Date().toISOString();
    const saveId=crypto.randomUUID();
    const exported=createLocalSaveExport(session.snapshot(),{
      saveId,
      name:`Augment Chess · ${session.game.configuration.mode.toUpperCase()}`,
      createdAt:now,
      updatedAt:now
    });
    const blob=new Blob([exported.content],{type:exported.mimeType});
    const url=URL.createObjectURL(blob);
    const link=document.createElement('a');
    link.href=url;link.download=exported.filename;link.hidden=true;
    document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
    resultMessage=`저장 파일을 내보냈습니다: ${exported.filename}`;
  }catch(error){
    console.error(error);resultMessage=`저장 내보내기 실패: ${error.message}`;
  }finally{
    setBusy(false);render();
    if(resultMessage)$('status').textContent=resultMessage;
  }
}

async function createNewGame(){
  if(sessionDeadlineTimer!==null){clearTimeout(sessionDeadlineTimer);sessionDeadlineTimer=null;}
  if(clockDisplayTimer!==null){clearTimeout(clockDisplayTimer);clockDisplayTimer=null;}
  setBusy(true);
  $('status').textContent='원본 V19 세션을 생성하는 중…';
  selectedSquare=null; selectedMoves=[]; clearCardUse();
  try{
    const mode=$('game-mode').value;
    const configuration=await createGameConfiguration({mode});
    session=await createV19LocalSession({
      gameId:crypto.randomUUID(), configuration, seed:randomSeed(), atMs:Date.now(), now:()=>Date.now()
    });
    render();
  }catch(error){
    console.error(error);
    $('status').textContent=`세션 생성 실패: ${error.message}`;
  }finally{setBusy(false);render();}
}

async function startFromEditor(editorSetup){
  if(busy)throw new Error('현재 세션 작업이 진행 중입니다.');
  if(sessionDeadlineTimer!==null){clearTimeout(sessionDeadlineTimer);sessionDeadlineTimer=null;}
  if(clockDisplayTimer!==null){clearTimeout(clockDisplayTimer);clockDisplayTimer=null;}
  setBusy(true);$('status').textContent='편집한 보드와 카드 구성을 V19 엔진에서 검증하고 있습니다…';
  selectedSquare=null;selectedMoves=[];clearCardUse();
  try{
    const configuration=await createGameConfiguration({mode:'editor',editorSetup});
    session=await createV19LocalSession({gameId:crypto.randomUUID(),configuration,seed:randomSeed(),atMs:Date.now(),now:()=>Date.now()});
    render();$('status').textContent=`편집한 시작 위치로 게임을 시작했습니다 · 백 ${editorSetup.decks.white.length}장 / 흑 ${editorSetup.decks.black.length}장`;
    return true;
  }catch(error){
    console.error('Custom editor setup rejected by V19:',error);
    $('status').textContent=`편집한 설정으로 시작하지 못했습니다: ${error.message}`;
    throw error;
  }finally{setBusy(false);render();}
}

const boardEditor=createBoardEditor({cards:CARD_CATALOG_V19,onStart:startFromEditor});


function renderDraft(game){
  const panel=$('draft-panel'), status=$('draft-status'), choicesEl=$('draft-choices');
  choicesEl.replaceChildren();
  const draft=game.cardState?.draft;
  const isDrafting=session.status==='DRAFTING'&&draft?.status==='PICKING'&&draft.offer;
  panel.hidden=!draft;
  if(!isDrafting){status.textContent=session.status==='ACTIVE'?'드래프트 완료':`현재 상태: ${session.status}`;return;}
  const actor=draft.pickingColor;
  status.textContent=`${draft.phase} · ${colorName(actor)} 차례 · 선택지 ${draft.offer.choices.length}개 중 1개를 선택하세요.`;
  for(const choice of draft.offer.choices){
    const card=cardById.get(choice.cardId);
    const button=createDraftChoiceButton(document,card,choice,{
      disabled:busy,
      onPick:choiceId=>pickCurrentDraft(choiceId)
    });
    choicesEl.append(button);
  }
}

async function pickCurrentDraft(choiceId){
  if(!session||busy)return;
  const game=currentGame(); const actor=game.cardState.draft.pickingColor; const offer=game.cardState.draft.offer;
  setBusy(true);
  try{
    const result=await session.pickDraft(actor,offer.offerId,choiceId,{expectedRevision:session.revision,atMs:Date.now()});
    if(!result.ok)throw new Error(result.code??'DRAFT_PICK_REJECTED');
    selectedSquare=null;selectedMoves=[];clearCardUse();
  }catch(error){console.error(error);$('status').textContent=`카드 선택 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}

function renderInventory(game){
  for(const ownerView of projectInventory(session,game,cardById)){
    const target=$(ownerView.owner==='white'?'white-inventory':'black-inventory');target.replaceChildren();
    if(!ownerView.cards.length){target.textContent='보유 카드 없음';continue;}
    for(const entry of ownerView.cards){
      const sourceItem=game.cardState.inventories[ownerView.owner].find(item=>item.cardInstanceId===entry.cardInstanceId);
      const button=createInventoryCardButton(document,entry,{
        disabled:busy,
        onUse:()=>beginCardUse(ownerView.owner,sourceItem)
      });
      target.append(button);
    }
  }
}

function clearCardUse(){selectedCardUse=null;}

function renderCardUse(){
  const panel=$('card-use-panel'),status=$('card-use-status'),choices=$('card-use-choices');
  choices.replaceChildren();
  if(!selectedCardUse){panel.hidden=true;return;}
  panel.hidden=false;
  const {card,mode,squares,targetQuery,choice}=selectedCardUse;
  const count=squares.length;
  status.dataset.cardUseMode=mode;
  renderCardIdentity(document,status,card,{variant:'action'});
  if(mode==='none'){
    choices.append(textNode('p','대상 칸 없이 원본 규칙 엔진에 카드 발동을 요청합니다.','hint'));
    const use=textNode('button','카드 발동');use.type='button';use.disabled=busy;use.addEventListener('click',dispatchSelectedNoTarget);choices.append(use);
  }else if(mode==='choice'){
    const availableChoices=selectedCardUse.choiceQuery.choices??[];
    if(!availableChoices.length){
      const explanation=card.id==='joker'
        ? '되돌릴 수 있는 사용 완료 액티브 카드가 없습니다. 먼저 다른 액티브 카드를 사용해야 합니다.'
        : '현재 원본 규칙 엔진이 허용하는 선택지가 없습니다.';
      choices.append(textNode('p',explanation,'hint'));
    }else{
      choices.append(textNode('p','원본 규칙 엔진이 제공한 선택지입니다.','hint'));
      for(const value of availableChoices){
        const choiceCardId=typeof value==='string'&&value.startsWith('card_')?value.slice(5).replaceAll('_','-'):null;
        const choiceCard=cardById.get(choiceCardId)??null;
        const valueLabel=choiceCard?.name??(typeof value==='string'?value:JSON.stringify(value));
        const button=createCardActionChoiceButton(document,choiceCard,valueLabel,{
          disabled:busy,
          onSelect:()=>dispatchSelectedChoice(value)
        });
        choices.append(button);
      }
    }
  }else if(mode==='choice-target'){
    choices.append(textNode('p','원본 규칙 엔진이 허용하는 방향을 선택한 뒤 보드에서 대상 칸을 선택하세요.','hint'));
    const options=selectedCardUse.choiceOptions??[];
    for(const option of options){
      const button=textNode('button',option.label);button.type='button';button.disabled=busy;button.addEventListener('click',()=>setCardTargetChoice(option.value));choices.append(button);
    }
    if(!options.length)choices.append(textNode('p','현재 선택 가능한 방향이나 대상 칸이 없습니다.','hint'));
  }else if(mode==='targets'){
    const min=targetQuery.requiredSquares??targetQuery.minSquares??card.selection.minSquares??1;
    const max=targetQuery.maxSquares??card.selection.maxSquares??min;
    choices.append(textNode('p',`보드에서 대상 칸을 선택하세요. 현재 ${count}칸 선택 · 최소 ${min}칸 / 최대 ${max}칸`,'hint'));
    if(count){
      choices.append(textNode('p',`선택: ${squares.join(', ')}`,'card-selection-summary'));
      const undoLast=textNode('button','마지막 대상 선택 취소');undoLast.type='button';undoLast.disabled=busy;undoLast.className='subtle-button';undoLast.addEventListener('click',undoLastCardTarget);choices.append(undoLast);
    }
    if(targetQuery.complete){
      const done=textNode('button','선택 완료 및 발동');done.type='button';done.disabled=busy;done.addEventListener('click',dispatchSelectedTargets);choices.append(done);
    }
    if(!targetQuery.squares?.length&&!targetQuery.complete)choices.append(textNode('p','현재 선택으로 가능한 다음 대상 칸이 없습니다.','hint'));
  }
  const cancel=textNode('button','선택 취소');cancel.type='button';cancel.disabled=busy;cancel.className='subtle-button';cancel.addEventListener('click',()=>{clearCardUse();render();});choices.append(cancel);
}

async function beginCardUse(color,item){
  if(!session||busy||session.status!=='ACTIVE')return;
  const game=currentGame(),card=cardById.get(item.cardId);
  if(color!==game.position.turn){$('status').textContent='현재 차례인 플레이어의 카드만 사용할 수 있습니다.';return;}
  const projected=projectInventory(session,game,cardById).find(group=>group.owner===color)?.cards.find(entry=>entry.cardInstanceId===item.cardInstanceId);
  if(!card||!projected?.canUse){$('status').textContent=`이 카드는 현재 직접 발동할 수 없습니다.${projected?.unavailableReason?` (${projected.unavailableReason})`:''} Passive 효과는 원본 획득/전이 규칙에 맡깁니다.`;return;}
  selectedSquare=null;selectedMoves=[];
  const choiceQuery=session.listCardChoices(color,item.cardInstanceId);
  if(choiceQuery.ok&&Array.isArray(choiceQuery.choices)){
    selectedCardUse={actor:color,item,card,mode:'choice',choiceQuery,squares:[],choice:null};
    render();return;
  }
  if(card.selection?.kind==='none'){
    selectedCardUse={actor:color,item,card,mode:'none',squares:[],choice:null};render();return;
  }
  if(card.id==='barricade'&&card.selection?.choiceRequired){
    const choiceOptions=[
      {value:'horizontal',label:'가로'},
      {value:'vertical',label:'세로'}
    ].map(option=>({...option,query:session.listCardTargets(color,item.cardInstanceId,[],option.value)}))
      .filter(option=>option.query.ok&&Array.isArray(option.query.squares)&&option.query.squares.length>0);
    selectedCardUse={actor:color,item,card,mode:'choice-target',choiceOptions,squares:[],choice:null};render();return;
  }
  const targetQuery=session.listCardTargets(color,item.cardInstanceId,[]);
  if(!targetQuery.ok){$('status').textContent=`${card.name}: 대상 조회 거부 (${targetQuery.code??targetQuery.reason??'UNKNOWN'})`;return;}
  selectedCardUse={actor:color,item,card,mode:'targets',targetQuery,squares:[],choice:null};render();
}

async function setCardTargetChoice(choice){
  if(!selectedCardUse||busy)return;
  const query=session.listCardTargets(selectedCardUse.actor,selectedCardUse.item.cardInstanceId,[],choice);
  if(!query.ok||!query.squares?.length){$('status').textContent=`선택지 거부: ${query.code??query.reason??'현재 가능한 대상 칸 없음'}`;return;}
  selectedCardUse.choice=choice;selectedCardUse.mode='targets';selectedCardUse.targetQuery=query;render();
}

async function selectCardTargetSquare(square){
  const state=selectedCardUse;
  if(!state||state.mode!=='targets'||busy)return;
  if(!state.targetQuery.squares?.includes(square))return;
  const next=[...state.squares,square];
  const query=session.listCardTargets(state.actor,state.item.cardInstanceId,next,state.choice);
  if(!query.ok){$('status').textContent=`대상 선택 거부: ${query.code??query.reason??'UNKNOWN'}`;return;}
  state.squares=next;state.targetQuery=query;render();
}

function undoLastCardTarget(){
  const state=selectedCardUse;
  if(!state||state.mode!=='targets'||!state.squares.length||busy)return;
  const next=state.squares.slice(0,-1);
  const query=session.listCardTargets(state.actor,state.item.cardInstanceId,next,state.choice);
  if(!query.ok){$('status').textContent=`선택 복원 거부: ${query.code??query.reason??'UNKNOWN'}`;return;}
  state.squares=next;state.targetQuery=query;render();
}

async function runCardAction(action){
  if(!session||busy||!selectedCardUse)return;
  setBusy(true);
  try{
    const result=await action();
    if(!result.ok)throw new Error(result.code??result.reason??'CARD_ACTION_REJECTED');
    $('status').textContent=`${selectedCardUse.card.name} 발동 완료`;
    clearCardUse();selectedSquare=null;selectedMoves=[];
  }catch(error){console.error(error);$('status').textContent=`카드 발동 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}

function dispatchSelectedNoTarget(){
  const state=selectedCardUse;if(!state)return;
  return runCardAction(()=>session.dispatchCardWithoutTargets(state.actor,state.item.cardInstanceId,{expectedRevision:session.revision,atMs:Date.now()}));
}
function dispatchSelectedChoice(choice){
  const state=selectedCardUse;if(!state)return;
  return runCardAction(()=>session.dispatchCardChoice(state.actor,state.choiceQuery,choice,{atMs:Date.now()}));
}
function dispatchSelectedTargets(){
  const state=selectedCardUse;if(!state||!state.targetQuery.complete)return;
  return runCardAction(()=>session.dispatchCardSelection(state.actor,state.targetQuery,state.squares,state.choice,{atMs:Date.now()}));
}

function gameInventoriesForResponses(){
  const game=currentGame();
  return ['white','black'].flatMap(owner=>game?.cardState?.inventories?.[owner]??[]);
}

function renderResponses(){
  const panel=$('response-panel'),list=$('response-choices');list.replaceChildren();
  const windows=[];
  for(const actor of ['white','black'])for(const window of session.responseChoices(actor))windows.push({actor,window});
  panel.hidden=windows.length===0;
  const inventories=gameInventoriesForResponses();
  for(const {actor,window} of windows){
    const sourceItem=inventories.find(item=>item.cardInstanceId===window.sourceCardInstanceId);
    const responseCard=sourceItem?cardById.get(sourceItem.cardId)??null:null;
    const item=createResponseItem(document,colorName(actor),window,responseCard,{
      disabled:busy,
      onChoose:choice=>runResponse(actor,window,choice)
    });
    list.append(item);
  }
}

async function runResponse(actor,window,choice){
  setBusy(true);
  try{
    const result=await session.dispatchCardResponse(actor,window,choice,{expectedRevision:session.revision,atMs:Date.now()});
    if(!result.ok)throw new Error(result.code??'CARD_RESPONSE_REJECTED');
    clearCardUse();selectedSquare=null;selectedMoves=[];
  }catch(error){console.error(error);$('status').textContent=`카드 응답 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}

function renderHistory(snapshot){
  const list=$('move-list');list.replaceChildren();
  $('move-list-count').textContent=String(snapshot.history.length);
  for(const [index,item] of snapshot.history.entries()){
    const action=item.action;const payload=action?.payload??{};
    if(action?.kind==='draft_pick'){
      const chosen=payload.choiceId;
      const offer=item.game?.cardState?.draft?.offer;
      const label=`${colorName(item.actor)} 드래프트 선택`;
      list.append(textNode('li',`${label} (${chosen?.slice(0,9)??''}…)`));
    }else if(action?.kind==='piece_move'){
      const number=snapshot.history.slice(0,index).filter(x=>x.action?.kind==='piece_move').length+1;
      list.append(textNode('li',`${number}. ${colorName(item.actor)} ${payload.from} → ${payload.to}${payload.promotion?` = ${payload.promotion}`:''}`));
    }else if(action?.kind==='card_action'){
      const owned=item.game?.cardState?.inventories?.[item.actor]?.find(card=>card.cardInstanceId===payload.cardInstanceId);
      list.append(textNode('li',`${colorName(item.actor)} · ${cardName(owned?.cardId??'')} 사용`));
    }else if(action?.kind==='card_response'){
      list.append(textNode('li',`${colorName(item.actor)} · 카드 응답 (${payload.choice})`));
    }else{
      list.append(textNode('li',`${colorName(item.actor)} · ${action?.kind??'기타 액션'}`));
    }
  }
}

function render(){
  if(!session){$('draft-panel').hidden=true;scheduleSessionDeadlines();return;}
  const snapshot=session.snapshot();const game=snapshot.game;
  renderBoard(boardEl,game,{selectedSquare,selectedMoves,selectedCardUse,onSquare,lastAction:snapshot.history.at(-1)??null,kingThreatReport:snapshot.kingThreatReport??game.kingThreatReport??null,blockedKingThreatReport:snapshot.blockedKingThreatReport??game.blockedKingThreatReport??null,revision:snapshot.revision});renderDraft(game);renderInventory(game);renderCardUse();renderResponses();renderHistory(snapshot);
  const active=session.status==='ACTIVE';
  const drafting=session.status==='DRAFTING';
  const turn=game.position.turn;
  const boardStatus=game.position.status;
  let status='';
  if(drafting){status=`카드 드래프트 진행 중 · ${colorName(game.cardState.draft.pickingColor)} 선택 차례`;}
  else if(active){status=`${colorName(turn)}의 차례입니다.${boardStatus!=='active'?` · ${boardStatus}`:''}`;}
  else status=`게임 상태: ${session.status}${game.position.winner?` · ${colorName(game.position.winner)} 승리`:''}`;
  $('status').textContent=status;
  $('white-status').textContent=active&&turn==='white'?'두는 중':'대기';
  $('black-status').textContent=active&&turn==='black'?'두는 중':'대기';
  $('selection').textContent=selectedCardUse?.mode==='targets'?`${selectedCardUse.card.name} 대상 선택 · ${selectedCardUse.squares.join(', ')||'보드에서 강조된 칸을 선택'}`:selectedSquare?`${selectedSquare} 선택됨 · 원본 규칙 엔진이 허용한 이동만 강조합니다.`:'기물을 선택하거나 현재 차례의 카드를 선택하세요.';
  $('save-export').disabled=busy;
  $('undo').disabled=busy||snapshot.history.length===0;
  $('offer-draw').disabled=busy||!active;
  $('resign').disabled=busy||!active;
  $('game-mode-badge').textContent=String(game.configuration.mode??$('game-mode').value).toUpperCase();
  updateTerminalElements(document,game,session.status);
  renderClockPanels();
  scheduleSessionDeadlines();
  window.dispatchEvent(new Event('augmentchess:session-changed'));
}

// Narrow local-only bridge for persistence UI modules. All restoration still
// goes through CanonicalEditorSession.restore via the V19 session adapter.
window.augmentChessLocalSession=Object.freeze({
  snapshot:()=>session?.snapshot()??null,
  status:()=>session?.status??null,
  async restore(snapshot){
    if(busy)return {ok:false,code:'SESSION_BUSY'};
    setBusy(true);
    try{
      const restored=await restoreV19LocalSession(snapshot,{now:()=>Date.now()});
      if(sessionDeadlineTimer!==null){clearTimeout(sessionDeadlineTimer);sessionDeadlineTimer=null;}
      if(clockDisplayTimer!==null){clearTimeout(clockDisplayTimer);clockDisplayTimer=null;}
      session=restored;selectedSquare=null;selectedMoves=[];clearCardUse();
      render();
      return {ok:true,status:session.status,revision:session.revision};
    }catch(error){
      return {ok:false,code:error.message||'RESTORE_FAILED'};
    }finally{setBusy(false);render();}
  }
});

async function chooseIntent(intents,destination){
  if(intents.length===1)return intents[0];
  const dialog=$('move-choice-dialog'), options=$('move-choice-options');
  $('move-choice-hint').textContent=`${destination}으로 이동하는 선택지가 ${intents.length}개 있습니다.`;
  options.replaceChildren();
  return new Promise(resolve=>{
    pendingMoveResolve=resolve;
    for(const intent of intents){
      const payload=intent.intent.payload??{};
      const label=payload.promotion?`프로모션: ${payload.promotion}`:payload.choiceId??intent.intent.kind;
      const button=textNode('button',label);button.type='button';
      button.addEventListener('click',()=>{dialog.close();pendingMoveResolve=null;resolve(intent);});options.append(button);
    }
    dialog.addEventListener('close',()=>{if(pendingMoveResolve){pendingMoveResolve=null;resolve(null);}},{once:true});
    dialog.showModal();
  });
}

async function commitMove(allowed){
  const intent=await chooseIntent(allowed,allowed[0]?.intent?.payload?.to??'선택한 칸');
  if(!intent)return;
  setBusy(true);
  try{
    const actor=session.game.position.turn;
    const result=await session.dispatch(actor,intent.intent,{expectedRevision:session.revision,atMs:Date.now()});
    if(!result.ok)throw new Error(result.code??'MOVE_REJECTED');
    selectedSquare=null;selectedMoves=[];clearCardUse();
  }catch(error){console.error(error);$('status').textContent=`이동 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}

async function onSquare(square){
  if(!session||busy||session.status!=='ACTIVE')return;
  if(selectedCardUse?.mode==='targets'){await selectCardTargetSquare(square);return;}
  const game=currentGame();const [file,rank]=[square[0],Number(square[1])];const col='abcdefgh'.indexOf(file);const row=8-rank;
  if(selectedSquare){
    const matches=selectedMoves.filter(move=>moveCoversSquare(move,square));
    if(matches.length){await commitMove(matches);return;}
  }
  const code=game.position.board[row][col];
  const largeOwner=findLargePieceAtSquare(game,square);
  const pieceColor=largeOwner?.piece?.color??(code?(code[0]==='w'?'white':'black'):null);
  const isActorPiece=pieceColor===game.position.turn&&(Boolean(code)||Boolean(largeOwner));
  if(isActorPiece){
    const origin=largeOwner?.anchor??square;
    selectedSquare=origin;
    const query=session.listMoves(game.position.turn,origin);
    selectedMoves=selectableMovesFromQuery(query);
  }else{selectedSquare=null;selectedMoves=[];}
  render();
}

async function doUndo(){
  if(!session||busy)return;setBusy(true);
  try{const result=await session.undo(Date.now());if(!result.ok)throw new Error(result.code??'UNDO_REJECTED');selectedSquare=null;selectedMoves=[];clearCardUse();}
  catch(error){console.error(error);$('status').textContent=`되돌리기 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}
async function doResign(){
  if(!session||busy||session.status!=='ACTIVE')return;
  setBusy(true);
  try{const actor=session.game.position.turn;const result=await session.resign(actor,{expectedRevision:session.revision,atMs:Date.now()});if(!result.ok)throw new Error(result.code??'RESIGN_REJECTED');}
  catch(error){console.error(error);$('status').textContent=`기권 처리 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}
async function doDraw(){
  if(!session||busy||session.status!=='ACTIVE')return;
  setBusy(true);
  try{const actor=session.game.position.turn;const result=await session.agreeDraw(actor,{expectedRevision:session.revision,atMs:Date.now()});if(!result.ok)throw new Error(result.code??'DRAW_REJECTED');}
  catch(error){console.error(error);$('status').textContent=`무승부 처리 실패: ${error.message}`;}
  finally{setBusy(false);render();}
}

function renderCatalog(){
  const query=$('card-search').value;const category=$('card-category').value;const rarity=$('card-rarity').value;const enabledOnly=$('card-status').value==='enabled';
  const filtered=searchCards({query,category,rarity,enabledOnly});
  $('catalog-summary').textContent=`원본 ${CARD_CATALOG_V19_METADATA.total}개 · 사용 가능 ${CARD_CATALOG_V19_METADATA.enabled}개 · 비활성 ${CARD_CATALOG_V19_METADATA.disabled}개 · 현재 ${filtered.length}개 표시`;
  const list=$('card-results');list.replaceChildren();
  if(!filtered.length){list.append(textNode('p','검색 결과가 없습니다.','hint'));return;}
  for(const card of filtered){
    const button=createCatalogCardButton(document,card,{
      selected:selectedCatalogCardId===card.id,
      onSelect:selected=>{
        selectedCatalogCardId=selected.id;
        renderCatalog();
        renderCardDetail(selected);
      }
    });
    list.append(button);
  }
}
function renderCardDetail(card){
  renderCardDetailView(document,$('card-detail'),card);
}

$('card-search').addEventListener('input',renderCatalog);$('card-category').addEventListener('change',renderCatalog);$('card-rarity').addEventListener('change',renderCatalog);$('card-status').addEventListener('change',renderCatalog);
$('new-game').addEventListener('click',createNewGame);$('open-board-editor').addEventListener('click',()=>{try{boardEditor.open();}catch(error){console.error('Board editor failed to initialize:',error);$('status').textContent=`보드 편집기를 열지 못했습니다: ${error.message}`;document.body.classList.remove('simple-board-editor-open');document.documentElement.classList.remove('simple-board-editor-open');}});$('terminal-new-game').addEventListener('click',createNewGame);$('save-export').addEventListener('click',exportCurrentSave);$('undo').addEventListener('click',doUndo);$('resign').addEventListener('click',doResign);$('offer-draw').addEventListener('click',doDraw);
$('move-choice-dialog').addEventListener('close',()=>{if(pendingMoveResolve){pendingMoveResolve(null);pendingMoveResolve=null;}});
renderCatalog();createNewGame();
