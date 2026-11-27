import { Navigate } from "react-router";
import { useMe } from "../auth/useMe";
import { sortedRooms, useChats } from "../chats/useChats";

export default function LandingRedirect() {
  const { data: me } = useMe();
  const { data: chats, isPending } = useChats();
  if (!me || isPending) return null;

  const list = chats ?? [];
  const stored = Number(localStorage.getItem(`lastChat:${me.id}`));
  const target =
    list.find((chat) => chat.chat_id === stored) ??
    sortedRooms(list, "public")[0] ??
    sortedRooms(list, "private")[0];

  return <Navigate to={target ? `/chats/${target.chat_id}` : "/public-rooms"} replace />;
}
