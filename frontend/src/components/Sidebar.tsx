import { Accordion, DropdownMenu } from "radix-ui";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { NavLink, useMatch } from "react-router";
import { formatCount } from "../chats/unread";
import { type RoomChat, sortedDialogs, sortedRooms, useChats } from "../chats/useChats";
import BanUserDialog from "../contacts/BanUserDialog";
import RemoveFriendDialog from "../contacts/RemoveFriendDialog";
import { usePresenceStore } from "../state/presenceStore";
import CreateRoomDialog from "./CreateRoomDialog";
import PresenceMarker from "./PresenceMarker";

type Group = "public" | "private";

const GROUPS: { id: Group; title: string; empty: string }[] = [
  { id: "public", title: "Public Rooms", empty: "No public rooms" },
  { id: "private", title: "Private Rooms", empty: "No private rooms" },
];

function ChatLink({
  chat,
  children,
}: {
  chat: { chat_id: number; unread_count: number };
  children: ReactNode;
}) {
  return (
    <NavLink
      to={`/chats/${chat.chat_id}`}
      className={({ isActive }) => `block py-1 pl-2 ${isActive ? "font-semibold text-accent" : ""}`}
    >
      {children}
      {chat.unread_count > 0 && ` (${formatCount(chat.unread_count)})`}
    </NavLink>
  );
}

function RoomLink({ chat }: { chat: RoomChat }) {
  return (
    <ChatLink chat={chat}>
      # <span>{chat.room.name}</span>
    </ChatLink>
  );
}

const MENU_ITEM = "cursor-pointer px-3 py-1 outline-none data-highlighted:bg-panel";

function ContactActionsMenu({ onRemove, onBan }: { onRemove: () => void; onBan: () => void }) {
  const chosen = useRef<(() => void) | null>(null);

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger type="button" aria-label="Contact actions" className="px-1">
        ⋯
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="start"
          className="min-w-40 border border-line bg-white py-1"
          onCloseAutoFocus={(event) => {
            const action = chosen.current;
            chosen.current = null;
            if (!action) return;
            event.preventDefault();
            action();
          }}
        >
          {(
            [
              ["Remove friend", onRemove],
              ["Ban user", onBan],
            ] as const
          ).map(([label, action]) => (
            <DropdownMenu.Item
              key={label}
              className={MENU_ITEM}
              onSelect={() => {
                chosen.current = action;
              }}
            >
              {label}
            </DropdownMenu.Item>
          ))}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

export default function Sidebar() {
  const { data: chats = [] } = useChats();
  const presence = usePresenceStore((state) => state.byUser);
  const [query, setQuery] = useState("");
  const [banTarget, setBanTarget] = useState<string | null>(null);
  const [removeTarget, setRemoveTarget] = useState<{ id: number; username: string } | null>(null);
  const [open, setOpen] = useState<string[]>(["public", "private"]);
  const activeId = useMatch("/chats/:chatId")?.params.chatId;
  const activeGroup = chats.find((chat) => chat.chat_id === Number(activeId))?.room?.visibility;

  useEffect(() => {
    if (!activeId) setOpen(["public", "private"]);
    else if (activeGroup) setOpen([activeGroup]);
  }, [activeId, activeGroup]);

  const needle = query.trim().toLowerCase();
  const rooms = (group: Group) =>
    sortedRooms(chats, group).filter((chat) => chat.room.name.toLowerCase().includes(needle));
  const dialogs = sortedDialogs(chats).filter((chat) =>
    (chat.partner?.username ?? "deleted user").toLowerCase().includes(needle),
  );
  const friends = dialogs.flatMap((chat) =>
    chat.can_post && chat.partner ? [{ chat, partner: chat.partner }] : [],
  );
  const pastDialogs = dialogs.filter((chat) => !chat.can_post);
  const shownOpen = needle
    ? GROUPS.filter(({ id }) => rooms(id).length > 0).map(({ id }) => id)
    : open;

  return (
    <nav
      aria-label="Chats"
      className="flex w-64 shrink-0 flex-col gap-3 overflow-auto border-r border-line bg-panel p-3"
    >
      <input
        type="search"
        aria-label="Search"
        placeholder="Search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        className="rounded-sm border border-line bg-white px-2 py-1"
      />
      <h2 className="text-sm font-semibold">ROOMS</h2>
      <Accordion.Root type="multiple" value={shownOpen} onValueChange={setOpen}>
        {GROUPS.map(({ id, title, empty }) => (
          <Accordion.Item key={id} value={id}>
            <Accordion.Header>
              <Accordion.Trigger className="w-full py-1 text-left font-semibold">
                {title}
              </Accordion.Trigger>
            </Accordion.Header>
            <Accordion.Content>
              {rooms(id).length === 0 && <p className="py-1 text-sm">{empty}</p>}
              {rooms(id).map((chat) => (
                <RoomLink key={chat.chat_id} chat={chat} />
              ))}
            </Accordion.Content>
            {!shownOpen.includes(id) &&
              rooms(id)
                .filter((chat) => chat.unread_count > 0)
                .map((chat) => <RoomLink key={chat.chat_id} chat={chat} />)}
          </Accordion.Item>
        ))}
      </Accordion.Root>
      <h2 className="text-sm font-semibold">CONTACTS</h2>
      {friends.length === 0 && <p className="text-sm">No contacts yet</p>}
      {friends.map(({ chat, partner }) => (
        <div key={chat.chat_id} className="flex items-center justify-between">
          <ChatLink chat={chat}>
            <PresenceMarker
              name={partner.username}
              status={presence[partner.id] ?? "offline"}
              hideSuffix
            />
          </ChatLink>
          <ContactActionsMenu
            onRemove={() => setRemoveTarget(partner)}
            onBan={() => setBanTarget(partner.username)}
          />
        </div>
      ))}
      {pastDialogs.length > 0 && <h2 className="text-sm font-semibold">PAST DIALOGS</h2>}
      {pastDialogs.map((chat) => (
        <ChatLink key={chat.chat_id} chat={chat}>
          {chat.partner?.username ?? "deleted user"} (read-only)
        </ChatLink>
      ))}
      <CreateRoomDialog />
      <BanUserDialog username={banTarget} onClose={() => setBanTarget(null)} />
      <RemoveFriendDialog friend={removeTarget} onClose={() => setRemoveTarget(null)} />
    </nav>
  );
}
