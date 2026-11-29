import { useState } from "react";
import { useNavigate } from "react-router";
import { errorMessage } from "../api/errors";
import { useMe } from "../auth/useMe";
import { sortedDialogs, useChats } from "../chats/useChats";
import PresenceMarker from "../components/PresenceMarker";
import BanUserDialog from "../contacts/BanUserDialog";
import FriendRequestForm from "../contacts/FriendRequestForm";
import { useFriendRequests, useRequestActions } from "../contacts/friendRequests";
import RemoveFriendDialog from "../contacts/RemoveFriendDialog";
import { usePresenceStore } from "../state/presenceStore";

export default function ContactsPage() {
  const { data: me } = useMe();
  const { data: requests } = useFriendRequests();
  const { data: chats } = useChats();
  const presence = usePresenceStore((state) => state.byUser);
  const navigate = useNavigate();
  const [banTarget, setBanTarget] = useState<string | null>(null);
  const [removeTarget, setRemoveTarget] = useState<{ id: number; username: string } | null>(null);
  const { accept, remove } = useRequestActions();

  const friends = chats
    ? sortedDialogs(chats).flatMap((chat) =>
        chat.can_post && chat.partner ? [{ chat, partner: chat.partner }] : [],
      )
    : undefined;

  const incoming = requests?.filter((request) => request.recipient_id === me?.id);
  const outgoing = requests?.filter((request) => request.sender_id === me?.id);
  const busy = accept.isPending || remove.isPending;
  const refusalFor = (requestId: number) =>
    [accept, remove].find((action) => action.isError && action.variables === requestId);

  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Contacts</h1>
      <div className="mb-6">
        <FriendRequestForm />
      </div>
      <h2 className="mb-2 font-semibold">Friends</h2>
      {friends?.length === 0 && <p>No friends yet</p>}
      <ul className="mb-6">
        {friends?.map(({ chat, partner }) => (
          <li
            key={chat.chat_id}
            className="flex items-center justify-between gap-4 border-b border-gray-200 py-2"
          >
            <PresenceMarker name={partner.username} status={presence[partner.id] ?? "offline"} />
            <div className="flex gap-2">
              <button type="button" onClick={() => navigate(`/chats/${chat.chat_id}`)}>
                Message
              </button>
              <button type="button" onClick={() => setRemoveTarget(partner)}>
                Remove friend
              </button>
              <button type="button" onClick={() => setBanTarget(partner.username)}>
                Ban user
              </button>
            </div>
          </li>
        ))}
      </ul>
      <h2 className="mb-2 font-semibold">Incoming requests</h2>
      {incoming?.length === 0 && <p>No incoming requests</p>}
      <ul className="mb-6">
        {incoming?.map((request) => {
          const refusal = refusalFor(request.id);
          return (
            <li key={request.id} className="border-b border-gray-200 py-2">
              <div className="flex items-center justify-between gap-4">
                <p className="min-w-0 break-words">
                  {request.text
                    ? `${request.sender.username}: ${request.text}`
                    : request.sender.username}
                </p>
                <div className="flex gap-2">
                  <button type="button" disabled={busy} onClick={() => accept.mutate(request.id)}>
                    Accept
                  </button>
                  <button type="button" disabled={busy} onClick={() => remove.mutate(request.id)}>
                    Decline
                  </button>
                  <button type="button" onClick={() => setBanTarget(request.sender.username)}>
                    Ban user
                  </button>
                </div>
              </div>
              {refusal && <p className="text-red-600">{errorMessage(refusal.error)}</p>}
            </li>
          );
        })}
      </ul>
      <h2 className="mb-2 font-semibold">Outgoing requests</h2>
      {outgoing?.length === 0 && <p>No outgoing requests</p>}
      <ul>
        {outgoing?.map((request) => {
          const refusal = refusalFor(request.id);
          return (
            <li key={request.id} className="border-b border-gray-200 py-2">
              <div className="flex items-center justify-between gap-4">
                <p className="min-w-0 break-words">
                  {request.text
                    ? `${request.recipient.username}: ${request.text}`
                    : request.recipient.username}
                </p>
                <button type="button" disabled={busy} onClick={() => remove.mutate(request.id)}>
                  Cancel request
                </button>
              </div>
              {refusal && <p className="text-red-600">{errorMessage(refusal.error)}</p>}
            </li>
          );
        })}
      </ul>
      <BanUserDialog username={banTarget} onClose={() => setBanTarget(null)} />
      <RemoveFriendDialog friend={removeTarget} onClose={() => setRemoveTarget(null)} />
    </main>
  );
}
