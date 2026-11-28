import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import { sortedRooms, useChats } from "../chats/useChats";
import { useInvitations } from "../chats/useInvitations";
import { DATE_TIME } from "../dates";

type Invitation = components["schemas"]["Invitation"];

export default function PrivateRoomsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: invitations } = useInvitations();
  const { data: chats } = useChats();

  const removeInvitation = (chatId: number) =>
    queryClient.setQueryData<Invitation[]>(["invitations"], (old) =>
      old?.filter((item) => item.chat_id !== chatId),
    );

  const accept = useMutation({
    mutationFn: async (chatId: number) => {
      const { error } = await client.POST("/api/v1/invitations/{chat_id}/accept", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return chatId;
    },
    onSuccess: (chatId) => {
      removeInvitation(chatId);
      queryClient.invalidateQueries({ queryKey: ["chat-list"] });
      navigate(`/chats/${chatId}`);
    },
  });

  const decline = useMutation({
    mutationFn: async (chatId: number) => {
      const { error } = await client.DELETE("/api/v1/invitations/{chat_id}", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return chatId;
    },
    onSuccess: removeInvitation,
  });

  const rooms = sortedRooms(chats ?? [], "private");
  const busy = accept.isPending || decline.isPending;

  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Private Rooms</h1>
      <h2 className="mb-2 font-semibold">Pending invitations</h2>
      {invitations?.length === 0 && <p>No pending invitations</p>}
      <ul className="mb-6">
        {invitations?.map((invitation) => {
          const refusal = [accept, decline].find(
            (action) => action.isError && action.variables === invitation.chat_id,
          );
          return (
            <li key={invitation.chat_id} className="border-b border-gray-200 py-2">
              <div className="flex items-center justify-between gap-4">
                <p className="min-w-0">
                  {`#${invitation.room.name}, invited by ${invitation.inviter.username}, ${DATE_TIME.format(new Date(invitation.created_at))}`}
                </p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => accept.mutate(invitation.chat_id)}
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => decline.mutate(invitation.chat_id)}
                  >
                    Decline
                  </button>
                </div>
              </div>
              {refusal && <p className="text-red-600">{errorMessage(refusal.error)}</p>}
            </li>
          );
        })}
      </ul>
      <h2 className="mb-2 font-semibold">Your private rooms</h2>
      {chats && rooms.length === 0 && <p>No private rooms</p>}
      <ul>
        {rooms.map((chat) => (
          <li
            key={chat.chat_id}
            className="flex items-center justify-between gap-4 border-b border-gray-200 py-2"
          >
            <p className="min-w-0 font-semibold"># {chat.room.name}</p>
            <Link to={`/chats/${chat.chat_id}`}>Open</Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
