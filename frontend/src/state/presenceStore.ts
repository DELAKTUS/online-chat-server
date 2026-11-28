import { create } from "zustand";
import { client } from "../api/client";
import type { components } from "../api/schema";

type PresenceStatus = components["schemas"]["PresenceStatus"];
type UserPresence = components["schemas"]["UserPresence"];

type PresenceStore = {
  byUser: Record<number, PresenceStatus>;
  apply: (presence: UserPresence) => void;
  replace: (entries: Record<number, PresenceStatus>) => void;
};

const buffers = new Set<UserPresence[]>();

export const usePresenceStore = create<PresenceStore>()((set) => ({
  byUser: {},
  apply: (presence) => {
    for (const buffer of buffers) buffer.push(presence);
    set((state) =>
      state.byUser[presence.user_id] === presence.status
        ? state
        : { byUser: { ...state.byUser, [presence.user_id]: presence.status } },
    );
  },
  replace: (byUser) => set({ byUser }),
}));

export async function refreshPresence() {
  const buffer: UserPresence[] = [];
  buffers.add(buffer);
  const { data } = await client.GET("/api/v1/presence/").catch(() => ({ data: undefined }));
  buffers.delete(buffer);
  if (data) {
    usePresenceStore
      .getState()
      .replace(Object.fromEntries([...data, ...buffer].map((p) => [p.user_id, p.status])));
  }
}
