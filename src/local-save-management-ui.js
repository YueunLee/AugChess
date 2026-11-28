import { LocalSaveStore } from './local-save-store.js';
import { renameLocalSave, deleteLocalSave } from './local-save-management.js';

const store = new LocalSaveStore();
const select = document.querySelector('#save-management-select');
const nameInput = document.querySelector('#save-management-name');
const renameButton = document.querySelector('#rename-local-save');
const deleteButton = document.querySelector('#delete-local-save');
const status = document.querySelector('#status');
const listRefreshButton = document.querySelector('#refresh-local-saves');

async function refreshManagementList(preferredId = null) {
  const saves = await store.list();
  select.replaceChildren();
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = '관리할 저장 게임 선택';
  select.append(placeholder);
  for (const envelope of saves) {
    const option = document.createElement('option');
    option.value = envelope.saveId;
    option.textContent = `${envelope.name} · ${envelope.compatibility.mode.toUpperCase()}`;
    select.append(option);
  }
  const selected = preferredId && saves.find(item => item.saveId === preferredId);
  select.value = selected?.saveId ?? '';
  nameInput.value = selected?.name ?? '';
  renameButton.disabled = !selected;
  deleteButton.disabled = !selected;
  return saves;
}

select.addEventListener('change', async () => {
  const item = await store.get(select.value);
  nameInput.value = item?.name ?? '';
  renameButton.disabled = !item;
  deleteButton.disabled = !item;
});

renameButton.addEventListener('click', async () => {
  const saveId = select.value;
  try {
    if (!saveId) throw Object.assign(new Error('LOCAL_SAVE_NOT_SELECTED'), { code: 'LOCAL_SAVE_NOT_SELECTED' });
    const updated = await renameLocalSave(saveId, nameInput.value);
    await refreshManagementList(updated.saveId);
    const row = [...document.querySelectorAll('#local-save-list [data-save-id]')].find(item => item.dataset.saveId === updated.saveId);
    if (row) {
      const title = row.querySelector('strong');
      if (title) title.textContent = updated.name;
      const modified = row.querySelectorAll('small')[1];
      if (modified) modified.textContent = `수정 ${new Date(updated.updatedAt).toLocaleString('ko-KR')}`;
    }
    status.textContent = `저장 게임 이름을 변경했습니다: ${updated.name}`;
  } catch (error) {
    status.textContent = `이름 변경 실패: ${error?.code ?? error?.message ?? 'UNKNOWN_ERROR'}`;
  }
});

deleteButton.addEventListener('click', async () => {
  const saveId = select.value;
  try {
    if (!saveId) throw Object.assign(new Error('LOCAL_SAVE_NOT_SELECTED'), { code: 'LOCAL_SAVE_NOT_SELECTED' });
    const current = await store.get(saveId);
    if (!current) throw Object.assign(new Error('LOCAL_SAVE_NOT_FOUND'), { code: 'LOCAL_SAVE_NOT_FOUND' });
    if (!window.confirm(`저장 게임 '${current.name}'을(를) 삭제하시겠습니까?`)) {
      status.textContent = '저장 게임 삭제를 취소했습니다.';
      return;
    }
    await deleteLocalSave(saveId);
    await refreshManagementList();
    const row = [...document.querySelectorAll('#local-save-list [data-save-id]')].find(item => item.dataset.saveId === saveId);
    row?.remove();
    if (document.querySelectorAll('#local-save-list [data-save-id]').length === 0) {
      const empty = document.createElement('p');
      empty.className = 'hint';
      empty.textContent = '이 기기에 저장된 게임이 없습니다.';
      document.querySelector('#local-save-list')?.replaceChildren(empty);
    }
    status.textContent = `저장 게임을 삭제했습니다: ${current.name}`;
  } catch (error) {
    status.textContent = `삭제 실패: ${error?.code ?? error?.message ?? 'UNKNOWN_ERROR'}`;
  }
});

window.augmentChessLocalSaveManagement = Object.freeze({ refresh: refreshManagementList });
void refreshManagementList().catch(error => {
  select.replaceChildren();
  const option = document.createElement('option');
  option.value = '';
  option.textContent = `저장 목록 오류: ${error?.message ?? 'UNKNOWN_ERROR'}`;
  select.append(option);
});
