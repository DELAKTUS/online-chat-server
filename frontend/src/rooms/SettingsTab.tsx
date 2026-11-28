import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import { dropChat } from "../chats/useChats";
import ConfirmDialog from "../components/ConfirmDialog";

type Room = components["schemas"]["Room"];

const FIELD = "rounded-sm border border-line px-2 py-1";

export default function SettingsTab({ chatId, room }: { chatId: number; room: Room }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [name, setName] = useState(room.name);
  const [description, setDescription] = useState(room.description);
  const [visibility, setVisibility] = useState(room.visibility);
  const [confirming, setConfirming] = useState(false);

  const save = useMutation({
    mutationFn: async () => {
      const { data, error } = await client.PUT("/api/v1/rooms/{chat_id}", {
        params: { path: { chat_id: chatId } },
        body: { name, description, visibility },
      });
      if (error) throw error;
      return data;
    },
    onSuccess: (updated) =>
      queryClient.setQueryData<components["schemas"]["ChatListItem"][]>(["chat-list"], (items) =>
        items?.map((chat) => (chat.chat_id === chatId ? { ...chat, room: updated } : chat)),
      ),
  });

  const remove = useMutation({
    mutationFn: async () => {
      const { error } = await client.DELETE("/api/v1/rooms/{chat_id}", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      dropChat(queryClient, chatId);
      navigate("/public-rooms", { state: { notice: `You deleted #${room.name}.` } });
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };

  return (
    <div className="flex flex-col gap-3">
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <label htmlFor="settings-name" className="flex flex-col gap-1">
          Room name
          <input
            id="settings-name"
            value={name}
            maxLength={32}
            onChange={(event) => {
              save.reset();
              setName(event.target.value.toLowerCase());
            }}
            className={FIELD}
          />
        </label>
        <label htmlFor="settings-description" className="flex flex-col gap-1">
          Description
          <input
            id="settings-description"
            value={description}
            maxLength={200}
            onChange={(event) => {
              save.reset();
              setDescription(event.target.value);
            }}
            className={FIELD}
          />
        </label>
        <fieldset className="flex gap-4">
          <legend className="mb-1">Visibility</legend>
          {(["public", "private"] as const).map((option) => (
            <label key={option} className="flex items-center gap-1">
              <input
                type="radio"
                name="settings-visibility"
                checked={visibility === option}
                onChange={() => {
                  save.reset();
                  setVisibility(option);
                }}
              />
              {option === "public" ? "Public" : "Private"}
            </label>
          ))}
        </fieldset>
        <button
          type="submit"
          disabled={save.isPending}
          className="self-start rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50"
        >
          Save changes
        </button>
        {save.isSuccess && <p>Changes saved.</p>}
        {save.isError && <p className="text-red-600">{errorMessage(save.error)}</p>}
      </form>
      <ConfirmDialog
        open={confirming}
        onOpenChange={(next) => {
          setConfirming(next);
          remove.reset();
        }}
        title={`Delete #${room.name}?`}
        description="All messages, files and images in this room will be deleted permanently."
        action="Delete room"
        onConfirm={() => remove.mutate()}
        pending={remove.isPending}
        error={remove.isError ? errorMessage(remove.error) : null}
        trigger={
          <button
            type="button"
            className="self-start rounded-sm border border-red-600 px-3 py-1 text-red-600"
          >
            Delete room
          </button>
        }
      />
    </div>
  );
}
