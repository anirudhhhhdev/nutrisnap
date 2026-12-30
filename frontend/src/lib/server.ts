import { useSyncExternalStore } from "react";

/** The free server sleeps after about 15 minutes without traffic and needs up to a minute to start.
 *  This module notices slow requests while it may be asleep, so the UI can say what is going on. */
export const SLOW_MS = 3000;
const AWAKE_FOR_MS = 14 * 60_000;

let lastAnswer = 0;
let slow = 0;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());

export const isAwake = () => lastAnswer > 0 && Date.now() - lastAnswer < AWAKE_FOR_MS;

export function markAnswered() {
  lastAnswer = Date.now();
  if (slow) { slow = 0; emit(); }
}

/** Runs a request and reports it as slow after 3 s, unless the server answered something recently. */
export async function track<T>(run: () => Promise<T>): Promise<T> {
  let counted = false;
  const timer = isAwake() ? undefined : setTimeout(() => { counted = true; slow += 1; emit(); }, SLOW_MS);
  try {
    return await run();
  } finally {
    clearTimeout(timer);
    if (counted && slow > 0) { slow -= 1; emit(); }
  }
}

export const useServerWaking = () => useSyncExternalStore(
  (l) => { listeners.add(l); return () => { listeners.delete(l); }; },
  () => slow > 0,
);

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
/** Statuses a proxy sends when the server behind it is still starting. */
export const isProxyTimeout = (status: number) => status === 502 || status === 504;

let waking: Promise<boolean> | null = null;

/** Pings the health endpoint until the server answers (about two minutes at most). Called once on page load. */
export function wake(tries = 8, pauseMs = 3000): Promise<boolean> {
  waking ??= track(async () => {
    for (let i = 0; i < tries; i++) {
      try {
        const r = await fetch("/api/health");
        if (!isProxyTimeout(r.status)) { markAnswered(); return true; }
      } catch { /* offline or connection dropped: try again */ }
      if (i < tries - 1) await sleep(pauseMs);
    }
    return false;
  }).finally(() => { waking = null; });
  return waking;
}

/** For tests. */
export const resetServer = () => { lastAnswer = 0; slow = 0; waking = null; emit(); };
