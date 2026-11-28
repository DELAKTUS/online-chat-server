import { beforeEach, describe, expect, it, vi } from "vitest";
import { jsonResponse } from "../test-utils";
import { refreshPresence, usePresenceStore } from "./presenceStore";

function deferred() {
  let resolve!: (response: Response) => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<Response>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const queueFetch = (count: number) => {
  const calls = Array.from({ length: count }, deferred);
  let next = 0;
  vi.mocked(fetch).mockImplementation(() => calls[next++].promise);
  return calls;
};

const snapshot = (entries: [number, "online" | "afk"][]) =>
  jsonResponse(
    entries.map(([user_id, status]) => ({ user_id, status })),
    200,
  );

const byUser = () => usePresenceStore.getState().byUser;
const apply = (user_id: number, status: "online" | "afk" | "offline") =>
  usePresenceStore.getState().apply({ user_id, status });

beforeEach(() => {
  usePresenceStore.setState({ byUser: {} });
});

describe("refreshPresence", () => {
  it("replaces the whole map, so a user missing from the snapshot reads offline", async () => {
    usePresenceStore.setState({ byUser: { 1: "online", 2: "afk" } });
    const [call] = queueFetch(1);

    const done = refreshPresence();
    call.resolve(snapshot([[1, "afk"]]));
    await done;

    expect(byUser()).toEqual({ 1: "afk" });
  });

  it("keeps an event that arrived while the request was in flight", async () => {
    const [call] = queueFetch(1);

    const done = refreshPresence();
    apply(2, "online");
    call.resolve(snapshot([[2, "afk"]]));
    await done;

    expect(byUser()[2]).toBe("online");
  });

  it("ends with the last snapshot plus every event since the first refresh began", async () => {
    const [first, second] = queueFetch(2);

    const firstDone = refreshPresence();
    apply(1, "online");
    const secondDone = refreshPresence();
    apply(2, "afk");
    second.resolve(snapshot([[3, "online"]]));
    await secondDone;
    first.resolve(snapshot([[4, "online"]]));
    await firstDone;

    expect(byUser()).toEqual({ 4: "online", 1: "online", 2: "afk" });
  });

  it("stops buffering once the request has settled", async () => {
    const [call] = queueFetch(1);

    const done = refreshPresence();
    call.resolve(snapshot([]));
    await done;
    apply(5, "online");
    queueFetch(1)[0].resolve(snapshot([]));
    await refreshPresence();

    expect(byUser()).toEqual({});
  });

  it("leaves the map unchanged when the request fails or answers an error", async () => {
    usePresenceStore.setState({ byUser: { 1: "online" } });
    const [rejected, failed] = queueFetch(2);

    const rejectedDone = refreshPresence();
    rejected.reject(new TypeError("network down"));
    await rejectedDone;
    const failedDone = refreshPresence();
    failed.resolve(jsonResponse({ detail: "down" }, 500));
    await failedDone;

    expect(byUser()).toEqual({ 1: "online" });
  });
});
