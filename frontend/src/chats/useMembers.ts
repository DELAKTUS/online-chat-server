import { useQuery } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";

export const byUsername = (
  a: components["schemas"]["Member"],
  b: components["schemas"]["Member"],
) => a.username.localeCompare(b.username, undefined, { sensitivity: "base" });

export const STATUS_RANK = { online: 0, afk: 1, offline: 2 } as const;

export function useMembers(chatId: number) {
  return useQuery({
    queryKey: ["members", chatId],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/chats/{chat_id}/members", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return data;
    },
  });
}
