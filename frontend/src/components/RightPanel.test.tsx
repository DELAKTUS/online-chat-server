import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { VirtuosoMockContext } from "react-virtuoso";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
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

type Options = { me?: typeof ME; leave?: () => Response };

function mockApi(
  members: unknown[],
  visibility: "public" | "private" = "public",
  { me = ME, leave = () => new Response(null, { status: 204 }) }: Options = {},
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
    if (pathname === "/api/v1/chats/") return jsonResponse([chatOf(visibility)], 200);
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

const memberRows = () => within(screen.getByTestId("members-list")).getAllByText(/\S/);

describe("RightPanel", () => {
  it("shows room info, owner, admins and the sorted members", async () => {
    renderPanel(MEMBERS);

    expect(await screen.findByText("Members (4)")).toBeTruthy();
    expect(screen.getByText("Room info")).toBeTruthy();
    expect(screen.getByText("Public room")).toBeTruthy();
    expect(screen.getByText("Owner: alice")).toBeTruthy();
    expect(screen.getByText("Admins")).toBeTruthy();
    expect(adminNames()).toEqual(["alice", "bob"]);
    expect(memberRows().map((row) => row.textContent)).toEqual(["alice", "bob", "carl", "Zed"]);
  });

  it("labels a private room", async () => {
    renderPanel(MEMBERS, "private");

    expect(await screen.findByText("Private room")).toBeTruthy();
  });

  it("counts the owner when the room has only its owner", async () => {
    renderPanel([member(1, "alice", "owner")]);

    expect(await screen.findByText("Members (1)")).toBeTruthy();
    expect(adminNames()).toEqual(["alice"]);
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
    expect(rows[0].textContent).toBe("user0000");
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
