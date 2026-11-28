import { createBoardEditor, createDefaultEditorSetup } from './native-board-editor.js';
import { getCardImageUrl, getPieceImageUrl } from './asset-resolver.js';
import { largeBodyClipPath } from './large-piece-geometry.js';
import { findNativeLargePieceAt, nativeLargePieceDescriptor, parseNativeSquare } from './native-board-geometry.js';

const $ = (id) => document.getElementById(id);
const boardNode = $('native-board');
const state = { meta: null, editor: null, snapshot: null, selectedSquare: null, flipped: false, busy: false };

const CANONICAL_TO_EDITOR = {
  'big-rook':'bigRook','big-bishop':'bigBishop','omega-chesstron':'omegaChesstron','prime-minister':'primeMinister',
  'standard-bearer':'standardBearer','baby-bear':'babyBear','magic-girl':'magicGirl','siege-ram':'siegeRam',
  'royal-knight':'royalKnight','transmission-tower':'transmissionTower','revolving-door':'revolvingDoor',
  'don-quixote':'donQuixote','berolina-pawn':'berolinaPawn','colossus-core':'core','unicorn':'pegasus','alibaba':'eagle'
};
const PIECE_SYMBOL = {
  king:'♔',queen:'♕',rook:'♖',bishop:'♗',knight:'♘',pawn:'♙',monster:'♟',
};
const MOVE_PATTERN = /^[a-h][1-8][a-h][1-8](?:[qrbn]|:[a-z0-9-]+)?$/;

async function api(path, body = undefined) {
  const response = await fetch(path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function setBusy(value) {
  state.busy = value;
  $('native-new-game').disabled = value;
  $('native-open-editor').disabled = value;
  $('native-undo').disabled = value || !(state.snapshot?.history?.length);
  $('native-export-state').disabled = value || !state.snapshot;
}

function showError(message) {
  const node = $('native-error');
  node.textContent = message;
  node.hidden = !message;
}

function setStatus(message) { $('native-status').textContent = message; }

async function startFromEditor(setup) {
  showError('');
  setBusy(true);
  try {
    const snapshot = await api('/api/session', { setup });
    applySnapshot(snapshot);
    setStatus('Native C++ Game / State에서 초기 상태를 생성했습니다.');
    return true;
  } catch (error) {
    showError(error.message);
    throw error;
  } finally {
    setBusy(false);
  }
}

async function createDefaultGame() {
  if (!state.editor) return;
  await startFromEditor(createDefaultEditorSetup());
}

function nativeColorName(player) {
  return player === 0 ? '백' : player === 1 ? '흑' : 'Chance';
}

function spriteType(type) { return CANONICAL_TO_EDITOR[type] || type; }

function squareFromIndex(row, col) { return `${'abcdefgh'[col]}${8-row}`; }

function moveActions() {
  return (state.snapshot?.actionOptions || []).filter(item => MOVE_PATTERN.test(item.action));
}

function selectedMoves() {
  if (!state.selectedSquare) return [];
  return moveActions().filter(item => item.action.slice(0,2) === state.selectedSquare);
}

function renderBoard() {
  const snapshot = state.snapshot;
  if (!snapshot) return;
  boardNode.replaceChildren();
  const selected = state.selectedSquare;
  const moves = selectedMoves();
  const targets = new Map();
  for (const option of moves) {
    const target = option.action.slice(2,4);
    targets.set(target, targets.has(target) || Boolean(snapshot.board[8-Number(target[1])]?.['abcdefgh'.indexOf(target[0])] || findNativeLargePieceAt(snapshot, target)) );
  }
  const lastAction = snapshot.history?.at(-1) || '';
  const lastFrom = MOVE_PATTERN.test(lastAction) ? lastAction.slice(0,2) : '';
  const lastTo = MOVE_PATTERN.test(lastAction) ? lastAction.slice(2,4) : '';
  const largePieces = [];
  for (let visualRow = 0; visualRow < 8; visualRow++) {
    for (let visualCol = 0; visualCol < 8; visualCol++) {
      const row = state.flipped ? 7-visualRow : visualRow;
      const col = state.flipped ? 7-visualCol : visualCol;
      const square = squareFromIndex(row,col);
      const piece = snapshot.board[row][col];
      const cell = document.createElement('button');
      cell.type = 'button';
      cell.className = `square native-square ${(row+col)%2 ? 'dark':'light'}`;
      cell.dataset.square = square;
      cell.setAttribute('role','gridcell');
      cell.setAttribute('aria-label', `${square}${piece ? ` ${piece.color} ${piece.type}` : ' 빈 칸'}`);
      if (selected === square) cell.classList.add('selected');
      if (targets.has(square)) cell.classList.add(piece ? 'legal-capture' : 'legal-target');
      if (square === lastFrom) cell.classList.add('last-from');
      if (square === lastTo) cell.classList.add('last-to');
      if (visualCol === 0) {
        const rank = document.createElement('span'); rank.className = 'native-square-label'; rank.textContent = String(8-row); cell.append(rank);
      }
      if (visualRow === 7) {
        const file = document.createElement('span'); file.className = 'native-square-label native-file-label'; file.textContent = 'abcdefgh'[col]; cell.append(file);
      }
      if (piece) {
        const descriptor = nativeLargePieceDescriptor(piece, square);
        if (descriptor) largePieces.push(descriptor);
        const imageColor = piece.color;
        const imageUrl = descriptor || imageColor === 'neutral' ? null : getPieceImageUrl(imageColor, spriteType(piece.type));
        if (descriptor) {
          // The large body is rendered once as an overlay spanning its full footprint.
        } else if (imageUrl) {
          const image = document.createElement('img');
          image.className = 'native-piece-image'; image.src = imageUrl; image.alt = `${piece.color} ${piece.type}`; image.draggable = false;
          image.onerror = () => { image.remove(); appendPieceFallback(cell,piece); };
          cell.append(image);
        } else appendPieceFallback(cell,piece);
      }
      cell.addEventListener('click', () => onSquareClick(square));
      boardNode.append(cell);
    }
  }
  // V19 renders large pieces as a single body over their complete 2×2 / 3×3 footprint.
  // The underlying Native State still stores one identity at its storage square.
  for (const descriptor of largePieces) {
    const { piece, storageSquare, anchor, span, missing } = descriptor;
    const overlay = document.createElement('span');
    overlay.className = `native-large-piece-overlay${selected === storageSquare ? ' selected-origin' : ''}`;
    overlay.setAttribute('aria-hidden', 'true');
    const displayRow = state.flipped ? 8 - anchor.row - span : anchor.row;
    const displayCol = state.flipped ? 8 - anchor.col - span : anchor.col;
    overlay.style.top = `${displayRow * 12.5}%`;
    overlay.style.left = `${displayCol * 12.5}%`;
    overlay.style.width = `${span * 12.5}%`;
    overlay.style.height = `${span * 12.5}%`;
    overlay.style.clipPath = largeBodyClipPath({ attributes: { largeMissingCells: missing } }, state.flipped);
    const imageUrl = piece.color === 'neutral' ? null : getPieceImageUrl(piece.color, spriteType(piece.type));
    if (imageUrl) {
      const image = document.createElement('img');
      image.src = imageUrl; image.alt = ''; image.draggable = false;
      image.onerror = () => { image.remove(); overlay.textContent = PIECE_SYMBOL[piece.type] || '?'; };
      overlay.append(image);
    } else overlay.textContent = PIECE_SYMBOL[piece.type] || '?';
    boardNode.append(overlay);
  }
}

function renderSelectedPieceInfo() {
  const host = $('native-piece-info');
  if (!host) return;
  host.replaceChildren();
  if (!state.snapshot || !state.selectedSquare) {
    const hint = document.createElement('p');
    hint.className = 'hint';
    hint.textContent = '보드에서 기물을 선택하면 Native State의 기물 identity와 관측 가능한 속성이 표시됩니다.';
    host.append(hint);
    return;
  }
  const row = 8 - Number(state.selectedSquare[1]);
  const col = 'abcdefgh'.indexOf(state.selectedSquare[0]);
  const piece = state.snapshot.board[row]?.[col];
  if (!piece) {
    const hint = document.createElement('p'); hint.className = 'hint'; hint.textContent = `${state.selectedSquare} · 빈 칸`;
    host.append(hint); return;
  }
  const heading = document.createElement('div'); heading.className = 'native-piece-info-heading';
  const title = document.createElement('strong'); title.textContent = `${state.selectedSquare} · ${piece.color === 'white' ? '백' : piece.color === 'black' ? '흑' : '중립'} ${piece.type}`;
  const subtitle = document.createElement('small'); subtitle.textContent = `baseType=${piece.baseType || '—'} · moved=${piece.moved ? 'true' : 'false'}`;
  heading.append(title, subtitle); host.append(heading);
  const identity = document.createElement('code'); identity.className = 'native-piece-identity';
  identity.textContent = `pieceId: ${piece.id || '(viewer projection에서 비공개)'}`; host.append(identity);
  const attrs = piece.attributes || {};
  const visible = Object.entries(attrs).filter(([key, value]) => {
    if (key === 'moved') return false;
    if (value === '' || value === '0' || value === '-1' || value === '[]' || value === 'false') return false;
    return true;
  });
  if (!visible.length) {
    const empty = document.createElement('p'); empty.className = 'hint'; empty.textContent = '추가로 표시할 관측 가능 속성이 없습니다.'; host.append(empty); return;
  }
  const list = document.createElement('dl'); list.className = 'native-piece-attribute-list';
  for (const [key, value] of visible) {
    const term = document.createElement('dt'); term.textContent = key;
    const detail = document.createElement('dd'); detail.textContent = value;
    list.append(term, detail);
  }
  host.append(list);
}

function appendPieceFallback(cell,piece) {
  const span = document.createElement('span');
  span.className = `native-piece-fallback ${piece.color}`;
  span.textContent = PIECE_SYMBOL[piece.type] || (piece.color === 'neutral' ? '◆' : String(piece.type || '?').slice(0,1).toUpperCase());
  cell.append(span);
}

async function onSquareClick(square) {
  if (state.busy || !state.snapshot || state.snapshot.terminal || state.snapshot.isChance) return;
  const snapshot = state.snapshot;
  const playerColor = snapshot.currentPlayer === 0 ? 'white' : 'black';
  const r = 8-Number(square[1]), c = 'abcdefgh'.indexOf(square[0]);
  let pieceSquare = square;
  let piece = snapshot.board[r][c];
  if (!piece) {
    const large = findNativeLargePieceAt(snapshot, square);
    if (large) {
      pieceSquare = large.storageSquare;
      const storage = parseNativeSquare(pieceSquare);
      piece = storage ? snapshot.board[storage.row]?.[storage.col] : null;
    }
  }
  if (state.selectedSquare) {
    const candidates = selectedMoves().filter(item => item.action.slice(2,4) === square);
    if (candidates.length === 1) return applyAction(candidates[0].action);
    if (candidates.length > 1) return showActionChoices(candidates, '승격 또는 이동 결과 선택');
  }
  if (piece && piece.color === playerColor) {
    state.selectedSquare = pieceSquare;
    const moves = selectedMoves();
    $('native-selection-hint').textContent = `${pieceSquare} · ${piece.type} · Native legal move ${moves.length}개`;
  } else {
    state.selectedSquare = null;
    $('native-selection-hint').textContent = '기물을 선택하세요.';
  }
  renderBoard(); renderSelectedPieceInfo();
}

function showActionChoices(options, title) {
  $('native-selection-hint').textContent = title;
  const host = $('native-card-actions');
  const group = document.createElement('details'); group.className = 'native-action-group'; group.open = true;
  const summary = document.createElement('summary'); summary.textContent = title; group.append(summary);
  const list = document.createElement('div'); list.className = 'native-action-options';
  for (const option of options) list.append(makeActionButton(option));
  group.append(list); host.prepend(group);
}

function makeActionButton(option) {
  const button = document.createElement('button');
  button.type = 'button'; button.className = 'native-action-option';
  button.textContent = option.label;
  button.addEventListener('click', () => applyAction(option.action));
  return button;
}

function groupCardActions(options) {
  const groups = new Map();
  for (const option of options) {
    const parts = option.action.split(':');
    const cardId = parts[1] || 'other';
    if (!groups.has(cardId)) groups.set(cardId, []);
    groups.get(cardId).push(option);
  }
  return groups;
}

function renderActionPanel() {
  const snapshot = state.snapshot;
  const host = $('native-card-actions'); host.replaceChildren();
  $('native-action-count').textContent = String(snapshot.actionOptions.length);
  $('native-actions-count').textContent = `Legal actions ${snapshot.legalActionCount}`;
  const nonMoves = snapshot.actionOptions.filter(option => !MOVE_PATTERN.test(option.action));
  if (snapshot.isChance) {
    $('native-selection-hint').textContent = 'Chance Node: 실제 Native 확률 분포에 따른 결과를 선택하거나 무작위로 진행하세요.';
  } else {
    $('native-selection-hint').textContent = state.selectedSquare
      ? `${state.selectedSquare}에서 이동 가능한 수 ${selectedMoves().length}개`
      : '기물을 선택하세요. 카드 행동은 아래에 표시됩니다.';
  }
  if (!nonMoves.length && !snapshot.isChance) {
    const note = document.createElement('p'); note.className = 'hint'; note.textContent = '현재 별도의 카드/선택 행동이 없습니다.'; host.append(note);
  }
  for (const [cardId, options] of groupCardActions(nonMoves)) {
    const group = document.createElement('details'); group.className = 'native-action-group';
    const summary = document.createElement('summary');
    const title = state.meta.cards.find(card => card.id === cardId)?.name || cardId;
    const count = document.createElement('small'); count.textContent = `${options.length}개`;
    summary.textContent = `카드 행동 · ${title}`; summary.append(count); group.append(summary);
    const list = document.createElement('div'); list.className = 'native-action-options';
    for (const option of options) list.append(makeActionButton(option));
    group.append(list); host.append(group);
  }
  const chanceHost = $('native-chance-actions'); chanceHost.hidden = !snapshot.isChance;
  chanceHost.replaceChildren();
  if (snapshot.isChance) {
    const text = document.createElement('p'); text.textContent = '확률 분기는 Native State의 chance_outcomes() 결과입니다. 무작위 선택은 표기된 확률에 비례해 수행합니다.';
    chanceHost.append(text);
    const randomButton = document.createElement('button'); randomButton.type = 'button'; randomButton.textContent = '확률에 따라 무작위 결과 진행';
    randomButton.addEventListener('click', applyRandomChance); chanceHost.append(randomButton);
    const outcomes = document.createElement('div'); outcomes.className = 'native-chance-options';
    for (const outcome of snapshot.chanceOptions) {
      const button = document.createElement('button'); button.type = 'button';
      const label = document.createElement('span'); label.textContent = outcome.action.replace(/^chance:/,'');
      const probability = document.createElement('strong'); probability.textContent = outcome.probability == null ? '확률 미제공' : `${(outcome.probability*100).toFixed(2)}%`;
      button.append(label,probability); button.addEventListener('click',()=>applyAction(outcome.action)); outcomes.append(button);
    }
    chanceHost.append(outcomes);
  }
}

function renderInventory() {
  for (const color of ['white','black']) {
    const host = $(`native-${color}-cards`); host.replaceChildren();
    const cards = state.snapshot.cards.filter(card => card.color === color);
    if (!cards.length) { const empty = document.createElement('span'); empty.className='hint'; empty.textContent='보유 카드 없음'; host.append(empty); continue; }
    for (const card of cards) {
      const item = document.createElement('article'); item.className = 'native-inventory-card';
      const image = document.createElement('img'); image.src = getCardImageUrl(card.cardId) || ''; image.alt = '';
      const copy = document.createElement('div');
      const name = document.createElement('strong'); name.textContent = card.name;
      const detail = document.createElement('small'); detail.textContent = `${card.status} · uses ${card.uses === '-1' ? '∞' : card.uses}`;
      copy.append(name,detail); item.append(image,copy); host.append(item);
    }
  }
}

function renderHistory() {
  const history = state.snapshot.history || [];
  $('native-history-count').textContent = String(history.length);
  const list = $('native-history'); list.replaceChildren();
  history.forEach((action,index) => {
    const item = document.createElement('li');
    if (MOVE_PATTERN.test(action)) {
      const promotion = action.match(/^[a-h][1-8][a-h][1-8]([qrbn])$/)?.[1];
      const specialType = action.match(/:([a-z0-9-]+)$/)?.[1];
      item.textContent = `${Math.floor(index/2)+1}. ${action.slice(0,2)} → ${action.slice(2,4)}${promotion ? ` =${promotion}` : specialType ? ` · ${specialType}` : ''}`;
    } else item.textContent = action;
    list.append(item);
  });
  list.scrollTop = list.scrollHeight;
}

function renderSnapshotDiagnostics() {
  const snapshot = state.snapshot;
  $('native-session-id').textContent = snapshot.sessionId;
  $('native-fen').textContent = snapshot.fen;
  $('native-viewer').textContent = nativeColorName(snapshot.viewer);
  $('native-installations').textContent = JSON.stringify(snapshot.installations);
  $('native-global-effects').textContent = JSON.stringify(snapshot.globalEffects);
}

function applySnapshot(snapshot) {
  state.snapshot = snapshot;
  state.selectedSquare = null;
  const current = snapshot.currentPlayer;
  $('native-white-strip').classList.toggle('active', current === 0);
  $('native-black-strip').classList.toggle('active', current === 1);
  $('native-white-status').textContent = current === 0 ? '현재 행동 주체' : '대기';
  $('native-black-status').textContent = current === 1 ? '현재 행동 주체' : '대기';
  $('native-turn').textContent = `Turn ${current === -1 ? 'Chance' : nativeColorName(current)}`;
  $('native-actions-count').textContent = `Legal actions ${snapshot.legalActionCount}`;
  $('native-mode-badge').textContent = 'NORMAL · 8×8';
  if (snapshot.terminal) {
    $('native-terminal').hidden = false;
    $('native-terminal-title').textContent = snapshot.winner === -1 ? '무승부 / 종료' : `${nativeColorName(snapshot.winner)} 승리`;
    $('native-terminal-detail').textContent = snapshot.termination || 'Native State가 terminal 상태에 도달했습니다.';
    setStatus('게임이 종료되었습니다.');
  } else {
    $('native-terminal').hidden = true;
    setStatus(snapshot.isChance ? 'Chance Node: 확률 결과를 처리해야 합니다.' : `${nativeColorName(current)} 차례입니다.`);
  }
  renderBoard(); renderSelectedPieceInfo(); renderActionPanel(); renderInventory(); renderHistory(); renderSnapshotDiagnostics();
  $('native-undo').disabled = state.busy || snapshot.history.length === 0;
  $('native-export-state').disabled = false;
}

async function applyAction(action) {
  if (state.busy || !state.snapshot) return;
  setBusy(true); showError('');
  try { applySnapshot(await api('/api/action',{sessionId:state.snapshot.sessionId,action})); }
  catch(error) { showError(error.message); }
  finally { setBusy(false); if(state.snapshot) applySnapshot(state.snapshot); }
}

async function applyRandomChance() {
  if (state.busy || !state.snapshot) return;
  setBusy(true); showError('');
  try { applySnapshot(await api('/api/chance/random',{sessionId:state.snapshot.sessionId})); }
  catch(error) { showError(error.message); }
  finally { setBusy(false); if(state.snapshot) applySnapshot(state.snapshot); }
}

async function undo() {
  if (state.busy || !state.snapshot) return;
  setBusy(true); showError('');
  try { applySnapshot(await api('/api/undo',{sessionId:state.snapshot.sessionId})); }
  catch(error) { showError(error.message); }
  finally { setBusy(false); if(state.snapshot) applySnapshot(state.snapshot); }
}

function exportSnapshot() {
  if (!state.snapshot) return;
  const artifact = {
    format: 'augment-chess-native-gui-snapshot-v1',
    game: 'augment_chess_v19_native_large_effects_dev',
    note: 'This is the viewer-projected GUI snapshot and action log, not a restorable authoritative state.',
    ...state.snapshot,
  };
  const blob = new Blob([JSON.stringify(artifact,null,2)],{type:'application/json'});
  const url = URL.createObjectURL(blob); const link = document.createElement('a');
  link.href=url; link.download='augmentchess-native-session-snapshot.json'; link.click(); URL.revokeObjectURL(url);
}

async function initialize() {
  try {
    state.meta = await api('/api/meta');
    state.editor = createBoardEditor({ cards: state.meta.cards, onStart: startFromEditor });
    $('native-open-editor').addEventListener('click',()=>state.editor.open());
    $('native-flip-board').addEventListener('click',()=>{state.flipped=!state.flipped;renderBoard();});
    $('native-new-game').addEventListener('click',createDefaultGame);
    $('native-terminal-new').addEventListener('click',createDefaultGame);
    $('native-undo').addEventListener('click',undo);
    $('native-export-state').addEventListener('click',exportSnapshot);
    await createDefaultGame();
    setStatus(`Native backend ready · ${state.meta.cards.length} enabled AI-eligible cards in the editor catalog.`);
  } catch (error) {
    setStatus('Native GUI 초기화에 실패했습니다.');
    showError(error.message);
  }
}

initialize();
