import {
  isLocalSaveEnvelopeShape,
  LOCAL_SAVE_FORMAT,
  LOCAL_SAVE_SCHEMA_VERSION
} from './local-save.js';
import { CARD_AUTHORITY_PROFILE_V19 } from './engine-v19-source.js';
import { restoreV19LocalSession } from './v19-session.js';

const DEFAULT_MAX_IMPORT_BYTES = 16 * 1024 * 1024;

function fail(code, message = code) {
  const error = new TypeError(message);
  error.code = code;
  throw error;
}

function utf8Length(text) {
  return new TextEncoder().encode(text).byteLength;
}

function assertIsoTimestamp(value, code) {
  if (typeof value !== 'string' || !Number.isFinite(Date.parse(value))) fail(code);
  const date = new Date(value);
  if (date.toISOString() !== value) fail(code);
}

function assertCurrentCompatibility(envelope) {
  const session = envelope.session;
  const compatibility = envelope.compatibility;
  const game = session.game;
  const profile = game.cardState?.profile;
  if (!profile) fail('SAVE_AUTHORITY_PROFILE_MISSING');

  if (game.rulesetVersion !== CARD_AUTHORITY_PROFILE_V19.rulesetVersion
    || game.cardCatalogVersion !== CARD_AUTHORITY_PROFILE_V19.catalogVersion
    || profile.rulesetVersion !== CARD_AUTHORITY_PROFILE_V19.rulesetVersion
    || profile.catalogVersion !== CARD_AUTHORITY_PROFILE_V19.catalogVersion
    || profile.catalogHash !== CARD_AUTHORITY_PROFILE_V19.catalogHash
    || profile.engineVersion !== CARD_AUTHORITY_PROFILE_V19.engineVersion) {
    fail('SAVE_CATALOG_OR_RULESET_MISMATCH');
  }

  if (compatibility.rulesetVersion !== CARD_AUTHORITY_PROFILE_V19.rulesetVersion
    || compatibility.catalogVersion !== CARD_AUTHORITY_PROFILE_V19.catalogVersion
    || compatibility.catalogHash !== CARD_AUTHORITY_PROFILE_V19.catalogHash
    || compatibility.authorityEngineVersion !== CARD_AUTHORITY_PROFILE_V19.engineVersion) {
    fail('SAVE_COMPATIBILITY_MISMATCH');
  }

  const configurationHash = game.configuration?.configurationHash ?? null;
  if (!configurationHash || compatibility.configurationHash !== configurationHash) {
    fail('SAVE_CONFIGURATION_MISMATCH');
  }
}

/**
 * Validate an imported local-save JSON document without mutating it.
 * Deep engine validation is delegated to the captured V19 restore path.
 */
export async function validateLocalSaveImport(input, {
  maxBytes = DEFAULT_MAX_IMPORT_BYTES,
  now = () => Date.now()
} = {}) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 1) fail('INVALID_IMPORT_SIZE_LIMIT');

  let text;
  let candidate;
  if (typeof input === 'string') {
    text = input;
    if (utf8Length(text) > maxBytes) fail('SAVE_TOO_LARGE');
    try { candidate = JSON.parse(text); }
    catch { fail('INVALID_SAVE_JSON'); }
  } else if (input && typeof input === 'object' && !Array.isArray(input)) {
    try { text = JSON.stringify(input); }
    catch { fail('INVALID_SAVE_DOCUMENT'); }
    if (utf8Length(text) > maxBytes) fail('SAVE_TOO_LARGE');
    candidate = input;
  } else {
    fail('INVALID_SAVE_DOCUMENT');
  }

  if (!candidate || candidate.format !== LOCAL_SAVE_FORMAT) fail('UNSUPPORTED_SAVE_FORMAT');
  if (candidate.schemaVersion !== LOCAL_SAVE_SCHEMA_VERSION) fail('UNSUPPORTED_SAVE_VERSION');
  if (!candidate.compatibility || typeof candidate.compatibility !== 'object'
    || !candidate.session || typeof candidate.session !== 'object'
    || !candidate.session.game || typeof candidate.session.game !== 'object') fail('INVALID_SAVE_ENVELOPE');
  if (typeof candidate.saveId !== 'string' || !candidate.saveId.trim() || candidate.saveId.length > 128) fail('INVALID_SAVE_ID');
  if (typeof candidate.name !== 'string' || !candidate.name.trim() || candidate.name.length > 120) fail('INVALID_SAVE_NAME');
  assertIsoTimestamp(candidate.createdAt, 'INVALID_SAVE_CREATED_AT');
  assertIsoTimestamp(candidate.updatedAt, 'INVALID_SAVE_UPDATED_AT');
  if (Date.parse(candidate.updatedAt) < Date.parse(candidate.createdAt)) fail('INVALID_SAVE_UPDATED_AT');

  const before = JSON.stringify(candidate);
  assertCurrentCompatibility(candidate);
  if (!isLocalSaveEnvelopeShape(candidate)) fail('INVALID_SAVE_ENVELOPE');

  let restored;
  try {
    restored = await restoreV19LocalSession(candidate.session, { now });
  } catch (error) {
    const wrapped = new TypeError(`INVALID_SOURCE_SESSION: ${error?.message ?? 'restore failed'}`);
    wrapped.code = 'INVALID_SOURCE_SESSION';
    throw wrapped;
  }

  const validatedSnapshot = restored.snapshot();
  if (validatedSnapshot.game.id !== candidate.session.game.id
    || validatedSnapshot.revision !== candidate.session.revision
    || restored.status !== restored.snapshot().game.position.status && !['DRAFTING', 'ACTIVE', 'FINISHED'].includes(restored.status)) {
    fail('RESTORED_SESSION_MISMATCH');
  }

  // Inputs are caller-owned. Validation and restore must not modify them.
  if (JSON.stringify(candidate) !== before) fail('IMPORT_MUTATED_INPUT');

  return Object.freeze({
    ok: true,
    envelope: structuredClone(candidate),
    sessionSnapshot: structuredClone(validatedSnapshot),
    byteLength: utf8Length(text)
  });
}

export { DEFAULT_MAX_IMPORT_BYTES };
