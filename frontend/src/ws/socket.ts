import type { QueryClient } from "@tanstack/react-query";
import { accountDeletion, client } from "../api/client";
import type { components } from "../api/schema";
import { type MessagesCache, messagesKey, rereadMessages, resyncMessages } from "../chats/messages";
import { useChatStore } from "../state/chatStore";
import { refreshPresence } from "../state/presenceStore";
import { reportActivity, startActivity, stopActivity } from "./activity";
import { handleServerEvent } from "./events";

let session: { queryClient: QueryClient; userId: number } | null = null;
let socket: WebSocket | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
let attempts = 0;

function endSession() {
  stopSocket();
  if (accountDeletion.pending) return;
  window.location.assign("/login?session=ended");
}

function onOnline() {
  if (timer !== undefined) void retry();
}

function onVisible() {
  if (document.visibilityState === "visible") onOnline();
}

function schedule() {
  useChatStore.getState().setStatus("reconnecting");
  const delay = Math.min(30000, 500 * 2 ** attempts) * (0.5 + Math.random() / 2);
  attempts += 1;
  timer = setTimeout(() => void retry(), delay);
}

function resyncOpenChats(queryClient: QueryClient) {
  queryClient.invalidateQueries({ queryKey: ["chat-list"] });
  queryClient.invalidateQueries({ queryKey: ["invitations"] });
  queryClient.invalidateQueries({ queryKey: ["friend-requests"] });
  queryClient.invalidateQueries({ queryKey: ["user-bans"] });
  for (const query of queryClient.getQueryCache().findAll({ queryKey: ["messages"] })) {
    const chatId = query.queryKey[1] as number;
    if (query.isActive()) {
      const held = queryClient.getQueryData<MessagesCache>(messagesKey(chatId))?.items ?? [];
      resyncMessages(queryClient, chatId)
        .then(() =>
          held.length > 0
            ? rereadMessages(queryClient, chatId, held[0].seq, held[held.length - 1].seq)
            : undefined,
        )
        .catch(() => queryClient.resetQueries({ queryKey: messagesKey(chatId), exact: true }));
    } else {
      queryClient.removeQueries({ queryKey: messagesKey(chatId), exact: true });
    }
  }
  queryClient.invalidateQueries({ queryKey: ["members"] });
}

function connect() {
  if (!session) return;
  const { queryClient, userId } = session;
  const ws = new WebSocket(`${window.location.origin.replace(/^http/, "ws")}/ws`);
  socket = ws;
  ws.onopen = () => {
    attempts = 0;
    useChatStore.getState().setStatus("open");
    reportActivity();
    void refreshPresence();
    resyncOpenChats(queryClient);
  };
  ws.onmessage = (message) => handleServerEvent(queryClient, JSON.parse(message.data), userId);
  ws.onclose = (event) => {
    if (event.code === 4401) endSession();
    else schedule();
  };
}

async function retry() {
  clearTimeout(timer);
  timer = undefined;
  try {
    const { response } = await client.GET("/api/v1/users/me");
    if (!session) return;
    if (response.status === 401) return endSession();
    if (response.ok) return connect();
  } catch {
    if (!session) return;
  }
  schedule();
}

export function startSocket(queryClient: QueryClient, userId: number) {
  if (session) return;
  session = { queryClient, userId };
  attempts = 0;
  useChatStore.getState().setStatus("connecting");
  window.addEventListener("online", onOnline);
  document.addEventListener("visibilitychange", onVisible);
  startActivity(sendFrame);
  connect();
}

export function sendFrame(frame: components["schemas"]["ClientMessage"]) {
  if (socket?.readyState !== WebSocket.OPEN) return;
  socket.send(JSON.stringify(frame));
}

export function sendTyping(chatId: number) {
  sendFrame({ type: "typing", typing: { chat_id: chatId } });
}

export function stopSocket() {
  session = null;
  stopActivity();
  clearTimeout(timer);
  timer = undefined;
  window.removeEventListener("online", onOnline);
  document.removeEventListener("visibilitychange", onVisible);
  if (socket) {
    socket.onopen = socket.onmessage = socket.onclose = null;
    socket.close(1000);
    socket = null;
  }
}
