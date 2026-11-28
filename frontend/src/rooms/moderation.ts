import { useMutation, useQueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";

type Member = components["schemas"]["Member"];

export type RowAction = "make-admin" | "remove-admin" | "ban" | "remove";

export function rowActions(row: Member, viewerId: number, viewerIsOwner: boolean): RowAction[] {
  if (row.role === "owner" || row.user_id === viewerId) return [];
  if (row.role === "admin") return viewerIsOwner ? ["remove-admin", "ban"] : ["remove-admin"];
  return ["make-admin", "ban", "remove"];
}

export function useRoleChange(chatId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, role }: { userId: number; role: "admin" | "member" }) => {
      const { data, error } = await client.PATCH("/api/v1/rooms/{chat_id}/members/{user_id}", {
        params: { path: { chat_id: chatId, user_id: userId } },
        body: { role },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: (updated) =>
      queryClient.setQueryData<Member[]>(["members", chatId], (old) =>
        old?.map((row) => (row.user_id === updated.user_id ? updated : row)),
      ),
  });
}
