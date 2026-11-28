/** Return the nearest source-managed local deadline for the current session. */
export function nextV19SessionDeadline(session) {
  if (!session) return null;
  const deadlines = [];

  if (session.status === 'DRAFTING') {
    const deadline = session.draftDeadline();
    if (Number.isSafeInteger(deadline)) deadlines.push(deadline);
  }

  if (session.status === 'ACTIVE') {
    // The source session owns both the official game clock and the separate
    // first-move limit. The UI scheduler must wake for whichever expires first.
    const clockInfo = session.clockInfo?.();
    const gameClock = clockInfo?.clock;
    if (gameClock?.phase === 'RUNNING' && Number.isSafeInteger(gameClock.deadlineAtMs)) {
      deadlines.push(gameClock.deadlineAtMs);
    }
    const firstMoveClock = clockInfo?.firstMoveClock;
    if (firstMoveClock?.runningColor !== null
        && firstMoveClock?.runningColor !== undefined
        && Number.isSafeInteger(firstMoveClock.deadlineAtMs)) {
      deadlines.push(firstMoveClock.deadlineAtMs);
    }

    for (const actor of ['white', 'black']) {
      for (const window of session.responseChoices(actor)) {
        const deadline = window.payload?.deadlineAtMs;
        if (Number.isSafeInteger(deadline)) deadlines.push(deadline);
      }
    }
  }

  return deadlines.length ? Math.min(...deadlines) : null;
}

/**
 * Advance source-owned local deadlines. No independent timer mutates game
 * state: this helper only calls the authoritative session timeout methods.
 */
export async function advanceV19SessionDeadlines(session, atMs = Date.now()) {
  if (!session) return { changed: false, results: [] };
  const results = [];

  if (session.status === 'DRAFTING') {
    results.push(await session.advanceDraftTime(atMs));
  }

  if (session.status === 'ACTIVE') {
    // Check the authoritative gameplay/first-move clock before card-response
    // deadlines. A game timeout finishes the session and supersedes responses.
    results.push(await session.advanceClockTime(atMs));
    if (session.status === 'ACTIVE') {
      results.push(await session.advanceResponseTime(atMs));
    }
  }

  return {
    changed: results.some(result => result?.ok === true && result.changed === true),
    results
  };
}
