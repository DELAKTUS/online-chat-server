import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { VirtuosoMockContext } from "react-virtuoso";
import { beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";
import { usePresenceStore } from "../state/presenceStore";
import { FakeWebSocket } from "../test-setup";
import { jsonResponse, renderAt } from "../test-utils";
import { startSocket, stopSocket } from "../ws/socket";
import AppLayout from "./AppLayout";
import RightPanel from "./RightPanel";

const ME = { id: 1, email: "a@x.com", username: "alice" };

const chatOf = (visibility: "public" | "private") => ({
  chat_id: 7,
  kind: "room",
  room: {
    chat_id: 7,
    name: "engineering-room",
    description: "",
    visibility,
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

const member = (userId: number, username: string, role: "owner" | "admin" | "member") => ({
  chat_id: 7,
  user_id: userId,
  username,
  role,
  joined_at: "2026-11-27T09:00:00",
});

const CARL = { id: 3, email: "c@x.com", username: "carl" };

const MEMBERS = [
  member(4, "Zed", "member"),
  member(1, "alice", "owner"),
  member(2, "bob", "admin"),
  member(3, "carl", "member"),
];

type Options = { me?: typeof ME; leave?: () => Response; chat?: unknown };

function mockApi(
  members: unknown[],
  visibility: "public" | "private" = "public",
  { me = ME, leave = () => new Response(null, { status: 204 }), chat }: Options = {},
) {
  let left = false;
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse(me, 200);
    if (pathname === "/api/v1/rooms/7/leave") {
      const response = leave();
      left = response.ok;
      return response;
    }
    if (pathname === "/api/v1/presence/") return jsonResponse([], 200);
    if (pathname === "/api/v1/invitations/") return jsonResponse([], 200);
    if (pathname === "/api/v1/friend-requests/") return jsonResponse([], 200);
    if (pathname === "/api/v1/rooms/7/invitations") return jsonResponse({}, 201);
    if (pathname === "/api/v1/user-bans/") return jsonResponse({}, 201);
    if (pathname === "/api/v1/chats/") return jsonResponse([chat ?? chatOf(visibility)], 200);
    if (pathname === "/api/v1/chats/7/members") {
      return left
        ? jsonResponse({ detail: "You are not a member of this chat" }, 403)
        : jsonResponse(members, 200);
    }
    throw new Error(`unexpected request ${pathname}`);
  });
}

function Landing() {
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  return <p data-testid="landing">{notice}</p>;
}

function renderPanel(
  members: unknown[],
  visibility: "public" | "private" = "public",
  options: Options = {},
) {
  mockApi(members, visibility, options);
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

function renderLayout(path: string) {
  mockApi(MEMBERS);
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/chats/:chatId" element={<p>chat page</p>} />
          <Route path="/sessions" element={<p>sessions page</p>} />
        </Route>
      </Routes>
    </VirtuosoMockContext.Provider>,
    path,
  );
}

const adminNames = () =>
  within(screen.getByRole("list", { name: "Admins" }))
    .getAllByRole("listitem")
    .map((item) => item.textContent);

const memberRows = () =>
  Array.from(screen.getByTestId("members-list").querySelectorAll("[data-index]"));

beforeEach(() => {
  usePresenceStore.setState({ byUser: {} });
});

describe("RightPanel", () => {
  it("shows room info, owner, admins and the sorted members", async () => {
    renderPanel(MEMBERS);

    expect(await screen.findByText("Members (4)")).toBeTruthy();
    expect(screen.getByText("Room info")).toBeTruthy();
    expect(screen.getByText("Public room")).toBeTruthy();
    expect(screen.getByText("Owner:").textContent).toBe("Owner: ○ alice (offline)");
    expect(screen.getByText("Admins")).toBeTruthy();
    expect(adminNames()).toEqual(["○ alice (offline)", "○ bob (offline)"]);
    expect(memberRows().map((row) => row.textContent)).toEqual([
      "○ alice (offline)",
      "○ bob (offline)",
      "○ carl (offline)",
      "○ Zed (offline)",
    ]);
  });

  it("marks owner, admins and members by status and orders each group by status then name", async () => {
    renderPanel(MEMBERS);
    await screen.findByText("Members (4)");

    act(() => {
      usePresenceStore.getState().apply({ user_id: 2, status: "online" });
      usePresenceStore.getState().apply({ user_id: 3, status: "afk" });
    });

    expect(screen.getByText("Owner:").textContent).toBe("Owner: ○ alice (offline)");
    expect(adminNames()).toEqual(["● bob online", "○ alice (offline)"]);
    expect(memberRows().map((row) => row.textContent)).toEqual([
      "● bob online",
      "◐ carl (AFK)",
      "○ alice (offline)",
      "○ Zed (offline)",
    ]);
    expect(screen.getAllByText(/alice/)).toHaveLength(3);
  });

  it("re-sorts members at once when a status changes", async () => {
    renderPanel(MEMBERS);
    await screen.findByText("Members (4)");
    act(() => usePresenceStore.getState().apply({ user_id: 2, status: "online" }));
    expect(memberRows()[1].textContent).toBe("○ alice (offline)");

    act(() => usePresenceStore.getState().apply({ user_id: 4, status: "online" }));

    expect(memberRows().map((row) => row.textContent)).toEqual([
      "● bob online",
      "● Zed online",
      "○ alice (offline)",
      "○ carl (offline)",
    ]);
  });

  it("keeps members with the same name in user id order", async () => {
    renderPanel([
      member(9, "Sam", "member"),
      member(1, "alice", "owner"),
      member(5, "sam", "member"),
    ]);
    await screen.findByText("Members (3)");

    expect(memberRows().map((row) => row.textContent)).toEqual([
      "○ alice (offline)",
      "○ sam (offline)",
      "○ Sam (offline)",
    ]);
  });

  it("puts the leave action and the owner notice below the members list", async () => {
    renderPanel(MEMBERS);
    const notice = await screen.findByText("You own this room and cannot leave it.");
    const list = screen.getByTestId("members-list");
    expect(list.compareDocumentPosition(notice) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const text = screen.getByRole("complementary").textContent ?? "";
    const order = ["Room info", "Public room", "Owner:", "Admins", "Members (4)"].map((label) =>
      text.indexOf(label),
    );
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(order).not.toContain(-1);
  });

  it("puts the leave button after the members list", async () => {
    renderPanel(MEMBERS, "public", { me: CARL });
    const button = await screen.findByRole("button", { name: "Leave room" });

    expect(
      screen.getByTestId("members-list").compareDocumentPosition(button) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("labels a private room", async () => {
    renderPanel(MEMBERS, "private");

    expect(await screen.findByText("Private room")).toBeTruthy();
  });

  it("counts the owner when the room has only its owner", async () => {
    renderPanel([member(1, "alice", "owner")]);

    expect(await screen.findByText("Members (1)")).toBeTruthy();
    expect(adminNames()).toEqual(["○ alice (offline)"]);
  });

  it("virtualises a thousand members", async () => {
    renderPanel(
      Array.from({ length: 1000 }, (_, index) =>
        member(
          index + 1,
          `user${String(index).padStart(4, "0")}`,
          index === 0 ? "owner" : "member",
        ),
      ),
    );

    expect(await screen.findByText("Members (1000)")).toBeTruthy();
    const rows = memberRows();
    expect(rows.length).toBeLessThan(100);
    expect(rows[0].textContent).toBe("○ user0000 (offline)");
  });

  it("reports activity on open and repaints member rows from presence.changed", async () => {
    const queryClient = renderPanel(MEMBERS);
    await screen.findByText("Members (4)");
    startSocket(queryClient, 1);
    onTestFinished(stopSocket);
    const ws = FakeWebSocket.instances[0];
    ws.open();

    const first = JSON.parse(ws.sent[0]);
    expect(first.type).toBe("activity");
    expect(first.activity.idle_ms).toBeLessThanOrEqual(61000);
    expect(typeof first.activity.idle_ms).toBe("number");

    act(() => {
      ws.receive({ type: "presence.changed", presence: { user_id: 3, status: "afk" } });
      ws.receive({ type: "presence.changed", presence: { user_id: 4, status: "online" } });
    });

    expect(memberRows().map((row) => row.textContent)).toEqual([
      "● Zed online",
      "◐ carl (AFK)",
      "○ alice (offline)",
      "○ bob (offline)",
    ]);
    const zed = memberRows()[0];
    expect(zed.querySelector("[aria-hidden]")?.textContent).toBe("●");
    expect(zed.querySelector(".sr-only")?.textContent).toBe(" online");
  });

  it("is mounted by the layout on chat routes only", async () => {
    renderLayout("/chats/7");
    expect(await screen.findByText("Members (4)")).toBeTruthy();
  });

  it("is absent from other routes", async () => {
    renderLayout("/sessions");

    expect(await screen.findByText("sessions page")).toBeTruthy();
    expect(screen.queryByText("Room info")).toBeNull();
  });
});

describe("RightPanel manage room", () => {
  it("shows the manage button to the owner and an admin and not to a member", async () => {
    renderPanel(MEMBERS);
    expect(await screen.findByRole("button", { name: "Manage room" })).toBeTruthy();
    cleanup();

    renderPanel(MEMBERS, "public", { me: { id: 2, email: "b@x.com", username: "bob" } });
    expect(await screen.findByRole("button", { name: "Manage room" })).toBeTruthy();
    cleanup();

    renderPanel(MEMBERS, "public", { me: CARL });
    await screen.findByText("Members (4)");
    expect(screen.queryByRole("button", { name: "Manage room" })).toBeNull();
  });
});

describe("RightPanel invite user", () => {
  it("opens the invite form for a plain member of a private room", async () => {
    renderPanel(MEMBERS, "private", { me: CARL });

    fireEvent.click(await screen.findByRole("button", { name: "Invite user" }));
    const dialog = await screen.findByRole("dialog", { name: "Invite user" });
    fireEvent.change(within(dialog).getByLabelText("Invite by username"), {
      target: { value: "Dave" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Send invite" }));

    expect(await within(dialog).findByText("Invitation sent to dave.")).toBeTruthy();
    const [request] = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .filter((call) => call.url.endsWith("/api/v1/rooms/7/invitations"));
    expect(await request.json()).toEqual({ username: "dave" });
  });

  it("shows no invite button on a public room", async () => {
    renderPanel(MEMBERS, "public", { me: CARL });
    await screen.findByText("Members (4)");

    expect(screen.queryByRole("button", { name: "Invite user" })).toBeNull();
  });
});

describe("RightPanel leave room", () => {
  const leaveButton = () => screen.findByRole("button", { name: "Leave room" });
  const openDialog = async () => {
    fireEvent.click(await leaveButton());
    return screen.findByRole("alertdialog", { name: "Leave #engineering-room?" });
  };

  it("tells the owner they cannot leave and offers no button", async () => {
    renderPanel(MEMBERS);

    expect(await screen.findByText("You own this room and cannot leave it.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Leave room" })).toBeNull();
  });

  it("asks for confirmation with focus on Cancel", async () => {
    renderPanel(MEMBERS, "public", { me: CARL });

    const dialog = await openDialog();

    expect(within(dialog).getByRole("button", { name: "Leave room" })).toBeTruthy();
    expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(fetch).not.toHaveBeenCalledWith(
      expect.objectContaining({ url: expect.stringContaining("/leave") }),
    );
  });

  it("leaves, drops the room from the caches and lands on the catalog with a notice", async () => {
    const queryClient = renderPanel(MEMBERS, "public", { me: CARL });
    await screen.findByText("Members (4)");
    queryClient.setQueryData(["messages", 7], { items: [], hasOlder: false });

    const dialog = await openDialog();
    fireEvent.click(within(dialog).getByRole("button", { name: "Leave room" }));

    expect((await screen.findByTestId("landing")).textContent).toBe("You left #engineering-room");
    const leaves = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .filter((request) => request.url.endsWith("/api/v1/rooms/7/leave"));
    expect(leaves.map((request) => request.method)).toEqual(["POST"]);
    expect(queryClient.getQueryData(["chat-list"])).toEqual([]);
    expect(queryClient.getQueryData(["messages", 7])).toBeUndefined();
    expect(queryClient.getQueryData(["members", 7])).toBeUndefined();
  });

  it("keeps the dialog open and shows the server text on failure", async () => {
    renderPanel(MEMBERS, "public", {
      me: CARL,
      leave: () => jsonResponse({ detail: "The owner cannot leave the room" }, 403),
    });

    const dialog = await openDialog();
    fireEvent.click(within(dialog).getByRole("button", { name: "Leave room" }));

    expect(await within(dialog).findByText("The owner cannot leave the room")).toBeTruthy();
    await waitFor(() => expect(screen.queryByTestId("landing")).toBeNull());
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });
});

describe("RightPanel dialog", () => {
  const dialogOf = (canPost: boolean, partner: { id: number; username: string } | null) => ({
    chat_id: 7,
    kind: "dm",
    room: null,
    partner_id: partner?.id ?? null,
    partner,
    can_post: canPost,
    last_read_seq: 0,
    unread_count: 0,
  });
  const BOB = { id: 2, username: "bob" };
  const PAIR = [member(1, "alice", "member"), member(2, "bob", "member")];
  const rowsOf = async () =>
    within(await screen.findByRole("list", { name: "Members" }))
      .getAllByRole("listitem")
      .map((row) => row.textContent);

  it("shows Members (2) with the partner's marker and suffix while they are friends", async () => {
    renderPanel(PAIR, "public", { chat: dialogOf(true, BOB) });
    usePresenceStore.getState().apply({ user_id: 2, status: "afk" });

    expect(await screen.findByText("Members (2)")).toBeTruthy();
    expect(await rowsOf()).toEqual(["○ alice (offline)", "◐ bob (AFK)"]);
  });

  it("has no room controls", async () => {
    renderPanel(PAIR, "private", { chat: dialogOf(true, BOB) });
    await screen.findByText("Members (2)");

    for (const label of ["Room info", "Admins", "Owner:"]) {
      expect(screen.queryByText(label)).toBeNull();
    }
    for (const name of ["Invite user", "Manage room", "Leave room"]) {
      expect(screen.queryByRole("button", { name })).toBeNull();
    }
  });

  it("shows the plain username without a marker when the dialog is read-only", async () => {
    renderPanel(PAIR, "public", { chat: dialogOf(false, BOB) });
    usePresenceStore.getState().apply({ user_id: 2, status: "online" });

    await screen.findByText("Members (2)");
    expect(await rowsOf()).toEqual(["○ alice (offline)", "bob"]);
  });

  it("adds a deleted user row from the null partner", async () => {
    renderPanel([member(1, "alice", "member")], "public", { chat: dialogOf(false, null) });

    expect(await screen.findByText("Members (2)")).toBeTruthy();
    expect(await rowsOf()).toEqual(["○ alice (offline)", "deleted user"]);
  });
});

describe("RightPanel member menu", () => {
  const PEOPLE = [
    member(1, "alice", "owner"),
    member(2, "bob", "member"),
    member(3, "carol", "member"),
  ];
  const rowButton = async (name: RegExp) =>
    within(await screen.findByTestId("members-list")).findByRole("button", { name });

  it("makes every other member's row a button and leaves the viewer's row plain", async () => {
    renderPanel(PEOPLE);
    await screen.findByText("Members (3)");

    expect(await rowButton(/bob/)).toBeTruthy();
    expect(await rowButton(/carol/)).toBeTruthy();
    expect(
      within(screen.getByTestId("members-list")).queryByRole("button", { name: /alice/ }),
    ).toBeNull();
    expect(within(screen.getByTestId("members-list")).getAllByRole("button")).toHaveLength(2);
  });

  it("offers only the two user-level actions", async () => {
    renderPanel(PEOPLE);

    fireEvent.keyDown(await rowButton(/bob/), { key: "Enter" });

    const menu = await screen.findByRole("menu");
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((item) => item.textContent),
    ).toEqual(["Send friend request", "Ban user"]);
  });

  it("confirms and bans the chosen member", async () => {
    renderPanel(PEOPLE);

    fireEvent.keyDown(await rowButton(/bob/), { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Ban user" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Ban bob?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Ban user" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const [ban] = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .filter((call) => call.url.endsWith("/api/v1/user-bans/"));
    expect(ban.method).toBe("POST");
    expect(await ban.json()).toEqual({ username: "bob" });
  });

  it("gives a dialog chat's panel no member menu", async () => {
    renderPanel([member(1, "alice", "member"), member(2, "bob", "member")], "public", {
      chat: {
        chat_id: 7,
        kind: "dm",
        room: null,
        partner_id: 2,
        partner: { id: 2, username: "bob" },
        can_post: true,
        last_read_seq: 0,
        unread_count: 0,
      },
    });
    await screen.findByText("Members (2)");

    expect(within(screen.getByRole("list", { name: "Members" })).queryAllByRole("button")).toEqual(
      [],
    );
  });
});
