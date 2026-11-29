import { QueryClient } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { components } from "../api/schema";
import {
  type Message,
  type MessagesCache,
  mergeIntoCache,
  resyncMessages,
} from "../chats/messages";
import { useChatStore } from "../state/chatStore";
import { usePresenceStore } from "../state/presenceStore";
import { jsonResponse } from "../test-utils";
import { handleServerEvent } from "./events";

type Member = components["schemas"]["Member"];

const message = (seq: number, clientMsgId: string | null = null): Message => ({
  chat_id: 7,
  seq,
  text: `m${seq}`,
  created_at: "2026-11-27T09:00:00",
  author_id: 2,
  author: { id: 2, username: "bob" },
  client_msg_id: clientMsgId,
  snippet: `m${seq}`,
  edited_at: null,
  reply_to_seq: null,
  reply_to: null,
  attachment: null,
});

const member = (userId: number, username: string): Member => ({
  chat_id: 7,
  user_id: userId,
  username,
  role: "member",
  joined_at: "2026-11-27T09:00:00",
});

const chat = (chatId: number, name: string) => ({
  chat_id: chatId,
  kind: "room",
  last_read_seq: 0,
  unread_count: 0,
  room: {
    chat_id: chatId,
    name,
    description: "",
    visibility: "public" as const,
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

const ME = 1;
let queryClient: QueryClient;

beforeEach(() => {
  queryClient = new QueryClient();
  useChatStore.setState({
    pending: {},
    revoked: {},
    arrivals: {},
    deleted: {},
    typing: {},
    openChatId: null,
  });
});

describe("handleServerEvent", () => {
  it("notes who is typing from typing.started and keeps the chats apart", () => {
    handleServerEvent(
      queryClient,
      { type: "typing.started", typing: { chat_id: 7, user_id: 2, username: "bob" } },
      ME,
    );
    handleServerEvent(
      queryClient,
      { type: "typing.started", typing: { chat_id: 8, user_id: 3, username: "carol" } },
      ME,
    );

    const { typing } = useChatStore.getState();
    expect(typing[7].map((t) => t.username)).toEqual(["bob"]);
    expect(typing[8].map((t) => t.username)).toEqual(["carol"]);
  });

  it("drops a typist at once when her message arrives in that chat only", () => {
    useChatStore.setState({
      typing: {
        7: [
          { user_id: 2, username: "bob", expiresAt: Date.now() + 6000 },
          { user_id: 3, username: "carol", expiresAt: Date.now() + 6000 },
        ],
        8: [{ user_id: 2, username: "bob", expiresAt: Date.now() + 6000 }],
      },
    });

    handleServerEvent(queryClient, { type: "message.created", message: message(1) }, ME);

    const { typing } = useChatStore.getState();
    expect(typing[7].map((t) => t.username)).toEqual(["carol"]);
    expect(typing[8].map((t) => t.username)).toEqual(["bob"]);
  });

  it("merges a message into a cached chat once and clears its pending row", () => {
    queryClient.setQueryData<MessagesCache>(["messages", 7], {
      items: [message(1)],
      hasOlder: false,
    });
    useChatStore.setState({
      pending: { 7: [{ client_msg_id: "c-1", text: "m2", reply_to_seq: null, status: "sending" }] },
    });
    const event = { type: "message.created", message: message(2, "c-1") } as const;

    handleServerEvent(queryClient, event, ME);
    handleServerEvent(queryClient, event, ME);

    expect(
      queryClient.getQueryData<MessagesCache>(["messages", 7])?.items.map((m) => m.seq),
    ).toEqual([1, 2]);
    expect(useChatStore.getState().pending[7]).toEqual([]);
  });

  it("counts each live message.created for its own chat only", () => {
    queryClient.setQueryData<MessagesCache>(["messages", 7], { items: [], hasOlder: false });
    useChatStore.setState({ arrivals: { 8: 4 } });

    handleServerEvent(queryClient, { type: "message.created", message: message(1) }, ME);
    handleServerEvent(queryClient, { type: "message.created", message: message(2) }, ME);

    expect(useChatStore.getState().arrivals).toEqual({ 7: 2, 8: 4 });
  });

  it("does not count rows merged by a resync or a direct merge", async () => {
    queryClient.setQueryData<MessagesCache>(["messages", 7], { items: [], hasOlder: false });
    vi.mocked(fetch).mockResolvedValue(
      jsonResponse({ items: [message(1), message(2)], has_more: false }, 200),
    );

    await resyncMessages(queryClient, 7);
    mergeIntoCache(queryClient, 7, [message(3)]);

    expect(queryClient.getQueryData<MessagesCache>(["messages", 7])?.items).toHaveLength(3);
    expect(useChatStore.getState().arrivals[7]).toBeUndefined();
  });

  it("patches the edited row and the quotes of loaded replies without reordering", () => {
    const original = message(1);
    const reply = {
      ...message(2),
      reply_to_seq: 1,
      reply_to: { seq: 1, author_id: 2, author: original.author, snippet: "m1" },
    };
    queryClient.setQueryData<MessagesCache>(["messages", 7], {
      items: [original, reply],
      hasOlder: false,
    });
    const edited = {
      ...original,
      text: "new\nmore",
      snippet: "new",
      edited_at: "2026-11-27T09:05:00",
    };

    handleServerEvent(queryClient, { type: "message.updated", message: edited }, ME);

    const items = queryClient.getQueryData<MessagesCache>(["messages", 7])?.items;
    expect(items?.map((m) => m.seq)).toEqual([1, 2]);
    expect(items?.[0]).toMatchObject({ text: "new\nmore", edited_at: "2026-11-27T09:05:00" });
    expect(items?.[1].reply_to?.snippet).toBe("new");
    expect(items?.[1].text).toBe("m2");
  });

  it("updates quotes of an edited message the cache does not hold and adds no row", () => {
    const reply = {
      ...message(5),
      reply_to_seq: 1,
      reply_to: { seq: 1, author_id: 2, author: message(1).author, snippet: "m1" },
    };
    queryClient.setQueryData<MessagesCache>(["messages", 7], { items: [reply], hasOlder: true });

    handleServerEvent(
      queryClient,
      { type: "message.updated", message: { ...message(1), snippet: "new", edited_at: "x" } },
      ME,
    );

    const items = queryClient.getQueryData<MessagesCache>(["messages", 7])?.items;
    expect(items?.map((m) => m.seq)).toEqual([5]);
    expect(items?.[0].reply_to?.snippet).toBe("new");
  });

  it("creates nothing for an uncached chat on message.updated", () => {
    handleServerEvent(queryClient, { type: "message.updated", message: message(1) }, ME);

    expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();
  });

  describe("message.deleted", () => {
    const quoteOf = (original: Message) => ({
      seq: original.seq,
      author_id: original.author_id,
      author: original.author,
      snippet: original.snippet,
    });
    const items = () => queryClient.getQueryData<MessagesCache>(["messages", 7])?.items;
    const seed = () => {
      const original = message(1);
      queryClient.setQueryData<MessagesCache>(["messages", 7], {
        items: [
          original,
          { ...message(2), reply_to_seq: 1, reply_to: quoteOf(original) },
          message(3),
        ],
        hasOlder: false,
      });
    };
    const deleted = (chatId: number, seq: number) =>
      ({
        type: "message.deleted",
        message: { chat_id: chatId, seq, author_id: 2 },
      }) as const;

    it("removes the row and turns loaded quotes of it into a deleted reply", () => {
      seed();

      handleServerEvent(queryClient, deleted(7, 1), ME);

      expect(items()?.map((m) => m.seq)).toEqual([2, 3]);
      expect(items()?.[0]).toMatchObject({ reply_to: null, reply_to_seq: 1 });
    });

    it("keeps the seq out of every later merge and patch", () => {
      seed();
      handleServerEvent(queryClient, deleted(7, 1), ME);

      mergeIntoCache(queryClient, 7, [message(1), message(4)]);
      handleServerEvent(queryClient, { type: "message.created", message: message(1) }, ME);
      handleServerEvent(queryClient, { type: "message.updated", message: message(1) }, ME);

      expect(items()?.map((m) => m.seq)).toEqual([2, 3, 4]);
    });

    it("still clears the pending row of a deleted message that a late answer carries", () => {
      seed();
      useChatStore.setState({
        pending: {
          7: [{ client_msg_id: "c-1", text: "m1", reply_to_seq: null, status: "sending" }],
        },
      });
      handleServerEvent(queryClient, deleted(7, 1), ME);

      mergeIntoCache(queryClient, 7, [message(1, "c-1")]);

      expect(items()?.map((m) => m.seq)).toEqual([2, 3]);
      expect(useChatStore.getState().pending[7]).toEqual([]);
    });

    it("records the seq for an uncached chat so its first load drops it", () => {
      handleServerEvent(queryClient, deleted(7, 1), ME);
      expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();

      queryClient.setQueryData<MessagesCache>(["messages", 7], { items: [], hasOlder: false });
      mergeIntoCache(queryClient, 7, [message(1), message(2)]);

      expect(items()?.map((m) => m.seq)).toEqual([2]);
    });

    it("leaves the same seq of another chat alone", () => {
      seed();
      queryClient.setQueryData<MessagesCache>(["messages", 8], {
        items: [{ ...message(1), chat_id: 8 }],
        hasOlder: false,
      });

      handleServerEvent(queryClient, deleted(7, 1), ME);
      mergeIntoCache(queryClient, 8, [{ ...message(1), chat_id: 8 }]);

      expect(queryClient.getQueryData<MessagesCache>(["messages", 8])?.items).toHaveLength(1);
    });
  });

  describe("unread counts", () => {
    const unread = () =>
      queryClient
        .getQueryData<{ chat_id: number; unread_count: number; last_read_seq: number }[]>([
          "chat-list",
        ])
        ?.find((c) => c.chat_id === 8);
    const inChat8 = (seq: number, authorId: number) => ({
      ...message(seq),
      chat_id: 8,
      author_id: authorId,
    });

    beforeEach(() => {
      queryClient.setQueryData(["chat-list"], [chat(8, "other")]);
    });

    it("raises the count for another user's message and not for the viewer's own", () => {
      handleServerEvent(queryClient, { type: "message.created", message: inChat8(1, 2) }, ME);
      expect(unread()?.unread_count).toBe(1);

      handleServerEvent(queryClient, { type: "message.created", message: inChat8(2, ME) }, ME);
      expect(unread()?.unread_count).toBe(1);
    });

    it("leaves the count on message.updated", () => {
      handleServerEvent(queryClient, { type: "message.created", message: inChat8(1, 2) }, ME);

      handleServerEvent(queryClient, { type: "message.updated", message: inChat8(1, 2) }, ME);

      expect(unread()?.unread_count).toBe(1);
    });

    it("lowers the count when an unread message is deleted", () => {
      handleServerEvent(queryClient, { type: "message.created", message: inChat8(1, 2) }, ME);

      handleServerEvent(
        queryClient,
        { type: "message.deleted", message: { chat_id: 8, seq: 1, author_id: 2 } },
        ME,
      );

      expect(unread()?.unread_count).toBe(0);
    });

    it("sets the cursor and the count from read_state.updated", () => {
      handleServerEvent(queryClient, { type: "message.created", message: inChat8(1, 2) }, ME);

      handleServerEvent(
        queryClient,
        {
          type: "read_state.updated",
          read_state: { chat_id: 8, last_read_seq: 12, unread_count: 0 },
        },
        ME,
      );

      expect(unread()).toMatchObject({ last_read_seq: 12, unread_count: 0 });
    });
  });

  it("creates nothing for an uncached chat", () => {
    handleServerEvent(queryClient, { type: "message.created", message: message(1) }, ME);

    expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();
  });

  it("adds or replaces a member in a cached members list", () => {
    queryClient.setQueryData(["members", 7], [member(2, "bob")]);

    handleServerEvent(queryClient, { type: "member.joined", member: member(3, "carol") }, ME);
    handleServerEvent(queryClient, { type: "member.joined", member: member(3, "carol") }, ME);

    expect(queryClient.getQueryData<Member[]>(["members", 7])?.map((m) => m.username)).toEqual([
      "bob",
      "carol",
    ]);
    expect(queryClient.getQueryData(["members", 8])).toBeUndefined();
  });

  it("refreshes the chat list when the current user joins", () => {
    queryClient.setQueryData(["chat-list"], []);

    handleServerEvent(queryClient, { type: "member.joined", member: member(3, "carol") }, ME);
    expect(queryClient.getQueryState(["chat-list"])?.isInvalidated).toBe(false);

    handleServerEvent(queryClient, { type: "member.joined", member: member(ME, "alice") }, ME);
    expect(queryClient.getQueryState(["chat-list"])?.isInvalidated).toBe(true);
  });

  it("reloads the presence snapshot when the current user joins, not for others", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse([], 200));

    handleServerEvent(queryClient, { type: "member.joined", member: member(3, "carol") }, ME);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(fetch).not.toHaveBeenCalled();

    handleServerEvent(queryClient, { type: "member.joined", member: member(ME, "alice") }, ME);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    expect((vi.mocked(fetch).mock.calls[0][0] as Request).url).toMatch(/\/api\/v1\/presence\/$/);
  });

  it("replaces the member with the same user id and leaves the others", () => {
    queryClient.setQueryData(["members", 7], [member(2, "bob"), member(3, "carol")]);

    handleServerEvent(
      queryClient,
      { type: "member.updated", member: { ...member(3, "carol"), role: "admin" } },
      ME,
    );

    expect(
      queryClient.getQueryData<Member[]>(["members", 7])?.map((m) => [m.user_id, m.role]),
    ).toEqual([
      [2, "member"],
      [3, "admin"],
    ]);
    expect(queryClient.getQueryData(["members", 8])).toBeUndefined();
  });

  it("removes a leaving member from the members list", () => {
    queryClient.setQueryData(["members", 7], [member(2, "bob"), member(3, "carol")]);

    handleServerEvent(queryClient, { type: "member.left", member: { chat_id: 7, user_id: 2 } }, ME);

    expect(queryClient.getQueryData<Member[]>(["members", 7])?.map((m) => m.user_id)).toEqual([3]);
  });

  describe("membership.revoked", () => {
    const revoke = (cause: "left" | "removed" | "banned" | "deleted", userId = ME) =>
      handleServerEvent(
        queryClient,
        { type: "membership.revoked", membership: { chat_id: 7, cause } },
        userId,
      );

    beforeEach(() => {
      queryClient.setQueryData(["chat-list"], [chat(7, "engineering-room"), chat(8, "other")]);
    });

    it.each([
      ["left", ME, "You left #engineering-room"],
      ["removed", ME, "You were removed from #engineering-room."],
      ["banned", ME, "You were banned from #engineering-room."],
      ["deleted", 2, "#engineering-room was deleted by its owner."],
      ["deleted", ME, "You deleted #engineering-room."],
    ] as const)("records the %s notice for user %s", (cause, userId, text) => {
      useChatStore.setState({ openChatId: 7 });

      revoke(cause, userId);

      expect(useChatStore.getState().revoked[7]).toBe(text);
    });

    it.each([null, 8])(
      "stores no notice when the open chat is %s but still drops the room",
      (open) => {
        useChatStore.setState({ openChatId: open });
        queryClient.setQueryData(["messages", 7], { items: [message(1)], hasOlder: false });
        queryClient.setQueryData(["members", 7], [member(2, "bob")]);

        revoke("banned");

        expect(useChatStore.getState().revoked[7]).toBeUndefined();
        expect(
          queryClient.getQueryData<{ chat_id: number }[]>(["chat-list"])?.map((c) => c.chat_id),
        ).toEqual([8]);
        expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();
        expect(queryClient.getQueryData(["members", 7])).toBeUndefined();
      },
    );

    it("empties the notices when the room closes", () => {
      useChatStore.setState({ openChatId: 7 });
      revoke("banned");
      expect(useChatStore.getState().revoked[7]).toBe("You were banned from #engineering-room.");

      useChatStore.getState().setOpenChatId(null);

      expect(useChatStore.getState().revoked).toEqual({});
    });
  });

  it("replaces the room of the same chat in the chat list on room.updated", () => {
    queryClient.setQueryData(["chat-list"], [chat(7, "engineering-room"), chat(8, "other")]);
    const updated = { ...chat(7, "core-team").room, visibility: "private" as const };

    handleServerEvent(queryClient, { type: "room.updated", room: updated }, ME);

    const list = queryClient.getQueryData<ReturnType<typeof chat>[]>(["chat-list"]);
    expect(list?.map((c) => c.room.name)).toEqual(["core-team", "other"]);
    expect(list?.[0].room.visibility).toBe("private");
    expect(list?.[0].unread_count).toBe(0);
  });

  describe("invitations", () => {
    const invitation = (chatId: number, name: string) => ({
      chat_id: chatId,
      room: { ...chat(chatId, name).room, visibility: "private" as const },
      inviter_id: 2,
      inviter: { id: 2, username: "bob" },
      created_at: "2026-11-27T14:05:00",
    });
    const cached = () =>
      queryClient
        .getQueryData<ReturnType<typeof invitation>[]>(["invitations"])
        ?.map((i) => i.room.name);

    it("adds an invitation and keeps one row per chat", () => {
      queryClient.setQueryData(["invitations"], [invitation(8, "other")]);

      handleServerEvent(
        queryClient,
        { type: "invitation.created", invitation: invitation(9, "core-team") },
        ME,
      );
      handleServerEvent(
        queryClient,
        { type: "invitation.created", invitation: invitation(9, "renamed") },
        ME,
      );

      expect(cached()).toEqual(["other", "renamed"]);
    });

    it("removes an invitation by chat id on invitation.deleted", () => {
      queryClient.setQueryData(
        ["invitations"],
        [invitation(8, "other"), invitation(9, "core-team")],
      );

      handleServerEvent(
        queryClient,
        { type: "invitation.deleted", invitation: { chat_id: 9 } },
        ME,
      );

      expect(cached()).toEqual(["other"]);
    });

    it("leaves an unloaded invitations cache unset", () => {
      handleServerEvent(
        queryClient,
        { type: "invitation.created", invitation: invitation(9, "core-team") },
        ME,
      );
      handleServerEvent(
        queryClient,
        { type: "invitation.deleted", invitation: { chat_id: 9 } },
        ME,
      );

      expect(queryClient.getQueryData(["invitations"])).toBeUndefined();
    });
  });

  describe("friend requests", () => {
    const friendRequest = (id: number) => ({
      id,
      sender_id: 2,
      sender: { id: 2, username: "bob" },
      recipient_id: ME,
      recipient: { id: ME, username: "alice" },
      text: null,
    });
    const cached = () =>
      queryClient
        .getQueryData<ReturnType<typeof friendRequest>[]>(["friend-requests"])
        ?.map((request) => request.id);

    it("adds a request and keeps one row per id", () => {
      queryClient.setQueryData(["friend-requests"], [friendRequest(1)]);

      handleServerEvent(
        queryClient,
        { type: "friend_request.created", friend_request: friendRequest(2) },
        ME,
      );
      handleServerEvent(
        queryClient,
        { type: "friend_request.created", friend_request: friendRequest(2) },
        ME,
      );

      expect(cached()).toEqual([1, 2]);
    });

    it("removes a request by id on friend_request.deleted", () => {
      queryClient.setQueryData(["friend-requests"], [friendRequest(1), friendRequest(2)]);

      handleServerEvent(
        queryClient,
        { type: "friend_request.deleted", friend_request: { id: 1 } },
        ME,
      );
      handleServerEvent(
        queryClient,
        { type: "friend_request.deleted", friend_request: { id: 9 } },
        ME,
      );

      expect(cached()).toEqual([2]);
    });

    it("leaves an unloaded requests cache unset", () => {
      handleServerEvent(
        queryClient,
        { type: "friend_request.created", friend_request: friendRequest(1) },
        ME,
      );
      handleServerEvent(
        queryClient,
        { type: "friend_request.deleted", friend_request: { id: 1 } },
        ME,
      );

      expect(queryClient.getQueryData(["friend-requests"])).toBeUndefined();
    });
  });

  describe("friendships", () => {
    const dialogRow = (canPost: boolean) => ({
      chat_id: 30,
      kind: "dm" as const,
      room: null,
      partner_id: 2,
      partner: { id: 2, username: "bob" },
      can_post: canPost,
      last_read_seq: 4,
      unread_count: 1,
    });
    const created = {
      type: "friendship.created" as const,
      friendship: { chat_id: 30, partner: { id: 2, username: "bob", status: "online" as const } },
    };
    const deleted = {
      type: "friendship.deleted" as const,
      friendship: { chat_id: 30, partner_id: 2 },
    };

    beforeEach(() => usePresenceStore.setState({ byUser: {} }));

    it("adds a postable dialog row and seeds the partner's presence", () => {
      queryClient.setQueryData(["chat-list"], [chat(7, "core-team")]);

      handleServerEvent(queryClient, created, ME);

      expect(queryClient.getQueryData(["chat-list"])).toEqual([
        chat(7, "core-team"),
        {
          chat_id: 30,
          kind: "dm",
          room: null,
          partner_id: 2,
          partner: { id: 2, username: "bob" },
          can_post: true,
          last_read_seq: 0,
          unread_count: 0,
        },
      ]);
      expect(usePresenceStore.getState().byUser[2]).toBe("online");
    });

    it("makes an existing read-only row postable and keeps its read state", () => {
      queryClient.setQueryData(["chat-list"], [dialogRow(false)]);

      handleServerEvent(queryClient, created, ME);

      expect(queryClient.getQueryData(["chat-list"])).toEqual([dialogRow(true)]);
    });

    it("makes the row read-only on friendship.deleted and keeps it", () => {
      queryClient.setQueryData(["chat-list"], [dialogRow(true), chat(7, "core-team")]);

      handleServerEvent(queryClient, deleted, ME);
      handleServerEvent(queryClient, deleted, ME);

      expect(queryClient.getQueryData(["chat-list"])).toEqual([
        dialogRow(false),
        chat(7, "core-team"),
      ]);
    });

    it("leaves an unloaded chat list unset", () => {
      handleServerEvent(queryClient, created, ME);
      handleServerEvent(queryClient, deleted, ME);

      expect(queryClient.getQueryData(["chat-list"])).toBeUndefined();
    });
  });

  describe("user bans", () => {
    const userBan = (bannedId: number, createdAt = "2026-11-27T09:00:00") => ({
      banned_id: bannedId,
      banned: { id: bannedId, username: `user${bannedId}` },
      created_at: createdAt,
    });
    const cached = () =>
      queryClient
        .getQueryData<ReturnType<typeof userBan>[]>(["user-bans"])
        ?.map((ban) => [ban.banned_id, ban.created_at]);

    it("adds a ban and keeps one row per banned id", () => {
      queryClient.setQueryData(["user-bans"], [userBan(2)]);

      handleServerEvent(queryClient, { type: "user_ban.created", user_ban: userBan(3) }, ME);
      handleServerEvent(
        queryClient,
        { type: "user_ban.created", user_ban: userBan(3, "2026-11-27T10:00:00") },
        ME,
      );

      expect(cached()).toEqual([
        [2, "2026-11-27T09:00:00"],
        [3, "2026-11-27T10:00:00"],
      ]);
    });

    it("removes a ban by banned id on user_ban.deleted", () => {
      queryClient.setQueryData(["user-bans"], [userBan(2), userBan(3)]);

      handleServerEvent(queryClient, { type: "user_ban.deleted", user_ban: { banned_id: 2 } }, ME);
      handleServerEvent(queryClient, { type: "user_ban.deleted", user_ban: { banned_id: 9 } }, ME);

      expect(cached()).toEqual([[3, "2026-11-27T09:00:00"]]);
    });

    it("leaves an unloaded bans cache unset", () => {
      handleServerEvent(queryClient, { type: "user_ban.created", user_ban: userBan(2) }, ME);
      handleServerEvent(queryClient, { type: "user_ban.deleted", user_ban: { banned_id: 2 } }, ME);

      expect(queryClient.getQueryData(["user-bans"])).toBeUndefined();
    });
  });

  it("leaves an uncached chat list alone on room.updated", () => {
    handleServerEvent(queryClient, { type: "room.updated", room: chat(7, "core-team").room }, ME);

    expect(queryClient.getQueryData(["chat-list"])).toBeUndefined();
  });

  it("drops a revoked room everywhere and records the notice", () => {
    useChatStore.setState({ openChatId: 7 });
    queryClient.setQueryData(["chat-list"], [chat(7, "engineering-room"), chat(8, "other")]);
    queryClient.setQueryData(["messages", 7], { items: [message(1)], hasOlder: false });
    queryClient.setQueryData(["members", 7], [member(2, "bob")]);

    handleServerEvent(
      queryClient,
      { type: "membership.revoked", membership: { chat_id: 7, cause: "left" } },
      ME,
    );

    expect(useChatStore.getState().revoked[7]).toBe("You left #engineering-room");
    expect(
      queryClient.getQueryData<{ chat_id: number }[]>(["chat-list"])?.map((c) => c.chat_id),
    ).toEqual([8]);
    expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();
    expect(queryClient.getQueryData(["members", 7])).toBeUndefined();
  });

  describe("user.deleted", () => {
    const gone = { type: "user.deleted" as const, user: { id: 9 } };
    const carol = { id: 9, username: "carol" };
    const byCarol = (seq: number, chatId = 7): Message => ({
      ...message(seq),
      chat_id: chatId,
      author_id: 9,
      author: carol,
    });
    const dialogRow = (chatId: number, partnerId: number, username: string) => ({
      chat_id: chatId,
      kind: "dm" as const,
      room: null,
      partner_id: partnerId,
      partner: { id: partnerId, username },
      can_post: true,
      last_read_seq: 0,
      unread_count: 0,
    });

    it("anonymises their messages and the quotes of them in every cached chat", () => {
      const bobs = message(2);
      const quoting: Message = {
        ...message(3),
        reply_to_seq: 1,
        reply_to: { seq: 1, author_id: 9, author: carol, snippet: "m1" },
      };
      queryClient.setQueryData<MessagesCache>(["messages", 7], {
        items: [byCarol(1), bobs, quoting],
        hasOlder: true,
      });
      queryClient.setQueryData<MessagesCache>(["messages", 8], {
        items: [byCarol(1, 8)],
        hasOlder: false,
      });

      handleServerEvent(queryClient, gone, ME);

      const first = queryClient.getQueryData<MessagesCache>(["messages", 7]);
      expect(first?.hasOlder).toBe(true);
      expect(first?.items.map((m) => [m.seq, m.author_id, m.author])).toEqual([
        [1, null, null],
        [2, 2, { id: 2, username: "bob" }],
        [3, 2, { id: 2, username: "bob" }],
      ]);
      expect(first?.items[1]).toBe(bobs);
      expect(first?.items[2].reply_to).toEqual({
        seq: 1,
        author_id: null,
        author: null,
        snippet: "m1",
      });
      expect(
        queryClient
          .getQueryData<MessagesCache>(["messages", 8])
          ?.items.map((m) => [m.author_id, m.author]),
      ).toEqual([[null, null]]);
    });

    it("drops them from every member list", () => {
      queryClient.setQueryData(["members", 7], [member(2, "bob"), member(9, "carol")]);
      queryClient.setQueryData(["members", 8], [member(9, "carol")]);

      handleServerEvent(queryClient, gone, ME);

      expect(queryClient.getQueryData<Member[]>(["members", 7])?.map((m) => m.user_id)).toEqual([
        2,
      ]);
      expect(queryClient.getQueryData(["members", 8])).toEqual([]);
    });

    it("freezes the dialog with them and leaves every other chat row as it was", () => {
      const room = chat(7, "core-team");
      const withBob = dialogRow(30, 2, "bob");
      queryClient.setQueryData(["chat-list"], [room, dialogRow(31, 9, "carol"), withBob]);

      handleServerEvent(queryClient, gone, ME);

      const rows = queryClient.getQueryData<unknown[]>(["chat-list"]);
      expect(rows?.[0]).toBe(room);
      expect(rows?.[1]).toEqual({
        ...dialogRow(31, 9, "carol"),
        partner_id: null,
        partner: null,
        can_post: false,
      });
      expect(rows?.[2]).toBe(withBob);
    });

    it("drops their friend requests in both directions and their user ban", () => {
      const request = (id: number, senderId: number, recipientId: number) => ({
        id,
        sender_id: senderId,
        sender: { id: senderId, username: `u${senderId}` },
        recipient_id: recipientId,
        recipient: { id: recipientId, username: `u${recipientId}` },
        text: null,
      });
      const userBan = (bannedId: number) => ({
        banned_id: bannedId,
        banned: { id: bannedId, username: `u${bannedId}` },
        created_at: "2026-11-27T09:00:00",
      });
      queryClient.setQueryData(
        ["friend-requests"],
        [request(1, 9, ME), request(2, ME, 9), request(3, 2, ME)],
      );
      queryClient.setQueryData(["user-bans"], [userBan(9), userBan(3)]);

      handleServerEvent(queryClient, gone, ME);

      expect(
        queryClient.getQueryData<{ id: number }[]>(["friend-requests"])?.map((r) => r.id),
      ).toEqual([3]);
      expect(
        queryClient.getQueryData<{ banned_id: number }[]>(["user-bans"])?.map((b) => b.banned_id),
      ).toEqual([3]);
    });

    describe("room bans", () => {
      const roomBan = (userId: number, bannedBy: number | null) => ({
        chat_id: 7,
        user_id: userId,
        user: { id: userId, username: `u${userId}` },
        banned_by: bannedBy,
        banned_by_user: bannedBy === null ? null : { id: bannedBy, username: `u${bannedBy}` },
        created_at: "2026-11-27T09:00:00",
      });
      type BanRow = ReturnType<typeof roomBan>;
      type BanPages = { pages: { items: BanRow[]; total: number }[]; pageParams: number[] };
      const seed = () =>
        queryClient.setQueryData(["bans", 7], {
          pages: [
            { items: [roomBan(2, 9), roomBan(9, 1), roomBan(3, 1)], total: 5 },
            { items: [roomBan(4, 9), roomBan(5, 2)], total: 5 },
          ],
          pageParams: [0, 50],
        });
      const cached = () => queryClient.getQueryData<BanPages>(["bans", 7]);

      it("drops their own rows, blanks the banner on rows they issued and keeps order", () => {
        seed();

        handleServerEvent(queryClient, gone, ME);

        expect(
          cached()?.pages.map((page) =>
            page.items.map((ban) => [ban.user_id, ban.banned_by, ban.banned_by_user]),
          ),
        ).toEqual([
          [
            [2, null, null],
            [3, 1, { id: 1, username: "u1" }],
          ],
          [
            [4, null, null],
            [5, 2, { id: 2, username: "u2" }],
          ],
        ]);
        expect(cached()?.pages.map((page) => page.total)).toEqual([4, 4]);
        expect(cached()?.pageParams).toEqual([0, 50]);
      });

      it("does not touch an unloaded ban list", () => {
        handleServerEvent(queryClient, gone, ME);

        expect(queryClient.getQueryData(["bans", 7])).toBeUndefined();
      });

      it("leaves the same state when applied twice and sends no request", () => {
        seed();
        queryClient.setQueryData(["friend-requests"], []);
        queryClient.setQueryData(["messages", 7], { items: [byCarol(1)], hasOlder: false });
        queryClient.setQueryData(["members", 7], [member(9, "carol")]);
        queryClient.setQueryData(["chat-list"], [dialogRow(31, 9, "carol")]);
        queryClient.setQueryData(["user-bans"], []);
        const fetchQuery = vi.spyOn(queryClient, "fetchQuery");
        const invalidate = vi.spyOn(queryClient, "invalidateQueries");
        const snapshot = () =>
          queryClient
            .getQueryCache()
            .getAll()
            .map((query) => [query.queryKey, query.state.data]);

        handleServerEvent(queryClient, gone, ME);
        const once = snapshot();
        handleServerEvent(queryClient, gone, ME);

        expect(snapshot()).toEqual(once);
        expect(fetchQuery).not.toHaveBeenCalled();
        expect(invalidate).not.toHaveBeenCalled();
        expect(fetch).not.toHaveBeenCalled();
      });
    });

    it("changes nothing when no cache mentions them", () => {
      handleServerEvent(queryClient, gone, ME);

      expect(queryClient.getQueryCache().getAll()).toEqual([]);
    });
  });
});
