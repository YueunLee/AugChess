import {
  CanonicalEditorSession,
  createGameConfiguration,
  supportedConfiguration
} from './engine-v19-source.js';

function sessionFacade(session, now) {
  const currentTurn = () => session.snapshot({ includeHistory: false }).game.position.turn;
  return Object.freeze({
    get revision() { return session.revision; },
    get status() { return session.status; },
    get game() { return session.snapshot({ includeHistory: false }).game; },
    snapshot(options) { return session.snapshot(options); },
    diagnosticContext() { return session.diagnosticContext(); },
    clockInfo(atMs = now()) { return session.clockInfo(atMs); },
    draftDeadline() { return session.draftDeadline(); },
    draftChoices(actor = currentTurn()) { return session.draftChoices(actor); },
    listMoves(actor, from, options = {}) { return session.listMoves(actor, from, options); },
    inspectMove(actor, intent, options = {}) { return session.inspectMove(actor, intent, options); },
    proposeMoves(actor, from) { return session.proposeMoves(actor, from); },
    selectMoves(actor, from, options = {}) { return session.selectMoves(actor, from, options); },
    listCardTargets(actor, cardInstanceId, prefix = [], choice = null, options = {}) {
      return session.listCardTargets(actor, cardInstanceId, prefix, choice, options);
    },
    listCardChoices(actor, cardInstanceId) {
      return Object.freeze({ ...session.listCardChoices(actor, cardInstanceId), revision: session.revision, actor, gameId: session.snapshot({ includeHistory: false }).game.id, cardInstanceId });
    },
    responseChoices(actor) { return session.responseChoices(actor); },
    async dispatch(actor, action, { expectedRevision = session.revision, atMs = now() } = {}) {
      return session.dispatch(actor, action, { expectedRevision, atMs });
    },
    async pickDraft(actor, offerId, choiceId, { expectedRevision = session.revision, atMs = now() } = {}) {
      return session.dispatch(actor, {
        schemaVersion: 1,
        kind: 'draft_pick',
        payload: { offerId, choiceId }
      }, { expectedRevision, atMs });
    },
    async dispatchMoveSelection(actor, selection, choice = null, { atMs = now() } = {}) {
      return session.dispatchSelection(actor, selection, choice, { atMs });
    },
    async dispatchCardSelection(actor, selection, squares, choice = null, { atMs = now() } = {}) {
      return session.dispatchCardSelection(actor, selection, squares, choice, { atMs });
    },
    async dispatchCardWithoutTargets(actor, cardInstanceId, { expectedRevision = session.revision, atMs = now() } = {}) {
      return session.dispatch(actor, { schemaVersion: 1, kind: 'card_action', payload: {
        cardInstanceId,
        selection: { schemaVersion: 1, kind: 'none', squares: [], choice: null }
      } }, { expectedRevision, atMs });
    },
    async dispatchCardChoice(actor, selection, choice, { atMs = now() } = {}) {
      if (!selection?.ok || selection.gameId !== session.snapshot({ includeHistory: false }).game.id || selection.actor !== actor || selection.revision !== session.revision || !Array.isArray(selection.choices) || !selection.choices.includes(choice)) {
        return { ok: false, code: 'STALE_OR_INVALID_CARD_CHOICE' };
      }
      return session.dispatch(actor, { schemaVersion: 1, kind: 'card_action', payload: {
        cardInstanceId: selection.cardInstanceId,
        selection: { schemaVersion: 1, kind: 'choice', squares: [], choice }
      } }, { expectedRevision: selection.revision, atMs });
    },
    async dispatchCardResponse(actor, window, choice, { expectedRevision = session.revision, atMs = now() } = {}) {
      if (!window?.windowId || !Number.isSafeInteger(window.version) || !Array.isArray(window.eligibleActors) || !window.eligibleActors.includes(actor)) {
        return { ok: false, code: 'INVALID_CARD_RESPONSE_SELECTION' };
      }
      return session.dispatch(actor, { schemaVersion: 1, kind: 'card_response', payload: {
        windowId: window.windowId, windowVersion: window.version, choice
      } }, { expectedRevision, atMs });
    },
    async agreeDraw(actor, { expectedRevision = session.revision, atMs = now() } = {}) {
      return session.agreeDraw(actor, { expectedRevision, atMs });
    },
    async resign(actor, { expectedRevision = session.revision, atMs = now() } = {}) {
      return session.resign(actor, { expectedRevision, atMs });
    },
    async advanceClockTime(atMs = now()) { return session.advanceClockTime(atMs); },
    async advanceDraftTime(atMs = now()) { return session.advanceDraftTime(atMs); },
    async advanceResponseTime(atMs = now()) { return session.advanceResponseTime(atMs); },
    async undo(atMs = now()) { return session.undo({ atMs }); }
  });
}

/** Create a local V19 session. AI setup/search options are deliberately not accepted. */
export async function createV19LocalSession({
  gameId,
  configuration = null,
  configurationOptions = { mode: 'normal' },
  seed,
  atMs = 0,
  clockSettings = null,
  cardBanIds = [],
  openingPresentation = false,
  localOptions,
  localRandomDraft = false,
  localTutorialDraft = false,
  localShotgunDlc = false,
  now = () => Date.now()
} = {}) {
  const resolvedConfiguration = configuration ?? await createGameConfiguration(configurationOptions);
  if (!supportedConfiguration(resolvedConfiguration)) throw new TypeError('UNSUPPORTED_SESSION_PROFILE');
  if (!gameId) throw new TypeError('INVALID_GAME_ID');
  const session = await CanonicalEditorSession.create({
    gameId,
    configuration: resolvedConfiguration,
    seed,
    atMs,
    clockSettings,
    cardBanIds,
    openingPresentation,
    localOptions,
    localRandomDraft,
    localTutorialDraft,
    localShotgunDlc
  });
  return sessionFacade(session, now);
}

/** Restore a validated source-format local session snapshot. */
export async function restoreV19LocalSession(snapshot, { now = () => Date.now() } = {}) {
  const session = await CanonicalEditorSession.restore(snapshot);
  return sessionFacade(session, now);
}

export { createGameConfiguration };
