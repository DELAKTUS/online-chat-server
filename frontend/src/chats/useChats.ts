import { useQuery } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";

export function sortedRooms(
  chats: components["schemas"]["ChatListItem"][],
  visibility: "public" | "private",
) {
  return chats
    .filter((chat) => chat.kind === "room" && chat.room.visibility === visibility)
    .sort((a, b) => a.room.name.localeCompare(b.room.name, undefined, { sensitivity: "base" }));
}

export function useChats() {
  return useQuery({
    queryKey: ["chat-list"],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/chats/");
      if (error) throw error;
      return data;
    },
  });
}
