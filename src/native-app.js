import { createBoardEditor, createDefaultEditorSetup } from './native-board-editor.js';
import { resolveExpansionSquareEffects, resolvePieceDisplayState, resolvePieceEffects } from './piece-effects.js';
import { createNativeVisualContext } from './native-state-projection.js';
import { getCardImageUrl, getPieceImageUrl } from './asset-resolver.js';
import { largeBodyClipPath } from './large-piece-geometry.js';
import { findNativeLargePieceAt, nativeLargePieceDescriptor, parseNativeSquare } from './native-board-geometry.js';
import { actionData, cardSelectionProjection, moveOptionCoversSquare, moveOptionsFromOrigin, parseNativeAction } from './native-action-model.js';

const $ = (id) => document.getElementById(id);
const boardNode = $('native-board');
const state = { meta: null, editor: null, snapshot: null, selectedSquare: null, cardSelection: null, flipped: false, busy: false };

const CANONICAL_TO_EDITOR = {
  'big-rook':'bigRook','big-bishop':'bigBishop','omega-chesstron':'omegaChesstron','prime-minister':'primeMinister',
  'standard-bearer':'standardBearer','baby-bear':'babyBear','magic-girl':'magicGirl','siege-ram':'siegeRam',
  'royal-knight':'royalKnight','transmission-tower':'transmissionTower','revolving-door':'revolvingDoor',
  'don-quixote':'donQuixote','berolina-pawn':'berolinaPawn','colossus-core':'core','unicorn':'pegasus','alibaba':'eagle'
};
const PIECE_SYMBOL = {
  king:'♔',queen:'♕',rook:'♖',bishop:'♗',knight:'♘',pawn:'♙',monster:'♟',
};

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
  return (state.snapshot?.actionOptions || []).map(actionData)
    .filter(item => item.kind === 'move' && item.selectable !== false);
}

function selectedMoves() {
  return moveOptionsFromOrigin(state.snapshot?.actionOptions || [], state.selectedSquare);
}

function cardSelectionState(selection = state.cardSelection) {
  return selection
    ? cardSelectionProjection(selection.candidates, selection.squares, selection.choice)
    : { viable: [], nextTargets: [], complete: [] };
}

function viableCardActions(selection = state.cardSelection) {
  return cardSelectionState(selection).viable;
}

function cardNextTargets(selection = state.cardSelection) {
  if (selection?.choiceRequired && !selection.choice) return [];
  return cardSelectionState(selection).nextTargets;
}

function cardCompleteActions(selection = state.cardSelection) {
  if (selection?.choiceRequired && !selection.choice) return [];
  return cardSelectionState(selection).complete;
}

function chooseCardTargetChoice(choice) {
  const selection = state.cardSelection;
  if (!selection?.choiceRequired || !selection.choiceOptions.includes(choice)) return;
  selection.choice = choice;
  renderBoard();
  renderActionPanel();
  renderInventory();
}

function beginCardSelection(card) {
  if (state.busy || !state.snapshot || state.snapshot.terminal || state.snapshot.isChance) return;
  if (card.color !== (state.snapshot.currentPlayer === 0 ? 'white' : 'black')) return;
  const candidates = (state.snapshot.actionOptions || []).map(actionData).filter(option =>
    option.kind === 'card' && option.cardInstanceId === card.cardInstanceId);
  if (!candidates.length) {
    setStatus(card.name + ': 현재 Native State에서 사용할 수 있는 카드 행동이 없습니다.');
    return;
  }
  const catalogCard = state.meta.cards.find(item => item.id === card.cardId);
  const choiceRequired = Boolean(catalogCard?.selection?.choiceRequired);
  const choiceOptions = [...new Set(candidates.map(option => option.choice).filter(Boolean))];
  if (choiceRequired && choiceOptions.length === 0) {
    setStatus(card.name + ': 원본 카드 메타데이터는 방향 선택을 요구하지만 Native legal action에 선택지가 없습니다.');
    return;
  }
  state.selectedSquare = null;
  state.cardSelection = {
    card, candidates, squares: [], choiceRequired, choiceOptions, choice: null,
  };
  renderBoard();
  renderSelectedPieceInfo();
  renderActionPanel();
  renderInventory();
}

function selectCardTargetSquare(square) {
  const selection = state.cardSelection;
  if (!selection || !cardNextTargets(selection).includes(square)) return;
  selection.squares.push(square);
  renderBoard();
  renderActionPanel();
  renderInventory();
}

function undoCardTarget() {
  if (!state.cardSelection?.squares.length) return;
  state.cardSelection.squares.pop();
  renderBoard();
  renderActionPanel();
  renderInventory();
}

function cancelCardSelection() {
  state.cardSelection = null;
  renderBoard();
  renderActionPanel();
  renderInventory();
}

function finishCardSelection(option = null) {
  const selection = state.cardSelection;
  if (!selection) return;
  const complete = cardCompleteActions(selection);
  const chosen = option || (complete.length === 1 ? complete[0] : null);
  if (!chosen || !complete.some(item => item.action === chosen.action)) return;
  applyAction(chosen.action);
}

function nativePieceVisualContext(snapshot) {
  return createNativeVisualContext(snapshot, nativePieceMetadata);
}

const NATIVE_BOOLEAN_ATTRIBUTES = new Set([
  'moved','heraldJumpUnlocked','regencyHeir','protected','sacrificeProtection',
  'lastResistance','coronationProtection','coronationPreviousProtected',
  'queensGambitProtection','queensGambitPreviousProtection','outpostProtected',
  'recurrence','submerged','frontlineActive','severance','frozen','evasion',
  'nullification','chargeRush','metalized','disarmed','bribed','potionManner',
  'potionSaturation','explosive','poisonedPawn','trojanHorse','counterattackReady',
  'grudge','loyalist','grapplerBound','chimera','chameleon','basicTraining',
  'ghost','crownRoyal','frenzyExtraMove','quantumFirstObservationFails',
]);
const NATIVE_NUMERIC_ATTRIBUTES = new Set([
  'sacrificeProtectionRemaining','lastResistanceRemaining','sacrificeProtectionAppliedPly',
  'coronationProtectionAppliedPly','severanceRemaining','severedRemaining',
  'freezeRemaining','frozenRemaining','disarmedUntilPly','disarmedRemaining',
  'witchTrialRemaining','poisonStunTurns','emptyLunchboxRemaining',
  'stakedRemaining','metalCooldown','capturesMade','bribedRemaining','reaperCaptures',
  'bearRetaliationsRemaining','bearMoveLockedUntilTurn','mana','maxMana','vipDuePly',
  'promotionRushUntilPly','crownRemaining','parryChance',
]);
const NATIVE_JSON_ATTRIBUTES = new Set(['imperialMoves']);

function normalizeNativePieceAttributes(raw = {}) {
  const attributes = {...raw};
  for (const key of NATIVE_BOOLEAN_ATTRIBUTES) {
    const value = attributes[key];
    if (value === '1' || value === 'true') attributes[key] = true;
    else if (value === '0' || value === 'false') attributes[key] = false;
  }
  for (const key of NATIVE_NUMERIC_ATTRIBUTES) {
    const value = attributes[key];
    if (typeof value === 'string' && value.trim() !== '') {
      const parsed = Number(value);
      if (Number.isFinite(parsed)) attributes[key] = parsed;
    }
  }
  for (const [key, value] of Object.entries(attributes)) {
    if (typeof value !== 'string') continue;
    const trimmed = value.trim();
    if ((trimmed.startsWith('{') && trimmed.endsWith('}')) ||
        (trimmed.startsWith('[') && trimmed.endsWith(']'))) {
      try { attributes[key] = JSON.parse(trimmed); } catch { /* Keep malformed source text visible. */ }
    }
  }
  const multiPositions = attributes.multiPositions;
  if (typeof multiPositions === 'string') {
    attributes.multiPositions = multiPositions.split(',').map(value => value.trim()).filter(Boolean);
  }
  if (!attributes.wanted && typeof attributes.wantedBy === 'string' && attributes.wantedBy) {
    attributes.wanted = {by: attributes.wantedBy};
  }
  return attributes;
}

function nativePieceMetadata(piece) {
  return {
    ...piece,
    instanceId: piece.id,
    baseType: piece.baseType ?? piece.type,
    typeOverride: piece.type !== (piece.baseType ?? piece.type) ? piece.type : null,
    statuses: Array.isArray(piece.statuses) ? piece.statuses : [],
    attributes: normalizeNativePieceAttributes(piece.attributes ?? {}),
  };
}

function appendNativePieceEffects(host, piece, context) {
  const metadata = nativePieceMetadata(piece);
  const visualState = resolvePieceDisplayState(
    metadata, metadata.id, context,
    {flipped: state.flipped, viewerColor: context.viewerColor}
  );
  for (const className of visualState.classes ?? []) host.classList.add(className);
  host.dataset.nativeStatuses = metadata.statuses.join(' ');
  const effects = resolvePieceEffects(metadata, metadata.id, {game: context});
  if (!effects.length) return;
  const badges = document.createElement('span');
  badges.className = 'native-piece-effect-badges';
  badges.setAttribute('aria-label', effects.map(effect =>
    effect.detail ? effect.label + ': ' + effect.detail : effect.label
  ).join(', '));
  for (const effect of effects.slice(0, 4)) {
    const badge = document.createElement('span');
    badge.className = 'native-piece-effect-badge';
    badge.dataset.effectId = effect.id;
    badge.title = effect.detail ? effect.label + ': ' + effect.detail : effect.label;
    if (effect.iconUrl || effect.pieceIconUrl) {
      const image = document.createElement('img');
      image.src = effect.iconUrl || effect.pieceIconUrl;
      image.alt = '';
      image.draggable = false;
      image.onerror = () => { image.remove(); badge.textContent = effect.glyph || effect.id.slice(0, 1); };
      badge.append(image);
    } else {
      badge.textContent = effect.glyph || effect.id.slice(0, 1).toUpperCase();
    }
    badges.append(badge);
  }
  if (effects.length > 4) {
    const more = document.createElement('span');
    more.className = 'native-piece-effect-badge native-piece-effect-more';
    more.textContent = '+' + (effects.length - 4);
    more.title = effects.slice(4).map(effect =>
      effect.detail ? effect.label + ': ' + effect.detail : effect.label
    ).join(', ');
    badges.append(more);
  }
  host.append(badges);
}

function installationIsActive(installation) {
  const statuses = Array.isArray(installation?.statuses) ? installation.statuses : [];
  return !statuses.some(status => ['inactive', 'removed', 'destroyed', 'expired'].includes(status)) &&
    (statuses.length === 0 || statuses.includes('active'));
}

function appendNativeInstallations(cell, snapshot, square) {
  const active = (snapshot.installations ?? []).filter(item => item?.square === square && installationIsActive(item));
  const walls = active.filter(item => item.type === 'wall');
  if (walls.length) {
    cell.classList.add('has-barricade-installation');
    cell.setAttribute('aria-label', [cell.getAttribute('aria-label') ?? '', `바리케이드 엄폐물 ${walls.length}개`].filter(Boolean).join(' · '));
    walls.forEach((installation, index) => {
      const direction = installation.attributes?.direction ?? 'horizontal';
      const orientation = direction === 'vertical' ? 'vertical' : 'horizontal';
      const node = document.createElement('span');
      node.className = `native-installation-wall ${orientation}`;
      node.dataset.installationKind = 'wall';
      node.dataset.installationDirection = orientation;
      node.dataset.installationIndex = String(index);
      if (installation.id) node.dataset.installationId = String(installation.id);
      if (installation.sourceCardInstanceId) node.dataset.sourceCardInstanceId = String(installation.sourceCardInstanceId);
      node.setAttribute('role', 'img');
      node.setAttribute('aria-label', '엄폐물');
      node.title = `바리케이드 · ${orientation === 'horizontal' ? '가로' : '세로'} 엄폐물`;
      cell.append(node);
    });
  }
  for (const installation of active.filter(item => ['scarecrow', 'football', 'monster'].includes(item.type))) {
    const owner = installation.owner === 'white' || installation.owner === 'black' ? installation.owner : 'neutral';
    const type = installation.type;
    const imageUrl = type === 'football' ? getPieceImageUrl('neutral', 'football') : getPieceImageUrl(owner, type);
    const wrap = document.createElement('span');
    wrap.className = `native-installation-piece ${type}${type === 'football' ? ' football' : ''}`;
    wrap.dataset.installationKind = type;
    if (installation.id) wrap.dataset.installationId = String(installation.id);
    if (installation.sourceCardInstanceId) wrap.dataset.sourceCardInstanceId = String(installation.sourceCardInstanceId);
    wrap.setAttribute('role', 'img');
    wrap.setAttribute('aria-label', type === 'football' ? '축구공 장애물' : type === 'monster' ? '괴물 장애물' : '허수아비 장애물');
    const image = document.createElement('img');
    image.className = 'native-installation-token';
    image.alt = '';
    image.setAttribute('aria-hidden', 'true');
    if (imageUrl) {
      image.src = imageUrl;
      image.onerror = () => { image.remove(); wrap.textContent = PIECE_SYMBOL[type] || type.slice(0, 1).toUpperCase(); };
      wrap.append(image);
    } else wrap.textContent = PIECE_SYMBOL[type] || type.slice(0, 1).toUpperCase();
    cell.append(wrap);
  }
  for (const installation of active.filter(item => !['wall', 'scarecrow', 'football', 'monster'].includes(item.type))) {
    const marker = document.createElement('span');
    marker.className = `native-installation-mark native-installation-${String(installation.type).replace(/[^a-z0-9-]/giu, '-')}`;
    marker.dataset.installationKind = installation.type;
    if (installation.id) marker.dataset.installationId = String(installation.id);
    marker.title = `${installation.type} 설치물`;
    marker.setAttribute('aria-label', marker.title);
    marker.textContent = installation.type === 'collapsed' ? '×' : installation.type.slice(0, 2).toUpperCase();
    cell.append(marker);
  }
}

function appendNativeExpansionSquareEffects(cell, visualContext, row, col) {
  const marks = resolveExpansionSquareEffects(visualContext, row, col, {
    viewerColor: visualContext.viewerColor, flipped: state.flipped,
  });
  for (const mark of marks) {
    if (mark.kind === 'highway') {
      cell.classList.add('highway', 'highway-connected');
      const network = document.createElement('span');
      network.className = 'highway-network';
      network.setAttribute('aria-label', mark.label);
      const center = document.createElement('i'); center.className = 'highway-center'; network.append(center);
      for (const direction of mark.directions ?? []) {
        const arm = document.createElement('i'); arm.className = `highway-arm ${direction}`; network.append(arm);
      }
      cell.append(network);
      continue;
    }
    if (mark.kind === 'revolving-door') {
      const marker = document.createElement('span');
      marker.className = 'conveyor-marker revolving-door-marker';
      marker.title = mark.label;
      marker.style.setProperty('--rotation', `${mark.rotation}deg`);
      cell.append(marker);
      continue;
    }
    const overlay = document.createElement('span');
    overlay.className = `expansion-square-effect expansion-${mark.kind}`;
    overlay.textContent = mark.text ?? '';
    overlay.title = mark.label ?? mark.kind;
    overlay.setAttribute('aria-label', overlay.title);
    cell.append(overlay);
  }
}

function nativeCanonicalPieceType(piece) {
  const raw = piece?.typeOverride ?? piece?.baseType ?? piece?.type;
  return typeof raw === 'string' ? raw.replace(/-([a-z])/gu, (_, letter) => letter.toUpperCase()) : '';
}

function nativePieceHasVisualAbility(piece, ability) {
  const attributes = {...piece, ...(piece?.attributes && typeof piece.attributes === 'object' ? piece.attributes : {})};
  const rawAbilities = attributes.abilities;
  const abilities = Array.isArray(rawAbilities) ? rawAbilities :
    Object.entries(rawAbilities ?? {}).filter(([, enabled]) => enabled === true).map(([name]) => name);
  return nativeCanonicalPieceType(piece) === ability || attributes.tricksterMoveType === ability ||
    abilities.includes(ability) || attributes[ability] === true;
}

function nativePieceHiddenFromViewer(piece, viewerColor) {
  const hiddenFrom = piece?.attributes?.hiddenFrom ?? piece?.hiddenFrom;
  return Boolean(hiddenFrom && hiddenFrom === viewerColor);
}

function renderNativeAuraOverlays(snapshot, visualContext) {
  const auraTypes = [
    ['knightmaster', 'knightmaster-aura-area'], ['clockwork', 'clockwork-aura-area'],
    ['paladin', 'paladin-aura-area'], ['idol', 'idol-aura-area'],
    ['siren', 'siren-aura-area'], ['reaper', 'reaper-aura-area'],
  ];
  const pieces = visualContext.cardState.pieces;
  const identities = visualContext.pieceIdentity.board;
  for (let row = 0; row < 8; row++) for (let col = 0; col < 8; col++) {
    const id = identities[row]?.[col]?.instanceId;
    if (!id || !snapshot.board?.[row]?.[col]) continue;
    const piece = pieces[id];
    if (!piece || nativePieceHiddenFromViewer(piece, visualContext.viewerColor)) continue;
    for (const [ability, className] of auraTypes) {
      if (!nativePieceHasVisualAbility(piece, ability)) continue;
      if (ability === 'paladin' && (row + col) % 2 !== 0) continue;
      const minRow = Math.max(0, row - 1), maxRow = Math.min(7, row + 1);
      const minCol = Math.max(0, col - 1), maxCol = Math.min(7, col + 1);
      const overlay = document.createElement('span');
      overlay.className = className;
      overlay.dataset.auraSourcePieceId = id;
      overlay.dataset.auraType = ability;
      overlay.style.left = `${minCol * 12.5}%`;
      overlay.style.top = `${minRow * 12.5}%`;
      overlay.style.width = `${(maxCol - minCol + 1) * 12.5}%`;
      overlay.style.height = `${(maxRow - minRow + 1) * 12.5}%`;
      overlay.setAttribute('aria-hidden', 'true');
      boardNode.append(overlay);
    }
  }
}

function nativeBoardCell(value) {
  if (typeof value === 'string') {
    const match = /^([a-h])([1-8])$/u.exec(value);
    return match ? {row: 8 - Number(match[2]), col: match[1].charCodeAt(0) - 97} : null;
  }
  const row = Number(value?.row), col = Number(value?.col);
  return Number.isInteger(row) && Number.isInteger(col) && row >= 0 && row < 8 && col >= 0 && col < 8
    ? {row, col} : null;
}

function renderNativeBlackHoleOverlay(snapshot, visualContext) {
  const cells = new Map();
  for (const effect of visualContext.cardState.effects.global) {
    if (effect.kind !== 'black-hole' || !Array.isArray(effect.attributes?.cells)) continue;
    for (const raw of effect.attributes.cells) { const cell = nativeBoardCell(raw); if (cell) cells.set(`${cell.row},${cell.col}`, cell); }
  }
  for (const installation of snapshot.installations ?? []) {
    if (installation.type !== 'black-hole' || !installationIsActive(installation)) continue;
    const cell = nativeBoardCell(installation.square); if (cell) cells.set(`${cell.row},${cell.col}`, cell);
  }
  if (!cells.size) return;
  const values = [...cells.values()];
  const minRow = Math.min(...values.map(cell => cell.row)), maxRow = Math.max(...values.map(cell => cell.row));
  const minCol = Math.min(...values.map(cell => cell.col)), maxCol = Math.max(...values.map(cell => cell.col));
  const overlay = document.createElement('span');
  overlay.className = 'black-hole-overlay';
  overlay.style.left = `${minCol * 12.5}%`; overlay.style.top = `${minRow * 12.5}%`;
  overlay.style.width = `${(maxCol - minCol + 1) * 12.5}%`; overlay.style.height = `${(maxRow - minRow + 1) * 12.5}%`;
  const image = getPieceImageUrl('neutral', 'blackHole');
  if (image) overlay.style.backgroundImage = `url("${image.replaceAll('"', '%22')}")`;
  overlay.setAttribute('aria-hidden', 'true'); boardNode.append(overlay);
}

function nativeSvgRect(parent, className, width, height, radius) {
  const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
  rect.classList.add(className);
  rect.setAttribute('x', String(-width / 2)); rect.setAttribute('y', String(-height / 2));
  rect.setAttribute('width', String(width)); rect.setAttribute('height', String(height)); rect.setAttribute('rx', String(radius));
  parent.append(rect); return rect;
}

function renderNativeChainBonds(visualContext) {
  const bonds = visualContext.cardState.effects.global.filter(effect => effect.kind === 'chain-bond').map(effect => ({
    id: effect.effectId, aId: effect.attributes?.aId, bId: effect.attributes?.bId, by: effect.attributes?.by,
  }));
  const unique = new Map();
  for (const bond of bonds) {
    if (!bond.aId || !bond.bId || bond.aId === bond.bId) continue;
    const key = [String(bond.aId), String(bond.bId)].sort().join('\u0000');
    if (!unique.has(key)) unique.set(key, bond);
  }
  if (!unique.size) return;
  const locations = new Map();
  for (let row = 0; row < 8; row++) for (let col = 0; col < 8; col++) {
    const id = visualContext.pieceIdentity.board[row]?.[col]?.instanceId;
    if (id && visualContext.position.board[row]?.[col]) locations.set(id, {row, col, piece: visualContext.cardState.pieces[id]});
  }
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.classList.add('chain-bond-layer'); svg.setAttribute('viewBox', '0 0 800 800'); svg.setAttribute('aria-hidden', 'true');
  const profileFor = (a, b) => {
    const dr = Math.abs(a.row - b.row), dc = Math.abs(a.col - b.col), major = Math.max(dr, dc), minor = Math.min(dr, dc);
    return ({'1:0':['one',4], '1:1':['sqrt2',5], '2:0':['two',8], '2:1':['sqrt5',9], '2:2':['two-sqrt2',11]})[`${major}:${minor}`] ?? ['offset',9];
  };
  for (const bond of [...unique.values()].slice(0, 64)) {
    const first = locations.get(bond.aId), second = locations.get(bond.bId);
    if (!first || !second || nativePieceHiddenFromViewer(first.piece, visualContext.viewerColor) || nativePieceHiddenFromViewer(second.piece, visualContext.viewerColor)) continue;
    const spanOf = piece => piece?.attributes?.omegaChesstron === true || piece?.omegaChesstron === true ? 3 :
      (Array.isArray(piece?.attributes?.largeFootprint) && piece.attributes.largeFootprint.length > 1) ||
      ['colossus','bigRook','bigBishop'].includes(nativeCanonicalPieceType(piece)) ? 2 : 1;
    const startSpan = spanOf(first.piece), endSpan = spanOf(second.piece);
    const start = {x:(first.col + .5) * 100 + (startSpan - 1) * 50, y:(first.row + .5) * 100 + (startSpan - 1) * 50};
    const end = {x:(second.col + .5) * 100 + (endSpan - 1) * 50, y:(second.row + .5) * 100 + (endSpan - 1) * 50};
    const dx = end.x - start.x, dy = end.y - start.y, distance = Math.hypot(dx, dy);
    if (!distance) continue;
    const angle = Math.atan2(dy, dx) * 180 / Math.PI, ux = dx / distance, uy = dy / distance, inset = Math.min(24, distance * .18);
    const [lengthKind, linkCount] = profileFor(first, second);
    const group = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    const owner = bond.by === 'black' ? 'black' : 'white';
    group.classList.add('chain-bond', `chain-owner-${owner}`, `chain-length-${lengthKind}`);
    group.dataset.chainOwner = owner; group.dataset.chainLength = lengthKind; group.dataset.chainBondId = String(bond.id ?? '');
    const appendShackle = point => {
      const shackle = document.createElementNS('http://www.w3.org/2000/svg', 'g'); shackle.classList.add('chain-bond-shackle');
      shackle.setAttribute('transform', `translate(${point.x} ${point.y}) rotate(${angle})`);
      nativeSvgRect(shackle, 'chain-bond-shackle-outline', 42, 27, 13.5); nativeSvgRect(shackle, 'chain-bond-shackle-metal', 42, 27, 13.5); group.append(shackle);
    };
    appendShackle(start);
    for (let index = 0; index < linkCount; index++) {
      const ratio = linkCount === 1 ? .5 : index / (linkCount - 1), along = inset + (distance - inset * 2) * ratio;
      const link = document.createElementNS('http://www.w3.org/2000/svg', 'g'), crossed = index % 2 === 1;
      link.classList.add('chain-bond-link', crossed ? 'crossed' : 'flat');
      link.setAttribute('transform', `translate(${start.x + ux * along} ${start.y + uy * along}) rotate(${angle + (crossed ? 90 : 0)})`);
      nativeSvgRect(link, 'chain-bond-link-outline', 30, 18, 9); nativeSvgRect(link, 'chain-bond-link-metal', 30, 18, 9); group.append(link);
    }
    appendShackle(end); svg.append(group);
  }
  if (svg.children.length) boardNode.append(svg);
}

function renderBoard() {
  const snapshot = state.snapshot;
  if (!snapshot) return;
  boardNode.replaceChildren();
  const visualContext = nativePieceVisualContext(snapshot);
  const selected = state.selectedSquare;
  const moves = selectedMoves();
  const targets = new Map();
  const targetSquares = state.cardSelection ? cardNextTargets() :
    moves.flatMap(option => option.targetSquares || [option.to]);
  for (const target of targetSquares) {
    const occupied = Boolean(
      snapshot.board[8-Number(target[1])]?.['abcdefgh'.indexOf(target[0])] ||
      findNativeLargePieceAt(snapshot, target)
    );
    targets.set(target, targets.get(target) || occupied);
  }
  const lastAction = snapshot.history?.at(-1) || '';
  const lastActionData = parseNativeAction(lastAction);
  const lastFrom = lastActionData.kind === 'move' ? lastActionData.from : '';
  const lastTo = lastActionData.kind === 'move' ? lastActionData.to : '';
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
      cell.dataset.row = String(row); cell.dataset.col = String(col);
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
      appendNativeInstallations(cell, snapshot, square);
      appendNativeExpansionSquareEffects(cell, visualContext, row, col);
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
        appendNativePieceEffects(cell,piece,visualContext);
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
    appendNativePieceEffects(overlay,piece,visualContext);
    boardNode.append(overlay);
  }
  boardNode.style.position = 'relative';
  renderNativeAuraOverlays(snapshot, visualContext);
  renderNativeBlackHoleOverlay(snapshot, visualContext);
  renderNativeChainBonds(visualContext);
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
  if (state.cardSelection) {
    selectCardTargetSquare(square);
    return;
  }

  const snapshot = state.snapshot;
  const playerColor = snapshot.currentPlayer === 0 ? 'white' : 'black';
  const r = 8-Number(square[1]), c = 'abcdefgh'.indexOf(square[0]);
  let pieceSquare = square;
  let piece = snapshot.board[r]?.[c] ?? null;
  if (!piece) {
    const large = findNativeLargePieceAt(snapshot, square);
    if (large) {
      pieceSquare = large.storageSquare;
      const storage = parseNativeSquare(pieceSquare);
      piece = storage ? snapshot.board[storage.row]?.[storage.col] : null;
    }
  }

  if (state.selectedSquare) {
    const candidates = selectedMoves().filter(item => moveOptionCoversSquare(item, square));
    if (candidates.length === 1) return applyAction(candidates[0].action);
    if (candidates.length > 1) return showActionChoices(candidates, '이동 결과 선택');
  }

  if (piece && piece.color === playerColor) {
    state.selectedSquare = pieceSquare;
    const moves = selectedMoves();
    $('native-selection-hint').textContent = pieceSquare + ' · ' + piece.type + ' · Native legal move ' + moves.length + '개';
  } else {
    state.selectedSquare = null;
    $('native-selection-hint').textContent = '기물을 선택하세요.';
  }
  renderBoard();
  renderSelectedPieceInfo();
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

function renderActionPanel() {
  const snapshot = state.snapshot;
  const host = $('native-card-actions'); host.replaceChildren();
  $('native-action-count').textContent = String(snapshot.actionOptions.length);
  $('native-actions-count').textContent = 'Legal actions ' + snapshot.legalActionCount;

  if (snapshot.isChance) {
    $('native-selection-hint').textContent = 'Chance Node: Native 확률 결과를 선택하거나 확률에 따라 무작위로 진행하세요.';
  } else if (state.cardSelection) {
    const selection = state.cardSelection;
    $('native-selection-hint').textContent = selection.card.name + ' 카드 선택';
    if (selection.choiceRequired && !selection.choice) {
      const prompt = document.createElement('p');
      prompt.className = 'hint';
      prompt.textContent = '보드에서 대상을 고르기 전에 방향을 선택하세요.';
      host.append(prompt);
      const labels = { horizontal: '가로', vertical: '세로' };
      for (const choice of selection.choiceOptions) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'native-action-option';
        button.textContent = labels[choice] || choice;
        button.addEventListener('click', () => chooseCardTargetChoice(choice));
        host.append(button);
      }
      const cancel = document.createElement('button');
      cancel.type = 'button';
      cancel.className = 'native-action-option';
      cancel.textContent = '카드 대상 선택 취소';
      cancel.addEventListener('click', cancelCardSelection);
      host.append(cancel);
    } else {
    const complete = cardCompleteActions(selection);
    const nextTargets = cardNextTargets(selection);
    $('native-selection-hint').textContent =
      selection.card.name + ' 대상 선택 · ' + selection.squares.length + '칸 선택';
    const hint = document.createElement('p');
    hint.className = 'hint';
    hint.textContent = nextTargets.length
      ? '보드에서 강조된 다음 대상 칸을 클릭하세요.'
      : complete.length ? '대상 선택이 완료되었습니다.' : '현재 선택에서 가능한 다음 대상이 없습니다.';
    host.append(hint);

    if (selection.squares.length) {
      const summary = document.createElement('p');
      summary.className = 'native-selection-summary';
      summary.textContent = '선택한 대상: ' + selection.squares.join(' → ');
      host.append(summary);
      const undoButton = document.createElement('button');
      undoButton.type = 'button';
      undoButton.className = 'native-action-option';
      undoButton.textContent = '마지막 대상 선택 취소';
      undoButton.addEventListener('click', undoCardTarget);
      host.append(undoButton);
    }

    if (complete.length) {
      const completeTitle = document.createElement('p');
      completeTitle.className = 'hint';
      completeTitle.textContent = complete.length > 1
        ? '같은 대상에 대한 선택지가 여러 개입니다. 원하는 결과를 선택하세요.'
        : '선택을 완료하고 카드를 발동할 수 있습니다.';
      host.append(completeTitle);
      if (complete.length === 1) {
        const finish = document.createElement('button');
        finish.type = 'button';
        finish.className = 'native-action-option';
        finish.textContent = '선택 완료 및 발동';
        finish.addEventListener('click', () => finishCardSelection(complete[0]));
        host.append(finish);
      } else {
        for (const option of complete) host.append(makeActionButton(option));
      }
    }

    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'native-action-option';
    cancel.textContent = '카드 대상 선택 취소';
    cancel.addEventListener('click', cancelCardSelection);
    host.append(cancel);
    }
  } else {
    $('native-selection-hint').textContent = state.selectedSquare
      ? state.selectedSquare + '에서 가능한 이동 ' + selectedMoves().length + '개'
      : '기물을 선택하거나 현재 차례의 인벤토리에서 카드를 선택하세요.';
    const otherActions = snapshot.actionOptions.map(actionData).filter(option => option.kind === 'other');
    if (!otherActions.length) {
      const note = document.createElement('p');
      note.className = 'hint';
      note.textContent = '이 패널에는 별도의 선택 행동이 없습니다. ACTIVE 카드는 인벤토리에서 선택하세요.';
      host.append(note);
    } else {
      for (const option of otherActions) host.append(makeActionButton(option));
    }
  }

  const chanceHost = $('native-chance-actions');
  chanceHost.hidden = !snapshot.isChance;
  chanceHost.replaceChildren();
  if (snapshot.isChance) {
    const text = document.createElement('p');
    text.textContent = '확률 분기는 Native State의 chance_outcomes() 결과입니다. 무작위 선택은 표기된 확률에 비례해 수행합니다.';
    chanceHost.append(text);
    const randomButton = document.createElement('button');
    randomButton.type = 'button';
    randomButton.textContent = '확률에 따라 무작위 결과 진행';
    randomButton.addEventListener('click', applyRandomChance);
    chanceHost.append(randomButton);
    const outcomes = document.createElement('div');
    outcomes.className = 'native-chance-options';
    for (const outcome of snapshot.chanceOptions) {
      const button = document.createElement('button');
      button.type = 'button';
      const label = document.createElement('span');
      label.textContent = outcome.action.replace(/^chance:/,'');
      const probability = document.createElement('strong');
      probability.textContent = outcome.probability == null
        ? '확률 미제공' : (outcome.probability*100).toFixed(2) + '%';
      button.append(label, probability);
      button.addEventListener('click', () => applyAction(outcome.action));
      outcomes.append(button);
    }
    chanceHost.append(outcomes);
  }
}

function renderInventory() {
  const currentColor = state.snapshot.currentPlayer === 0 ? 'white' : 'black';
  const availableActions = state.snapshot.actionOptions.map(actionData)
    .filter(option => option.kind === 'card');
  for (const color of ['white','black']) {
    const host = $('native-' + color + '-cards');
    host.replaceChildren();
    const cards = state.snapshot.cards.filter(card => card.color === color);
    if (!cards.length) {
      const empty = document.createElement('span');
      empty.className = 'hint';
      empty.textContent = '보유 카드 없음';
      host.append(empty);
      continue;
    }
    for (const card of cards) {
      const hasLegalAction = availableActions.some(option => option.cardInstanceId === card.cardInstanceId);
      const selectable = color === currentColor && card.status === 'AVAILABLE' && hasLegalAction && !state.snapshot.isChance;
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'native-inventory-card' +
        (state.cardSelection?.card.cardInstanceId === card.cardInstanceId ? ' selected' : '');
      item.disabled = !selectable || state.busy;
      item.setAttribute('aria-pressed', String(state.cardSelection?.card.cardInstanceId === card.cardInstanceId));
      item.title = selectable
        ? '카드를 선택한 뒤 보드에서 강조된 대상 칸을 클릭하세요.'
        : card.status !== 'AVAILABLE' ? card.status : '현재 차례에 사용할 수 있는 행동이 없습니다.';
      const image = document.createElement('img');
      image.src = getCardImageUrl(card.cardId) || '';
      image.alt = '';
      const copy = document.createElement('span');
      const name = document.createElement('strong');
      name.textContent = card.name;
      const detail = document.createElement('small');
      detail.textContent = card.status + ' · uses ' + (card.uses === '-1' ? '∞' : card.uses);
      copy.append(name, detail);
      item.append(image, copy);
      item.addEventListener('click', () => beginCardSelection(card));
      host.append(item);
    }
  }
}

function renderHistory() {
  const history = state.snapshot.history || [];
  $('native-history-count').textContent = String(history.length);
  const list = $('native-history');
  list.replaceChildren();
  history.forEach((action,index) => {
    const item = document.createElement('li');
    const parsed = parseNativeAction(action);
    if (parsed.kind === 'move') {
      const suffix = [
        parsed.promotion ? '승격 ' + parsed.promotion : '',
        parsed.promotionType ? '승격 유형 ' + parsed.promotionType : '',
        ...(parsed.special || []),
      ].filter(Boolean).join(' · ');
      item.textContent = (Math.floor(index/2)+1) + '. ' + parsed.from + ' → ' + parsed.to +
        (suffix ? ' (' + suffix + ')' : '');
    } else if (parsed.kind === 'card') {
      const title = state.meta.cards.find(card => card.id === parsed.cardId)?.name || parsed.cardId;
      item.textContent = (Math.floor(index/2)+1) + '. 카드 사용 · ' + title +
        (parsed.squares.length ? ' · ' + parsed.squares.join(', ') : '') +
        (parsed.choice ? ' · ' + parsed.choice : '');
    } else {
      item.textContent = action;
    }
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
  state.cardSelection = null;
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
