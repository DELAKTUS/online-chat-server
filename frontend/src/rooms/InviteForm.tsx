import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

export default function InviteForm({ chatId }: { chatId: number }) {
  const [username, setUsername] = useState("");

  const invite = useMutation({
    mutationFn: async (name: string) => {
      const { error } = await client.POST("/api/v1/rooms/{chat_id}/invitations", {
        params: { path: { chat_id: chatId } },
        body: { username: name },
      });
      if (error) throw error;
      return name;
    },
    onSuccess: () => setUsername(""),
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    invite.mutate(username);
  };

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-2">
      <label htmlFor="invite-username" className="flex flex-col gap-1">
        Invite by username
        <input
          id="invite-username"
          value={username}
          maxLength={32}
          onChange={(event) => setUsername(event.target.value.toLowerCase())}
          className="rounded-sm border border-line px-2 py-1"
        />
      </label>
      {invite.isError && <p className="text-red-600">{errorMessage(invite.error)}</p>}
      {invite.isSuccess && <p>Invitation sent to {invite.data}.</p>}
      <button
        type="submit"
        disabled={invite.isPending}
        className="self-start rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50"
      >
        Send invite
      </button>
    </form>
  );
}
