import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { VirtuosoMockContext } from "react-virtuoso";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RightPanel from "../components/RightPanel";
import { usePresenceStore } from "../state/presenceStore";
import { jsonResponse, renderAt } from "../test-utils";
import { handleServerEvent } from "../ws/events";

const user = (id: number, username: string) => ({ id, email: `${username}@x.com`, username });
const ALICE = user(1, "alice");
const BOB = user(2, "bob");

const room = {
  chat_id: 7,
  name: "engineering-room",
  description: "Where engineers talk",
  visibility: "public",
  owner_id: 1,
  owner: { id: 1, username: "alice" },
};

const member = (userId: number, username: string, role: "owner" | "admin" | "member") => ({
  chat_id: 7,
  user_id: userId,
  username,
  role,
  joined_at: "2026-11-27T09:00:00",
});

const MEMBERS = [
  member(1, "alice", "owner"),
  member(2, "bob", "admin"),
  member(3, "carol", "member"),
  member(4, "Zed", "member"),
];

type Handlers = {
  del?: () => Response;
  patch?: () => Response;
  bans?: (request: Request) => Response;
  unban?: () => Response;
  visibility?: "public" | "private";
  put?: (request: Request) => Response | Promise<Response>;
  deleteRoom?: () => Response;
  invite?: (request: Request) => Response | Promise<Response>;
};

function mockApi(
  members: unknown[],
  me: typeof ALICE,
  {
    del = () => new Response(null, { status: 204 }),
    patch,
    bans = () => jsonResponse({ items: [], total: 0 }, 200),
    unban = () => new Response(null, { status: 204 }),
    visibility = "public",
    put = async (request) => jsonResponse({ ...room, visibility, ...(await request.json()) }, 200),
    deleteRoom = () => new Response(null, { status: 204 }),
    invite = () => jsonResponse({}, 201),
  }: Handlers = {},
) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const request = input as Request;
    const { pathname } = new URL(request.url);
    if (pathname === "/api/v1/users/me") return jsonResponse(me, 200);
    if (pathname === "/api/v1/presence/") return jsonResponse([], 200);
    if (pathname === "/api/v1/chats/") {
      return jsonResponse(
        [
          {
            chat_id: 7,
            kind: "room",
            room: { ...room, visibility },
            last_read_seq: 0,
            unread_count: 0,
          },
        ],
        200,
      );
    }
    if (pathname === "/api/v1/chats/7/members") return jsonResponse(members, 200);
    if (request.method === "POST" && pathname === "/api/v1/rooms/7/invitations")
      return invite(request);
    if (request.method === "PUT" && pathname === "/api/v1/rooms/7") return put(request);
    if (request.method === "DELETE" && pathname === "/api/v1/rooms/7") return deleteRoom();
    if (request.method === "GET" && pathname === "/api/v1/rooms/7/bans") return bans(request);
    if (request.method === "DELETE" && pathname.startsWith("/api/v1/rooms/7/bans/")) return unban();
    if (request.method === "DELETE" && pathname.startsWith("/api/v1/rooms/7/members/"))
      return del();
    if (request.method === "PATCH" && pathname.startsWith("/api/v1/rooms/7/members/")) {
      return (
        patch?.() ??
        jsonResponse({ ...member(Number(pathname.split("/").at(-1)), "carol", "admin") }, 200)
      );
    }
    throw new Error(`unexpected request ${request.method} ${pathname}`);
  });
}

function Landing() {
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  return <p data-testid="landing">{notice}</p>;
}

function renderPanel(members: unknown[], me = ALICE, handlers: Handlers = {}) {
  mockApi(members, me, handlers);
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route path="/chats/:chatId" element={<RightPanel chatId={7} />} />
        <Route path="/public-rooms" element={<Landing />} />
      </Routes>
    </VirtuosoMockContext.Provider>,
    "/chats/7",
  );
}

async function openDialog() {
  fireEvent.click(await screen.findByRole("button", { name: "Manage room" }));
  return screen.findByRole("dialog", { name: "Manage Room: #engineering-room" });
}

const rowOf = (dialog: HTMLElement, username: string) =>
  within(dialog).getByRole("cell", { name: username }).closest("tr") as HTMLElement;

const actionsOf = (dialog: HTMLElement, username: string) =>
  within(rowOf(dialog, username))
    .queryAllByRole("button")
    .map((button) => button.textContent);

const sent = (method: string) =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => input as Request)
    .filter((request) => request.method === method && request.url.includes("/members/"));

const usernames = (dialog: HTMLElement) =>
  within(dialog)
    .getAllByRole("row")
    .slice(1)
    .map((row) => row.querySelector("td")?.textContent);

beforeEach(() => {
  usePresenceStore.setState({ byUser: {} });
});

describe("Manage room dialog", () => {
  it("shows the title, a close button and the four column headers", async () => {
    renderPanel(MEMBERS);

    const dialog = await openDialog();

    expect(within(dialog).getByRole("button", { name: "Close" }).textContent).toBe("X");
    expect(
      within(dialog)
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual(["Username", "Status", "Role", "Actions"]);
    expect(within(dialog).getByRole("tab", { name: "Members" })).toBeTruthy();
  });

  it("shows the manage button to the owner and an admin and not to a member", async () => {
    renderPanel(MEMBERS, user(3, "carol"));
    await screen.findByText("Members (4)");

    expect(screen.queryByRole("button", { name: "Manage room" })).toBeNull();
  });

  it("offers the owner's row actions", async () => {
    renderPanel(MEMBERS);

    const dialog = await openDialog();

    expect(actionsOf(dialog, "alice")).toEqual([]);
    expect(rowOf(dialog, "alice").textContent).toContain("--");
    expect(actionsOf(dialog, "bob")).toEqual(["Remove admin", "Ban"]);
    expect(actionsOf(dialog, "carol")).toEqual(["Make admin", "Ban", "Remove from room"]);
    expect(within(rowOf(dialog, "carol")).getByText("Member")).toBeTruthy();
    expect(within(rowOf(dialog, "bob")).getByText("Admin")).toBeTruthy();
    expect(within(rowOf(dialog, "alice")).getByText("Owner")).toBeTruthy();
  });

  it("offers a non-owner admin only what D-01 allows", async () => {
    renderPanel([...MEMBERS, member(5, "dave", "admin")], BOB);

    const dialog = await openDialog();

    expect(actionsOf(dialog, "alice")).toEqual([]);
    expect(actionsOf(dialog, "bob")).toEqual([]);
    expect(actionsOf(dialog, "dave")).toEqual(["Remove admin"]);
    expect(actionsOf(dialog, "carol")).toEqual(["Make admin", "Ban", "Remove from room"]);
  });

  it("reads the status column from presence", async () => {
    renderPanel(MEMBERS);
    usePresenceStore.setState({ byUser: { 2: "online", 3: "afk" } });

    const dialog = await openDialog();

    expect(within(rowOf(dialog, "bob")).getByText("online")).toBeTruthy();
    expect(within(rowOf(dialog, "carol")).getByText("AFK")).toBeTruthy();
    expect(within(rowOf(dialog, "Zed")).getByText("offline")).toBeTruthy();
  });

  it("bans after a confirmation that names the room and drops the row", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();

    fireEvent.click(within(rowOf(dialog, "carol")).getByRole("button", { name: "Ban" }));
    const confirm = await screen.findByRole("alertdialog", {
      name: "Ban carol from #engineering-room?",
    });

    expect(within(confirm).getByText("carol cannot rejoin until unbanned.")).toBeTruthy();
    expect(document.activeElement).toBe(within(confirm).getByRole("button", { name: "Cancel" }));
    expect(sent("DELETE")).toHaveLength(0);

    fireEvent.click(within(confirm).getByRole("button", { name: "Ban" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const [request] = sent("DELETE");
    expect(request.url).toMatch(/\/api\/v1\/rooms\/7\/members\/3\?cause=banned$/);
    expect(within(dialog).queryByRole("cell", { name: "carol" })).toBeNull();
  });

  it("removes with the removed cause and its own texts", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();

    fireEvent.click(
      within(rowOf(dialog, "carol")).getByRole("button", { name: "Remove from room" }),
    );
    const confirm = await screen.findByRole("alertdialog", {
      name: "Remove carol from #engineering-room?",
    });
    fireEvent.click(within(confirm).getByRole("button", { name: "Remove from room" }));

    await waitFor(() => expect(sent("DELETE")).toHaveLength(1));
    expect(sent("DELETE")[0].url).toMatch(/\/members\/3\?cause=removed$/);
  });

  it("shows a refusal inside the open confirmation", async () => {
    renderPanel(MEMBERS, ALICE, {
      del: () => jsonResponse({ detail: "You cannot ban an admin" }, 403),
    });
    const dialog = await openDialog();

    fireEvent.click(within(rowOf(dialog, "carol")).getByRole("button", { name: "Ban" }));
    const confirm = await screen.findByRole("alertdialog");
    fireEvent.click(within(confirm).getByRole("button", { name: "Ban" }));

    expect(await within(confirm).findByText("You cannot ban an admin")).toBeTruthy();
    expect(within(dialog).getByRole("cell", { name: "carol", hidden: true })).toBeTruthy();
  });

  it("promotes at once with no confirmation", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();

    fireEvent.click(within(rowOf(dialog, "carol")).getByRole("button", { name: "Make admin" }));

    await waitFor(() => expect(within(rowOf(dialog, "carol")).getByText("Admin")).toBeTruthy());
    expect(screen.queryByRole("alertdialog")).toBeNull();
    const [request] = sent("PATCH");
    expect(request.url).toMatch(/\/api\/v1\/rooms\/7\/members\/3$/);
    expect(await request.json()).toEqual({ role: "admin" });
  });

  it("shows a role refusal in the tab", async () => {
    renderPanel(MEMBERS, ALICE, {
      patch: () => jsonResponse({ detail: "Only the owner can change roles" }, 403),
    });
    const dialog = await openDialog();

    fireEvent.click(within(rowOf(dialog, "carol")).getByRole("button", { name: "Make admin" }));

    expect(await within(dialog).findByText("Only the owner can change roles")).toBeTruthy();
    expect(within(rowOf(dialog, "carol")).getByText("Member")).toBeTruthy();
  });

  it("keeps room moderation out of the right panel member menu", async () => {
    renderPanel(MEMBERS);
    await screen.findByText("Members (4)");

    fireEvent.keyDown(
      await within(screen.getByTestId("members-list")).findByRole("button", { name: /carol/ }),
      { key: "Enter" },
    );

    const labels = within(await screen.findByRole("menu"))
      .getAllByRole("menuitem")
      .map((item) => item.textContent);
    expect(labels).toEqual(["Send friend request", "Ban user"]);
  });
});

const live = (
  queryClient: ReturnType<typeof renderPanel>,
  event: Parameters<typeof handleServerEvent>[1],
) =>
  act(async () => {
    handleServerEvent(queryClient, event, 1);
    await new Promise((resolve) => setTimeout(resolve, 0));
  });

describe("Members tab order, search and live updates", () => {
  const search = (dialog: HTMLElement, text: string) =>
    fireEvent.change(within(dialog).getByLabelText("Search member"), { target: { value: text } });

  it("orders by role, then status, then name on open and keeps it when presence changes", async () => {
    usePresenceStore.setState({ byUser: { 4: "online" } });
    renderPanel(MEMBERS);

    const dialog = await openDialog();

    expect(usernames(dialog)).toEqual(["alice", "bob", "Zed", "carol"]);

    act(() => usePresenceStore.getState().apply({ user_id: 3, status: "online" }));

    expect(usernames(dialog)).toEqual(["alice", "bob", "Zed", "carol"]);
    expect(within(rowOf(dialog, "carol")).getByText("online")).toBeTruthy();
  });

  it("filters by a case-insensitive substring and re-sorts when the search changes", async () => {
    usePresenceStore.setState({ byUser: { 4: "online" } });
    renderPanel(MEMBERS);
    const dialog = await openDialog();
    act(() => usePresenceStore.getState().apply({ user_id: 3, status: "online" }));

    search(dialog, "BO");
    expect(usernames(dialog)).toEqual(["bob"]);

    search(dialog, "");
    expect(usernames(dialog)).toEqual(["alice", "bob", "carol", "Zed"]);
  });

  it("shows a role change in place and in the right panel's admins", async () => {
    const queryClient = renderPanel(MEMBERS);
    const dialog = await openDialog();

    await live(queryClient, { type: "member.updated", member: member(3, "carol", "admin") });

    expect(within(rowOf(dialog, "carol")).getByText("Admin")).toBeTruthy();
    expect(usernames(dialog)).toEqual(["alice", "bob", "carol", "Zed"]);
    const admins = screen.getByRole("list", { name: "Admins", hidden: true });
    expect(within(admins).getByText(/carol/)).toBeTruthy();
  });

  it("removes a leaving member and appends a joining match at the end", async () => {
    const queryClient = renderPanel(MEMBERS);
    const dialog = await openDialog();

    await live(queryClient, { type: "member.left", member: { chat_id: 7, user_id: 3 } });
    expect(usernames(dialog)).toEqual(["alice", "bob", "Zed"]);

    await live(queryClient, { type: "member.joined", member: member(6, "erin", "member") });
    expect(usernames(dialog)).toEqual(["alice", "bob", "Zed", "erin"]);
  });

  it("does not show a joining member the search does not match", async () => {
    const queryClient = renderPanel(MEMBERS);
    const dialog = await openDialog();
    search(dialog, "zz");

    await live(queryClient, { type: "member.joined", member: member(6, "erin", "member") });

    expect(usernames(dialog)).toEqual([]);
    search(dialog, "");
    expect(usernames(dialog)).toEqual(["alice", "bob", "carol", "erin", "Zed"]);
  });

  it("replaces the tabs with one line when the viewer loses admin rights", async () => {
    const queryClient = renderPanel(MEMBERS, BOB);
    const dialog = await openDialog();

    await live(queryClient, { type: "member.updated", member: member(2, "bob", "member") });

    expect(
      within(dialog).getByText("You are no longer an admin of #engineering-room."),
    ).toBeTruthy();
    expect(within(dialog).queryByRole("tab")).toBeNull();
    expect(
      within(dialog)
        .getAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(["X"]);
  });
});

const openTab = (dialog: HTMLElement, name: string) =>
  fireEvent.mouseDown(within(dialog).getByRole("tab", { name }));

const ban = (userId: number, username: string, bannedBy: string | null, createdAt: Date) => ({
  chat_id: 7,
  user_id: userId,
  user: { id: userId, username },
  banned_by: bannedBy === null ? null : 1,
  banned_by_user: bannedBy === null ? null : { id: 1, username: bannedBy },
  created_at: createdAt.toISOString(),
});

const banRequests = (method: string) =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => input as Request)
    .filter((request) => request.method === method && request.url.includes("/bans"));

describe("Admins tab", () => {
  const DAVE = member(5, "dave", "admin");

  it("lists the owner first, the owner line and a Remove admin button per other admin", async () => {
    renderPanel([...MEMBERS, DAVE]);
    const dialog = await openDialog();

    openTab(dialog, "Admins");

    expect(await within(dialog).findByText("Current admins: alice, bob, dave")).toBeTruthy();
    expect(within(dialog).getByText("alice = owner (cannot lose admin rights)")).toBeTruthy();
    const lines = within(dialog).getAllByRole("listitem");
    expect(lines.map((line) => line.textContent)).toEqual(["bobRemove admin", "daveRemove admin"]);
  });

  it("gives a non-owner admin no button on their own line", async () => {
    renderPanel([...MEMBERS, DAVE], BOB);
    const dialog = await openDialog();

    openTab(dialog, "Admins");

    const lines = await within(dialog).findAllByRole("listitem");
    expect(lines.map((line) => line.textContent)).toEqual(["bob", "daveRemove admin"]);
  });

  it("demotes with role member", async () => {
    renderPanel([...MEMBERS, DAVE], ALICE, {
      patch: () => jsonResponse(member(5, "dave", "member"), 200),
    });
    const dialog = await openDialog();
    openTab(dialog, "Admins");

    const line = (await within(dialog).findByText("dave")).closest("li") as HTMLElement;
    fireEvent.click(within(line).getByRole("button", { name: "Remove admin" }));

    await waitFor(() => expect(sent("PATCH")).toHaveLength(1));
    expect(sent("PATCH")[0].url).toMatch(/\/api\/v1\/rooms\/7\/members\/5$/);
    expect(await sent("PATCH")[0].json()).toEqual({ role: "member" });
    await waitFor(() =>
      expect(within(dialog).getByText("Current admins: alice, bob")).toBeTruthy(),
    );
  });

  it("shows a refusal as a line in the tab", async () => {
    renderPanel([...MEMBERS, DAVE], ALICE, {
      patch: () => jsonResponse({ detail: "Only the owner can change roles" }, 403),
    });
    const dialog = await openDialog();
    openTab(dialog, "Admins");

    const line = (await within(dialog).findByText("dave")).closest("li") as HTMLElement;
    fireEvent.click(within(line).getByRole("button", { name: "Remove admin" }));

    expect(await within(dialog).findByText("Only the owner can change roles")).toBeTruthy();
  });
});

describe("Banned users tab", () => {
  const BOB_BAN = ban(2, "bob", "alice", new Date(2026, 3, 18, 13, 25));
  const CAROL_BAN = ban(3, "carol", null, new Date(2026, 3, 19, 9, 5));

  it("shows the columns, the banner and a 24-hour local date", async () => {
    renderPanel(MEMBERS, ALICE, {
      bans: () => jsonResponse({ items: [BOB_BAN, CAROL_BAN], total: 2 }, 200),
    });
    const dialog = await openDialog();

    openTab(dialog, "Banned users");

    expect(await within(dialog).findByRole("cell", { name: "bob" })).toBeTruthy();
    expect(
      within(dialog)
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual(["Username", "Banned by", "Date/time", "Actions"]);
    const [bobRow, carolRow] = within(dialog).getAllByRole("row").slice(1);
    expect(
      within(bobRow)
        .getAllByRole("cell")
        .map((cell) => cell.textContent),
    ).toEqual(["bob", "alice", "2026-04-18 13:25", "Unban"]);
    expect(
      within(carolRow)
        .getAllByRole("cell")
        .map((cell) => cell.textContent),
    ).toEqual(["carol", "deleted user", "2026-04-19 09:05", "Unban"]);
  });

  it("shows deleted user as the banner at once when the banner's account is deleted", async () => {
    const bannedByBob = {
      ...ban(4, "dave", "alice", new Date(2026, 3, 18, 13, 25)),
      banned_by: 2,
      banned_by_user: { id: 2, username: "bob" },
    };
    const queryClient = renderPanel(MEMBERS, ALICE, {
      bans: () => jsonResponse({ items: [bannedByBob], total: 1 }, 200),
    });
    const dialog = await openDialog();
    openTab(dialog, "Banned users");
    const cells = async () =>
      within(
        (await within(dialog).findByRole("cell", { name: "dave" })).closest("tr") as HTMLElement,
      )
        .getAllByRole("cell")
        .map((cell) => cell.textContent);
    expect(await cells()).toEqual(["dave", "bob", "2026-04-18 13:25", "Unban"]);

    await act(async () =>
      handleServerEvent(queryClient, { type: "user.deleted", user: { id: 2 } }, 1),
    );

    expect(await cells()).toEqual(["dave", "deleted user", "2026-04-18 13:25", "Unban"]);
    expect(banRequests("GET")).toHaveLength(1);
  });

  it("unbans at once and refetches the list without the row", async () => {
    let bans = [BOB_BAN, CAROL_BAN];
    renderPanel(MEMBERS, ALICE, {
      bans: () => jsonResponse({ items: bans, total: bans.length }, 200),
      unban: () => {
        bans = bans.filter((row) => row.user_id !== 2);
        return new Response(null, { status: 204 });
      },
    });
    const dialog = await openDialog();
    openTab(dialog, "Banned users");

    const row = (await within(dialog).findByRole("cell", { name: "bob" })).closest(
      "tr",
    ) as HTMLElement;
    fireEvent.click(within(row).getByRole("button", { name: "Unban" }));

    await waitFor(() => expect(within(dialog).queryByRole("cell", { name: "bob" })).toBeNull());
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(banRequests("DELETE")[0].url).toMatch(/\/api\/v1\/rooms\/7\/bans\/2$/);
    expect(within(dialog).getByRole("cell", { name: "carol" })).toBeTruthy();
  });

  it("shows a refusal as a line in the tab", async () => {
    renderPanel(MEMBERS, ALICE, {
      bans: () => jsonResponse({ items: [BOB_BAN], total: 1 }, 200),
      unban: () => jsonResponse({ detail: "You cannot unban here" }, 403),
    });
    const dialog = await openDialog();
    openTab(dialog, "Banned users");

    fireEvent.click(await within(dialog).findByRole("button", { name: "Unban" }));

    expect(await within(dialog).findByText("You cannot unban here")).toBeTruthy();
    expect(within(dialog).getByRole("cell", { name: "bob" })).toBeTruthy();
  });

  it("says so when nobody is banned", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();

    openTab(dialog, "Banned users");

    expect(await within(dialog).findByText("No banned users")).toBeTruthy();
  });

  it("loads the next page of 50 on Load more", async () => {
    const first = Array.from({ length: 50 }, (_, index) =>
      ban(100 + index, `user${index}`, "alice", new Date(2026, 3, 18, 13, 25)),
    );
    renderPanel(MEMBERS, ALICE, {
      bans: (request) => {
        const skip = new URL(request.url).searchParams.get("skip");
        return jsonResponse(
          { items: skip === "0" ? first : [ban(900, "last", "alice", new Date())], total: 51 },
          200,
        );
      },
    });
    const dialog = await openDialog();
    openTab(dialog, "Banned users");

    fireEvent.click(await within(dialog).findByRole("button", { name: "Load more" }));

    expect(await within(dialog).findByRole("cell", { name: "last" })).toBeTruthy();
    const urls = banRequests("GET").map((request) => new URL(request.url).search);
    expect(urls).toEqual(["?skip=0&limit=50", "?skip=50&limit=50"]);
    expect(within(dialog).queryByRole("button", { name: "Load more" })).toBeNull();
  });

  it("fetches the list again each time the tab opens", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();
    openTab(dialog, "Banned users");
    await within(dialog).findByText("No banned users");
    expect(banRequests("GET")).toHaveLength(1);

    openTab(dialog, "Members");
    openTab(dialog, "Banned users");

    await waitFor(() => expect(banRequests("GET")).toHaveLength(2));
  });
});

describe("Invitations tab", () => {
  const inviteRequests = () =>
    vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .filter((request) => request.url.endsWith("/api/v1/rooms/7/invitations"));
  const openInvitations = async (handlers: Handlers = {}, me = ALICE) => {
    renderPanel(MEMBERS, me, { visibility: "private", ...handlers });
    const dialog = await openDialog();
    openTab(dialog, "Invitations");
    return dialog;
  };
  const field = (dialog: HTMLElement) =>
    within(dialog).getByLabelText("Invite by username") as HTMLInputElement;

  it("lists the five tabs to the owner and the first four to a non-owner admin", async () => {
    renderPanel(MEMBERS, ALICE, { visibility: "private" });
    let dialog = await openDialog();
    expect(
      within(dialog)
        .getAllByRole("tab")
        .map((tab) => tab.textContent),
    ).toEqual(["Members", "Admins", "Banned users", "Invitations", "Settings"]);
    cleanup();

    renderPanel(MEMBERS, BOB, { visibility: "private" });
    dialog = await openDialog();
    expect(
      within(dialog)
        .getAllByRole("tab")
        .map((tab) => tab.textContent),
    ).toEqual(["Members", "Admins", "Banned users", "Invitations"]);
  });

  it("lowercases the name, sends it, clears the field and confirms", async () => {
    const dialog = await openInvitations();

    fireEvent.change(field(dialog), { target: { value: "Bob" } });
    expect(field(dialog).value).toBe("bob");
    fireEvent.click(within(dialog).getByRole("button", { name: "Send invite" }));

    expect(await within(dialog).findByText("Invitation sent to bob.")).toBeTruthy();
    expect(field(dialog).value).toBe("");
    expect(inviteRequests()).toHaveLength(1);
    expect(await inviteRequests()[0].json()).toEqual({ username: "bob" });
  });

  it("shows a refusal under the field and keeps the typed name", async () => {
    const dialog = await openInvitations({
      invite: () => jsonResponse({ detail: 'No user named "bob"' }, 404),
    });

    fireEvent.change(field(dialog), { target: { value: "bob" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Send invite" }));

    expect(await within(dialog).findByText('No user named "bob"')).toBeTruthy();
    expect(field(dialog).value).toBe("bob");
    expect(within(dialog).queryByText("Invitation sent to bob.")).toBeNull();
  });

  it("points a public room to the catalog and offers no field", async () => {
    renderPanel(MEMBERS);
    const dialog = await openDialog();
    openTab(dialog, "Invitations");

    expect(within(dialog).getByText("Public rooms are joined from the catalog.")).toBeTruthy();
    expect(within(dialog).queryByLabelText("Invite by username")).toBeNull();
  });
});

describe("Settings tab", () => {
  const triggers = (dialog: HTMLElement) =>
    within(dialog)
      .getAllByRole("tab")
      .map((tab) => tab.textContent);
  it("shows Settings last to the owner and not to a non-owner admin", async () => {
    renderPanel(MEMBERS);
    let dialog = await openDialog();
    expect(triggers(dialog)).toEqual([
      "Members",
      "Admins",
      "Banned users",
      "Invitations",
      "Settings",
    ]);
    cleanup();

    renderPanel(MEMBERS, BOB);
    dialog = await openDialog();
    expect(triggers(dialog)).toEqual(["Members", "Admins", "Banned users", "Invitations"]);
  });

  it("starts from the room, lowercases the name and saves all three fields in one PUT", async () => {
    const bodies: unknown[] = [];
    renderPanel(MEMBERS, ALICE, {
      visibility: "private",
      put: async (request) => {
        const body = await request.json();
        bodies.push(body);
        return jsonResponse({ ...room, ...body }, 200);
      },
    });
    const dialog = await openDialog();
    openTab(dialog, "Settings");

    const name = (await within(dialog).findByLabelText("Room name")) as HTMLInputElement;
    expect(name.value).toBe("engineering-room");
    expect((within(dialog).getByLabelText("Description") as HTMLInputElement).value).toBe(
      "Where engineers talk",
    );
    expect(
      (within(dialog).getByRole("radio", { name: "Private" }) as HTMLInputElement).checked,
    ).toBe(true);

    fireEvent.change(name, { target: { value: "Core-Team" } });
    expect(name.value).toBe("core-team");
    fireEvent.click(within(dialog).getByRole("radio", { name: "Public" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));

    expect(await within(dialog).findByText("Changes saved.")).toBeTruthy();
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(bodies).toEqual([
      { name: "core-team", description: "Where engineers talk", visibility: "public" },
    ]);
    expect(screen.getByRole("dialog", { name: "Manage Room: #core-team" })).toBeTruthy();

    fireEvent.change(within(dialog).getByLabelText("Description"), { target: { value: "New" } });
    expect(within(dialog).queryByText("Changes saved.")).toBeNull();
  });

  it("shows a refusal under the form", async () => {
    renderPanel(MEMBERS, ALICE, {
      put: () => jsonResponse({ detail: "This room name is taken" }, 409),
    });
    const dialog = await openDialog();
    openTab(dialog, "Settings");

    fireEvent.click(await within(dialog).findByRole("button", { name: "Save changes" }));

    expect(await within(dialog).findByText("This room name is taken")).toBeTruthy();
    expect(within(dialog).queryByText("Changes saved.")).toBeNull();
  });

  it("deletes after a confirmation and lands on the catalog with a notice", async () => {
    const queryClient = renderPanel(MEMBERS);
    const dialog = await openDialog();
    openTab(dialog, "Settings");

    fireEvent.click(await within(dialog).findByRole("button", { name: "Delete room" }));
    const confirm = await screen.findByRole("alertdialog", { name: "Delete #engineering-room?" });

    expect(
      within(confirm).getByText(
        "All messages, files and images in this room will be deleted permanently.",
      ),
    ).toBeTruthy();
    expect(document.activeElement).toBe(within(confirm).getByRole("button", { name: "Cancel" }));

    fireEvent.click(within(confirm).getByRole("button", { name: "Delete room" }));

    expect((await screen.findByTestId("landing")).textContent).toBe(
      "You deleted #engineering-room.",
    );
    const [request] = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .filter((call) => call.method === "DELETE");
    expect(new URL(request.url).pathname).toBe("/api/v1/rooms/7");
    expect(
      queryClient.getQueryData<{ chat_id: number }[]>(["chat-list"])?.map((chat) => chat.chat_id),
    ).toEqual([]);
  });

  it("shows a delete refusal inside the confirmation", async () => {
    renderPanel(MEMBERS, ALICE, {
      deleteRoom: () => jsonResponse({ detail: "Only the owner can delete the room" }, 403),
    });
    const dialog = await openDialog();
    openTab(dialog, "Settings");

    fireEvent.click(await within(dialog).findByRole("button", { name: "Delete room" }));
    const confirm = await screen.findByRole("alertdialog");
    fireEvent.click(within(confirm).getByRole("button", { name: "Delete room" }));

    expect(await within(confirm).findByText("Only the owner can delete the room")).toBeTruthy();
    expect(screen.queryByTestId("landing")).toBeNull();
  });

  it("follows room.updated in the dialog title and the right panel", async () => {
    const queryClient = renderPanel(MEMBERS);
    await openDialog();

    await live(queryClient, {
      type: "room.updated",
      room: { ...room, name: "core-team", visibility: "private" },
    });

    expect(screen.getByRole("dialog", { name: "Manage Room: #core-team" })).toBeTruthy();
    expect(screen.getByText("Private room", { selector: "p" })).toBeTruthy();
  });
});
