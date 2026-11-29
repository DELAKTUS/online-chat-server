import { useMutation } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import { useFriendRequests, useRequestActions } from "./friendRequests";

export default function FriendRequestForm({ username }: { username?: string }) {
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const { data: requests } = useFriendRequests();
  const { accept, remove } = useRequestActions();

  const send = useMutation({
    mutationFn: async (body: { username: string; text: string | null }) => {
      const { error } = await client.POST("/api/v1/friend-requests/", { body });
      if (error) throw error;
      return body.username;
    },
    onSuccess: () => {
      setName("");
      setText("");
    },
  });

  const crossing = send.isError
    ? requests?.find((request) => request.sender.username === send.variables.username)
    : undefined;
  const refusal = [accept, remove].find((action) => action.isError);

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    send.mutate({ username: username ?? name, text: text || null });
  };

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-2">
      {username === undefined && (
        <label htmlFor="friend-request-username" className="flex flex-col gap-1">
          Add friend by username
          <input
            id="friend-request-username"
            value={name}
            maxLength={32}
            onChange={(event) => setName(event.target.value.toLowerCase())}
            className="rounded-sm border border-line px-2 py-1"
          />
        </label>
      )}
      <label htmlFor="friend-request-text" className="flex flex-col gap-1">
        Message (optional)
        <textarea
          id="friend-request-text"
          value={text}
          maxLength={500}
          onChange={(event) => setText(event.target.value)}
          className="rounded-sm border border-line px-2 py-1"
        />
      </label>
      {send.isError && <p className="text-red-600">{errorMessage(send.error)}</p>}
      {crossing && (
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => accept.mutate(crossing.id, { onSuccess: send.reset })}
          >
            Accept
          </button>
          <button
            type="button"
            onClick={() => remove.mutate(crossing.id, { onSuccess: send.reset })}
          >
            Decline
          </button>
        </div>
      )}
      {crossing && refusal && <p className="text-red-600">{errorMessage(refusal.error)}</p>}
      {send.isSuccess && <p>Friend request sent to {send.data}</p>}
      <button
        type="submit"
        disabled={send.isPending}
        className="self-start rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50"
      >
        Send request
      </button>
    </form>
  );
}
