import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Virtuoso, type VirtuosoHandle } from "react-virtuoso";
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
const AT_BOTTOM_PX = 32;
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
  canDeleteAny,
  onRetry,
  onReply,
  onEdit,
  onDelete,
}: {
  chatId: number;
  cache: MessagesCache;
  meId: number;
  beginning: string;
  canDeleteAny: boolean;
  onRetry: (message: PendingMessage) => void;
  onReply?: (message: Message) => void;
  onEdit?: (message: Message) => void;
  onDelete?: (message: Message) => void;
}) {
  const queryClient = useQueryClient();
  const { items, hasOlder } = cache;
  const pending = useChatStore((state) => state.pending[chatId]) ?? NO_PENDING;
  const arrivals = useChatStore((state) => state.arrivals[chatId]) ?? 0;
  const oldestSeq = items[0]?.seq;
  const list = useRef<VirtuosoHandle>(null);
  const scroller = useRef<HTMLElement | null>(null);

  const [atBottom, setAtBottom] = useState(true);
  const [seen, setSeen] = useState(arrivals);
  if (atBottom && seen !== arrivals) setSeen(arrivals);
  const unseen = atBottom ? 0 : arrivals - seen;

  const followOwnSend = useRef(false);
  const pendingCount = useRef(pending.length);
  if (pending.length > pendingCount.current) followOwnSend.current = true;
  pendingCount.current = pending.length;

  const [anchor, setAnchor] = useState({ seq: oldestSeq, firstIndex: FIRST_INDEX });
  if (oldestSeq !== undefined && oldestSeq !== anchor.seq) {
    const anchorSeq = anchor.seq;
    const prepended =
      anchorSeq === undefined ? 0 : items.findIndex((message) => message.seq >= anchorSeq);
    setAnchor({ seq: oldestSeq, firstIndex: anchor.firstIndex - Math.max(prepended, 0) });
  }

  // Virtuoso compensates prepends but not removals above the viewport, so the drift is measured and undone.
  const heldItems = useRef(items);
  const restore = useRef<{ seq: number; offset: number } | null>(null);
  if (heldItems.current !== items) {
    const seqs = new Set(items.map((message) => message.seq));
    const removed = heldItems.current.some((message) => !seqs.has(message.seq));
    const el = scroller.current;
    if (removed && el && !atBottom) {
      const top = el.getBoundingClientRect().top;
      const row = Array.from(el.querySelectorAll<HTMLElement>("[data-seq]")).find(
        (candidate) =>
          candidate.getBoundingClientRect().top >= top + el.clientHeight / 3 &&
          seqs.has(Number(candidate.dataset.seq)),
      );
      if (row)
        restore.current = {
          seq: Number(row.dataset.seq),
          offset: row.getBoundingClientRect().top - top,
        };
    }
    heldItems.current = items;
  }

  useEffect(() => {
    const target = restore.current;
    if (!target) return;
    restore.current = null;
    requestAnimationFrame(() => {
      const el = scroller.current;
      const row = el?.querySelector(`[data-seq="${target.seq}"]`);
      if (el && row) {
        el.scrollTop +=
          row.getBoundingClientRect().top - el.getBoundingClientRect().top - target.offset;
      }
    });
  });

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
    <div className="relative flex min-h-0 flex-1 flex-col">
      <Virtuoso
        ref={list}
        scrollerRef={(element) => {
          scroller.current = element instanceof HTMLElement ? element : null;
        }}
        style={{ flex: 1 }}
        data={rows}
        context={{ beginning, hasOlder, failed: loadOlder.isError, retry: fetchOlder }}
        startReached={() => {
          if (!loadOlder.isPending && !loadOlder.isError) fetchOlder();
        }}
        firstItemIndex={anchor.firstIndex}
        initialTopMostItemIndex={{ index: "LAST", align: "end" }}
        atBottomThreshold={AT_BOTTOM_PX}
        atBottomStateChange={setAtBottom}
        followOutput={(isAtBottom) => {
          const follow = followOwnSend.current || isAtBottom;
          followOwnSend.current = false;
          return follow ? "auto" : false;
        }}
        alignToBottom
        // Apply measured row heights before paint so a prepended page is corrected in the frame it lands.
        skipAnimationFrameInResizeObserver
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
              onReply={onReply}
              onEdit={onEdit}
              onDelete={onDelete}
              canDeleteAny={canDeleteAny}
            />
          </>
        )}
      />
      {unseen > 0 && (
        <button
          type="button"
          className="absolute bottom-2 left-1/2 -translate-x-1/2 rounded-full border border-line bg-panel px-3 py-1 text-sm shadow"
          onClick={() => list.current?.scrollToIndex({ index: "LAST", align: "end" })}
        >
          {`New messages (${unseen}) ↓`}
        </button>
      )}
    </div>
  );
}
