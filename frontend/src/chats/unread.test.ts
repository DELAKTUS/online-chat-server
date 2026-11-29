import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../api/schema";
import { useChatStore } from "../state/chatStore";
import {
  applyReadState,
  clearUnread,
  countUnreadArrival,
  countUnreadRemoval,
  formatCount,
} from "./unread";

type ChatList = components["schemas"]["ChatListItem"][];

const ME = 1;
let queryClient: QueryClient;

const chat = (chatId: number, lastReadSeq: number, unreadCount: number) =>
  ({
    chat_id: chatId,
    kind: "room",
    partner_id: null,
    partner: null,
    can_post: true,
    last_read_seq: lastReadSeq,
    unread_count: unreadCount,
    room: {
      chat_id: chatId,
      name: `room${chatId}`,
      description: "",
      visibility: "public",
      owner_id: 1,
      owner: { id: 1, username: "alice" },
    },
  }) as const;

const seed = (...chats: ChatList) => queryClient.setQueryData<ChatList>(["chat-list"], chats);
const cached = (chatId: number) =>
  queryClient.getQueryData<ChatList>(["chat-list"])?.find((item) => item.chat_id === chatId);
const ref = (seq: number, authorId: number | null = 2, chatId = 8) => ({
  chat_id: chatId,
  seq,
  author_id: authorId,
});

beforeEach(() => {
  queryClient = new QueryClient();
  useChatStore.setState({ openChatId: null });
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("formatCount", () => {
  it.each([
    [1, "1"],
    [99, "99"],
    [100, "99+"],
    [250, "99+"],
  ])("formats %i as %s", (count, text) => {
    expect(formatCount(count)).toBe(text);
  });
});

describe("countUnreadArrival", () => {
  it("raises the count of a closed chat for another user's message after the cursor", () => {
    seed(chat(8, 5, 2));

    countUnreadArrival(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(3);
  });

  it("counts a message without an author", () => {
    seed(chat(8, 5, 2));

    countUnreadArrival(queryClient, ref(6, null), ME);

    expect(cached(8)?.unread_count).toBe(3);
  });

  it("never counts the viewer's own message", () => {
    seed(chat(8, 5, 2));

    countUnreadArrival(queryClient, ref(6, ME), ME);

    expect(cached(8)?.unread_count).toBe(2);
  });

  it("ignores a message at or below the cursor", () => {
    seed(chat(8, 5, 2));

    countUnreadArrival(queryClient, ref(5), ME);

    expect(cached(8)?.unread_count).toBe(2);
  });

  it("keeps a capped count at 100", () => {
    seed(chat(8, 5, 100));

    countUnreadArrival(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(100);
  });

  it("skips the chat this tab shows while the page is visible", () => {
    seed(chat(8, 5, 0));
    useChatStore.setState({ openChatId: 8 });
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");

    countUnreadArrival(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(0);
  });

  it("counts in the shown chat while the page is hidden", () => {
    seed(chat(8, 5, 0));
    useChatStore.setState({ openChatId: 8 });
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");

    countUnreadArrival(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(1);
  });

  it("counts in another chat while a different one is shown", () => {
    seed(chat(8, 5, 0));
    useChatStore.setState({ openChatId: 9 });
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");

    countUnreadArrival(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(1);
  });

  it("leaves the cache alone for a chat it does not hold or without a list", () => {
    countUnreadArrival(queryClient, ref(6), ME);
    expect(queryClient.getQueryData(["chat-list"])).toBeUndefined();

    seed(chat(9, 0, 0));
    countUnreadArrival(queryClient, ref(6), ME);
    expect(queryClient.getQueryData<ChatList>(["chat-list"])).toEqual([chat(9, 0, 0)]);
  });
});

describe("countUnreadRemoval", () => {
  it("lowers the count for another user's deleted message after the cursor", () => {
    seed(chat(8, 5, 3));

    countUnreadRemoval(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(2);
  });

  it("lowers the count for a message without an author", () => {
    seed(chat(8, 5, 3));

    countUnreadRemoval(queryClient, ref(6, null), ME);

    expect(cached(8)?.unread_count).toBe(2);
  });

  it("ignores the viewer's own message", () => {
    seed(chat(8, 5, 3));

    countUnreadRemoval(queryClient, ref(6, ME), ME);

    expect(cached(8)?.unread_count).toBe(3);
  });

  it("ignores a message at or below the cursor", () => {
    seed(chat(8, 5, 3));

    countUnreadRemoval(queryClient, ref(5), ME);

    expect(cached(8)?.unread_count).toBe(3);
  });

  it("never drops below 0", () => {
    seed(chat(8, 5, 0));

    countUnreadRemoval(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(0);
  });

  it("does not lower a capped count", () => {
    seed(chat(8, 5, 100));

    countUnreadRemoval(queryClient, ref(6), ME);

    expect(cached(8)?.unread_count).toBe(100);
  });
});

describe("applyReadState", () => {
  it("sets the cursor and the count from the event", () => {
    seed(chat(8, 5, 4));

    applyReadState(queryClient, { chat_id: 8, last_read_seq: 9, unread_count: 1 });

    expect(cached(8)).toMatchObject({ last_read_seq: 9, unread_count: 1 });
  });

  it("applies an event at the cached cursor", () => {
    seed(chat(8, 5, 4));

    applyReadState(queryClient, { chat_id: 8, last_read_seq: 5, unread_count: 0 });

    expect(cached(8)).toMatchObject({ last_read_seq: 5, unread_count: 0 });
  });

  it("ignores an event whose cursor is below the cached one", () => {
    seed(chat(8, 5, 0));

    applyReadState(queryClient, { chat_id: 8, last_read_seq: 4, unread_count: 7 });

    expect(cached(8)).toMatchObject({ last_read_seq: 5, unread_count: 0 });
  });

  it("leaves other chats alone", () => {
    seed(chat(8, 5, 4), chat(9, 5, 4));

    applyReadState(queryClient, { chat_id: 8, last_read_seq: 9, unread_count: 0 });

    expect(cached(9)).toMatchObject({ last_read_seq: 5, unread_count: 4 });
  });
});

describe("clearUnread", () => {
  it("zeroes the count and moves the cursor forward", () => {
    seed(chat(8, 5, 4));

    clearUnread(queryClient, 8, 8);

    expect(cached(8)).toMatchObject({ last_read_seq: 8, unread_count: 0 });
  });

  it("keeps a higher cached cursor", () => {
    seed(chat(8, 5, 4));

    clearUnread(queryClient, 8, 3);

    expect(cached(8)).toMatchObject({ last_read_seq: 5, unread_count: 0 });
  });
});
