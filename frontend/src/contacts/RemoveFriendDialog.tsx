import { useMutation } from "@tanstack/react-query";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import ConfirmDialog from "../components/ConfirmDialog";

export default function RemoveFriendDialog({
  friend,
  onClose,
}: {
  friend: { id: number; username: string } | null;
  onClose: () => void;
}) {
  const remove = useMutation({
    mutationFn: async (userId: number) => {
      const { error } = await client.DELETE("/api/v1/friends/{user_id}", {
        params: { path: { user_id: userId } },
      });
      if (error) throw error;
    },
    onSuccess: onClose,
  });

  return (
    <ConfirmDialog
      open={friend !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
          remove.reset();
        }
      }}
      title={`Remove ${friend?.username} from friends?`}
      description={`Your conversation with ${friend?.username} becomes read-only. You can send a new friend request later.`}
      action="Remove friend"
      onConfirm={() => friend && remove.mutate(friend.id)}
      pending={remove.isPending}
      error={remove.isError ? errorMessage(remove.error) : null}
    />
  );
}
