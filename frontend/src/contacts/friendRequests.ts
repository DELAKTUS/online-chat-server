import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";

type FriendRequest = components["schemas"]["FriendRequest"];

export function useFriendRequests() {
  return useQuery({
    queryKey: ["friend-requests"],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/friend-requests/");
      if (error) throw error;
      return data;
    },
  });
}

export function useRequestActions() {
  const queryClient = useQueryClient();
  const drop = (requestId: number) =>
    queryClient.setQueryData<FriendRequest[]>(["friend-requests"], (old) =>
      old?.filter((request) => request.id !== requestId),
    );

  const accept = useMutation({
    mutationFn: async (requestId: number) => {
      const { error } = await client.POST("/api/v1/friend-requests/{request_id}/accept", {
        params: { path: { request_id: requestId } },
      });
      if (error) throw error;
      return requestId;
    },
    onSuccess: drop,
  });

  const remove = useMutation({
    mutationFn: async (requestId: number) => {
      const { error } = await client.DELETE("/api/v1/friend-requests/{request_id}", {
        params: { path: { request_id: requestId } },
      });
      if (error) throw error;
      return requestId;
    },
    onSuccess: drop,
  });

  return { accept, remove };
}
