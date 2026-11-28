/** UI-only projections for V19 clock and terminal state. */

export function formatClockTime(milliseconds) {
  if (milliseconds === null || milliseconds === undefined || !Number.isFinite(milliseconds)) return '—';
  const totalSeconds = Math.max(0, Math.ceil(milliseconds / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const mm = String(minutes).padStart(2, '0');
  const ss = String(seconds).padStart(2, '0');
  return hours > 0 ? `${String(hours).padStart(2, '0')}:${mm}:${ss}` : `${mm}:${ss}`;
}

/**
 * Present only source-projected clock fields. This function never advances a
 * deadline or mutates a session; timeout handling remains in session-deadlines.
 */
export function playerClockPresentation(clockInfo, color, atMs = clockInfo?.atMs ?? Date.now()) {
  const clock = clockInfo?.clock;
  const firstMoveClock = clockInfo?.firstMoveClock;
  if (!clock) {
    return {main: '시간 제한 없음', sub: '', running: false, phase: 'NO_CLOCK'};
  }

  const value = clock.remainingMs?.[color];
  const running = clock.phase === 'RUNNING' && clock.runningColor === color;
  // This row is specifically the first-move deadline, not the clock phase.
  // Keep it hidden after the first move or when the source has no such limit.
  let sub = '';

  if (firstMoveClock && firstMoveClock.completed?.[color] === false) {
    const elapsed = firstMoveClock.runningColor === color
      ? Math.max(0, atMs - firstMoveClock.anchorServerTimeMs)
      : 0;
    const remaining = Math.max(0, firstMoveClock.remainingMs[color] - elapsed);
    sub = `첫 수 제한 ${formatClockTime(remaining)}`;
  }

  return {
    main: clock.remainingMs?.[color] === null ? '무제한' : formatClockTime(value),
    sub,
    running,
    phase: clock.phase
  };
}

export function gameResultPresentation(game, sessionStatus) {
  if (sessionStatus !== 'FINISHED') return {visible: false, title: '', detail: ''};
  const winner = game?.position?.winner ?? null;
  return {
    visible: true,
    title: winner === 'white' ? '백 승리' : winner === 'black' ? '흑 승리' : '무승부',
    detail: '원본 V19 세션이 종료되었습니다.'
  };
}

export function updateClockElements(document, session, atMs = Date.now()) {
  const info = session?.clockInfo?.(atMs) ?? null;
  for (const color of ['white', 'black']) {
    const view = playerClockPresentation(info, color, atMs);
    const main = document.getElementById(`${color}-clock`);
    const sub = document.getElementById(`${color}-first-move-clock`);
    if (main) {
      main.textContent = view.main;
      main.dataset.phase = view.phase;
      main.dataset.running = String(view.running);
    }
    if (sub) {
      sub.textContent = view.sub;
      sub.hidden = !view.sub;
    }
  }
  return info;
}

export function updateTerminalElements(document, game, sessionStatus) {
  const panel = document.getElementById('terminal-panel');
  const title = document.getElementById('terminal-title');
  const detail = document.getElementById('terminal-detail');
  const result = gameResultPresentation(game, sessionStatus);
  if (panel) panel.hidden = !result.visible;
  if (title) title.textContent = result.title;
  if (detail) detail.textContent = result.detail;
  return result;
}
