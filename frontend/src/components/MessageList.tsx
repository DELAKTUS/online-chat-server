import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Virtuoso } from "react-virtuoso";
import {
  fetchMessagePage,
  type Message,
  type MessagesCache,
  mergeIntoCache,
  PAGE_SIZE,
} from "../chats/messages";
import { type PendingMessage, useChatStore } from "../state/chatStore";
import MessageRow from "./MessageRow";

const FIRST_INDEX = 1_000_000;
const NO_PENDING: PendingMessage[] = [];
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

type ListContext = { beginning: string; hasOlder: boolean; failed: boolean; retry: () => void };

function HistoryRow({ context }: { context: ListContext }) {
  return (
    <div className="flex h-8 items-center justify-center gap-2 text-sm text-gray-500">
      {context.failed ? (
        <>
          Couldn't load older messages.
          <button type="button" onClick={context.retry}>
            Retry
          </button>
        </>
      ) : context.hasOlder ? (
        "Loading older messages…"
      ) : (
        context.beginning
      )}
    </div>
  );
}

export default function MessageList({
  chatId,
  cache,
  meId,
  beginning,
  onRetry,
}: {
  chatId: number;
  cache: MessagesCache;
  meId: number;
  beginning: string;
  onRetry: (message: PendingMessage) => void;
}) {
  const queryClient = useQueryClient();
  const { items, hasOlder } = cache;
  const pending = useChatStore((state) => state.pending[chatId]) ?? NO_PENDING;
  const oldestSeq = items[0]?.seq;

  const [anchor, setAnchor] = useState({ seq: oldestSeq, firstIndex: FIRST_INDEX });
  if (oldestSeq !== undefined && oldestSeq !== anchor.seq) {
    const anchorSeq = anchor.seq;
    const prepended =
      anchorSeq === undefined ? 0 : items.findIndex((message) => message.seq >= anchorSeq);
    setAnchor({ seq: oldestSeq, firstIndex: anchor.firstIndex - Math.max(prepended, 0) });
  }

  const loadOlder = useMutation({
    mutationFn: async (beforeSeq: number) => {
      const page = await fetchMessagePage(chatId, { before_seq: beforeSeq, limit: PAGE_SIZE });
      mergeIntoCache(queryClient, chatId, page.items, page.has_more);
    },
  });

  function fetchOlder() {
    if (hasOlder && oldestSeq !== undefined) loadOlder.mutate(oldestSeq);
  }

  const rows = useMemo<{ message: Message | PendingMessage; day: string | null }[]>(
    () => [
      ...items.map((message, index) => ({
        message,
        day:
          index > 0 &&
          new Date(items[index - 1].created_at).toDateString() !==
            new Date(message.created_at).toDateString()
            ? DAY.format(new Date(message.created_at))
            : null,
      })),
      ...pending.map((message) => ({ message, day: null })),
    ],
    [items, pending],
  );

  return (
    <Virtuoso
      style={{ flex: 1 }}
      data={rows}
      context={{ beginning, hasOlder, failed: loadOlder.isError, retry: fetchOlder }}
      startReached={() => {
        if (!loadOlder.isPending && !loadOlder.isError) fetchOlder();
      }}
      firstItemIndex={anchor.firstIndex}
      initialTopMostItemIndex={{ index: "LAST", align: "end" }}
      followOutput="auto"
      alignToBottom
      computeItemKey={(_, { message }) =>
        "seq" in message ? message.seq : `pending-${message.client_msg_id}`
      }
      components={{ Header: HistoryRow }}
      itemContent={(_, { message, day }) => (
        <>
          {day && <p className="py-1 text-center text-sm">— {day} —</p>}
          <MessageRow
            message={message}
            meId={meId}
            onRetry={"seq" in message ? undefined : () => onRetry(message)}
          />
        </>
      )}
    />
  );
}
