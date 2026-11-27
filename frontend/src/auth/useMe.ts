import { type QueryClient, useQuery } from "@tanstack/react-query";
import { client } from "../api/client";
import { useChatStore } from "../state/chatStore";

export function dropOtherUsersData(queryClient: QueryClient) {
  queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
  useChatStore.setState(useChatStore.getInitialState());
}

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    queryFn: async () => {
      const { data, error, response } = await client.GET("/api/v1/users/me");
      if (response.status === 401) return null;
      if (error) throw error;
      return data;
    },
  });
}
