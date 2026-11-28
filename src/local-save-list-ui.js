import { createLocalSaveEnvelope } from './local-save.js';
import { validateLocalSaveImport } from './local-save-validation.js';
import { LocalSaveStore } from './local-save-store.js';

const saveButton = document.querySelector('#save-local');
const refreshButton = document.querySelector('#refresh-local-saves');
const list = document.querySelector('#local-save-list');
const status = document.querySelector('#status');
const store = new LocalSaveStore();

function element(tag, text, className = '') {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function openSavedGame(saveId) {
  const openButtons = [...document.querySelectorAll('[data-local-save-open]')];
  for (const button of openButtons) button.disabled = true;
  try {
    const envelope = await store.get(saveId);
    if (!envelope) throw Object.assign(new Error('LOCAL_SAVE_NOT_FOUND'), { code: 'LOCAL_SAVE_NOT_FOUND' });
    const validated = await validateLocalSaveImport(envelope);
    const restored = await window.augmentChessLocalSession.restore(validated.sessionSnapshot);
    if (!restored?.ok) throw Object.assign(new Error(restored?.code ?? 'RESTORE_FAILED'), { code: restored?.code ?? 'RESTORE_FAILED' });
    status.textContent = `기기 저장 게임을 불러왔습니다: ${envelope.name}`;
  } catch (error) {
    status.textContent = `기기 저장 게임 불러오기 실패: ${error?.code ?? error?.message ?? 'UNKNOWN_ERROR'}`;
  } finally {
    await renderLocalSaveList();
  }
}

async function renderLocalSaveList() {
  if (!list) return [];
  const saves = await store.list();
  list.replaceChildren();
  if (!saves.length) {
    list.append(element('p', '이 기기에 저장된 게임이 없습니다.', 'hint'));
    return saves;
  }
  for (const envelope of saves) {
    const row = element('article', undefined, 'local-save-entry');
    const details = element('div', undefined, 'local-save-entry-details');
    details.append(element('strong', envelope.name));
    details.append(element('small', `${envelope.compatibility.mode.toUpperCase()} · Revision ${envelope.session.revision} · ${envelope.session.history.length}개 기록`));
    details.append(element('small', `수정 ${new Date(envelope.updatedAt).toLocaleString('ko-KR')}`));
    const open = element('button', '불러오기');
    open.type = 'button';
    open.dataset.localSaveOpen = envelope.saveId;
    open.addEventListener('click', () => openSavedGame(envelope.saveId));
    row.append(details, open);
    row.dataset.saveId = envelope.saveId;
    list.append(row);
  }
  return saves;
}

async function saveCurrentGameLocally() {
  if (saveButton) saveButton.disabled = true;
  try {
    const snapshot = window.augmentChessLocalSession?.snapshot();
    if (!snapshot) throw Object.assign(new Error('LOCAL_SESSION_UNAVAILABLE'), { code: 'LOCAL_SESSION_UNAVAILABLE' });
    const now = new Date().toISOString();
    const envelope = createLocalSaveEnvelope(snapshot, {
      saveId: crypto.randomUUID(),
      name: `Augment Chess · ${snapshot.game.configuration.mode.toUpperCase()}`,
      createdAt: now,
      updatedAt: now
    });
    await store.put(envelope);
    await renderLocalSaveList();
    status.textContent = `게임을 이 기기에 저장했습니다: ${envelope.name}`;
  } catch (error) {
    status.textContent = `기기 저장 실패: ${error?.code ?? error?.message ?? 'UNKNOWN_ERROR'}`;
  } finally {
    if (saveButton) saveButton.disabled = false;
  }
}

saveButton?.addEventListener('click', saveCurrentGameLocally);
refreshButton?.addEventListener('click', async () => {
  try {
    const saves = await renderLocalSaveList();
    status.textContent = `기기 저장 목록을 새로고침했습니다: ${saves.length}개`;
  } catch (error) {
    status.textContent = `저장 목록을 읽지 못했습니다: ${error?.message ?? 'UNKNOWN_ERROR'}`;
  }
});

window.augmentChessLocalSaveStore = Object.freeze({
  list: () => store.list(),
  get: saveId => store.get(saveId)
});

void renderLocalSaveList().catch(error => {
  if (list) list.replaceChildren(element('p', `저장 목록을 읽지 못했습니다: ${error?.message ?? 'UNKNOWN_ERROR'}`, 'hint'));
});
