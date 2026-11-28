import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../api/schema";
import { reportActivity, startActivity, stopActivity } from "./activity";

type Activity = components["schemas"]["Activity"];

const sender = vi.fn<(frame: components["schemas"]["ClientMessage"]) => void>();
const idles = () => sender.mock.calls.map(([frame]) => (frame as Activity).activity.idle_ms);
const fire = (type: string, target: EventTarget = window) => target.dispatchEvent(new Event(type));
const visibility = (state: "visible" | "hidden") =>
  vi.spyOn(document, "visibilityState", "get").mockReturnValue(state);

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "performance"] });
  sender.mockReset();
  visibility("visible");
});

afterEach(() => {
  stopActivity();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("activity throttle", () => {
  it("sends the open report at once and one trailing frame at the end of the window", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(1000);
    fire("keydown");
    vi.advanceTimersByTime(3999);
    expect(idles()).toEqual([0]);

    vi.advanceTimersByTime(1);

    expect(idles()).toEqual([0, 4000]);
  });

  it("sends an interaction after a quiet window at once", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(12000);

    fire("pointerdown");

    expect(idles()).toEqual([0, 0]);
  });

  it("collapses a burst of pointer moves into one trailing frame with the true age", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(12000);
    fire("pointerdown");
    sender.mockClear();
    vi.advanceTimersByTime(1000);
    for (let move = 0; move <= 40; move++) {
      fire("pointermove");
      if (move < 40) vi.advanceTimersByTime(75);
    }
    vi.advanceTimersByTime(999);
    expect(sender).not.toHaveBeenCalled();

    vi.advanceTimersByTime(1);

    expect(idles()).toEqual([1000]);
    vi.advanceTimersByTime(60000);
    expect(sender).toHaveBeenCalledTimes(1);
  });

  it("ignores scroll and a tab becoming hidden", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(6000);
    sender.mockClear();

    fire("scroll");
    fire("scroll", document);
    visibility("hidden");
    fire("visibilitychange", document);
    vi.advanceTimersByTime(60000);

    expect(sender).not.toHaveBeenCalled();
  });

  it("counts wheel, focus and a tab becoming visible", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(6000);
    fire("wheel");
    vi.advanceTimersByTime(6000);
    fire("focus");
    vi.advanceTimersByTime(6000);
    visibility("visible");
    fire("visibilitychange", document);

    expect(idles()).toEqual([0, 0, 0, 0]);
  });

  it("reports the capped idle time when the page is hidden at start", () => {
    visibility("hidden");
    startActivity(sender);

    reportActivity();

    expect(idles()).toEqual([61000]);
  });

  it("stops listening and cancels a pending trailing frame", () => {
    startActivity(sender);
    reportActivity();
    vi.advanceTimersByTime(1000);
    fire("keydown");
    sender.mockClear();

    stopActivity();
    vi.advanceTimersByTime(10000);
    fire("keydown");
    vi.advanceTimersByTime(10000);

    expect(sender).not.toHaveBeenCalled();
  });
});
