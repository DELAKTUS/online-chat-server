import { useQuery } from "@tanstack/react-query";
import { client } from "../api/client";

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
