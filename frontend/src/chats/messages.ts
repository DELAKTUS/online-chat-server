import type { QueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";
import { useChatStore } from "../state/chatStore";

export type Message = components["schemas"]["Message"];
export type MessagesCache = { items: Message[]; hasOlder: boolean };

export const PAGE_SIZE = 50;
export const REREAD_LIMIT = 100;

const rereadUpdates = new Map<number, Message[]>();

export const messagesKey = (chatId: number) => ["messages", chatId];

export class HttpError extends Error {
  status: number;

  constructor(status: number) {
    super(`HTTP ${status}`);
    this.status = status;
  }
}

export function mergeMessages(items: Message[], incoming: Message[]) {
  const bySeq = new Map(items.map((message) => [message.seq, message]));
  for (const message of incoming) bySeq.set(message.seq, message);
  return [...bySeq.values()].sort((a, b) => a.seq - b.seq);
}

export function mergeIntoCache(
  queryClient: QueryClient,
  chatId: number,
  items: Message[],
  hasOlder?: boolean,
) {
  const gone = useChatStore.getState().deleted[chatId] ?? [];
  const alive = items.filter((message) => !gone.includes(message.seq));
  queryClient.setQueryData<MessagesCache>(
    messagesKey(chatId),
    (old) => old && { items: mergeMessages(old.items, alive), hasOlder: hasOlder ?? old.hasOlder },
  );
  useChatStore.getState().removePending(
    chatId,
    items.flatMap((message) => message.client_msg_id ?? []),
  );
}

export function patchMessage(queryClient: QueryClient, message: Message) {
  const { seq, author_id, author, snippet } = message;
  if (useChatStore.getState().deleted[message.chat_id]?.includes(seq)) return;
  rereadUpdates.get(message.chat_id)?.push(message);
  queryClient.setQueryData<MessagesCache>(
    messagesKey(message.chat_id),
    (old) =>
      old && {
        ...old,
        items: old.items.map((item) =>
          item.seq === seq
            ? message
            : item.reply_to_seq === seq
              ? { ...item, reply_to: { seq, author_id, author, snippet } }
              : item,
        ),
      },
  );
}

export function removeMessage(queryClient: QueryClient, chatId: number, seq: number) {
  useChatStore.getState().markDeleted(chatId, seq);
  queryClient.setQueryData<MessagesCache>(
    messagesKey(chatId),
    (old) =>
      old && {
        ...old,
        items: old.items
          .filter((item) => item.seq !== seq)
          .map((item) => (item.reply_to_seq === seq ? { ...item, reply_to: null } : item)),
      },
  );
}

export async function fetchMessagePage(
  chatId: number,
  query: { before_seq?: number; after_seq?: number; limit?: number },
) {
  const { data, error, response } = await client.GET("/api/v1/chats/{chat_id}/messages", {
    params: { path: { chat_id: chatId }, query },
  });
  if (error) throw new HttpError(response.status);
  return data;
}

export async function resyncMessages(queryClient: QueryClient, chatId: number) {
  let hasMore = true;
  while (hasMore) {
    const cache = queryClient.getQueryData<MessagesCache>(messagesKey(chatId));
    if (!cache) return;
    const page = await fetchMessagePage(chatId, {
      after_seq: cache.items.at(-1)?.seq ?? 0,
      limit: PAGE_SIZE,
    });
    mergeIntoCache(queryClient, chatId, page.items);
    hasMore = page.has_more && page.items.length > 0;
  }
}

export async function rereadMessages(
  queryClient: QueryClient,
  chatId: number,
  oldestSeq: number,
  newestSeq: number,
) {
  const updates: Message[] = [];
  rereadUpdates.set(chatId, updates);
  try {
    let cursor = newestSeq + 1;
    while (cursor > oldestSeq && queryClient.getQueryData(messagesKey(chatId))) {
      const page = await fetchMessagePage(chatId, { before_seq: cursor, limit: REREAD_LIMIT });
      const floor =
        page.has_more && page.items.length > 0 ? Math.max(page.items[0].seq, oldestSeq) : oldestSeq;
      const gone = useChatStore.getState().deleted[chatId] ?? [];
      const fresh = page.items.filter(
        (message) => message.seq >= floor && message.seq < cursor && !gone.includes(message.seq),
      );
      queryClient.setQueryData<MessagesCache>(
        messagesKey(chatId),
        (old) =>
          old && {
            ...old,
            items: mergeMessages(
              old.items.filter((item) => item.seq < floor || item.seq >= cursor),
              fresh,
            ),
          },
      );
      cursor = page.has_more ? floor : oldestSeq;
    }
  } finally {
    if (rereadUpdates.get(chatId) === updates) rereadUpdates.delete(chatId);
    for (const message of updates) patchMessage(queryClient, message);
  }
}
