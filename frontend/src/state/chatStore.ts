import { create } from "zustand";

export type PendingMessage = {
  client_msg_id: string;
  text: string;
  reply_to_seq: number | null;
  status: "sending" | "failed";
};

type ChatStore = {
  status: "connecting" | "open" | "reconnecting";
  setStatus: (status: ChatStore["status"]) => void;
  revoked: Record<number, string>;
  setRevoked: (chatId: number, notice: string) => void;
  pending: Record<number, PendingMessage[]>;
  addPending: (chatId: number, message: PendingMessage) => void;
  setPendingStatus: (chatId: number, clientMsgId: string, status: PendingMessage["status"]) => void;
  removePending: (chatId: number, clientMsgIds: string[]) => void;
  deleted: Record<number, number[]>;
  markDeleted: (chatId: number, seq: number) => void;
  arrivals: Record<number, number>;
  noteArrival: (chatId: number) => void;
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
  setPendingStatus: (chatId, clientMsgId, status) =>
    set((state) => ({
      pending: {
        ...state.pending,
        [chatId]: (state.pending[chatId] ?? []).map((message) =>
          message.client_msg_id === clientMsgId ? { ...message, status } : message,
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
  arrivals: {},
  noteArrival: (chatId) =>
    set((state) => ({
      arrivals: { ...state.arrivals, [chatId]: (state.arrivals[chatId] ?? 0) + 1 },
    })),
}));
