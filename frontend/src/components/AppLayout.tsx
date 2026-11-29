import { useMutation, useQueryClient } from "@tanstack/react-query";
import { DropdownMenu } from "radix-ui";
import { useEffect } from "react";
import { Link, Outlet, useMatch, useNavigate } from "react-router";
import { client } from "../api/client";
import { dropOtherUsersData, useMe } from "../auth/useMe";
import { formatCount } from "../chats/unread";
import { useChats } from "../chats/useChats";
import { useInvitations } from "../chats/useInvitations";
import { useFriendRequests } from "../contacts/friendRequests";
import { startSocket, stopSocket } from "../ws/socket";
import RightPanel from "./RightPanel";
import Sidebar from "./Sidebar";

export default function AppLayout() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { data: me } = useMe();
  const chatMatch = useMatch("/chats/:chatId");
  const { data: chats } = useChats();
  const { data: invitations } = useInvitations();
  const { data: friendRequests } = useFriendRequests();
  const meId = me?.id;
  const incomingRequests =
    friendRequests?.filter((request) => request.recipient_id === meId).length ?? 0;
  const unread = chats?.reduce((sum, chat) => sum + chat.unread_count, 0) ?? 0;
  useEffect(() => {
    if (meId !== undefined) startSocket(queryClient, meId);
  }, [queryClient, meId]);
  useEffect(() => {
    document.title = unread > 0 ? `(${formatCount(unread)}) Chat` : "Chat";
    return () => {
      document.title = "Chat";
    };
  }, [unread]);
  useEffect(() => {
    const cancelFileDrag = (event: DragEvent) => {
      if (event.dataTransfer?.types.includes("Files")) event.preventDefault();
    };
    window.addEventListener("dragover", cancelFileDrag);
    window.addEventListener("drop", cancelFileDrag);
    return () => {
      window.removeEventListener("dragover", cancelFileDrag);
      window.removeEventListener("drop", cancelFileDrag);
    };
  }, []);
  const signOut = useMutation({
    mutationFn: async () => {
      stopSocket();
      const { error } = await client.POST("/api/v1/auth/logout");
      if (error) throw error;
    },
    onSuccess: () => {
      dropOtherUsersData(queryClient);
      queryClient.setQueryData(["me"], null);
      navigate("/login");
    },
    onError: () => {
      if (meId !== undefined) startSocket(queryClient, meId);
    },
  });

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center gap-4 border-b border-line px-4 py-2 text-accent">
        <Link to="/" className="font-semibold">
          ChatLogo
        </Link>
        <nav className="flex flex-1 items-center gap-4">
          <Link to="/public-rooms">Public Rooms</Link>
          <Link to="/private-rooms">
            Private Rooms{invitations?.length ? ` (${invitations.length})` : ""}
          </Link>
          <Link to="/contacts">Contacts{incomingRequests ? ` (${incomingRequests})` : ""}</Link>
          <Link to="/sessions">Sessions</Link>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <button type="button">Profile ▼</button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                align="start"
                className="min-w-40 border border-line bg-white py-1"
              >
                <DropdownMenu.Label className="px-3 py-1 text-sm">
                  {me?.username}
                </DropdownMenu.Label>
                <DropdownMenu.Item
                  className="cursor-pointer px-3 py-1 outline-none data-highlighted:bg-panel"
                  onSelect={() => navigate("/profile")}
                >
                  Change password
                </DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
          {me?.is_admin && <Link to="/admin">Admin</Link>}
        </nav>
        <button type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
          Sign out
        </button>
      </header>
      <div className="flex min-h-0 flex-1">
        <Sidebar />
        <div className="min-w-0 flex-1 overflow-auto">
          <Outlet />
        </div>
        {chatMatch && <RightPanel chatId={Number(chatMatch.params.chatId)} />}
      </div>
    </div>
  );
}
