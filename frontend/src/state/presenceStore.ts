import { create } from "zustand";
import type { components } from "../api/schema";

type PresenceStatus = components["schemas"]["PresenceStatus"];
type UserPresence = components["schemas"]["UserPresence"];

type PresenceStore = {
  byUser: Record<number, PresenceStatus>;
  apply: (presence: UserPresence) => void;
};

export const usePresenceStore = create<PresenceStore>()((set) => ({
  byUser: {},
  apply: ({ user_id, status }) =>
    set((state) =>
      state.byUser[user_id] === status ? state : { byUser: { ...state.byUser, [user_id]: status } },
    ),
}));
