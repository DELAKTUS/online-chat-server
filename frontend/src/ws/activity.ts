import type { components } from "../api/schema";

const MAX_IDLE_MS = 61000;

let send: ((frame: components["schemas"]["ClientMessage"]) => void) | null = null;
let lastInteraction = 0;

export function startActivity(sender: NonNullable<typeof send>) {
  send = sender;
  lastInteraction =
    document.visibilityState === "visible" ? performance.now() : Number.NEGATIVE_INFINITY;
}

export function reportActivity() {
  send?.({
    type: "activity",
    activity: { idle_ms: Math.min(MAX_IDLE_MS, Math.round(performance.now() - lastInteraction)) },
  });
}

export function stopActivity() {
  send = null;
}
