import { useMutation } from "@tanstack/react-query";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import ConfirmDialog from "../components/ConfirmDialog";

export default function BanUserDialog({
  username,
  onClose,
}: {
  username: string | null;
  onClose: () => void;
}) {
  const ban = useMutation({
    mutationFn: async (name: string) => {
      const { error } = await client.POST("/api/v1/user-bans/", { body: { username: name } });
      if (error) throw error;
    },
    onSuccess: onClose,
  });

  return (
    <ConfirmDialog
      open={username !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
          ban.reset();
        }
      }}
      title={`Ban ${username}?`}
      description={`${username} will no longer be able to message you, send you friend requests or invite you to rooms. Your friendship ends and your conversation becomes read-only. Unbanning does not restore the friendship.`}
      action="Ban user"
      onConfirm={() => username !== null && ban.mutate(username)}
      pending={ban.isPending}
      error={ban.isError ? errorMessage(ban.error) : null}
    />
  );
}
