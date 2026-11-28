import { QueryClient } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useChatStore } from "../state/chatStore";
import { jsonResponse } from "../test-utils";
import {
  type Message,
  type MessagesCache,
  messagesKey,
  patchMessage,
  removeMessage,
  rereadMessages,
} from "./messages";

const message = (seq: number, text = `v1-${seq}`): Message => ({
  chat_id: 7,
  seq,
  text,
  created_at: "2026-11-27T09:00:00",
  author_id: 2,
  author: { id: 2, username: "bob" },
  client_msg_id: null,
  snippet: text,
  edited_at: null,
  reply_to_seq: null,
  reply_to: null,
  attachment: null,
});

const page = (items: Message[], hasMore: boolean) =>
  jsonResponse({ items, has_more: hasMore }, 200);
const range = (from: number, to: number) =>
  Array.from({ length: to - from + 1 }, (_, i) => message(from + i));

let queryClient: QueryClient;

const seed = (items: Message[], hasOlder = false) =>
  queryClient.setQueryData<MessagesCache>(messagesKey(7), { items, hasOlder });
const cached = () => queryClient.getQueryData<MessagesCache>(messagesKey(7));
const requested = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => new URL((input as Request).url).search);

function holdNextRequest() {
  let release!: (response: Response) => void;
  vi.mocked(fetch).mockImplementationOnce(() => new Promise((resolve) => (release = resolve)));
  return (response: Response) => release(response);
}

beforeEach(() => {
  queryClient = new QueryClient();
  useChatStore.setState({ pending: {}, arrivals: {}, deleted: {} });
});

describe("rereadMessages", () => {
  it("replaces held rows with the page and drops held rows the page lacks", async () => {
    seed(range(1, 5));
    vi.mocked(fetch).mockImplementation(async () =>
      page([message(1), message(2, "v2"), message(4), message(5)], false),
    );

    await rereadMessages(queryClient, 7, 1, 5);

    expect(requested()).toEqual(["?before_seq=6&limit=100"]);
    expect(cached()?.items.map((m) => [m.seq, m.text])).toEqual([
      [1, "v1-1"],
      [2, "v2"],
      [4, "v1-4"],
      [5, "v1-5"],
    ]);
  });

  it("pages down one request at a time, stays inside the held range and keeps hasOlder", async () => {
    seed(range(101, 250), true);
    let inflight = 0;
    let peak = 0;
    vi.mocked(fetch).mockImplementation(async (input) => {
      inflight += 1;
      peak = Math.max(peak, inflight);
      await new Promise((resolve) => setTimeout(resolve, 0));
      inflight -= 1;
      const before = Number(new URL((input as Request).url).searchParams.get("before_seq"));
      return page(range(Math.max(1, before - 100), before - 1), before > 101);
    });

    await rereadMessages(queryClient, 7, 101, 250);

    expect(requested()).toEqual(["?before_seq=251&limit=100", "?before_seq=151&limit=100"]);
    expect(peak).toBe(1);
    expect(cached()?.items.map((m) => m.seq)).toEqual(range(101, 250).map((m) => m.seq));
    expect(cached()?.hasOlder).toBe(true);
  });

  it("keeps a message deleted while its page is in flight deleted", async () => {
    seed(range(1, 5));
    const release = holdNextRequest();

    const done = rereadMessages(queryClient, 7, 1, 5);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    removeMessage(queryClient, 7, 4);
    release(page(range(1, 5), false));
    await done;

    expect(cached()?.items.map((m) => m.seq)).toEqual([1, 2, 3, 5]);
  });

  it("lets an edit received while its page is in flight win over the older page", async () => {
    seed(range(1, 5));
    const release = holdNextRequest();

    const done = rereadMessages(queryClient, 7, 1, 5);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    patchMessage(queryClient, message(2, "v3"));
    release(page([message(1), message(2, "v2"), message(3), message(4), message(5)], false));
    await done;

    expect(cached()?.items.find((m) => m.seq === 2)?.text).toBe("v3");
  });

  it("keeps recording edits after an overlapping re-read of the same chat finishes first", async () => {
    seed(range(1, 5));
    const releaseFirst = holdNextRequest();
    const releaseSecond = holdNextRequest();

    const first = rereadMessages(queryClient, 7, 1, 5);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const second = rereadMessages(queryClient, 7, 1, 5);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
    releaseFirst(page(range(1, 5), false));
    await first;
    patchMessage(queryClient, message(2, "v3"));
    releaseSecond(page([message(1), message(2, "v2"), message(3), message(4), message(5)], false));
    await second;

    expect(cached()?.items.find((m) => m.seq === 2)?.text).toBe("v3");
  });

  it("stops without recreating a chat whose cache was removed", async () => {
    seed(range(101, 250));
    const release = holdNextRequest();

    const done = rereadMessages(queryClient, 7, 101, 250);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    queryClient.removeQueries({ queryKey: messagesKey(7), exact: true });
    release(page(range(151, 250), true));
    await done;

    expect(fetch).toHaveBeenCalledTimes(1);
    expect(cached()).toBeUndefined();
  });

  it("leaves arrivals alone", async () => {
    seed(range(1, 2));
    vi.mocked(fetch).mockImplementation(async () => page([message(1, "v2"), message(2)], false));

    await rereadMessages(queryClient, 7, 1, 2);

    expect(useChatStore.getState().arrivals).toEqual({});
  });
});
