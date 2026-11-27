import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertDialog } from "radix-ui";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { Virtuoso } from "react-virtuoso";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { messagesKey } from "../chats/messages";
import { useChats } from "../chats/useChats";

type Member = components["schemas"]["Member"];

const byUsername = (a: Member, b: Member) =>
  a.username.localeCompare(b.username, undefined, { sensitivity: "base" });

const MemberRow = ({ member }: { member: Member }) => (
  <div className="flex gap-1">
    <span className="w-3" aria-hidden="true" />
    {member.username}
  </div>
);

function LeaveRoom({ chatId, name }: { chatId: number; name: string }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const leave = useMutation({
    mutationFn: async () => {
      const { error } = await client.POST("/api/v1/rooms/{chat_id}/leave", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
    },
    onSuccess: () => {
      queryClient.setQueryData<components["schemas"]["ChatListItem"][]>(["chat-list"], (items) =>
        items?.filter((chat) => chat.chat_id !== chatId),
      );
      queryClient.removeQueries({ queryKey: messagesKey(chatId) });
      queryClient.removeQueries({ queryKey: ["members", chatId] });
      navigate("/public-rooms", { state: { notice: `You left #${name}` } });
    },
  });

  return (
    <AlertDialog.Root
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        leave.reset();
      }}
    >
      <AlertDialog.Trigger className="mt-2 rounded-sm border border-accent px-3 py-1 text-accent">
        Leave room
      </AlertDialog.Trigger>
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="fixed inset-0 bg-black/30" />
        <AlertDialog.Content
          aria-describedby={undefined}
          className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"
        >
          <AlertDialog.Title className="mb-3 text-lg font-semibold">
            Leave #{name}?
          </AlertDialog.Title>
          {leave.isError && <p className="mb-3 text-red-600">{errorMessage(leave.error)}</p>}
          <div className="flex justify-end gap-2">
            <AlertDialog.Cancel className="rounded-sm border border-line px-3 py-1">
              Cancel
            </AlertDialog.Cancel>
            <button
              type="button"
              disabled={leave.isPending}
              onClick={() => leave.mutate()}
              className="rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50"
            >
              Leave room
            </button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}

export default function RightPanel({ chatId }: { chatId: number }) {
  const { data: me } = useMe();
  const room = useChats().data?.find((chat) => chat.chat_id === chatId)?.room;
  const members = useQuery({
    queryKey: ["members", chatId],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/chats/{chat_id}/members", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return data;
    },
  });

  const sorted = useMemo(() => [...(members.data ?? [])].sort(byUsername), [members.data]);
  const admins = sorted.filter((member) => member.role !== "member");

  return (
    <aside className="flex w-60 shrink-0 flex-col gap-3 border-l border-line bg-panel p-3">
      <section>
        <h2 className="font-semibold">Room info</h2>
        {room && (
          <>
            <p>{room.visibility === "public" ? "Public room" : "Private room"}</p>
            <p>Owner: {room.owner.username}</p>
            {me &&
              (room.owner_id === me.id ? (
                <p>You own this room and cannot leave it.</p>
              ) : (
                <LeaveRoom chatId={chatId} name={room.name} />
              ))}
          </>
        )}
      </section>
      <section>
        <h2 className="font-semibold">Admins</h2>
        <ul aria-label="Admins">
          {admins.map((member) => (
            <li key={member.user_id}>
              <MemberRow member={member} />
            </li>
          ))}
        </ul>
      </section>
      <section className="flex min-h-0 flex-1 flex-col">
        <h2 className="font-semibold">Members ({sorted.length})</h2>
        <Virtuoso
          data-testid="members-list"
          style={{ flex: 1 }}
          data={sorted}
          computeItemKey={(_, member) => member.user_id}
          itemContent={(_, member) => <MemberRow member={member} />}
        />
      </section>
    </aside>
  );
}
