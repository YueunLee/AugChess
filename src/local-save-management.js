import { isLocalSaveEnvelopeShape } from './local-save.js';
import { LocalSaveStore, LOCAL_SAVE_DATABASE_NAME, LOCAL_SAVE_DATABASE_VERSION, LOCAL_SAVE_OBJECT_STORE } from './local-save-store.js';

function nonEmptyName(value) {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > 120) {
    const error = new TypeError('INVALID_LOCAL_SAVE_NAME');
    error.code = 'INVALID_LOCAL_SAVE_NAME';
    throw error;
  }
  return value.trim();
}

/** Rename only envelope metadata; the canonical V19 session payload is untouched. */
export async function renameLocalSave(saveId, name, { store = new LocalSaveStore(), now = () => new Date().toISOString() } = {}) {
  if (typeof saveId !== 'string' || !saveId.trim()) throw new TypeError('INVALID_LOCAL_SAVE_ID');
  const normalizedName = nonEmptyName(name);
  const current = await store.get(saveId);
  if (!current) throw new TypeError('LOCAL_SAVE_NOT_FOUND');
  const updated = structuredClone(current);
  updated.name = normalizedName;
  updated.updatedAt = now();
  if (Date.parse(updated.updatedAt) < Date.parse(updated.createdAt)) throw new TypeError('INVALID_LOCAL_SAVE_UPDATED_AT');
  if (!isLocalSaveEnvelopeShape(updated)) throw new TypeError('INVALID_LOCAL_SAVE_ENVELOPE');
  return store.put(updated);
}

/** Delete a single local IndexedDB record. This does not delete the database or other saves. */
export async function deleteLocalSave(saveId, {
  indexedDBImpl = globalThis.indexedDB,
  databaseName = LOCAL_SAVE_DATABASE_NAME
} = {}) {
  if (typeof saveId !== 'string' || !saveId.trim()) throw new TypeError('INVALID_LOCAL_SAVE_ID');
  if (!indexedDBImpl || typeof indexedDBImpl.open !== 'function') throw new TypeError('INDEXEDDB_UNAVAILABLE');
  const database = await new Promise((resolve, reject) => {
    const request = indexedDBImpl.open(databaseName, LOCAL_SAVE_DATABASE_VERSION);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('LOCAL_SAVE_DATABASE_OPEN_FAILED'));
    request.onblocked = () => reject(new Error('LOCAL_SAVE_DATABASE_BLOCKED'));
  });
  try {
    const transaction = database.transaction(LOCAL_SAVE_OBJECT_STORE, 'readwrite');
    const done = new Promise((resolve, reject) => {
      transaction.oncomplete = resolve;
      transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_SAVE_DELETE_ABORTED'));
      transaction.onerror = () => reject(transaction.error ?? new Error('LOCAL_SAVE_DELETE_FAILED'));
    });
    transaction.objectStore(LOCAL_SAVE_OBJECT_STORE).delete(saveId);
    await done;
    return { ok: true, saveId };
  } finally {
    database.close();
  }
}
