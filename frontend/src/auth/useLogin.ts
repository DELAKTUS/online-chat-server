import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { client } from "../api/client";
import type { components } from "../api/schema";
import { dropOtherUsersData } from "./useMe";

export function useLogin() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: async (body: components["schemas"]["LoginRequest"]) => {
      const { data, error } = await client.POST("/api/v1/auth/login", { body });
      if (error) throw error;
      return data;
    },
    onSuccess: (user) => {
      dropOtherUsersData(queryClient);
      queryClient.setQueryData(["me"], user);
      navigate("/");
    },
  });
}
