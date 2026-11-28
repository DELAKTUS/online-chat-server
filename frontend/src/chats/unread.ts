import type { QueryClient } from "@tanstack/react-query";
import type { components } from "../api/schema";
import { useChatStore } from "../state/chatStore";

type ChatListItem = components["schemas"]["ChatListItem"];
type MessageRef = components["schemas"]["MessageRef"];
type ReadState = components["schemas"]["ReadState"];

export const UNREAD_CAP = 100;

export function formatCount(count: number) {
  return count >= UNREAD_CAP ? "99+" : String(count);
}

function patchChat(
  queryClient: QueryClient,
  chatId: number,
  patch: (chat: ChatListItem) => ChatListItem,
) {
  queryClient.setQueryData<ChatListItem[]>(["chat-list"], (old) =>
    old?.map((chat) => (chat.chat_id === chatId ? patch(chat) : chat)),
  );
}

export function countUnreadArrival(queryClient: QueryClient, message: MessageRef, userId: number) {
  if (message.author_id === userId) return;
  if (
    useChatStore.getState().openChatId === message.chat_id &&
    document.visibilityState === "visible"
  )
    return;
  patchChat(queryClient, message.chat_id, (chat) =>
    message.seq > chat.last_read_seq && chat.unread_count < UNREAD_CAP
      ? { ...chat, unread_count: chat.unread_count + 1 }
      : chat,
  );
}

export function countUnreadRemoval(queryClient: QueryClient, ref: MessageRef, userId: number) {
  patchChat(queryClient, ref.chat_id, (chat) =>
    ref.seq > chat.last_read_seq &&
    ref.author_id !== userId &&
    chat.unread_count > 0 &&
    chat.unread_count < UNREAD_CAP
      ? { ...chat, unread_count: chat.unread_count - 1 }
      : chat,
  );
}

export function applyReadState(queryClient: QueryClient, readState: ReadState) {
  patchChat(queryClient, readState.chat_id, (chat) =>
    readState.last_read_seq >= chat.last_read_seq
      ? {
          ...chat,
          last_read_seq: readState.last_read_seq,
          unread_count: readState.unread_count,
        }
      : chat,
  );
}

export function clearUnread(queryClient: QueryClient, chatId: number, seq: number) {
  patchChat(queryClient, chatId, (chat) => ({
    ...chat,
    last_read_seq: Math.max(chat.last_read_seq, seq),
    unread_count: 0,
  }));
}
