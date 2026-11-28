import { validateLocalSaveImport } from './local-save-validation.js';

const button = document.querySelector('#save-import');
const input = document.querySelector('#save-import-file');
const status = document.querySelector('#status');

if (button && input && status) {
  button.addEventListener('click', () => input.click());
  input.addEventListener('change', async () => {
    const file = input.files?.[0];
    if (!file) return;
    button.disabled = true;
    let resultMessage = '';
    try {
      const text = await file.text();
      const validated = await validateLocalSaveImport(text);
      const bridge = window.augmentChessLocalSession;
      if (!bridge || typeof bridge.restore !== 'function') throw Object.assign(new Error('LOCAL_SESSION_UNAVAILABLE'), { code: 'LOCAL_SESSION_UNAVAILABLE' });
      const restored = await bridge.restore(validated.sessionSnapshot);
      if (!restored?.ok) throw Object.assign(new Error(restored?.code ?? 'RESTORE_FAILED'), { code: restored?.code ?? 'RESTORE_FAILED' });
      resultMessage = `저장 파일을 불러왔습니다: ${validated.envelope.name}`;
    } catch (error) {
      resultMessage = `저장 파일을 불러오지 못했습니다: ${error?.code ?? error?.message ?? 'INVALID_SAVE'}`;
    } finally {
      input.value = '';
      button.disabled = false;
      // Restore triggers the app's own render; set feedback afterwards so it is not overwritten.
      status.textContent = resultMessage;
    }
  });
}
