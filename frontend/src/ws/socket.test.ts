import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";
import type { Message, MessagesCache } from "../chats/messages";
import { accountDeletion } from "../api/client";
import { useChatStore } from "../state/chatStore";
import { usePresenceStore } from "../state/presenceStore";
import { FakeWebSocket } from "../test-setup";
import { jsonResponse } from "../test-utils";
import { sendTyping, startSocket, stopSocket } from "./socket";

const message = (seq: number): Message => ({
  chat_id: 1,
  seq,
  text: `m${seq}`,
  created_at: "2026-11-27T09:00:00",
  author_id: 2,
  author: { id: 2, username: "bob" },
  client_msg_id: null,
  snippet: `m${seq}`,
  edited_at: null,
  reply_to_seq: null,
  reply_to: null,
  attachment: null,
});

const realLocation = window.location;
const assign = vi.fn();
let queryClient: QueryClient;
let meStatus: number;
let rereadResponse: () => Response;
let presenceSnapshot: { user_id: number; status: string }[];

const requested = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => new URL((input as Request).url));
const messageSearches = () =>
  requested()
    .filter((url) => url.pathname.includes("/messages"))
    .map((url) => url.search);
const presenceLoads = () => requested().filter((url) => url.pathname === "/api/v1/presence/");
const meChecks = () => requested().filter((url) => url.pathname === "/api/v1/users/me");

beforeEach(() => {
  vi.useFakeTimers();
  vi.spyOn(Math, "random").mockReturnValue(0.5);
  vi.stubGlobal("location", { origin: "http://localhost:3000", assign });
  assign.mockReset();
  meStatus = 200;
  useChatStore.setState({ status: "connecting", pending: {}, revoked: {}, arrivals: {} });
  usePresenceStore.setState({ byUser: {} });
  presenceSnapshot = [];
  rereadResponse = () => jsonResponse({ items: [message(1), message(2)], has_more: false }, 200);
  queryClient = new QueryClient();
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname, searchParams } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse({ detail: "x" }, meStatus);
    if (pathname === "/api/v1/presence/") return jsonResponse(presenceSnapshot, 200);
    if (pathname === "/api/v1/chats/1/messages" && searchParams.has("after_seq"))
      return jsonResponse({ items: [message(3)], has_more: false }, 200);
    if (pathname === "/api/v1/chats/1/messages" && searchParams.has("before_seq"))
      return rereadResponse();
    throw new Error(`unexpected request ${pathname}`);
  });
});

afterEach(() => {
  accountDeletion.pending = false;
  stopSocket();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.stubGlobal("location", realLocation);
});

const observeChat = (items: Message[]) => {
  queryClient.setQueryData<MessagesCache>(["messages", 1], { items, hasOlder: false });
  const observer = new QueryObserver(queryClient, {
    queryKey: ["messages", 1],
    queryFn: async (): Promise<MessagesCache> => ({ items: [message(5)], hasOlder: false }),
    staleTime: Number.POSITIVE_INFINITY,
  });
  onTestFinished(observer.subscribe(() => undefined));
};

const connected = () => {
  startSocket(queryClient, 1);
  const ws = FakeWebSocket.instances[0];
  ws.open();
  return ws;
};

describe("startSocket", () => {
  it("opens one socket to the page's own origin", () => {
    startSocket(queryClient, 1);
    startSocket(queryClient, 1);

    expect(FakeWebSocket.instances.map((ws) => ws.url)).toEqual(["ws://localhost:3000/ws"]);
  });

  it("on open refreshes lists, resyncs observed chats and drops unobserved ones", async () => {
    queryClient.setQueryData<MessagesCache>(["messages", 1], {
      items: [message(1), message(2)],
      hasOlder: false,
    });
    queryClient.setQueryData<MessagesCache>(["messages", 2], {
      items: [message(1)],
      hasOlder: false,
    });
    queryClient.setQueryData(["chat-list"], []);
    queryClient.setQueryData(["members", 2], []);
    const observer = new QueryObserver(queryClient, {
      queryKey: ["messages", 1],
      queryFn: () => queryClient.getQueryData(["messages", 1]),
      staleTime: Number.POSITIVE_INFINITY,
    });
    const unsubscribe = observer.subscribe(() => undefined);

    connected();
    await vi.advanceTimersByTimeAsync(0);
    unsubscribe();

    expect(useChatStore.getState().status).toBe("open");
    expect(queryClient.getQueryState(["chat-list"])?.isInvalidated).toBe(true);
    expect(queryClient.getQueryState(["members", 2])?.isInvalidated).toBe(true);
    expect(queryClient.getQueryData(["messages", 2])).toBeUndefined();
    expect(requested().filter((url) => url.pathname === "/api/v1/chats/2/messages")).toEqual([]);
    expect(messageSearches()).toContain("?after_seq=2&limit=50");
    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 1])?.items.map((m) => m.seq),
    ).toEqual([1, 2, 3]);
  });

  it("on open also invalidates the invitations", () => {
    queryClient.setQueryData(["invitations"], []);

    connected();

    expect(queryClient.getQueryState(["invitations"])?.isInvalidated).toBe(true);
  });

  it("on open also invalidates the friend requests", () => {
    queryClient.setQueryData(["friend-requests"], []);

    connected();

    expect(queryClient.getQueryState(["friend-requests"])?.isInvalidated).toBe(true);
  });

  it("on open also invalidates the user bans", () => {
    queryClient.setQueryData(["user-bans"], []);

    connected();

    expect(queryClient.getQueryState(["user-bans"])?.isInvalidated).toBe(true);
  });

  it("resets a chat's messages to load from scratch when its resync fails", async () => {
    vi.mocked(fetch).mockImplementation(async () => jsonResponse({ detail: "down" }, 500));
    queryClient.setQueryData<MessagesCache>(["messages", 1], {
      items: [message(1), message(2)],
      hasOlder: false,
    });
    const queryFn = vi.fn(
      async (): Promise<MessagesCache> => ({
        items: [message(5)],
        hasOlder: false,
      }),
    );
    const observer = new QueryObserver(queryClient, {
      queryKey: ["messages", 1],
      queryFn,
      staleTime: Number.POSITIVE_INFINITY,
    });
    const unsubscribe = observer.subscribe(() => undefined);

    connected();
    await vi.advanceTimersByTimeAsync(0);
    unsubscribe();

    expect(queryFn).toHaveBeenCalledTimes(1);
    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 1])?.items.map((m) => m.seq),
    ).toEqual([5]);
  });

  it("re-reads the range an observed chat held after resyncing it", async () => {
    observeChat([message(1), message(2)]);
    rereadResponse = () =>
      jsonResponse(
        { items: [message(1), { ...message(2), text: "edited" }], has_more: false },
        200,
      );

    connected();
    await vi.advanceTimersByTimeAsync(0);

    expect(messageSearches()).toEqual(["?after_seq=2&limit=50", "?before_seq=3&limit=100"]);
    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 1])?.items.map((m) => [m.seq, m.text]),
    ).toEqual([
      [1, "m1"],
      [2, "edited"],
      [3, "m3"],
    ]);
    expect(useChatStore.getState().arrivals).toEqual({});
  });

  it("sends no re-read request for a chat that holds no rows", async () => {
    observeChat([]);

    connected();
    await vi.advanceTimersByTimeAsync(0);

    expect(messageSearches()).toEqual(["?after_seq=0&limit=50"]);
  });

  it("resets a chat's messages when its re-read fails", async () => {
    observeChat([message(1), message(2)]);
    rereadResponse = () => jsonResponse({ detail: "down" }, 500);

    connected();
    await vi.advanceTimersByTimeAsync(0);

    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 1])?.items.map((m) => m.seq),
    ).toEqual([5]);
  });

  it("parses a frame and hands the event to the cache router", () => {
    const ws = connected();
    queryClient.setQueryData<MessagesCache>(["messages", 1], {
      items: [message(1)],
      hasOlder: false,
    });

    ws.receive({ type: "message.created", message: message(2) });

    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 1])?.items.map((m) => m.seq),
    ).toEqual([1, 2]);
  });

  it("reconnects after a drop once /users/me answers", async () => {
    connected().drop(1013);

    expect(useChatStore.getState().status).toBe("reconnecting");
    expect(meChecks()).toHaveLength(0);

    await vi.advanceTimersByTimeAsync(500);

    expect(meChecks()).toHaveLength(1);
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it("backs off exponentially while the server stays unreachable", async () => {
    meStatus = 502;
    connected().drop(1006);

    await vi.advanceTimersByTimeAsync(500);
    expect(meChecks()).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(500);
    expect(meChecks()).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(500);
    expect(meChecks()).toHaveLength(2);
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("retries at once on the window online event", async () => {
    connected().drop(1013);

    window.dispatchEvent(new Event("online"));
    await vi.advanceTimersByTimeAsync(0);

    expect(meChecks()).toHaveLength(1);
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it("stops and loads the sign-in page when the session is gone (close 4401)", async () => {
    connected().drop(4401);
    await vi.advanceTimersByTimeAsync(60000);

    expect(assign).toHaveBeenCalledWith("/login?session=ended");
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("loads the sign-in page when /users/me answers 401 during a reconnect", async () => {
    meStatus = 401;
    connected().drop(1006);
    await vi.advanceTimersByTimeAsync(500);

    expect(assign).toHaveBeenCalledWith("/login?session=ended");
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("stops without loading the sign-in page on close 4401 while the account is being deleted", async () => {
    accountDeletion.pending = true;
    const ws = connected();

    ws.drop(4401);
    await vi.advanceTimersByTimeAsync(60000);

    expect(assign).not.toHaveBeenCalled();
    expect(ws.closeCode).toBe(1000);
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("does not load the sign-in page on a 401 reconnect probe while the account is being deleted", async () => {
    accountDeletion.pending = true;
    meStatus = 401;
    connected().drop(1006);

    await vi.advanceTimersByTimeAsync(500);

    expect(assign).not.toHaveBeenCalled();
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("stopSocket closes with 1000 and no reconnect follows", async () => {
    const ws = connected();

    stopSocket();
    ws.drop(1000);
    await vi.advanceTimersByTimeAsync(60000);

    expect(ws.closeCode).toBe(1000);
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(meChecks()).toHaveLength(0);
    expect(assign).not.toHaveBeenCalled();
  });
});

describe("presence snapshot", () => {
  const byUser = () => usePresenceStore.getState().byUser;

  it("loads on every open and keeps the markers while the socket is down", async () => {
    presenceSnapshot = [{ user_id: 2, status: "online" }];
    const ws = connected();
    await vi.advanceTimersByTimeAsync(0);

    expect(presenceLoads()).toHaveLength(1);
    expect(byUser()).toEqual({ 2: "online" });

    presenceSnapshot = [{ user_id: 3, status: "afk" }];
    ws.drop(1006);
    await vi.advanceTimersByTimeAsync(0);
    expect(byUser()).toEqual({ 2: "online" });

    await vi.advanceTimersByTimeAsync(500);
    FakeWebSocket.instances[1].open();
    await vi.advanceTimersByTimeAsync(0);

    expect(presenceLoads()).toHaveLength(2);
    expect(byUser()).toEqual({ 3: "afk" });
  });
});

describe("activity report", () => {
  const firstFrame = () => JSON.parse(connected().sent[0]);

  it("is the first frame on open, with idle_ms near zero for a visible page", () => {
    expect(firstFrame()).toEqual({ type: "activity", activity: { idle_ms: 0 } });
  });

  it("reports the idle cap for a page loaded hidden", () => {
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");

    expect(firstFrame()).toEqual({ type: "activity", activity: { idle_ms: 61000 } });
  });
});

describe("sendTyping", () => {
  it("sends one typing frame for the chat once the socket is open", () => {
    const ws = connected();

    sendTyping(5);

    expect(ws.sent.map((frame) => JSON.parse(frame)).slice(1)).toEqual([
      { type: "typing", typing: { chat_id: 5 } },
    ]);
  });

  it("sends nothing before the socket opens or after it is stopped", () => {
    startSocket(queryClient, 1);
    const ws = FakeWebSocket.instances[0];

    sendTyping(5);
    ws.open();
    stopSocket();
    sendTyping(5);

    expect(ws.sent.map((frame) => JSON.parse(frame).type)).toEqual(["activity"]);
  });
});
