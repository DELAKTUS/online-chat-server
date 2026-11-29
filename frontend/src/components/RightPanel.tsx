import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { Virtuoso } from "react-virtuoso";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { dropChat, useChats } from "../chats/useChats";
import { byUsername, STATUS_RANK, useMembers } from "../chats/useMembers";
import InviteForm from "../rooms/InviteForm";
import ManageRoomDialog from "../rooms/ManageRoomDialog";
import { usePresenceStore } from "../state/presenceStore";
import ConfirmDialog from "./ConfirmDialog";
import MemberMenu from "./MemberMenu";
import PresenceMarker from "./PresenceMarker";

type Member = components["schemas"]["Member"];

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
      dropChat(queryClient, chatId);
      navigate("/public-rooms", { state: { notice: `You left #${name}` } });
    },
  });

  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        leave.reset();
      }}
      title={`Leave #${name}?`}
      action="Leave room"
      onConfirm={() => leave.mutate()}
      pending={leave.isPending}
      error={leave.isError ? errorMessage(leave.error) : null}
      trigger={
        <button
          type="button"
          className="mt-2 rounded-sm border border-accent px-3 py-1 text-accent"
        >
          Leave room
        </button>
      }
    />
  );
}

function InviteUser({ chatId }: { chatId: number }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger className="rounded-sm border border-accent px-3 py-1 text-accent">
        Invite user
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/30" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"
        >
          <div className="mb-3 flex items-start justify-between">
            <Dialog.Title className="text-lg font-semibold">Invite user</Dialog.Title>
            <Dialog.Close aria-label="Close" className="rounded-sm border border-line px-2">
              X
            </Dialog.Close>
          </div>
          <InviteForm chatId={chatId} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export default function RightPanel({ chatId }: { chatId: number }) {
  const { data: me } = useMe();
  const chat = useChats().data?.find((item) => item.chat_id === chatId);
  const room = chat?.room;
  const members = useMembers(chatId);

  const statuses = usePresenceStore((state) => state.byUser);
  const statusOf = (userId: number) => statuses[userId] ?? "offline";
  const sorted = useMemo(() => {
    const rank = (member: Member) => STATUS_RANK[statuses[member.user_id] ?? "offline"];
    return [...(members.data ?? [])].sort(
      (a, b) => rank(a) - rank(b) || byUsername(a, b) || a.user_id - b.user_id,
    );
  }, [members.data, statuses]);
  const admins = sorted.filter((member) => member.role !== "member");

  if (chat?.kind === "dm") {
    return (
      <aside className="flex w-60 shrink-0 flex-col gap-3 border-l border-line bg-panel p-3">
        <section>
          <h2 className="font-semibold">Members (2)</h2>
          <ul aria-label="Members">
            {members.data?.map((member) => (
              <li key={member.user_id}>
                {member.user_id === chat.partner_id && !chat.can_post ? (
                  member.username
                ) : (
                  <PresenceMarker name={member.username} status={statusOf(member.user_id)} />
                )}
              </li>
            ))}
            {!chat.partner && <li>deleted user</li>}
          </ul>
        </section>
      </aside>
    );
  }

  return (
    <aside className="flex w-60 shrink-0 flex-col gap-3 border-l border-line bg-panel p-3">
      <section>
        <h2 className="font-semibold">Room info</h2>
        {room && (
          <>
            <p>{room.visibility === "public" ? "Public room" : "Private room"}</p>
            <p>
              Owner: <PresenceMarker name={room.owner.username} status={statusOf(room.owner.id)} />
            </p>
          </>
        )}
      </section>
      <ManageRoomDialog chatId={chatId} />
      {room?.visibility === "private" && <InviteUser chatId={chatId} />}
      <section>
        <h2 className="font-semibold">Admins</h2>
        <ul aria-label="Admins">
          {admins.map((member) => (
            <li key={member.user_id}>
              <PresenceMarker name={member.username} status={statusOf(member.user_id)} />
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
          itemContent={(_, member) => {
            const marker = (
              <PresenceMarker name={member.username} status={statusOf(member.user_id)} />
            );
            return me && member.user_id !== me.id ? (
              <MemberMenu username={member.username}>{marker}</MemberMenu>
            ) : (
              marker
            );
          }}
        />
      </section>
      {room &&
        me &&
        (room.owner_id === me.id ? (
          <p>You own this room and cannot leave it.</p>
        ) : (
          <LeaveRoom chatId={chatId} name={room.name} />
        ))}
    </aside>
  );
}
