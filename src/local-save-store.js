import { isLocalSaveEnvelopeShape } from './local-save.js';

export const LOCAL_SAVE_DATABASE_NAME = 'augment-chess-local-saves';
export const LOCAL_SAVE_DATABASE_VERSION = 1;
export const LOCAL_SAVE_OBJECT_STORE = 'saves';

function requestValue(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('LOCAL_SAVE_STORAGE_REQUEST_FAILED'));
  });
}

function transactionDone(transaction) {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_SAVE_STORAGE_TRANSACTION_ABORTED'));
    transaction.onerror = () => reject(transaction.error ?? new Error('LOCAL_SAVE_STORAGE_TRANSACTION_FAILED'));
  });
}

/** Browser-local IndexedDB storage; no remote endpoint or network request is used. */
export class LocalSaveStore {
  #indexedDB;
  #databaseName;
  #databasePromise = null;

  constructor({ indexedDBImpl = globalThis.indexedDB, databaseName = LOCAL_SAVE_DATABASE_NAME } = {}) {
    if (!indexedDBImpl || typeof indexedDBImpl.open !== 'function') throw new TypeError('INDEXEDDB_UNAVAILABLE');
    this.#indexedDB = indexedDBImpl;
    this.#databaseName = databaseName;
  }

  async #database() {
    if (!this.#databasePromise) {
      this.#databasePromise = new Promise((resolve, reject) => {
        const request = this.#indexedDB.open(this.#databaseName, LOCAL_SAVE_DATABASE_VERSION);
        request.onupgradeneeded = () => {
          const database = request.result;
          if (!database.objectStoreNames.contains(LOCAL_SAVE_OBJECT_STORE)) {
            const store = database.createObjectStore(LOCAL_SAVE_OBJECT_STORE, { keyPath: 'saveId' });
            store.createIndex('updatedAt', 'updatedAt', { unique: false });
            store.createIndex('createdAt', 'createdAt', { unique: false });
          }
        };
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error ?? new Error('LOCAL_SAVE_DATABASE_OPEN_FAILED'));
        request.onblocked = () => reject(new Error('LOCAL_SAVE_DATABASE_BLOCKED'));
      }).catch(error => {
        this.#databasePromise = null;
        throw error;
      });
    }
    return this.#databasePromise;
  }

  async put(envelope) {
    if (!isLocalSaveEnvelopeShape(envelope)) throw new TypeError('INVALID_LOCAL_SAVE_ENVELOPE');
    const database = await this.#database();
    const transaction = database.transaction(LOCAL_SAVE_OBJECT_STORE, 'readwrite');
    const completion = transactionDone(transaction);
    transaction.objectStore(LOCAL_SAVE_OBJECT_STORE).put(structuredClone(envelope));
    await completion;
    return structuredClone(envelope);
  }

  async get(saveId) {
    if (typeof saveId !== 'string' || !saveId.trim()) throw new TypeError('INVALID_LOCAL_SAVE_ID');
    const database = await this.#database();
    const transaction = database.transaction(LOCAL_SAVE_OBJECT_STORE, 'readonly');
    const completion = transactionDone(transaction);
    const value = await requestValue(transaction.objectStore(LOCAL_SAVE_OBJECT_STORE).get(saveId));
    await completion;
    return value ? structuredClone(value) : null;
  }

  async list() {
    const database = await this.#database();
    const transaction = database.transaction(LOCAL_SAVE_OBJECT_STORE, 'readonly');
    const completion = transactionDone(transaction);
    const values = await requestValue(transaction.objectStore(LOCAL_SAVE_OBJECT_STORE).getAll());
    await completion;
    return values
      .filter(isLocalSaveEnvelopeShape)
      .sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt)
        || Date.parse(b.createdAt) - Date.parse(a.createdAt)
        || a.saveId.localeCompare(b.saveId))
      .map(value => structuredClone(value));
  }

  async close() {
    if (!this.#databasePromise) return;
    const database = await this.#databasePromise;
    database.close();
    this.#databasePromise = null;
  }
}
