import { Dialog, Tabs } from "radix-ui";
import { useState } from "react";
import { useMe } from "../auth/useMe";
import { useChats } from "../chats/useChats";
import { useMembers } from "../chats/useMembers";
import AdminsTab from "./AdminsTab";
import BannedUsersTab from "./BannedUsersTab";
import InviteForm from "./InviteForm";
import MembersTab from "./MembersTab";
import SettingsTab from "./SettingsTab";

const TRIGGER = "rounded-sm border border-line px-3 py-1 data-[state=active]:border-accent";

export default function ManageRoomDialog({ chatId }: { chatId: number }) {
  const { data: me } = useMe();
  const room = useChats().data?.find((chat) => chat.chat_id === chatId)?.room;
  const members = useMembers(chatId);
  const [open, setOpen] = useState(false);
  const role = members.data?.find((member) => member.user_id === me?.id)?.role;

  if (!room || !me) return null;

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      {role && role !== "member" && (
        <Dialog.Trigger className="rounded-sm border border-accent px-3 py-1 text-accent">
          Manage room
        </Dialog.Trigger>
      )}
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/30" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-1/4 left-1/2 w-[40rem] -translate-x-1/2 border border-line bg-white p-4"
        >
          <div className="mb-3 flex items-start justify-between">
            <Dialog.Title className="text-lg font-semibold">Manage Room: #{room.name}</Dialog.Title>
            <Dialog.Close aria-label="Close" className="rounded-sm border border-line px-2">
              X
            </Dialog.Close>
          </div>
          {role === "member" ? (
            <p>You are no longer an admin of #{room.name}.</p>
          ) : (
            <Tabs.Root defaultValue="members">
              <Tabs.List className="mb-3 flex gap-2">
                <Tabs.Trigger value="members" className={TRIGGER}>
                  Members
                </Tabs.Trigger>
                <Tabs.Trigger value="admins" className={TRIGGER}>
                  Admins
                </Tabs.Trigger>
                <Tabs.Trigger value="banned" className={TRIGGER}>
                  Banned users
                </Tabs.Trigger>
                <Tabs.Trigger value="invitations" className={TRIGGER}>
                  Invitations
                </Tabs.Trigger>
                {role === "owner" && (
                  <Tabs.Trigger value="settings" className={TRIGGER}>
                    Settings
                  </Tabs.Trigger>
                )}
              </Tabs.List>
              <Tabs.Content value="members">
                <MembersTab
                  chatId={chatId}
                  roomName={room.name}
                  viewerId={me.id}
                  viewerIsOwner={role === "owner"}
                />
              </Tabs.Content>
              <Tabs.Content value="admins">
                <AdminsTab chatId={chatId} viewerId={me.id} viewerIsOwner={role === "owner"} />
              </Tabs.Content>
              <Tabs.Content value="banned">
                <BannedUsersTab chatId={chatId} />
              </Tabs.Content>
              <Tabs.Content value="invitations">
                {room.visibility === "private" ? (
                  <InviteForm chatId={chatId} />
                ) : (
                  <p>Public rooms are joined from the catalog.</p>
                )}
              </Tabs.Content>
              {role === "owner" && (
                <Tabs.Content value="settings">
                  <SettingsTab chatId={chatId} room={room} />
                </Tabs.Content>
              )}
            </Tabs.Root>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
