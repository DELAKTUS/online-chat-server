import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { usePresenceStore } from "../state/presenceStore";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import Sidebar from "./Sidebar";

const chat = (chatId: number, name: string, visibility: "public" | "private", unreadCount = 0) => ({
  chat_id: chatId,
  kind: "room",
  last_read_seq: 0,
  unread_count: unreadCount,
  room: {
    chat_id: chatId,
    name,
    description: "",
    visibility,
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

const USER_IDS: Record<string, number> = { bob: 2, carol: 3, dave: 4 };

const dialog = (chatId: number, name: string | null, canPost = true, unreadCount = 0) => ({
  chat_id: chatId,
  kind: "dm",
  room: null,
  partner_id: name === null ? null : USER_IDS[name],
  partner: name === null ? null : { id: USER_IDS[name], username: name },
  can_post: canPost,
  last_read_seq: 0,
  unread_count: unreadCount,
});

const LIST = [chat(1, "zeta", "public"), chat(2, "alpha", "public"), chat(3, "core", "private")];

function renderSidebar(items: unknown[], path = "/") {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/chats/") return jsonResponse(items, 200);
    if (pathname.startsWith("/api/v1/friends/") && method === "DELETE")
      return new Response(null, { status: 204 });
    if (pathname === "/api/v1/user-bans/" && method === "POST") return jsonResponse({}, 201);
    throw new Error(`unexpected request ${method} ${url}`);
  });
  return renderAt(
    <Routes>
      <Route path="*" element={<Sidebar />} />
    </Routes>,
    path,
  );
}

const calls = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => {
    const { url, method } = input as Request;
    return `${method} ${new URL(url).pathname}`;
  });

const room = (name: string) => screen.queryByRole("link", { name: `# ${name}` });
const group = (name: string) => screen.getByRole("button", { name });
const isOpen = (name: string) => group(name).getAttribute("aria-expanded") === "true";

afterEach(() => {
  usePresenceStore.setState({ byUser: {} });
});

describe("Sidebar", () => {
  it("shows the sections in order with both groups open and rooms alphabetical", async () => {
    renderSidebar(LIST);

    expect(await screen.findByRole("link", { name: "# alpha" })).toBeTruthy();
    const text = screen.getByRole("navigation", { name: "Chats" }).textContent as string;
    const order = ["ROOMS", "Public Rooms", "Private Rooms", "CONTACTS", "Create room"].map(
      (label) => text.indexOf(label),
    );
    expect(text).not.toContain("PAST DIALOGS");
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(order).not.toContain(-1);
    expect(screen.getByRole("searchbox", { name: "Search" }).getAttribute("placeholder")).toBe(
      "Search",
    );
    const links = screen.getAllByRole("link").map((link) => link.textContent);
    expect(links).toEqual(["# alpha", "# zeta", "# core"]);
    expect(isOpen("Public Rooms") && isOpen("Private Rooms")).toBe(true);
    expect(screen.getByText("No contacts yet")).toBeTruthy();
  });

  it("links each room to its chat", async () => {
    renderSidebar(LIST);

    expect((await screen.findByRole("link", { name: "# alpha" })).getAttribute("href")).toBe(
      "/chats/2",
    );
  });

  it("shows both empty texts for an empty list", async () => {
    renderSidebar([]);

    expect(await screen.findByText("No public rooms")).toBeTruthy();
    expect(screen.getByText("No private rooms")).toBeTruthy();
  });

  it("keeps only the active room's group open and compacts on each entry", async () => {
    renderSidebar(LIST, "/chats/3");

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(room("core")).toBeTruthy();
    expect(room("alpha")).toBeNull();

    fireEvent.click(group("Public Rooms"));
    fireEvent.click(await screen.findByRole("link", { name: "# alpha" }));

    await waitFor(() => expect(isOpen("Private Rooms")).toBe(false));
    expect(isOpen("Public Rooms")).toBe(true);
    expect(room("core")).toBeNull();
  });

  it("filters by name case-insensitively and forces matching groups open", async () => {
    renderSidebar(LIST, "/chats/3");
    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "ZE" },
    });

    expect(await screen.findByRole("link", { name: "# zeta" })).toBeTruthy();
    expect(room("alpha")).toBeNull();
    expect(room("core")).toBeNull();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), { target: { value: "" } });

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(room("core")).toBeTruthy();
  });

  it("shows the unread count in parentheses after the room name", async () => {
    renderSidebar([
      chat(1, "general", "public", 3),
      chat(2, "busy", "public", 100),
      chat(3, "quiet", "public", 0),
    ]);

    expect(await screen.findByRole("link", { name: "# general (3)" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "# busy (99+)" })).toBeTruthy();
    expect(room("quiet")).toBeTruthy();
  });

  it("lists rooms with unread messages in a collapsed group and hides the rest", async () => {
    renderSidebar(
      [chat(1, "zeta", "public", 2), chat(2, "alpha", "public"), chat(3, "core", "private")],
      "/chats/3",
    );

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(screen.getByRole("link", { name: "# zeta (2)" })).toBeTruthy();
    expect(room("alpha")).toBeNull();

    fireEvent.click(group("Public Rooms"));

    expect(await screen.findByRole("link", { name: "# alpha" })).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "# zeta (2)" })).toHaveLength(1);
  });
});

describe("Sidebar contacts", () => {
  const FRIENDS = [
    dialog(21, "carol", true, 2),
    dialog(22, "bob"),
    dialog(23, "dave", false),
    dialog(24, null, false, 1),
  ];

  it("lists friends with presence and unread, and read-only dialogs below them", async () => {
    usePresenceStore.setState({ byUser: { 2: "afk" } });
    renderSidebar([...LIST, ...FRIENDS]);

    expect(await screen.findByRole("link", { name: /^bob\s?\(AFK\)$/ })).toBeTruthy();
    const links = screen.getAllByRole("link").map((link) => link.textContent);
    expect(links).toEqual([
      "# alpha",
      "# zeta",
      "# core",
      "◐ bob (AFK)",
      "○ carol (offline) (2)",
      "dave (read-only)",
      "deleted user (read-only) (1)",
    ]);
    expect(
      screen.getByRole("link", { name: /^carol\s?\(offline\) \(2\)$/ }).getAttribute("href"),
    ).toBe("/chats/21");
    expect(
      screen.getByRole("link", { name: "deleted user (read-only) (1)" }).getAttribute("href"),
    ).toBe("/chats/24");
    expect(screen.getByText("(AFK)").className).toContain("sr-only");
    expect(screen.getByText("(offline)").className).toContain("sr-only");
    const text = screen.getByRole("navigation", { name: "Chats" }).textContent as string;
    const order = ["CONTACTS", "PAST DIALOGS", "Create room"].map((label) => text.indexOf(label));
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(order).not.toContain(-1);
  });

  it("hides PAST DIALOGS and shows the empty line when there is no dialog", async () => {
    renderSidebar(LIST);

    expect(await screen.findByText("No contacts yet")).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "PAST DIALOGS" })).toBeNull();
  });

  it("filters both groups by username case-insensitively", async () => {
    renderSidebar(FRIENDS);
    await screen.findByRole("link", { name: "dave (read-only)" });

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "car" },
    });

    expect(screen.getByRole("link", { name: /carol/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /bob/ })).toBeNull();
    expect(screen.queryByRole("heading", { name: "PAST DIALOGS" })).toBeNull();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "DAVE" },
    });

    expect(screen.getByRole("link", { name: "dave (read-only)" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /carol/ })).toBeNull();
    expect(screen.getByText("No contacts yet")).toBeTruthy();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "deleted" },
    });

    expect(screen.getByRole("link", { name: /deleted user/ })).toBeTruthy();
  });

  it("moves a friend to PAST DIALOGS when the cache flips can_post", async () => {
    const queryClient = renderSidebar([dialog(22, "bob")]);
    expect(await screen.findByRole("link", { name: /^bob\s?\(offline\)$/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "CONTACTS" })).toBeTruthy();

    act(() => {
      queryClient.setQueryData(["chat-list"], [dialog(22, "bob", false)]);
    });

    expect(await screen.findByRole("link", { name: "bob (read-only)" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "PAST DIALOGS" })).toBeTruthy();
    expect(screen.getByText("No contacts yet")).toBeTruthy();
  });
});

describe("Sidebar contact menu", () => {
  const openMenu = async () => {
    const trigger = await screen.findByRole("button", { name: "Contact actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
  };

  it("gives only friend rows a Contact actions button", async () => {
    renderSidebar([dialog(22, "bob"), dialog(23, "dave", false)]);

    await screen.findByRole("link", { name: "dave (read-only)" });

    expect(screen.getAllByRole("button", { name: "Contact actions" })).toHaveLength(1);
  });

  it("opens a menu with Remove friend and Ban user", async () => {
    renderSidebar([dialog(22, "bob")]);

    await openMenu();

    const items = await screen.findAllByRole("menuitem");
    expect(items.map((item) => item.textContent)).toEqual(["Remove friend", "Ban user"]);
  });

  it("confirms Remove friend and deletes the friendship", async () => {
    renderSidebar([dialog(22, "bob")]);
    await openMenu();

    fireEvent.click(await screen.findByRole("menuitem", { name: "Remove friend" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Remove bob from friends?")).toBeTruthy();
    expect(calls()).not.toContain("DELETE /api/v1/friends/2");
    fireEvent.click(confirm.getByRole("button", { name: "Remove friend" }));

    await waitFor(() => expect(calls()).toContain("DELETE /api/v1/friends/2"));
  });

  it("confirms Ban user and posts the username", async () => {
    renderSidebar([dialog(22, "bob")]);
    await openMenu();

    fireEvent.click(await screen.findByRole("menuitem", { name: "Ban user" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Ban bob?")).toBeTruthy();
    expect(calls()).not.toContain("POST /api/v1/user-bans/");
    fireEvent.click(confirm.getByRole("button", { name: "Ban user" }));

    await waitFor(() => expect(calls()).toContain("POST /api/v1/user-bans/"));
    expect((await sentRequest(calls().indexOf("POST /api/v1/user-bans/"))).body).toEqual({
      username: "bob",
    });
  });
});
