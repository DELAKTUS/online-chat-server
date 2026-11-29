import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";

const FIELD = "rounded-sm border border-line px-2 py-1";

export default function CreateRoomDialog() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [visibility, setVisibility] = useState<"public" | "private">("public");

  const create = useMutation({
    mutationFn: async () => {
      const { data, error } = await client.POST("/api/v1/rooms/", {
        body: { name, description, visibility },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: (room) => {
      queryClient.setQueryData<components["schemas"]["ChatListItem"][]>(
        ["chat-list"],
        (items) =>
          items && [
            ...items,
            {
              chat_id: room.chat_id,
              kind: "room",
              room,
              partner_id: null,
              partner: null,
              can_post: true,
              last_read_seq: 0,
              unread_count: 0,
            },
          ],
      );
      setOpen(false);
      setName("");
      setDescription("");
      setVisibility("public");
      navigate(`/chats/${room.chat_id}`);
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    create.mutate();
  };

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        create.reset();
      }}
    >
      <Dialog.Trigger className="rounded-sm border border-accent px-3 py-1 text-accent">
        Create room
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/30" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"
        >
          <Dialog.Title className="mb-3 text-lg font-semibold">Create room</Dialog.Title>
          <form onSubmit={onSubmit} className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <label htmlFor="room-name" className="flex flex-col gap-1">
                Name
                <input
                  id="room-name"
                  value={name}
                  maxLength={32}
                  onChange={(event) => setName(event.target.value.toLowerCase())}
                  className={FIELD}
                />
              </label>
              {create.isError && <p className="text-red-600">{errorMessage(create.error)}</p>}
            </div>
            <label htmlFor="room-description" className="flex flex-col gap-1">
              Description
              <input
                id="room-description"
                value={description}
                maxLength={200}
                onChange={(event) => setDescription(event.target.value)}
                className={FIELD}
              />
            </label>
            <fieldset className="flex gap-4">
              <legend className="mb-1">Visibility</legend>
              {(["public", "private"] as const).map((option) => (
                <label key={option} className="flex items-center gap-1">
                  <input
                    type="radio"
                    name="visibility"
                    checked={visibility === option}
                    onChange={() => setVisibility(option)}
                  />
                  {option === "public" ? "Public" : "Private"}
                </label>
              ))}
            </fieldset>
            <button
              type="submit"
              disabled={create.isPending}
              className="rounded-sm bg-accent px-3 py-2 text-white disabled:opacity-50"
            >
              Create room
            </button>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
