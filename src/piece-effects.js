import {getAssetUrl, getChameleonEyeUrl, getExtraAssetUrl, getIconUrl, getPieceImageUrl} from './asset-resolver.js';

const STATUS_EFFECTS = Object.freeze({
  'nullification': ['상쇄', '⊘'],
  'recurrence': ['회귀', '↻'],
  'shielded': ['가호', '⬟'],
  'permanent-protection': ['영구 보호', '◆'],
  'sacrifice-protection': ['희생 보호', '◇'],
  'last-resistance': ['마지막 저항', '◇'],
  'coronation-protected': ['대관 보호', '♛'],
  'outpost-protected': ['전초기지 보호', '⬡'],
  'evasion': ['회피', '◌'],
  'ghost': ['유령', '◉'],
  'chameleon': ['카멜레온', '◉'],
  'basic-training': ['기초 교습', '♟'],
  'stealth': ['은신', '◌'],
  'loyalist': ['충신', '✚'],
  'explosive': ['폭발', '✹'],
  'parry': ['패링 준비', '↶'],
  'submerged': ['잠복', '≋'],
  'chimera': ['키메라', '♧'],
  'witch-trial': ['마녀 재판', '?'],
  'staked': ['말뚝', '⌖'],
  'calling-card': ['예고장', '✉'],
  'empty-lunchbox': ['빈 찬합', '☠'],
  'poison-stun': ['중독 마비', '☠'],
  'frozen': ['빙결', '❄'],
  'winter-frozen': ['겨울 빙결', '❄'],
  'disarmed': ['무장 해제', '⊘'],
  'manner-no-capture': ['포획 금지', '⚑'],
  'saturation-no-capture': ['포화 포획 제한', '3'],
  'poisoned-pawn': ['독이 든 폰', '☠'],
  'trojan-horse': ['트로이 목마', '♞'],
  'severed': ['절단', '╱'],
  'inertia': ['관성', '⦿'],
  'spy': ['첩자', '?'],
  'quantum': ['양자', '◌'],
  'crown-bearer': ['왕관 보유', '♛'],
  'ice-sheet': ['빙판', '❄'],
  'brutal-knight': ['난폭한 나이트', '♞'],
  'underground-bunker': ['지하 벙커', '▦'],
  'frenzy': ['광란', '!'],
  'pawn-storm-no-capture': ['폰 폭풍: 포획 불가', '⚑'],
  'parry-ready': ['패링 준비', '↶'],
  'promotion-rush': ['승격 돌진', '↑'],
  'manner-no-capture': ['포획 제한', '⊘'],
  'blood-curse': ['핏빛 저주', '🩸'],
  'twin-bond': ['쌍둥이 연결', '∞'],
  'necromancy': ['강령술', '☠']
});

const GRUDGE_COMPONENTS = Object.freeze([
  {bit:1,type:'rook',label:'가로·세로 행마 상실'},
  {bit:2,type:'bishop',label:'대각선 행마 상실'},
  {bit:4,type:'knight',label:'나이트 행마 상실'},
  {bit:8,type:'camel',label:'낙타 행마 상실'}
]);

const STATUS_DETAILS = Object.freeze({
  'frozen': attributes => positiveCount(attributes.frozenRemaining ?? attributes.frozenByCard?.remaining ?? attributes.iceKing?.remaining),
  'poison-stun': attributes => positiveCount(attributes.poisonStunTurns ?? attributes.poisonStun?.remaining) || (attributes.poisonStun ? '1' : ''),
  'staked': attributes => positiveCount(attributes.stakedRemaining ?? attributes.staked?.remaining),
  'disarmed': attributes => positiveCount(attributes.disarmedRemaining ?? attributes.disarmed?.remaining),
  'severed': attributes => positiveCount(attributes.severedRemaining ?? attributes.severed?.remaining),
  'witch-trial': attributes => positiveCount(attributes.witchTrialRemaining ?? attributes.witchTrial?.remaining) || (attributes.witchTrial ? '1' : ''),
  'empty-lunchbox': attributes => positiveCount(attributes.emptyLunchboxRemaining ?? attributes.emptyLunchbox?.remaining) || (attributes.emptyLunchbox ? '0' : ''),
  'sacrifice-protection': attributes => positiveCount(attributes.sacrificeProtectionRemaining ?? attributes.sacrificeProtection?.remaining),
  'last-resistance': attributes => positiveCount(attributes.lastResistanceRemaining ?? attributes.lastResistance?.remaining),
  'coronation-protected': attributes => positiveCount(attributes.coronationRemaining ?? attributes.coronationProtection?.remaining),
  'ice-sheet': attributes => positiveCount(attributes.iceSheetRemaining ?? attributes.iceSheet?.remaining),
  'metalized': attributes => positiveCount(attributes.metalCooldown ?? attributes.metalized?.remaining),
  'winter-frozen': attributes => positiveCount(attributes.frozenRemaining),
  'saturation-no-capture': attributes => positiveCount(attributes.capturesMade)
});


const OCTOBER_27_REFORM_CATALOG_HASHES = new Set([
  'eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8',
  'Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY'
]);
// Exact historical catalog policy copied from V19 usesSeptember18Balance().
const SEPTEMBER18_LOCUST_CATALOG_HASHES = new Set([
  'tTesj4xdVWnhp50bGUovzj57nCHcJbwV9sr9qS9n4r4',
  'disfTpO_11gGrXKr6Q_AO_SsQHVecw5XIXQ0mJExQ4k',
  '9YwxpfnQcuOpqR_QnEsr2f1dp7kLsc0amgzrBRAL3yM',
  '9PtuPBKHTX1s8w7w9VFuEif5hUENE_nLNurKQ0ECn4U',
  'wdTnrr2zglejL_hYlR0UGzAv-fuFD8FTLWqr5U0yp20',
  'rbwVVqABcPOXIZszqQQ8cWmfxxNq3TGsqow9sp-ZSyM',
  '51gURSy-mP7tSVad2V3SCAOMsn534nOsc1Khn1JJoJw',
  'YQaA9RuBUAhFZ4tXucfXWFR4YfJGmXXxMTk7hQm70lE',
  'IEhCEAfUpRtswvGM-2WqhuGPjhjILnALORK66mBogzE',
  'eyQ6GRb0e4zwKInPzEkZFrCCnRt7ONNR7CeCdGqFgY8',
  'i6t9UEbZXEOqgN8Tlj1dVKw_NccyKIvHZsGfInK5T_E',
  'XTnfvD2L_Ks5QkRgXMp6m7kI1l7ddPBx56l9DMd3sBk',
  'drGkQl48rdEdjdg0X_jIMMBezRqU0hSluwv8cbJejMQ',
  'giYyZqGTO1slW2ALIQUpwRGh1FyYYTiGsencjeRGZd8',
  '569SszHZuOkuevm22b-Bghsrobz62_79acWMgJtWZl0',
  '7fzOqflTtGqD_9JtGK0E82yovQ8hLbjUYdDqRR0b6iY',
  '3IG9DQkzDDMiWyQManVlruerL8QZ7OZZlrVMj6Dg7Lc',
  'VZ0vH4GGXwyciX6B4mCBgE0dxpNUpEcTw9M4hhET9D4',
  'dJu4YyByvU3ynoi1P2hGwYUAlS9OIIhXOwxiWkYdxrQ',
  'lwMxwrEQPLjsVSTJZfIJNl1Ow-NAtvtoAzONMPSd7Pk',
  'IOegFxVdfLAnSuy20ILYImk1wI9VBKsf3RSz0JZLrog',
  'NyOzOJxFhcaiJQslbj2K_hfftsAlSjRwqpZ1HYnJxVg',
  'aDq9WPtWpobCkht8BCLssep9M--mSFBHz7Fj4qNwtdc',
  'gTRGE9LB6hA1IM0iGha51mcenRD7t0zxRTrT74crmwY',
  'dyGOxZBJVgCiSXHtFV8q81ipzOAhBquouooaAuxZ6XU',
  'RTCUsSL1ufLXqAMrPj5SIK_GlFgJ9hE3qH1gAUhB_vk',
  '1bOvXF7EwXL4o_f6Y_U_WEUlUd2ngIQqvatOjpAYapE',
  'd_sWZ2fDrXiMSkYfUa7PH05FJ-Yam9IPyNByw3e5N9E',
  '1u8zgZf-n6V0ONViCx1JZf1nJ-7TVG6T1kZ3GKfTeL0',
  'boI2A5XHY0RS32CYEK0VOMECk9nb-EBo48RKw5H-53s',
  'r0-nZ8JBKcXEQ9p1sZTOu8ItybjTxIC1M__uzk_2K10',
  '7dz2VBhzh2xqfjA335-xRpk02M1Fj1MZaYQxR2g4kDc',
  'b1eDLsDDuidKyEP9cSyCLBtXCd1oNylrT2um1PtIixA',
  'e9w0eeOtT5A2QN4Pt4yW149Uuk01dw4XfdAOKdwQd-Q',
  'MQ0t4ViAQZSGAgyC70UNLrGU43UPI470Fnr507yuDOs',
  'rwTFSfVdQYhCMPvkFRuw7ILdc7nI1bN8jFfOKOqft2Q',
  'FMS1owxDYbg7DO8kT4BlY9NWV9L53FXxC9YRI2Y4uSA',
  '98DvHDPwm8tQV3slo-ClWfvLAeLxkZVQMZQS3pAyEdo',
  '9OPa9gKJAjb1u6cBW9i5D0nGzTJtcnr8wlbmuJY6Os8',
  '6g8MZmwk2Mb3w0CUYxaMF8JUEcS-YxZGx-ZCmGda1GY',
  'YfyW8QJQpDBXQXOpGPhepCCi4ivpwqb9dpHIfqd1oQ4',
  'Yw_qOlqrKCbIBna1RtKjhfbUftYwHHNw8FDmNFeE51A',
  '6hvyl4_s7nHC7kZkyyRpM3ayDR7xTMDzA8CCsO_HQkA',
  'LgAbujWUV5Lt8xQqei_92hosNsyuvEfALBydyVX9Yq4',
  'OQXn3ttryvzuE6niHIS8F7J0-UaXy1W34UEEC1Rf0hE',
  'GeTgTJpPlBdd7oR1hKte-dCS_Kq1rIYtUFP7cZQTLlw',
  'yt63f_Lcq4xUPu4GbbdwAyv5IUTuC079nNxvF3IFrj4',
  'V4n3CNLCGaC3g3oB8pBsmXSzqHCUP5PTvK6E5X5uReI',
  'fREmSQ2Dm168z-Kbw2yQqvivoP-lJ-CxFGC5YFLTKZs',
  'kWXPFPmgOmKoI1zMkHzSLbhkx-2wxOhsNXGvDmO6KFc',
  'P9ZXnDcBx7WGbrutYve1S2Q5255dQug3pnmS8YQym-g',
  'HVzv4vxzNKDRi-ylshTw9HnLmIlyiQhMScQ4caG_aSI'
]);

export function usesSeptember18LocustPolicy(game) {
  const cardState = game?.cardState ?? game;
  const hash = cardState?.profile?.catalogHash;
  return hash ? SEPTEMBER18_LOCUST_CATALOG_HASHES.has(hash) : game?.september18Balance !== false;
}
const ROYAL_BARRIER_RECIPIENT_TYPES = new Set(['king','royalKnight','shotgunKing','darkWizard','merchant']);
const PROTECTION_STATUSES = new Set(['permanent-protection','sacrifice-protection','last-resistance','coronation-protected','outpost-protected']);

function projectPieceAttributes(piece) {
  // The original createPieceElement consumes metadata projected as top-level
  // fields, while canonical V19 snapshots may persist those same fields in
  // `attributes`. Prefer the persisted nested value if both shapes are present.
  return piece && typeof piece === 'object'
    ? {...piece, ...(piece.attributes && typeof piece.attributes === 'object' ? piece.attributes : {})}
    : {};
}

function normalizedPieceType(piece) {
  const raw = piece?.typeOverride ?? piece?.baseType ?? piece?.type;
  const value = typeof raw === 'object' && raw
    ? (raw.type ?? raw.id ?? raw.name)
    : raw;
  if (typeof value !== 'string') return '';
  const aliases = {
    'royal-knight':'royalKnight', 'shotgun-king':'shotgunKing',
    'dark-wizard':'darkWizard', 'berolina-pawn':'berolinaPawn'
  };
  return aliases[value] ?? value.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
}

function usesOctober27Balance(game) {
  const ruleState = game?.cardState ?? game;
  const hash = ruleState?.profile?.catalogHash;
  return hash ? OCTOBER_27_REFORM_CATALOG_HASHES.has(hash) : (ruleState?.october27BalancePolicy === 1 || ruleState?.november09BalancePolicy === 1);
}

function isBarrierSource(piece) {
  const type = normalizedPieceType(piece);
  const attributes = projectPieceAttributes(piece);
  const moveType = attributes.tricksterMoveType ?? piece?.tricksterMoveType;
  return type === 'barrier' || (type === 'trickster' && (
    moveType === 'barrier' || (!moveType && attributes.barrierAuraSource === true)
  ));
}

function boardBarrierAuraActive(game, piece) {
  // The source client falls back to the piece's projected aura when no live
  // game state is supplied (for example, encyclopedia previews).
  if (!game) return piece?.barrierAura === true || piece?.attributes?.barrierAura === true;
  if (!usesOctober27Balance(game) || !piece || normalizedPieceType(piece) === 'barrier') return false;

  const attributes = projectPieceAttributes(piece);
  const type = normalizedPieceType(piece);
  const cardState = game.cardState ?? game;
  const royal = attributes.editorRoyal === true || attributes.crownRoyal === true ||
    ROYAL_BARRIER_RECIPIENT_TYPES.has(type) ||
    (attributes.regencyHeir === true && cardState?.kingDead?.[piece.color] && cardState?.regency?.[piece.color]);
  if (!royal) return false;

  const board = game.position?.board ?? game.board;
  const identityBoard = game.pieceIdentity?.board;
  const pieces = cardState?.pieces ?? {};
  if (!Array.isArray(board) || !Array.isArray(identityBoard)) {
    return piece.barrierAura === true || attributes.barrierAura === true;
  }
  return board.some((row, rowIndex) => row.some((_code, colIndex) => {
    const instanceId = identityBoard[rowIndex]?.[colIndex]?.instanceId;
    if (!instanceId) return false;
    const source = pieces[instanceId];
    return source?.color === piece.color && isBarrierSource(source);
  }));
}

function pieceProtectionActive(piece, statuses, game) {
  const attributes = projectPieceAttributes(piece);
  const exileProtected = piece?.exileProtected === true || attributes.exileProtected === true || attributes.exileProtection === true;
  const explicitProtection = piece?.protected === true || attributes.protected === true ||
    [...PROTECTION_STATUSES].some(status => statuses.has(status));
  const legacyBarrierProtection = (piece?.barrierProtected === true || attributes.barrierProtected === true) &&
    (!game || !usesOctober27Balance(game));
  const vigilance = Number((piece?.vigilanceProtection ?? attributes.vigilanceProtection)?.remaining) > 0;
  const wizard = Number((piece?.wizardProtection ?? attributes.wizardProtection)?.remaining) > 0;
  const witchTrial = Number((piece?.witchTrialProtection ?? attributes.witchTrialProtection)?.remainingEnds) > 0;
  return exileProtected || explicitProtection || legacyBarrierProtection || vigilance || wizard || witchTrial;
}

function freshNoCaptureIsActive(piece, game) {
  const attributes = projectPieceAttributes(piece);
  const position = game?.position;
  if (!position || !['white','black'].includes(piece?.color)) return false;
  const currentPly = gameMoveCount(game);
  const untilPly = Number(attributes.freshNoCaptureUntilPly);
  if (Number.isFinite(untilPly) && untilPly > 0) return currentPly < untilPly;
  const completedTurns = Math.max(0, Number(game?.cardState?.turnsTaken?.[piece.color] ?? game?.turnsTaken?.[piece.color]) || 0);
  const projectedUntil = Number(piece.freshNoCaptureUntil);
  if (Number.isFinite(projectedUntil) && projectedUntil > 0) return completedTurns < projectedUntil;
  const legacyUntil = Number(attributes.freshNoCaptureUntil);
  return Number.isFinite(legacyUntil) && legacyUntil > completedTurns;
}

function resolveCaptureRestriction(piece) {
  const attributes = projectPieceAttributes(piece);
  const explicit = piece?.captureRestriction ?? attributes.captureRestriction;
  if (explicit === 'immune' || explicit === 'royal-only') return explicit;

  const type = normalizedPieceType(piece);
  const moveType = attributes.tricksterMoveType ?? piece?.tricksterMoveType;
  const rawAbilities = attributes.abilities ?? piece?.abilities;
  const abilities = Array.isArray(rawAbilities)
    ? new Set(rawAbilities)
    : new Set(Object.entries(rawAbilities ?? {}).filter(([, enabled]) => enabled === true).map(([name]) => name));
  const hasGuard = attributes.guard === true || piece?.guard === true || abilities.has('guard');
  const hasJester = attributes.jester === true || piece?.jester === true || abilities.has('jester');

  // The original UI receives captureRestriction from the V19 metadata
  // projection. This fallback mirrors its effective-type / Trickster mapping.
  if (type === 'guard' || moveType === 'guard' || hasGuard) return 'immune';
  if (type === 'jester' || moveType === 'jester' || hasJester) return 'royal-only';
  return null;
}

function attributeEffectIsActive(value, {requireRemaining = false} = {}) {
  if (value === true) return !requireRemaining;
  if (!value || typeof value !== 'object') return false;
  if (Object.hasOwn(value, 'remaining')) return Number(value.remaining) > 0;
  if (Object.hasOwn(value, 'remainingTurns')) return Number(value.remainingTurns) > 0;
  if (Object.hasOwn(value, 'remainingHalfTurns')) return Number(value.remainingHalfTurns) > 0;
  return !requireRemaining;
}

function currentFullMove(game) {
  const raw = game?.position?.fullmoveNumber ?? game?.fullMove ?? game?.fullmoveNumber;
  return Math.max(1, Number(raw) || 1);
}

function activeAttributeStatuses(attributes, game = null) {
  // The source UI reads these fields directly from each piece object. In local
  // V19 snapshots they are commonly nested in `attributes`, not duplicated in
  // `statuses`; project them into the same visual vocabulary before rendering.
  const bindings = [
    ['basicTraining', 'basic-training'], ['stealth', 'stealth'],
    ['loyalist', 'loyalist'], ['ghost', 'ghost'], ['submerged', 'submerged'],
    ['frozen', 'frozen'], ['winterFrozen', 'winter-frozen'],
    ['witchTrial', 'witch-trial'], ['staked', 'staked'],
    ['disarmed', 'disarmed'], ['severed', 'severed'], ['inertia', 'inertia'],
    ['frenzy', 'frenzy'], ['poisonedPawn', 'poisoned-pawn'],
    ['evasion', 'evasion'], ['parry', 'parry'], ['iceSheet', 'ice-sheet'],
    ['emptyLunchbox', 'empty-lunchbox'], ['callingCard', 'calling-card'],
    ['metalized', 'metalized'], ['crownBearer', 'crown-bearer'],
    ['wanted', 'wanted'], ['twinBondId', 'twin-bond']
  ];
  const active = new Set();
  if (attributes.hiddenFrom === 'white' || attributes.hiddenFrom === 'black') active.add('stealth');
  for (const [field, status] of bindings) {
    const value = attributes[field];
    if (field === 'twinBondId') {
      if (typeof value === 'string' && value.length > 0) active.add(status);
      continue;
    }
    if (field === 'frozen') {
      if (value === true || attributeEffectIsActive(value) || Number(attributes.frozenByCard?.remaining) > 0 || Number(attributes.iceKing?.remaining) > 0) active.add(status);
      continue;
    }
    if (field === 'severed') {
      if (value === true) {
        active.add(status);
      } else if (value && typeof value === 'object') {
        if (value.remaining !== undefined && Number.isFinite(Number(value.remaining))) {
          if (Number(value.remaining) > 0) active.add(status);
        } else if (value.expiresFullMove !== undefined && Number.isFinite(Number(value.expiresFullMove))) {
          if (Number(value.expiresFullMove) > currentFullMove(game)) active.add(status);
        }
      }
      continue;
    }
    if (['staked','disarmed','iceSheet'].includes(field)) {
      if (attributeEffectIsActive(value, {requireRemaining: typeof value === 'object'})) active.add(status);
      continue;
    }
    if (field === 'witchTrial' || field === 'emptyLunchbox' || field === 'metalized') {
      if (value === true || Boolean(value && typeof value === 'object')) active.add(status);
      continue;
    }
    if (attributeEffectIsActive(value)) active.add(status);
  }
  if (Number(attributes.poisonStunTurns ?? attributes.poisonStun?.remaining) > 0) active.add('poison-stun');
  if (Number(attributes.necromancyRemaining ?? attributes.necromancy?.remaining) > 0) active.add('necromancy');
  return active;
}

function statusHasExpiredTimer(status, attributes, game = null) {
  const timers = {
    'poison-stun': [attributes.poisonStunTurns, attributes.poisonStun?.remaining],
    'staked': [attributes.stakedRemaining, attributes.staked?.remaining],
    'disarmed': [attributes.disarmedRemaining, attributes.disarmed?.remaining],
    'ice-sheet': [attributes.iceSheetRemaining, attributes.iceSheet?.remaining],
  }[status];
  if (status === 'severed') {
    const remaining = attributes.severedRemaining ?? attributes.severed?.remaining;
    if (remaining !== undefined && remaining !== null) return Number(remaining) <= 0;
    const expiresFullMove = attributes.severed?.expiresFullMove;
    if (expiresFullMove !== undefined && expiresFullMove !== null) return Number(expiresFullMove) <= currentFullMove(game);
    return false;
  }
  if (!timers) return false;
  const supplied = timers.find(value => value !== undefined && value !== null);
  return supplied !== undefined && Number(supplied) <= 0;
}

function positiveCount(value) {
  const count = Math.floor(Number(value));
  return Number.isFinite(count) && count > 0 ? String(Math.min(99, count)) : '';
}

/**
 * Produce display-only indicators from the authoritative V19 piece metadata.
 * No rule state is mutated and no effect is inferred from the displayed piece name.
 */
export function resolvePieceEffects(piece, pieceId = null, context = {}) {
  if (!piece || typeof piece !== 'object') return [];
  const attributes = projectPieceAttributes(piece);
  const statuses = new Set(Array.isArray(piece.statuses) ? piece.statuses.filter(value => typeof value === 'string') : []);
  const game = context?.game ?? (context && (context.position || context.cardState || context.board) ? context : null);
  const effects = new Map();
  const add = (id, label, glyph, detail = '', options = {}) => {
    const key = String(id);
    const existing = effects.get(key);
    if (existing) {
      if (!existing.detail && detail) existing.detail = detail;
      if (!existing.iconUrl && options.iconUrl) existing.iconUrl = options.iconUrl;
      if (!existing.pieceIconUrl && options.pieceIconUrl) existing.pieceIconUrl = options.pieceIconUrl;
      return;
    }
    effects.set(key, {
      id:key,
      label,
      detail,
      glyph,
      iconUrl:options.iconUrl ?? null,
      pieceIconUrl:options.pieceIconUrl ?? null,
      family:options.family ?? 'status'
    });
  };

  for (const status of [...new Set([...statuses, ...activeAttributeStatuses(attributes, game)])].sort()) {
    if (statusHasExpiredTimer(status, attributes, game)) continue;
    const definition = STATUS_EFFECTS[status];
    const [label, glyph] = definition ?? [status.replace(/-/gu, ' '), '✦'];
    let detail = STATUS_DETAILS[status]?.(attributes) ?? '';
    if (status === 'severed' && attributes.severed && typeof attributes.severed === 'object' &&
        attributes.severed.remaining === undefined && attributes.severed.expiresFullMove !== undefined) {
      detail = positiveCount(Number(attributes.severed.expiresFullMove) - currentFullMove(game));
    }
    if (status === 'empty-lunchbox' && attributes.emptyLunchbox && typeof attributes.emptyLunchbox === 'object') {
      const lunchbox = attributes.emptyLunchbox;
      const supplied = Number.isFinite(lunchbox.remaining) ? lunchbox.remaining
        : Number.isFinite(attributes.emptyLunchboxRemaining) ? attributes.emptyLunchboxRemaining
        : (Number(lunchbox.deadlineTurn) || 0) - (Number(game?.cardState?.turnsTaken?.[piece.color] ?? game?.turnsTaken?.[piece.color]) || 0);
      detail = String(Math.max(0, Math.min(9, supplied)));
    }
    let iconUrl = null;
    let pieceIconUrl = null;
    if (status === 'witch-trial') iconUrl = getExtraAssetUrl('encyclopediaEffectPreviewSuspectIcon');
    if (status === 'chameleon') iconUrl = getChameleonEyeUrl(String(piece.typeOverride ?? piece.baseType ?? 'default'));
    if (status === 'underground-bunker' && Number(attributes.hp) > 0) iconUrl = getAssetUrl('piece-image:ico-HP.svg');
    if (status === 'basic-training') pieceIconUrl = getPieceImageUrl(piece.color, 'pawn');
    if (status === 'trojan-horse') pieceIconUrl = getPieceImageUrl(piece.color === 'black' ? 'white' : 'black', 'knight');
    if (status === 'staked') iconUrl = getIconUrl('effect-stake');
    add(status, label, glyph, detail, {iconUrl, pieceIconUrl});
  }

  if (attributes.grudge === true) add('grudge', '원한', '⚔', '', {family:'combat'});
  if (attributes.twinBondId && !statuses.has('twin-bond')) add('twin-bond', '쌍둥이 연결', '∞', '', {family:'special'});
  const grudgeLoss = Number.isSafeInteger(attributes.grudgeLoss) ? attributes.grudgeLoss & 15 : 0;
  for (const component of GRUDGE_COMPONENTS) {
    if (grudgeLoss & component.bit) {
      add(`grudge-loss-${component.type}`, `원한: ${component.label}`, '', '', {
        family:'combat', pieceIconUrl:getPieceImageUrl(piece.color, component.type)
      });
    }
  }
  if (attributes.counterattackReady === true) add('counterattack-ready', '반격 대기', '↶', '', {family:'combat'});
  const shielded = piece.shielded === true || attributes.shielded === true || statuses.has('shielded');
  if (shielded && !statuses.has('shielded')) add('shielded', '가호', '', '', {family:'protection'});
  if (typeof attributes.frontlineGrantedTo === 'string' && attributes.frontlineGrantedTo === (pieceId ?? piece.instanceId ?? piece.id)) {
    add('frontline', '철벽', '▤', attributes.frontlineActive === false ? '현재 비활성' : '', {family:'protection'});
  }

  // Keep the three original protection visuals semantically separate.
  // The source renderer computes protection from the projected piece state;
  // a barrier aura is evaluated independently from the live board.
  if (pieceProtectionActive(piece, statuses, game)) add('protection', '보호', '◆', '', {family:'protection'});
  if (boardBarrierAuraActive(game, piece)) add('barrier', '배리어', '▧', '', {family:'protection'});

  const wizardProtectionRemaining = Number(attributes.wizardProtection?.remaining);
  if (Number.isFinite(wizardProtectionRemaining) && wizardProtectionRemaining > 0) {
    add('wizard-protection-count', '마법사 보호', '', positiveCount(wizardProtectionRemaining), {family:'protection'});
  }
  const lastResistanceRemaining = Number(attributes.lastResistanceRemaining ?? attributes.lastResistance?.remaining);
  if (Number.isFinite(lastResistanceRemaining) && lastResistanceRemaining > 0 && (statuses.has('last-resistance') || attributes.lastResistance)) {
    add('last-resistance-count', '마지막 저항', '', positiveCount(lastResistanceRemaining), {family:'protection'});
  }
  const sacrificeProtectionRemaining = Number(attributes.sacrificeProtectionRemaining ?? attributes.sacrificeProtection?.remaining);
  if (Number.isFinite(sacrificeProtectionRemaining) && sacrificeProtectionRemaining > 0 && (statuses.has('sacrifice-protection') || attributes.sacrificeProtection)) {
    add('sacrifice-protection-count', '희생 보호', '', positiveCount(sacrificeProtectionRemaining), {family:'protection'});
  }

  if (attributes.metalized === true) add('metalized', '금속화', '⚙', positiveCount(attributes.metalCooldown), {family:'defense'});
  if (attributes.potionManner === true && attributes.coolGuyCapturedLast === true && !statuses.has('manner-no-capture')) {
    add('manner-no-capture', '포획 제한', '⊘', '', {family:'warning'});
  }
  if (attributes.potionSaturation === true && Number(attributes.capturesMade) >= 3 && !statuses.has('saturation-no-capture')) {
    add('saturation-no-capture', '포화: 포획 제한', '⊘', positiveCount(attributes.capturesMade), {family:'warning'});
  }
  if (attributes.frenzy && !statuses.has('frenzy')) add('frenzy', '광란', '!', '', {family:'combat'});
  if (attributes.promotionRushUntil !== undefined && !statuses.has('promotion-rush')) add('promotion-rush', '승격 돌진', '↑', '', {family:'special'});
  if (attributes.chameleon === true && !statuses.has('chameleon')) add('chameleon', '카멜레온', '◉', '', {iconUrl:getChameleonEyeUrl(String(piece.typeOverride ?? piece.baseType ?? 'default'))});
  if (attributes.chimera === true && !statuses.has('chimera')) add('chimera', '키메라', '♧', '', {family:'special'});
  if (attributes.explosive === true && !statuses.has('explosive')) add('explosive', '폭발', '✹', '', {family:'warning'});
  if (attributes.bloodCurse === true && !statuses.has('blood-curse')) add('blood-curse', '핏빛 저주', '🩸', '', {family:'warning'});
  // Regency/crown overlays are resolved above with the original king/crown sprites.
  if (attributes.chargeRush === true) add('charge-rush', '돌격', '➤', '', {family:'combat'});
  if (attributes.potionSaturation === true && Number(attributes.capturesMade) < 3 && !statuses.has('saturation-no-capture')) {
    add('saturation', '포화', '◉', positiveCount(attributes.capturesMade), {family:'warning'});
  }
  if (attributes.quantumSquare) add('quantum-location', '양자 위치', '◌', String(attributes.quantumSquare), {family:'special'});
  if (attributes.vipDuePly !== undefined || attributes.vipInvitation) add('vip-invitation', '귀빈 초대', '★', positiveCount(attributes.vipInvitation?.remaining), {family:'special'});
  if (attributes.holdoutDuePly !== undefined || attributes.holdoutPromotion) add('holdout-promotion', '존버 승격', '↑', positiveCount(attributes.holdoutPromotion?.remaining), {family:'special'});
  if (attributes.babyBearGrowthDueTurn !== undefined || attributes.babyBearGrowthDuePly !== undefined || attributes.babyBearGrowAtTurn || attributes.babyBearGrowAtMove) add('baby-bear-growth', '아기 곰 성장', '♜', positiveCount(attributes.babyBearRemaining), {family:'special'});
  if (String(piece.typeOverride ?? piece.baseType ?? '').toLowerCase() === 'reaper' && attributes.reaperCaptures > 0) add('reaper-souls', '사신 영혼', '☠', positiveCount(attributes.reaperCaptures), {family:'special'});
  if (attributes.grapplerBound) add('grappler-bound', '그래플러 속박', '', '', {family:'warning'});
  if (attributes.sealPending) add('seal-pending', '봉인 예정', '', '', {family:'warning'});
  if (attributes.wanted && !statuses.has('wanted')) add('wanted', '현상 수배', '', '', {family:'warning'});
  if (attributes.regencyHeir === true) add('regency-heir', '섭정 계승자', '', '', {family:'special',pieceIconUrl:getPieceImageUrl(piece.color,'king')});
  if (attributes.crownBearer === true || statuses.has('crown-bearer')) add('crown-bearer', '왕관 보유', '', '', {family:'special',pieceIconUrl:getPieceImageUrl('neutral','crown')});
  if (attributes.beaconActivation) add('beacon-activation', '비콘 활성화', '✺', positiveCount(attributes.beaconActivation.remaining), {family:'special'});
  if (attributes.iceKing && !statuses.has('frozen') && !statuses.has('winter-frozen')) {
    add('frozen', '빙결', '❄', positiveCount(attributes.iceKing.remaining), {family:'defense'});
  }
  if (attributes.necromancyRemaining > 0) add('necromancy', '강령술', '☠', positiveCount(attributes.necromancyRemaining), {family:'special'});
  if (attributes.bribedRemaining > 0) add('bribed', '매수', '₩', positiveCount(attributes.bribedRemaining), {family:'warning'});
  // The original piece renderer uses the same ⊘ frenzy badge for explicit
  // capture restrictions. It derives Guard/Jester restrictions for Tricksters.
  const captureRestriction = resolveCaptureRestriction(piece);
  if (captureRestriction) {
    add('capture-restriction', '포획 제한', '⊘', captureRestriction === 'immune' ? '포획 불가' : '왕족만 포획 가능', {
      family:'warning', restriction:captureRestriction
    });
  }
  if (freshNoCaptureIsActive(piece, game)) {
    add('fresh-no-capture', '신규 기물 포획 제한', '⊘', '보호 기간 중', {family:'warning'});
  }
  if (attributes.scarecrowReserved === true) add('scarecrow-reserved', '허수아비 예약', '▧', '', {family:'warning'});
  if (attributes.twinBondId) add('twin-bond', '쌍둥이 연결', '∞', '', {family:'special'});

  // Resource-bearing special pieces expose their current amount without changing
  // the piece sprite or the engine's underlying attributes.
  if (attributes.hp !== undefined && attributes.hp !== null && Number.isFinite(Number(attributes.hp)) && Number(attributes.maxHp) > 0) {
    add('hit-points', '생명력', '♥', `${Math.max(0, Math.floor(Number(attributes.hp)))}/${Math.max(1, Math.floor(Number(attributes.maxHp)))}`, {
      family:'resource', iconUrl:getAssetUrl('piece-image:ico-HP.svg')
    });
  }
  const type = normalizedPieceType(piece);
  const abilities = Array.isArray(attributes.abilities) ? attributes.abilities : Object.entries(attributes.abilities ?? {}).filter(([, enabled]) => enabled === true).map(([name]) => name);
  const wizardPiece = type === 'wizard' || abilities.includes('wizard') || attributes.wizard === true;
  if (wizardPiece && attributes.mana !== undefined && attributes.mana !== null && Number.isFinite(Number(attributes.mana))) {
    add('mana', '마나', '✦', String(Math.max(0, Math.floor(Number(attributes.mana)))), {family:'resource'});
  }
  // The original board does not render Shotgun King's ammunition on the piece.
  if (type === 'merchant' && attributes.gold !== undefined && attributes.gold !== null && Number.isFinite(Number(attributes.gold))) {
    add('gold', '골드', '●', String(Math.max(0, Math.floor(Number(attributes.gold)))), {family:'resource'});
  }
  if (attributes.brutalKnight === true) add('brutal-knight', '난폭한 나이트', '♞', '', {family:'special'});

  return [...effects.values()];
}

const OCTOBER7_VISUAL_CATALOG_HASHES = new Set([
  'tTesj4xdVWnhp50bGUovzj57nCHcJbwV9sr9qS9n4r4',
  'disfTpO_11gGrXKr6Q_AO_SsQHVecw5XIXQ0mJExQ4k',
  '9YwxpfnQcuOpqR_QnEsr2f1dp7kLsc0amgzrBRAL3yM',
  '9PtuPBKHTX1s8w7w9VFuEif5hUENE_nLNurKQ0ECn4U',
  'wdTnrr2zglejL_hYlR0UGzAv-fuFD8FTLWqr5U0yp20',
  'rbwVVqABcPOXIZszqQQ8cWmfxxNq3TGsqow9sp-ZSyM',
  '51gURSy-mP7tSVad2V3SCAOMsn534nOsc1Khn1JJoJw',
  'YQaA9RuBUAhFZ4tXucfXWFR4YfJGmXXxMTk7hQm70lE'
]);
function gameMoveCount(game) {
  if (Number.isFinite(Number(game?.moveCount))) return Math.max(0, Math.floor(Number(game.moveCount)));
  const position = game?.position;
  if (!position) return 0;
  return Math.max(0, (Math.max(1, Number(position.fullmoveNumber) || 1) - 1) * 2 + (position.turn === 'black' ? 1 : 0));
}
function originalOctober7Policy(game) {
  const cardState = game?.cardState ?? game;
  const hash = cardState?.profile?.catalogHash;
  if (hash) return OCTOBER7_VISUAL_CATALOG_HASHES.has(hash) || Boolean(cardState?.october7Balance);
  return cardState?.october7Balance !== false;
}
function colorEffect(cardState, color, kind) {
  return (cardState?.effects?.colors?.[color] ?? []).find(effect => effect?.kind === kind) ?? null;
}
function hasAppliedCard(cardState, color, cardId) {
  if ((cardState?.inventories?.[color] ?? []).some(entry => entry?.cardId === cardId && entry.status === 'APPLIED')) return true;
  return (cardState?.effects?.colors?.[color] ?? []).some(effect =>
    ['clone-passives','white-box-passive'].includes(effect?.kind) && effect?.attributes?.grantedCardIds?.includes(cardId)
  );
}
function pieceType(piece) { return normalizedPieceType(piece); }
function kingAugmentRecipient(piece, cardState) {
  const type = pieceType(piece);
  const attributes = projectPieceAttributes(piece);
  return ['king','royalKnight','shotgunKing','darkWizard'].includes(type) || attributes.crownRoyal === true ||
    attributes.editorRoyal === true || Boolean(attributes.regencyHeir === true && cardState?.kingDead?.[piece?.color] && cardState?.regency?.[piece?.color]);
}
function logRotation(logDir, flipped = false) {
  if (!logDir || typeof logDir !== 'object') return 0;
  const rawDr = Math.sign(Number(logDir.dr) || 0), rawDc = Math.sign(Number(logDir.dc) || 0);
  const dr = flipped && rawDr ? -rawDr : rawDr, dc = flipped && rawDc ? -rawDc : rawDc;
  if (!dc && dr) return dr > 0 ? 180 : 0;
  if (!dr && dc) return dc > 0 ? 90 : -90;
  if (dr > 0 && dc > 0) return 135;
  if (dr > 0 && dc < 0) return -135;
  if (dr < 0 && dc > 0) return 45;
  if (dr < 0 && dc < 0) return -45;
  return 0;
}

/** Resolve original createPieceElement() wrapper classes and non-status overlays
 * from canonical V19 card effects. This is presentation-only and read-only. */
export function resolvePieceDisplayState(piece, pieceId, game, {flipped = false,row = null,col = null,viewerColor = 'white'} = {}) {
  if (!piece || typeof piece !== 'object') return {classes:[], overlays:[], logRotation:0, facing:null};
  const attributes = projectPieceAttributes(piece);
  const statuses = new Set(Array.isArray(piece.statuses) ? piece.statuses : []);
  const type = pieceType(piece);
  const cardState = game?.cardState ?? game;
  const color = piece.color;
  const classes = new Set();
  const overlays = [];
  const addClass = value => { if (value) classes.add(value); };
  const has = (...names) => names.some(name => statuses.has(name));

  if (piece.shielded === true || attributes.shielded === true || has('shielded')) addClass('shielded');
  if (pieceProtectionActive(piece, statuses, game)) addClass('protected');
  if (attributes.chameleon === true || has('chameleon')) addClass('chameleon');
  if (attributes.chimera === true || has('chimera')) addClass('chimera-piece');
  if (type === 'pawn' && (attributes.holdoutPromotion || attributes.holdoutDuePly !== undefined || statuses.has('holdout-promotion'))) addClass('holdout-pawn');
  if (has('staked') || Number(attributes.stakedRemaining ?? attributes.staked?.remaining) > 0) addClass('staked-piece');
  // Mirror the source client's isMannerCaptureLocked() /
  // shouldShowMannerCaptureLockVisual() ordering. The capture restriction is
  // a wrapper class, not the generic ⊘ badge used by explicit captureRestriction.
  const movePly = gameMoveCount(game);
  const turnsTaken = Math.max(0, Number(cardState?.turnsTaken?.[color] ?? game?.turnsTaken?.[color]) || 0);
  const freshCaptureLock = freshNoCaptureIsActive(piece, game);
  const barrierAura = boardBarrierAuraActive(game, piece);
  const pawnStormUntil = Number(cardState?.pawnStormNoCaptureUntil?.[color] ?? game?.pawnStormNoCaptureUntil?.[color]) || 0;
  const cardTurnUntil = Number(attributes.cardNoCaptureUntil) || 0;
  const cardPlyUntil = Number(attributes.cardNoCaptureUntilPly) || 0;
  const freeMoveLock = Boolean(cardState?.freeMoveCaptureLock?.[color] ?? game?.freeMoveCaptureLock?.[color]);
  const promotionRushLock = !attributes.promotionRushCaptureCleared && (
    Number(attributes.promotionRushUntil) > turnsTaken || has('promotion-rush')
  );
  const quantumLock = Boolean(cardState?.quantumPending?.[color] ?? game?.quantumPending?.[color]) ||
    Number(attributes.quantumNoCaptureUntilPly) > movePly ||
    Number(attributes.quantumNoCaptureUntil) > turnsTaken;
  const globalEffects = cardState?.effects?.global ?? [];
  const coolGuyActive = Boolean(cardState?.coolGuy ?? game?.coolGuy) || globalEffects.some(effect => effect?.kind === 'cool-guy');
  const mannerLock = (attributes.potionManner === true || coolGuyActive) && attributes.coolGuyCapturedLast === true;
  const checkerPiece = type === 'checker' || attributes.checkerPiece === true;
  const cardCaptureLock = cardPlyUntil > movePly || cardTurnUntil > turnsTaken ||
    pawnStormUntil > turnsTaken || promotionRushLock;
  const captureLocked = attributes.repositionSecondMove === true || freshCaptureLock ||
    type !== 'monster' && (freeMoveLock || cardCaptureLock || mannerLock ||
      has('manner-no-capture') || has('pawn-storm-no-capture') || !checkerPiece && quantumLock);
  // A live Barrier aura blocks captures but the original renderer deliberately
  // suppresses the cooling visual because the dedicated aura overlay conveys it.
  const suppressChaosFreshVisual = freshCaptureLock && Boolean(cardState?.chaosNoCaptureUntilHalfTurn) &&
    Number(cardState.chaosNoCaptureUntilHalfTurn?.[color] ?? cardState.chaosNoCaptureUntilHalfTurn) > movePly;
  const showCooling = captureLocked && !barrierAura && (!suppressChaosFreshVisual ||
    freeMoveLock || cardPlyUntil > movePly || cardTurnUntil > turnsTaken || pawnStormUntil > turnsTaken ||
    promotionRushLock || mannerLock || !checkerPiece && quantumLock);
  if (showCooling) addClass('cooling');
  const moveCount = gameMoveCount(game), turn = game?.position?.turn ?? game?.turn ?? 'white';
  const october7 = originalOctober7Policy(game);
  const monsterDue = october7 ? moveCount + 1 > 0 && (moveCount + 1) % 3 === 0 : turn === 'black';
  const monsterWarning = october7 && moveCount + 2 > 0 && (moveCount + 2) % 3 === 0;
  if (attributes.explosive === true || has('explosive') || type === 'monster' && monsterDue) addClass('explosive');
  if (type === 'monster' && attributes.explosive !== true && !has('explosive') && monsterWarning) addClass('monster-move-warning');
  if (attributes.brutalKnight === true || colorEffect(cardState,color,'radical-charge')) addClass('brutal-knight');
  if (attributes.quantum === true || has('quantum') || attributes.quantumSource) addClass('quantum-source');
  if (attributes.quantumShadow === true || attributes.isQuantumShadow === true) addClass('quantum-shadow');
  const hasSimpleEditorAwakeningOverride = typeof attributes.simpleEditorMagicGirlAwakened === 'boolean';
  const magicGirlAwakened = type === 'magicGirl' && (hasSimpleEditorAwakeningOverride
    ? attributes.simpleEditorMagicGirlAwakened
    : attributes.magicGirlAwakened === true || Boolean(
      game?.magicGirlSurge?.[color] ?? cardState?.magicGirlSurge?.[color] ??
      cardState?.effects?.colors?.[color]?.some(effect=>effect?.kind==='magic-girl-surge')
    ));
  if (magicGirlAwakened) {
    addClass('magic-girl-awakened');
    overlays.push({kind:'magic-girl-awakening',label:'마법소녀 각성'});
  }
  if (attributes.potionSaturation === true && Number(attributes.capturesMade) >= 3) addClass('saturation-locked');
  const basicTraining = attributes.basicTraining === true || has('basic-training');
  if (basicTraining) {
    addClass('basic-trained');
    overlays.push({kind:'basic-training',label:'기초 교습'});
  }
  if (attributes.bribed === true || Number(attributes.bribedRemaining) > 0) addClass('bribed');
  if (Number(attributes.poisonStunTurns ?? attributes.poisonStun?.remaining) > 0 || has('poison-stun')) addClass('poison-stunned');
  for (const [field, className] of [
    ['witchTrial','witch-trial'],['disarmed','disarmed'],['severed','severed'],['inertia','inertia-effect'],['frenzy','frenzy-active'],
    ['crownBearer','crown-bearer'],['iceSheet','ice-sheeted'],['lastResistance','sacrifice-protection'],['sacrificeProtection','sacrifice-protection'],
    ['necromancyRemaining','necromancy-piece'],['regencyHeir','regency-heir'],['frozen','frozen'],['bloodCurse','blood-cursed'],
    ['poisonedPawn','poisoned-pawn'],['evasion','evasion-ready'],['ghost','ghosted'],['submerged','submerged'],['metalized','metalized'],
    ['twinBondId','twins-linked'],['loyalist','loyalist-active'],['parry','parry-ready'],['emptyLunchbox','empty-lunchbox-target']
  ]) if (attributes[field] === true || attributes[field] && typeof attributes[field] === 'object' || field === 'twinBondId' && attributes[field] || has(field.replace(/[A-Z]/g, letter => `-${letter.toLowerCase()}`))) addClass(className);
  // The original client reveals the stealth treatment to the owner of the
  // hidden piece (or in a full-record reveal), not to the opponent who should
  // not be shown that hidden-status marker. Legacy boolean-only snapshots are
  // retained for compatibility with older local save data.
  const hiddenFrom = attributes.hiddenFrom;
  const fullRecordReveal = game?.fullRecordReveal === true || cardState?.fullRecordReveal === true;
  if (hiddenFrom === 'white' || hiddenFrom === 'black') {
    if (fullRecordReveal || piece.color === viewerColor) addClass('stealthed');
  } else if (attributes.stealth === true || has('stealth')) {
    addClass('stealthed');
  }

  const exhaustion = cardState?.exhaustion?.[color] ?? game?.exhaustion?.[color] ?? null;
  const exhaustionImmune = attributes.regencyHeir === true || attributes.crownRoyal === true ||
    ['king','royalKnight','shotgunKing','darkWizard'].includes(type);
  const exhaustionBlocked = Boolean(exhaustion?.enabled && exhaustion?.pieceId &&
    exhaustion.pieceId === (pieceId ?? piece.instanceId ?? piece.id) && Number(exhaustion.count) >= 3 &&
    !exhaustionImmune);
  if (exhaustionBlocked) {
    addClass('exhaustion-locked');
    overlays.push({kind:'exhaustion',label:'탈진: 연속 이동 제한'});
  }

  const dice = cardState?.diceLocks?.[color] ?? game?.diceLocks?.[color] ?? colorEffect(cardState,color,'dice-lock')?.attributes;
  if (Number(dice?.remaining) > 0 && (dice.type === 'king' ? kingAugmentRecipient(piece, cardState) : dice.type === type)) {
    addClass('dice-locked');
    overlays.push({kind:'dice-lock',label:'주사위 봉인'});
  }

  const erasing = game?.timeErasingPieceIds;
  const erased = game?.timeErasedPieceIds;
  if (erasing instanceof Set ? erasing.has(pieceId) : Array.isArray(erasing) && erasing.includes(pieceId)) addClass('time-erasing');
  if (erased instanceof Set ? erased.has(pieceId) : Array.isArray(erased) && erased.includes(pieceId)) addClass('time-erased');
  if (game?.campaign?.setup === 'timeTraveler' && attributes.timePhase) {
    const phases = ['past','present','future'];
    const phase = phases.includes(attributes.timePhase) ? attributes.timePhase : 'future';
    addClass(`time-phase-${phase}`);
    const traveler = Object.values(cardState?.pieces ?? {}).find(candidate => pieceType(candidate) === 'timeTraveler' && candidate.color === 'white');
    const activePhase = phases.includes(traveler?.attributes?.timePhase) ? traveler.attributes.timePhase : phases.includes(game?.campaign?.timeTraveler?.phase) ? game.campaign.timeTraveler.phase : 'future';
    if (!['timeTraveler','wall','football'].includes(type) && phase !== activePhase) addClass('time-phase-distant');
  }
  const abilities = Array.isArray(attributes.abilities) ? attributes.abilities : Object.entries(attributes.abilities ?? {}).filter(([,enabled])=>enabled===true).map(([name])=>name);
  const isLog = type === 'log' || attributes.tricksterMoveType === 'log' || abilities.includes('log');
  if (isLog && attributes.logDir) addClass('rolling');
  let facing = null;
  if (type === 'shotgunKing') {
    const facingAliases={N:'up',NE:'up-right',E:'right',SE:'down-right',S:'down',SW:'down-left',W:'left',NW:'up-left'};
    const rawFacing=attributes.facing;
    facing = facingAliases[rawFacing] ?? (['up','down','left','right','up-right','up-left','down-right','down-left'].includes(rawFacing) ? rawFacing : color === 'white' ? 'up' : 'down');
    addClass(`facing-${facing}`);
  }

  const siren = (cardState?.effects?.global ?? []).find(effect => effect?.kind === 'siren-exposure');
  const sirenCounts = siren?.attributes?.counts ?? {};
  const exposure = Math.max(0,Math.floor(Number(sirenCounts[pieceId])||0));
  if (exposure >= 1 && exposure < 2) overlays.push({kind:'siren-warning',label:'다음 수에도 세이렌 주변에 머무르면 전향'});

  const inventoryHas = (card,color,cardId) => hasAppliedCard(card,color,cardId);
  const fieldPromotion = inventoryHas(cardState,color,'field-promotion');
  const recycling = inventoryHas(cardState,color,'recycling');
  const captures = Math.max(0,Number(attributes.totalCaptures ?? attributes.capturesMade) || 0);
  if (type === 'pawn' && fieldPromotion && attributes.specialPromotionUsed !== true && (captures === 1 || recycling && captures >= 2)) {
    overlays.push({kind:'field-promotion-capture',label:recycling && captures >= 2 ? '재활용 특진 준비 완료' : '특진까지 포획 1회 남음'});
  }

  if (type === 'reaper' || abilities.includes('reaper')) {
    const target = october7 ? 3 : 4;
    const souls = Math.max(0,Math.min(target,Math.floor(Number(attributes.reaperCaptures)||0)));
    overlays.push({kind:'reaper-souls',value:String(souls),label:`사신 영혼 ${souls}/${target}`});
  }
  if (Number(attributes.necromancyRemaining ?? attributes.necromancy?.remaining) > 0) {
    const value = Math.max(0,Math.min(9,Math.floor(Number(attributes.necromancyRemaining ?? attributes.necromancy?.remaining)||0)));
    overlays.push({kind:'necromancy-count',value:String(value),label:`빙의 해제까지 ${value}수`});
  }
  if (Number(attributes.bribedRemaining) > 0) overlays.push({kind:'bribed-count',value:String(Math.floor(Number(attributes.bribedRemaining))),label:`매수 ${Math.floor(Number(attributes.bribedRemaining))}수 남음`});
  if (type === 'merchant') overlays.push({kind:'merchant-gold',value:String(Math.max(0,Math.floor(Number(attributes.gold)||0))),label:`골드 ${Math.max(0,Math.floor(Number(attributes.gold)||0))}`});
  if (type === 'wizard' || abilities.includes('wizard') || attributes.wizard === true) {
    if (Number.isFinite(Number(attributes.mana))) overlays.push({kind:'wizard-mana',value:String(Math.max(0,Math.floor(Number(attributes.mana)||0))),label:`마나 ${Math.max(0,Math.floor(Number(attributes.mana)||0))}`});
  }

  const locustActive = hasAppliedCard(cardState,color,'locust-swarm');
  const locustOrigin = attributes.locustOrigin;
  const moved = attributes.moved ?? game?.pieceIdentity?.board?.[row]?.[col]?.moved ?? false;
  const locustTypeAllowed = !usesSeptember18LocustPolicy(game) || ['knight','bishop','camel','rook'].includes(type);
  if (locustActive && locustTypeAllowed && type !== 'pawn' && moved !== true && attributes.locustUsed !== true && Number.isInteger(row) && Number.isInteger(col) && locustOrigin?.row === row && locustOrigin?.col === col) overlays.push({kind:'locust-jump',label:'메뚜기떼: 첫 도약 가능'});
  if (type === 'rook' && hasAppliedCard(cardState,color,'rocket') && moved !== true) overlays.push({kind:'rocket-jump',label:'로켓: 첫 이동 가능'});
  return {
    classes:[...classes], overlays,
    logRotation: isLog ? logRotation(attributes.logDir,flipped) : 0,
    logDirection: attributes.logDir ?? null,
    isLog,
    facing
  };
}

/** Board-level effects from the original expansionSquareMarks() and
 * appendExpansionSquareEffects() branches. */
export function resolveExpansionSquareEffects(game,row,col,{viewerColor='white',flipped=false}={}) {
  const cardState = game?.cardState ?? game;
  const globalEffects = cardState?.effects?.global ?? [];
  const colorEffects = cardState?.effects?.colors ?? {};
  const marks = [];
  const hasColorEffect = (color,kind) => (colorEffects?.[color] ?? []).some(effect => effect?.kind === kind);
  for (const color of ['white','black']) {
    const owner = color === 'white' ? '백' : '흑';
    const enemy = color === 'white' ? '흑' : '백';
    const dRow = 8 - (color === 'black' ? 5 : 4), eRow = dRow;
    if (hasColorEffect(color,'d4') && dRow === row && 3 === col) {
      marks.push({kind:color === viewerColor ? 'friendly':'forbidden',text:'⊘',label:`d4: ${enemy} 도착·배치 금지`});
    }
    if (hasColorEffect(color,'e4') && eRow === row && 4 === col) {
      marks.push({kind:'destination',text:'◎',label:`e4: 이번 턴 ${owner} 이동 가능`});
    }
    for (const effect of colorEffects?.[color] ?? []) {
      if (effect?.kind !== 'taboo-pending') continue;
      const square = effect.attributes?.square;
      if (square?.row === row && square?.col === col) marks.push({kind:'taboo',text:'!',label:'뒤틀린 소환: 턴 종료 시 괴물 소환 예정'});
      if (typeof square === 'string' && square === `${String.fromCharCode(97+col)}${8-row}`) marks.push({kind:'taboo',text:'!',label:'뒤틀린 소환: 턴 종료 시 괴물 소환 예정'});
    }
  }

  const parseSquare = value => typeof value === 'string' && /^[a-h][1-8]$/.test(value)
    ? {row:8-Number(value[1]),col:value.charCodeAt(0)-97} : null;
  const roadTrail = globalEffects.find(effect => effect?.kind === 'highway-trail');
  const highway = Boolean(cardState?.highway || game?.highway || globalEffects.some(effect => effect?.kind === 'highway'));
  const legacyCells = cardState?.highwayCells ?? game?.highwayCells ?? [];
  const highwayCells = new Set([...(roadTrail?.attributes?.cells ?? []),...legacyCells].map(value => {
    const point = typeof value === 'string' ? parseSquare(value) : value;
    return point && Number.isInteger(point.row) && Number.isInteger(point.col) ? `${point.row},${point.col}` : null;
  }).filter(Boolean));
  const isRoad = (r,c) => r >= 0 && r < 8 && c >= 0 && c < 8 && (highway && (c === 1 || c === 6) || highwayCells.has(`${r},${c}`));
  if (isRoad(row,col)) {
    const directions = [[-1,0,'north'],[0,1,'east'],[1,0,'south'],[0,-1,'west']].filter(([dr,dc])=>isRoad(row+dr,col+dc)).map(([, ,dir])=>dir);
    marks.push({kind:'highway',directions:flipped ? directions.map(dir=>({north:'south',south:'north',east:'west',west:'east'}[dir])) : directions,label:'고속도로'});
  }

  const board = game?.position?.board ?? [];
  const identityBoard = game?.pieceIdentity?.board ?? [];
  const pieces = cardState?.pieces ?? {};
  const offsets = [[-1,-1],[-1,0],[-1,1],[0,1],[1,1],[1,0],[1,-1],[0,-1]];
  const angles = new Set();
  for (let r=Math.max(0,row-1);r<=Math.min(7,row+1);r++) for(let c=Math.max(0,col-1);c<=Math.min(7,col+1);c++) {
    const id = identityBoard[r]?.[c]?.instanceId;
    if(!id || !board[r]?.[c]) continue;
    const piece = pieces[id];
    if(!['revolvingDoor','revolving-door'].includes(pieceType(piece))) continue;
    const ring = offsets.map(([dr,dc])=>({row:r+dr,col:c+dc}));
    if(ring.some(point=>point.row<0||point.row>=8||point.col<0||point.col>=8)) continue;
    const index = ring.findIndex(point=>point.row===row&&point.col===col);
    if(index<0) continue;
    const from = ring[index], to = ring[(index+1)%8];
    const degrees = (Math.atan2(to.row-from.row,to.col-from.col)*180/Math.PI + (flipped?180:0)+360)%360;
    angles.add(degrees);
  }
  for(const rotation of angles) marks.push({kind:'revolving-door',rotation,label:'회전문: 시계방향 회전'});
  return marks;
}
