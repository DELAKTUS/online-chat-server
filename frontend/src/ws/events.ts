import type { InfiniteData, QueryClient } from "@tanstack/react-query";
import type { components } from "../api/schema";
import { type MessagesCache, mergeIntoCache, patchMessage, removeMessage } from "../chats/messages";
import { applyReadState, countUnreadArrival, countUnreadRemoval } from "../chats/unread";
import { dropChat } from "../chats/useChats";
import { useChatStore } from "../state/chatStore";
import { refreshPresence, usePresenceStore } from "../state/presenceStore";

type ServerEvent = components["schemas"]["ServerEvent"];
type ChatList = components["schemas"]["ChatListItem"][];
type Member = components["schemas"]["Member"];
type Invitation = components["schemas"]["Invitation"];
type FriendRequest = components["schemas"]["FriendRequest"];
type UserBan = components["schemas"]["UserBan"];
type RoomBanPage = components["schemas"]["PaginatedResponse_RoomBan_"];

export function handleServerEvent(queryClient: QueryClient, event: ServerEvent, userId: number) {
  switch (event.type) {
    case "message.created":
      mergeIntoCache(queryClient, event.message.chat_id, [event.message]);
      countUnreadArrival(queryClient, event.message, userId);
      useChatStore.getState().noteArrival(event.message.chat_id);
      if (event.message.author_id !== null)
        useChatStore.getState().clearTyping(event.message.chat_id, event.message.author_id);
      break;
    case "typing.started": {
      const { chat_id, user_id, username } = event.typing;
      useChatStore.getState().noteTyping(chat_id, user_id, username, Date.now());
      break;
    }
    case "message.updated":
      patchMessage(queryClient, event.message);
      break;
    case "message.deleted":
      removeMessage(queryClient, event.message.chat_id, event.message.seq);
      countUnreadRemoval(queryClient, event.message, userId);
      break;
    case "read_state.updated":
      applyReadState(queryClient, event.read_state);
      break;
    case "presence.changed":
      usePresenceStore.getState().apply(event.presence);
      break;
    case "member.joined": {
      const { member } = event;
      queryClient.setQueryData<Member[]>(
        ["members", member.chat_id],
        (old) => old && [...old.filter((m) => m.user_id !== member.user_id), member],
      );
      if (member.user_id === userId) {
        queryClient.invalidateQueries({ queryKey: ["chat-list"] });
        void refreshPresence();
      }
      break;
    }
    case "member.updated":
      queryClient.setQueryData<Member[]>(["members", event.member.chat_id], (old) =>
        old?.map((m) => (m.user_id === event.member.user_id ? event.member : m)),
      );
      break;
    case "member.left":
      queryClient.setQueryData<Member[]>(["members", event.member.chat_id], (old) =>
        old?.filter((m) => m.user_id !== event.member.user_id),
      );
      break;
    case "membership.revoked": {
      const { chat_id: chatId, cause } = event.membership;
      const room = queryClient
        .getQueryData<ChatList>(["chat-list"])
        ?.find((chat) => chat.chat_id === chatId)?.room;
      if (room && useChatStore.getState().openChatId === chatId) {
        const notices = {
          left: `You left #${room.name}`,
          removed: `You were removed from #${room.name}.`,
          banned: `You were banned from #${room.name}.`,
          deleted:
            room.owner_id === userId
              ? `You deleted #${room.name}.`
              : `#${room.name} was deleted by its owner.`,
        };
        useChatStore.getState().setRevoked(chatId, notices[cause]);
      }
      dropChat(queryClient, chatId);
      break;
    }
    case "invitation.created": {
      const { invitation } = event;
      queryClient.setQueryData<Invitation[]>(
        ["invitations"],
        (old) => old && [...old.filter((item) => item.chat_id !== invitation.chat_id), invitation],
      );
      break;
    }
    case "invitation.deleted":
      queryClient.setQueryData<Invitation[]>(["invitations"], (old) =>
        old?.filter((item) => item.chat_id !== event.invitation.chat_id),
      );
      break;
    case "friend_request.created": {
      const { friend_request: request } = event;
      queryClient.setQueryData<FriendRequest[]>(
        ["friend-requests"],
        (old) => old && [...old.filter((item) => item.id !== request.id), request],
      );
      break;
    }
    case "friend_request.deleted":
      queryClient.setQueryData<FriendRequest[]>(["friend-requests"], (old) =>
        old?.filter((item) => item.id !== event.friend_request.id),
      );
      break;
    case "friendship.created": {
      const { chat_id: chatId, partner } = event.friendship;
      const ref = { id: partner.id, username: partner.username };
      queryClient.setQueryData<ChatList>(["chat-list"], (old) =>
        old?.some((chat) => chat.chat_id === chatId)
          ? old.map((chat) =>
              chat.chat_id === chatId
                ? { ...chat, partner_id: ref.id, partner: ref, can_post: true }
                : chat,
            )
          : old && [
              ...old,
              {
                chat_id: chatId,
                kind: "dm",
                room: null,
                partner_id: ref.id,
                partner: ref,
                can_post: true,
                last_read_seq: 0,
                unread_count: 0,
              },
            ],
      );
      usePresenceStore.getState().apply({ user_id: partner.id, status: partner.status });
      break;
    }
    case "friendship.deleted":
      queryClient.setQueryData<ChatList>(["chat-list"], (old) =>
        old?.map((chat) =>
          chat.chat_id === event.friendship.chat_id ? { ...chat, can_post: false } : chat,
        ),
      );
      break;
    case "user_ban.created": {
      const { user_ban: ban } = event;
      queryClient.setQueryData<UserBan[]>(
        ["user-bans"],
        (old) => old && [...old.filter((item) => item.banned_id !== ban.banned_id), ban],
      );
      break;
    }
    case "user_ban.deleted":
      queryClient.setQueryData<UserBan[]>(["user-bans"], (old) =>
        old?.filter((item) => item.banned_id !== event.user_ban.banned_id),
      );
      break;
    case "room.updated":
      queryClient.setQueryData<ChatList>(["chat-list"], (old) =>
        old?.map((chat) =>
          chat.chat_id === event.room.chat_id ? { ...chat, room: event.room } : chat,
        ),
      );
      break;
    case "user.deleted": {
      const { id } = event.user;
      queryClient.setQueriesData<MessagesCache>({ queryKey: ["messages"] }, (old) => {
        if (!old) return old;
        return {
          ...old,
          items: old.items.map((message) => {
            const authored = message.author_id === id;
            const quoted = message.reply_to?.author_id === id;
            if (!authored && !quoted) return message;
            return {
              ...message,
              ...(authored && { author_id: null, author: null }),
              ...(quoted &&
                message.reply_to && {
                  reply_to: { ...message.reply_to, author_id: null, author: null },
                }),
            };
          }),
        };
      });
      queryClient.setQueriesData<Member[]>({ queryKey: ["members"] }, (old) =>
        old?.filter((member) => member.user_id !== id),
      );
      queryClient.setQueryData<FriendRequest[]>(["friend-requests"], (old) =>
        old?.filter((item) => item.sender_id !== id && item.recipient_id !== id),
      );
      queryClient.setQueryData<UserBan[]>(["user-bans"], (old) =>
        old?.filter((item) => item.banned_id !== id),
      );
      queryClient.setQueriesData<InfiniteData<RoomBanPage>>({ queryKey: ["bans"] }, (old) => {
        if (!old) return old;
        const removed = old.pages.reduce(
          (count, page) => count + page.items.filter((ban) => ban.user_id === id).length,
          0,
        );
        return {
          ...old,
          pages: old.pages.map((page) => ({
            ...page,
            total: page.total - removed,
            items: page.items
              .filter((ban) => ban.user_id !== id)
              .map((ban) =>
                ban.banned_by === id ? { ...ban, banned_by: null, banned_by_user: null } : ban,
              ),
          })),
        };
      });
      queryClient.setQueryData<ChatList>(["chat-list"], (old) =>
        old?.map((chat) =>
          chat.partner_id === id
            ? { ...chat, partner_id: null, partner: null, can_post: false }
            : chat,
        ),
      );
      break;
    }
  }
}
