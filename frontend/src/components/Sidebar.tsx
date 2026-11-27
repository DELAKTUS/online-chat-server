import { Accordion } from "radix-ui";
import { useEffect, useState } from "react";
import { NavLink, useMatch } from "react-router";
import { useChats } from "../chats/useChats";

type Group = "public" | "private";

const GROUPS: { id: Group; title: string; empty: string }[] = [
  { id: "public", title: "Public Rooms", empty: "No public rooms" },
  { id: "private", title: "Private Rooms", empty: "No private rooms" },
];

export default function Sidebar() {
  const { data: chats = [] } = useChats();
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<string[]>(["public", "private"]);
  const activeId = useMatch("/chats/:chatId")?.params.chatId;
  const activeGroup = chats.find((chat) => chat.chat_id === Number(activeId))?.room.visibility;

  useEffect(() => {
    if (!activeId) setOpen(["public", "private"]);
    else if (activeGroup) setOpen([activeGroup]);
  }, [activeId, activeGroup]);

  const needle = query.trim().toLowerCase();
  const rooms = (group: Group) =>
    chats
      .filter(
        (chat) =>
          chat.kind === "room" &&
          chat.room.visibility === group &&
          chat.room.name.toLowerCase().includes(needle),
      )
      .sort((a, b) => a.room.name.localeCompare(b.room.name, undefined, { sensitivity: "base" }));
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
              {rooms(id).map(({ chat_id, room }) => (
                <NavLink
                  key={chat_id}
                  to={`/chats/${chat_id}`}
                  className={({ isActive }) =>
                    `block py-1 pl-2 ${isActive ? "font-semibold text-accent" : ""}`
                  }
                >
                  # <span>{room.name}</span>
                </NavLink>
              ))}
            </Accordion.Content>
          </Accordion.Item>
        ))}
      </Accordion.Root>
      <h2 className="text-sm font-semibold">CONTACTS</h2>
      <p className="text-sm">No contacts yet</p>
      <button type="button" className="rounded-sm border border-accent px-3 py-1 text-accent">
        Create room
      </button>
    </nav>
  );
}
