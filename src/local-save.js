/**
 * Versioned local-save envelope for complete V19 session snapshots.
 *
 * This module deliberately does not interpret or rewrite rule-engine state.
 * The `session` member is a structured clone of CanonicalEditorSession.snapshot().
 */
export const LOCAL_SAVE_FORMAT = 'augment-chess-local-save';
export const LOCAL_SAVE_SCHEMA_VERSION = 1;
export const DEFAULT_LOCAL_SAVE_NAME = '이름 없는 게임';

const SESSION_FORMATS = new Set([
  'augment-canonical-editor-session-v1',
  'augment-canonical-game-session-v1'
]);

function requireNonEmptyString(value, code, maxLength = 256) {
  if (typeof value !== 'string' || !value.trim() || value.length > maxLength) {
    throw new TypeError(code);
  }
  return value.trim();
}

function requireIsoTimestamp(value, code) {
  if (typeof value !== 'string' || !Number.isFinite(Date.parse(value))) {
    throw new TypeError(code);
  }
  const parsed = new Date(value);
  if (parsed.toISOString() !== value) throw new TypeError(code);
  return value;
}

function assertSessionSnapshot(snapshot) {
  if (!snapshot || typeof snapshot !== 'object' || Array.isArray(snapshot)) {
    throw new TypeError('INVALID_LOCAL_SAVE_SESSION');
  }
  if (!SESSION_FORMATS.has(snapshot.format)
    || !Number.isSafeInteger(snapshot.revision) || snapshot.revision < 0
    || !Array.isArray(snapshot.history)
    || !snapshot.game || typeof snapshot.game !== 'object'
    || typeof snapshot.game.id !== 'string' || !snapshot.game.id
    || !snapshot.game.configuration || typeof snapshot.game.configuration.mode !== 'string'
    || typeof snapshot.game.rulesetVersion !== 'string'
    || typeof snapshot.game.cardCatalogVersion !== 'string') {
    throw new TypeError('INVALID_LOCAL_SAVE_SESSION');
  }
}

/**
 * Wrap a complete V19 session snapshot without modifying the source object.
 * Callers should provide stable metadata when deterministic serialization is
 * required (the UI may use generated identifiers/timestamps).
 */
export function createLocalSaveEnvelope(snapshot, {
  saveId = globalThis.crypto?.randomUUID?.(),
  name = DEFAULT_LOCAL_SAVE_NAME,
  createdAt = new Date().toISOString(),
  updatedAt = createdAt
} = {}) {
  assertSessionSnapshot(snapshot);

  const normalizedSaveId = requireNonEmptyString(saveId, 'INVALID_LOCAL_SAVE_ID', 128);
  const normalizedName = requireNonEmptyString(name, 'INVALID_LOCAL_SAVE_NAME', 120);
  const normalizedCreatedAt = requireIsoTimestamp(createdAt, 'INVALID_LOCAL_SAVE_CREATED_AT');
  const normalizedUpdatedAt = requireIsoTimestamp(updatedAt, 'INVALID_LOCAL_SAVE_UPDATED_AT');
  if (Date.parse(normalizedUpdatedAt) < Date.parse(normalizedCreatedAt)) {
    throw new TypeError('INVALID_LOCAL_SAVE_UPDATED_AT');
  }

  // structuredClone is intentional: the engine snapshot stays caller-owned and
  // can be retained for Undo/continued play without aliasing the save record.
  const session = structuredClone(snapshot);
  const game = session.game;

  return {
    format: LOCAL_SAVE_FORMAT,
    schemaVersion: LOCAL_SAVE_SCHEMA_VERSION,
    saveId: normalizedSaveId,
    name: normalizedName,
    createdAt: normalizedCreatedAt,
    updatedAt: normalizedUpdatedAt,
    compatibility: {
      sessionFormat: session.format,
      mode: game.configuration.mode,
      rulesetVersion: game.rulesetVersion,
      catalogVersion: game.cardCatalogVersion,
      catalogHash: game.cardState?.profile?.catalogHash ?? null,
      authorityEngineVersion: game.cardState?.profile?.engineVersion ?? null,
      configurationHash: game.configuration.configurationHash ?? null
    },
    session
  };
}

export function isLocalSaveEnvelopeShape(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  if (value.format !== LOCAL_SAVE_FORMAT || value.schemaVersion !== LOCAL_SAVE_SCHEMA_VERSION) return false;
  if (typeof value.saveId !== 'string' || !value.saveId.trim()) return false;
  if (typeof value.name !== 'string' || !value.name.trim()) return false;
  if (typeof value.createdAt !== 'string' || !Number.isFinite(Date.parse(value.createdAt))) return false;
  if (typeof value.updatedAt !== 'string' || !Number.isFinite(Date.parse(value.updatedAt))) return false;
  if (!value.compatibility || typeof value.compatibility !== 'object') return false;
  try {
    assertSessionSnapshot(value.session);
  } catch {
    return false;
  }
  return value.compatibility.sessionFormat === value.session.format
    && value.compatibility.mode === value.session.game.configuration.mode
    && value.compatibility.rulesetVersion === value.session.game.rulesetVersion
    && value.compatibility.catalogVersion === value.session.game.cardCatalogVersion
    && value.compatibility.catalogHash === (value.session.game.cardState?.profile?.catalogHash ?? null)
    && value.compatibility.authorityEngineVersion === (value.session.game.cardState?.profile?.engineVersion ?? null);
}


/** Serialize a validated save envelope as a portable UTF-8 JSON document. */
export function serializeLocalSaveEnvelope(envelope) {
  if (!isLocalSaveEnvelopeShape(envelope)) throw new TypeError('INVALID_LOCAL_SAVE_ENVELOPE');
  return `${JSON.stringify(envelope, null, 2)}\n`;
}

/** Build an in-memory download descriptor; this function performs no I/O. */
export function createLocalSaveExport(snapshot, metadata = {}) {
  const envelope = createLocalSaveEnvelope(snapshot, metadata);
  const safeId = envelope.saveId.replace(/[^A-Za-z0-9_-]/g, '-');
  return {
    envelope,
    filename: `augment-chess-${safeId}.json`,
    mimeType: 'application/json;charset=utf-8',
    content: serializeLocalSaveEnvelope(envelope)
  };
}
