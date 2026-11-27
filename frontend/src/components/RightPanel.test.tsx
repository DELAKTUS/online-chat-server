import { screen, within } from "@testing-library/react";
import { Route, Routes } from "react-router";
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

const MEMBERS = [
  member(4, "Zed", "member"),
  member(1, "alice", "owner"),
  member(2, "bob", "admin"),
  member(3, "carl", "member"),
];

function mockApi(members: unknown[], visibility: "public" | "private" = "public") {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/chats/") return jsonResponse([chatOf(visibility)], 200);
    if (pathname === "/api/v1/chats/7/members") return jsonResponse(members, 200);
    throw new Error(`unexpected request ${pathname}`);
  });
}

function renderPanel(members: unknown[], visibility: "public" | "private" = "public") {
  mockApi(members, visibility);
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route path="/chats/:chatId" element={<RightPanel chatId={7} />} />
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
