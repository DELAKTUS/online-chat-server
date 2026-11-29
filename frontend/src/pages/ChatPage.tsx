import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type DragEvent, useEffect, useState } from "react";
import { Navigate, useParams } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import { useMe } from "../auth/useMe";
import {
  fetchMessagePage,
  HttpError,
  type Message,
  type MessagesCache,
  mergeIntoCache,
  messagesKey,
  PAGE_SIZE,
  patchMessage,
  removeMessage,
  resyncMessages,
} from "../chats/messages";
import { clearUnread } from "../chats/unread";
import { useChats } from "../chats/useChats";
import { useMembers } from "../chats/useMembers";
import { useUpload } from "../chats/useUpload";
import Composer, { type ComposerTarget } from "../components/Composer";
import ConfirmDialog from "../components/ConfirmDialog";
import MessageList from "../components/MessageList";
import { displayName } from "../components/MessageRow";
import PresenceMarker from "../components/PresenceMarker";
import TypingLine from "../components/TypingLine";
import { type PendingMessage, useChatStore } from "../state/chatStore";
import { usePresenceStore } from "../state/presenceStore";
import { sendFrame, sendTyping } from "../ws/socket";

const READ_ONLY_NOTICE = "This conversation is read-only. You can no longer send messages here.";

function newClientMsgId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export default function ChatPage() {
  const chatId = Number(useParams().chatId);
  const queryClient = useQueryClient();
  const { data: me } = useMe();
  const chats = useChats();
  const chat = chats.data?.find((item) => item.chat_id === chatId);
  const room = chat?.room;
  const partner = chat?.partner;
  const readOnly = chat?.kind === "dm" && !chat.can_post;
  const partnerStatus = usePresenceStore((state) => state.byUser[partner?.id ?? 0]) ?? "offline";
  const cursor = chat?.last_read_seq;
  const inList = chat !== undefined;
  const userId = me?.id;
  const viewerRole = useMembers(chatId).data?.find((member) => member.user_id === userId)?.role;
  const canDeleteAny = chat?.kind === "room" && (viewerRole === "owner" || viewerRole === "admin");
  const revokedNotice = useChatStore((state) => state.revoked[chatId]);
  const reconnecting = useChatStore((state) => state.status === "reconnecting");
  const socketOpen = useChatStore((state) => state.status === "open");
  const [visible, setVisible] = useState(document.visibilityState === "visible");

  const upload = useUpload(chatId);
  const [target, setTarget] = useState<ComposerTarget | null>(null);
  const [deleting, setDeleting] = useState<Message | null>(null);
  const [dragDepth, setDragDepth] = useState(0);
  const [targetChatId, setTargetChatId] = useState(chatId);
  if (targetChatId !== chatId) {
    setTargetChatId(chatId);
    setTarget(null);
    setDeleting(null);
  }
  if (readOnly && (target !== null || deleting !== null)) {
    setTarget(null);
    setDeleting(null);
  }

  const remove = useMutation({
    mutationFn: async (seq: number) => {
      const { error } = await client.DELETE("/api/v1/chats/{chat_id}/messages/{seq}", {
        params: { path: { chat_id: chatId, seq } },
      });
      if (error) throw error;
    },
    onSuccess: (_, seq) => {
      removeMessage(queryClient, chatId, seq);
      setDeleting(null);
    },
  });

  const messages = useQuery({
    queryKey: messagesKey(chatId),
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    retry: false,
    queryFn: async () => {
      const page = await fetchMessagePage(chatId, { limit: PAGE_SIZE });
      const newest: MessagesCache = { items: [], hasOlder: page.has_more };
      queryClient.setQueryData(messagesKey(chatId), newest);
      mergeIntoCache(queryClient, chatId, page.items);
      await resyncMessages(queryClient, chatId);
      return queryClient.getQueryData<MessagesCache>(messagesKey(chatId)) ?? newest;
    },
  });

  async function post({
    client_msg_id,
    text,
    reply_to_seq,
    attachment_id,
    comment,
  }: PendingMessage) {
    const { setPendingStatus } = useChatStore.getState();
    try {
      const { data, error, response } = await client.POST("/api/v1/chats/{chat_id}/messages", {
        params: { path: { chat_id: chatId } },
        body: { text, client_msg_id, reply_to_seq, attachment_id, comment },
      });
      if (data) mergeIntoCache(queryClient, chatId, [data]);
      else if (response.status === 409) {
        await resyncMessages(queryClient, chatId);
        useChatStore.getState().removePending(chatId, [client_msg_id]);
      } else setPendingStatus(chatId, client_msg_id, "failed", errorMessage(error));
    } catch {
      setPendingStatus(chatId, client_msg_id, "failed");
    }
  }

  function send(text: string) {
    const message: PendingMessage = {
      client_msg_id: newClientMsgId(),
      text,
      reply_to_seq: target?.seq ?? null,
      status: "sending",
      ...upload.take(),
    };
    useChatStore.getState().addPending(chatId, message);
    setTarget(null);
    void post(message);
  }

  async function save(text: string, comment?: string) {
    if (target?.kind !== "edit") return;
    const { data, error } = await client.PATCH("/api/v1/chats/{chat_id}/messages/{seq}", {
      params: { path: { chat_id: chatId, seq: target.seq } },
      body: comment === undefined ? { text } : { text, comment },
    });
    if (error) throw error;
    patchMessage(queryClient, data);
    setTarget((current) => (current === target ? null : current));
  }

  function retry(message: PendingMessage) {
    useChatStore.getState().setPendingStatus(chatId, message.client_msg_id, "sending");
    void post(message);
  }

  useEffect(() => {
    if (readOnly && upload.pending) upload.discard();
  }, [readOnly, upload]);

  useEffect(() => {
    const onChange = () => setVisible(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", onChange);
    return () => document.removeEventListener("visibilitychange", onChange);
  }, []);

  useEffect(() => {
    useChatStore.getState().setOpenChatId(chatId);
    return () => useChatStore.getState().setOpenChatId(null);
  }, [chatId]);

  const newestSeq = messages.data?.items.at(-1)?.seq;
  useEffect(() => {
    if (!visible || !socketOpen || newestSeq === undefined || cursor === undefined) return;
    if (newestSeq <= cursor) return;
    clearUnread(queryClient, chatId, newestSeq);
    sendFrame({ type: "read", read: { chat_id: chatId, seq: newestSeq } });
  }, [queryClient, chatId, newestSeq, cursor, visible, socketOpen]);

  useEffect(() => {
    if (userId !== undefined && inList) localStorage.setItem(`lastChat:${userId}`, String(chatId));
  }, [userId, chatId, inList]);

  const dropActive =
    messages.data !== undefined && me !== undefined && target?.kind !== "edit" && !readOnly;
  const isFileDrag = (event: DragEvent) => dropActive && event.dataTransfer.types.includes("Files");

  const lostAccess =
    (messages.error instanceof HttpError && [403, 404].includes(messages.error.status)) ||
    (chats.isSuccess && !chats.isFetching && !inList);
  if (lostAccess) {
    return (
      <Navigate
        to="/public-rooms"
        replace
        state={{ notice: revokedNotice ?? "You no longer have access to this room" }}
      />
    );
  }

  return (
    <section
      aria-label="Chat"
      className="relative flex h-full flex-col"
      onDragEnter={(event) => {
        if (!isFileDrag(event)) return;
        event.preventDefault();
        setDragDepth((depth) => depth + 1);
      }}
      onDragOver={(event) => {
        if (isFileDrag(event)) event.preventDefault();
      }}
      onDragLeave={(event) => {
        if (isFileDrag(event)) setDragDepth((depth) => depth - 1);
      }}
      onDrop={(event) => {
        if (!isFileDrag(event)) return;
        event.preventDefault();
        setDragDepth(0);
        upload.attachFiles(Array.from(event.dataTransfer.files));
      }}
    >
      {dropActive && dragDepth > 0 && (
        <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center border-2 border-dashed border-line bg-white/70">
          Drop file to attach
        </div>
      )}
      {room && (
        <header className="border-b border-line px-3 py-2">
          <h1 className="font-semibold"># {room.name}</h1>
          {room.description && <p>{`"${room.description}"`}</p>}
        </header>
      )}
      {chat?.kind === "dm" && (
        <header className="border-b border-line px-3 py-2">
          <h1 className="font-semibold">
            {chat.can_post && partner ? (
              <PresenceMarker name={`@${partner.username}`} status={partnerStatus} />
            ) : partner ? (
              `@${partner.username} (read-only)`
            ) : (
              "deleted user (read-only)"
            )}
          </h1>
        </header>
      )}
      {messages.isError && <p className="px-3 py-2 text-red-600">{errorMessage(messages.error)}</p>}
      {messages.data && me && (
        <>
          <MessageList
            key={chatId}
            chatId={chatId}
            cache={messages.data}
            meId={me.id}
            beginning={room ? `Beginning of #${room.name}` : "Beginning of conversation"}
            onRetry={retry}
            canDeleteAny={canDeleteAny}
            {...(readOnly
              ? {}
              : {
                  onDelete: (original: Message) => {
                    remove.reset();
                    setDeleting(original);
                  },
                  onEdit: (original: Message) =>
                    setTarget({
                      kind: "edit",
                      seq: original.seq,
                      text: original.text,
                      attachment: original.attachment,
                    }),
                  onReply: (original: Message) =>
                    setTarget({
                      kind: "reply",
                      seq: original.seq,
                      name: displayName(original.author_id, original.author, me.id),
                    }),
                })}
          />
          <ConfirmDialog
            open={deleting !== null}
            onOpenChange={() => {
              setDeleting(null);
              remove.reset();
            }}
            title={
              deleting === null || deleting.author_id === me.id
                ? "Delete message?"
                : `Delete ${displayName(deleting.author_id, deleting.author, me.id)}'s message?`
            }
            action="Delete"
            onConfirm={() => deleting !== null && remove.mutate(deleting.seq)}
            pending={remove.isPending}
            error={remove.isError ? errorMessage(remove.error) : null}
          />
          <TypingLine chatId={chatId} />
          {reconnecting && (
            <p role="status" className="border-t border-line bg-panel px-3 py-1 text-sm">
              Reconnecting…
            </p>
          )}
          {readOnly ? (
            <p className="border-t border-line px-3 py-2">{READ_ONLY_NOTICE}</p>
          ) : (
            <Composer
              key={`composer-${chatId}`}
              onSend={send}
              onSave={save}
              upload={upload}
              target={target}
              onCancelTarget={() => setTarget(null)}
              onTyping={() => sendTyping(chatId)}
            />
          )}
        </>
      )}
    </section>
  );
}
