import { useQuery } from "@tanstack/react-query";
import { client } from "../api/client";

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
