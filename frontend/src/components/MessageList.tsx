import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Virtuoso } from "react-virtuoso";
import { errorMessage } from "../api/errors";
import {
  fetchMessagePage,
  type MessagesCache,
  mergeMessages,
  messagesKey,
  PAGE_SIZE,
} from "../chats/messages";
import MessageRow from "./MessageRow";

const FIRST_INDEX = 1_000_000;
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

type ListContext = { loadOlder: (() => void) | null; pending: boolean; error: string | null };

function LoadOlder({ context }: { context: ListContext }) {
  return (
    <div className="px-3 py-1">
      {context.loadOlder && (
        <button type="button" onClick={context.loadOlder} disabled={context.pending}>
          Load older
        </button>
      )}
      {context.error && <p className="text-red-600">{context.error}</p>}
    </div>
  );
}

export default function MessageList({
  chatId,
  cache,
  meId,
}: {
  chatId: number;
  cache: MessagesCache;
  meId: number;
}) {
  const queryClient = useQueryClient();
  const { items, hasOlder } = cache;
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
      queryClient.setQueryData<MessagesCache>(
        messagesKey(chatId),
        (old) => old && { items: mergeMessages(old.items, page.items), hasOlder: page.has_more },
      );
    },
  });

  const rows = useMemo(
    () =>
      items.map((message, index) => ({
        message,
        day:
          index > 0 &&
          new Date(items[index - 1].created_at).toDateString() !==
            new Date(message.created_at).toDateString()
            ? DAY.format(new Date(message.created_at))
            : null,
      })),
    [items],
  );

  return (
    <Virtuoso
      style={{ flex: 1 }}
      data={rows}
      context={{
        loadOlder: hasOlder && oldestSeq !== undefined ? () => loadOlder.mutate(oldestSeq) : null,
        pending: loadOlder.isPending,
        error: loadOlder.isError ? errorMessage(loadOlder.error) : null,
      }}
      firstItemIndex={anchor.firstIndex}
      initialTopMostItemIndex={{ index: "LAST", align: "end" }}
      followOutput="auto"
      alignToBottom
      computeItemKey={(_, row) => row.message.seq}
      components={{ Header: LoadOlder }}
      itemContent={(_, { message, day }) => (
        <>
          {day && <p className="py-1 text-center text-sm">— {day} —</p>}
          <MessageRow message={message} meId={meId} />
        </>
      )}
    />
  );
}
