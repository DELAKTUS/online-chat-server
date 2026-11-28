import { useQuery } from "@tanstack/react-query";
import { client } from "../api/client";

export function useInvitations() {
  return useQuery({
    queryKey: ["invitations"],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/invitations/");
      if (error) throw error;
      return data;
    },
  });
}
