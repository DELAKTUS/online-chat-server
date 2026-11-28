import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes } from "react-router";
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
  description: "",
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
};

function mockApi(
  members: unknown[],
  me: typeof ALICE,
  { del = () => new Response(null, { status: 204 }), patch }: Handlers = {},
) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const request = input as Request;
    const { pathname } = new URL(request.url);
    if (pathname === "/api/v1/users/me") return jsonResponse(me, 200);
    if (pathname === "/api/v1/presence/") return jsonResponse([], 200);
    if (pathname === "/api/v1/chats/") {
      return jsonResponse(
        [{ chat_id: 7, kind: "room", room, last_read_seq: 0, unread_count: 0 }],
        200,
      );
    }
    if (pathname === "/api/v1/chats/7/members") return jsonResponse(members, 200);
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

function renderPanel(members: unknown[], me = ALICE, handlers: Handlers = {}) {
  mockApi(members, me, handlers);
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route path="/chats/:chatId" element={<RightPanel chatId={7} />} />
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

  it("keeps the right panel member rows free of menus", async () => {
    renderPanel(MEMBERS);
    await screen.findByText("Members (4)");

    const list = screen.getByTestId("members-list");
    expect(within(list).queryAllByRole("button")).toHaveLength(0);
  });
});

describe("Members tab order, search and live updates", () => {
  const search = (dialog: HTMLElement, text: string) =>
    fireEvent.change(within(dialog).getByLabelText("Search member"), { target: { value: text } });
  const live = (
    queryClient: ReturnType<typeof renderPanel>,
    event: Parameters<typeof handleServerEvent>[1],
  ) =>
    act(async () => {
      handleServerEvent(queryClient, event, 1);
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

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
