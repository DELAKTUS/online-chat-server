import { create } from "zustand";

export type PendingMessage = {
  client_msg_id: string;
  text: string;
  reply_to_seq: number | null;
  attachment_id?: number;
  comment?: string;
  status: "sending" | "failed";
  error?: string;
};

export const TYPING_TTL_MS = 6000;

export type Typist = { user_id: number; username: string; expiresAt: number };

type ChatStore = {
  status: "connecting" | "open" | "reconnecting";
  setStatus: (status: ChatStore["status"]) => void;
  revoked: Record<number, string>;
  setRevoked: (chatId: number, notice: string) => void;
  pending: Record<number, PendingMessage[]>;
  addPending: (chatId: number, message: PendingMessage) => void;
  setPendingStatus: (
    chatId: number,
    clientMsgId: string,
    status: PendingMessage["status"],
    error?: PendingMessage["error"],
  ) => void;
  removePending: (chatId: number, clientMsgIds: string[]) => void;
  deleted: Record<number, number[]>;
  markDeleted: (chatId: number, seq: number) => void;
  openChatId: number | null;
  setOpenChatId: (chatId: number | null) => void;
  arrivals: Record<number, number>;
  noteArrival: (chatId: number) => void;
  typing: Record<number, Typist[]>;
  noteTyping: (chatId: number, userId: number, username: string, now: number) => void;
  clearTyping: (chatId: number, userId: number) => void;
  pruneTyping: (chatId: number, now: number) => void;
};

export const useChatStore = create<ChatStore>()((set) => ({
  status: "connecting",
  setStatus: (status) => set({ status }),
  revoked: {},
  setRevoked: (chatId, notice) =>
    set((state) => ({ revoked: { ...state.revoked, [chatId]: notice } })),
  pending: {},
  addPending: (chatId, message) =>
    set((state) => ({
      pending: { ...state.pending, [chatId]: [...(state.pending[chatId] ?? []), message] },
    })),
  setPendingStatus: (chatId, clientMsgId, status, error) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [chatId]: (state.pending[chatId] ?? []).map((message) =>
          message.client_msg_id === clientMsgId ? { ...message, status, error } : message,
        ),
      },
    })),
  removePending: (chatId, clientMsgIds) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [chatId]: (state.pending[chatId] ?? []).filter(
          (message) => !clientMsgIds.includes(message.client_msg_id),
        ),
      },
    })),
  deleted: {},
  markDeleted: (chatId, seq) =>
    set((state) =>
      state.deleted[chatId]?.includes(seq)
        ? state
        : { deleted: { ...state.deleted, [chatId]: [...(state.deleted[chatId] ?? []), seq] } },
    ),
  openChatId: null,
  setOpenChatId: (chatId) =>
    set(chatId === null ? { openChatId: null, revoked: {} } : { openChatId: chatId }),
  arrivals: {},
  noteArrival: (chatId) =>
    set((state) => ({
      arrivals: { ...state.arrivals, [chatId]: (state.arrivals[chatId] ?? 0) + 1 },
    })),
  typing: {},
  noteTyping: (chatId, userId, username, now) =>
    set((state) => {
      const current = (state.typing[chatId] ?? []).filter((typist) => typist.expiresAt > now);
      const expiresAt = now + TYPING_TTL_MS;
      const next = current.some((typist) => typist.user_id === userId)
        ? current.map((typist) => (typist.user_id === userId ? { ...typist, expiresAt } : typist))
        : [...current, { user_id: userId, username, expiresAt }];
      return { typing: { ...state.typing, [chatId]: next } };
    }),
  clearTyping: (chatId, userId) =>
    set((state) => {
      const current = state.typing[chatId];
      if (!current?.some((typist) => typist.user_id === userId)) return state;
      return {
        typing: {
          ...state.typing,
          [chatId]: current.filter((typist) => typist.user_id !== userId),
        },
      };
    }),
  pruneTyping: (chatId, now) =>
    set((state) => {
      const current = state.typing[chatId];
      const live = current?.filter((typist) => typist.expiresAt > now);
      if (!current || live?.length === current.length) return state;
      return { typing: { ...state.typing, [chatId]: live ?? [] } };
    }),
}));
