import type { components } from "../api/schema";

const MAX_IDLE_MS = 61000;
const THROTTLE_MS = 5000;
const WINDOW_EVENTS = ["keydown", "pointerdown", "pointermove", "wheel"] as const;
const LISTEN = { capture: true, passive: true };

let send: ((frame: components["schemas"]["ClientMessage"]) => void) | null = null;
let lastInteraction = 0;
let lastSent = Number.NEGATIVE_INFINITY;
let trailing: ReturnType<typeof setTimeout> | undefined;

export function reportActivity() {
  clearTimeout(trailing);
  trailing = undefined;
  lastSent = performance.now();
  send?.({
    type: "activity",
    activity: { idle_ms: Math.min(MAX_IDLE_MS, Math.round(lastSent - lastInteraction)) },
  });
}

function onInteraction() {
  lastInteraction = performance.now();
  const wait = lastSent + THROTTLE_MS - lastInteraction;
  if (wait <= 0) reportActivity();
  else trailing ??= setTimeout(reportActivity, wait);
}

function onVisible() {
  if (document.visibilityState === "visible") onInteraction();
}

export function startActivity(sender: NonNullable<typeof send>) {
  send = sender;
  lastSent = Number.NEGATIVE_INFINITY;
  lastInteraction =
    document.visibilityState === "visible" ? performance.now() : Number.NEGATIVE_INFINITY;
  for (const type of WINDOW_EVENTS) window.addEventListener(type, onInteraction, LISTEN);
  window.addEventListener("focus", onInteraction);
  document.addEventListener("visibilitychange", onVisible);
}

export function stopActivity() {
  send = null;
  clearTimeout(trailing);
  trailing = undefined;
  for (const type of WINDOW_EVENTS) window.removeEventListener(type, onInteraction, LISTEN);
  window.removeEventListener("focus", onInteraction);
  document.removeEventListener("visibilitychange", onVisible);
}
