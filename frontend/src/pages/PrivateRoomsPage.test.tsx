import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import PrivateRoomsPage from "./PrivateRoomsPage";

const room = (chatId: number, name: string, visibility: "public" | "private" = "private") => ({
  chat_id: chatId,
  name,
  description: "",
  visibility,
  owner_id: 2,
  owner: { id: 2, username: "alice" },
});

const invitation = (chatId: number, name: string) => ({
  chat_id: chatId,
  room: room(chatId, name),
  inviter_id: 2,
  inviter: { id: 2, username: "alice" },
  created_at: new Date(2026, 10, 27, 14, 5).toISOString(),
});

const chat = (chatId: number, name: string, visibility: "public" | "private" = "private") => ({
  chat_id: chatId,
  kind: "room",
  last_read_seq: 0,
  unread_count: 0,
  room: room(chatId, name, visibility),
});

function Probe() {
  return <p data-testid="path">{useLocation().pathname}</p>;
}

type Answers = {
  invitations?: unknown[];
  chats?: unknown[];
  accept?: () => Response;
  decline?: () => Response;
};

function mockApi({
  invitations = [],
  chats = [],
  accept = () => jsonResponse(room(9, "core-team"), 201),
  decline = () => new Response(null, { status: 204 }),
}: Answers) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/invitations/" && method === "GET")
      return jsonResponse(invitations, 200);
    if (pathname === "/api/v1/chats/") return jsonResponse(chats, 200);
    if (pathname.endsWith("/accept") && method === "POST") return accept();
    if (pathname.startsWith("/api/v1/invitations/") && method === "DELETE") return decline();
    throw new Error(`unexpected request ${method} ${url}`);
  });
}

function renderPage(answers: Answers) {
  mockApi(answers);
  return renderAt(
    <Routes>
      <Route path="/private-rooms" element={<PrivateRoomsPage />} />
      <Route path="/chats/:chatId" element={<Probe />} />
    </Routes>,
    "/private-rooms",
  );
}

const requests = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => {
    const { url, method } = input as Request;
    return `${method} ${new URL(url).pathname}`;
  });

const row = (text: string) =>
  screen.getAllByRole("listitem").find((item) => item.textContent?.includes(text)) as HTMLElement;

afterEach(() => vi.restoreAllMocks());

describe("PrivateRoomsPage", () => {
  it("lists a pending invitation with Accept and Decline", async () => {
    renderPage({ invitations: [invitation(9, "core-team")] });

    expect(await screen.findByRole("heading", { name: "Private Rooms" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Pending invitations" })).toBeTruthy();
    const item = await screen.findByText("#core-team, invited by alice, 2026-11-27 14:05", {
      exact: false,
    });
    expect(item.textContent).toBe("#core-team, invited by alice, 2026-11-27 14:05");
    const invited = row("core-team");
    expect(within(invited).getByRole("button", { name: "Accept" })).toBeTruthy();
    expect(within(invited).getByRole("button", { name: "Decline" })).toBeTruthy();
    expect(screen.queryByText("No pending invitations")).toBeNull();
  });

  it("says so when there are no invitations", async () => {
    renderPage({});

    await screen.findByText("No pending invitations");
  });

  it("lists the private rooms from the chat list with Open and leaves public rooms out", async () => {
    renderPage({ chats: [chat(5, "zeta"), chat(6, "alpha"), chat(7, "lobby", "public")] });

    await screen.findByRole("heading", { name: "Your private rooms" });
    await screen.findByText("# alpha");
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "# alphaOpen",
      "# zetaOpen",
    ]);
    expect(within(row("alpha")).getByRole("link", { name: "Open" }).getAttribute("href")).toBe(
      "/chats/6",
    );
  });

  it("says so when the user has no private rooms", async () => {
    renderPage({ chats: [chat(7, "lobby", "public")] });

    await screen.findByText("No private rooms");
  });

  it("accepts, refreshes the chat list and opens the room", async () => {
    const queryClient = renderPage({
      invitations: [invitation(9, "core-team")],
      chats: [],
    });
    fireEvent.click(await screen.findByRole("button", { name: "Accept" }));

    await waitFor(() => expect(screen.getByTestId("path").textContent).toBe("/chats/9"));
    expect(requests()).toContain("POST /api/v1/invitations/9/accept");
    expect(requests().filter((entry) => entry === "GET /api/v1/chats/")).toHaveLength(2);
    expect(queryClient.getQueryData(["invitations"])).toEqual([]);
  });

  it("declines at once without a confirmation and removes the row", async () => {
    const confirm = vi.spyOn(window, "confirm");
    renderPage({ invitations: [invitation(9, "core-team"), invitation(8, "other")] });
    await screen.findByText("#core-team", { exact: false });

    fireEvent.click(within(row("core-team")).getByRole("button", { name: "Decline" }));

    await waitFor(() => expect(screen.queryByText("#core-team", { exact: false })).toBeNull());
    expect(screen.getByText("#other", { exact: false })).toBeTruthy();
    expect(requests()).toContain("DELETE /api/v1/invitations/9");
    expect(confirm).not.toHaveBeenCalled();
  });

  it("shows a vanished invitation's refusal under that row", async () => {
    renderPage({
      invitations: [invitation(9, "core-team"), invitation(8, "other")],
      decline: () => jsonResponse({ detail: "This invitation no longer exists" }, 404),
    });
    await screen.findByText("#core-team", { exact: false });

    fireEvent.click(within(row("core-team")).getByRole("button", { name: "Decline" }));

    const refusal = await screen.findByText("This invitation no longer exists");
    expect(row("core-team").contains(refusal)).toBe(true);
    expect(row("other").contains(refusal)).toBe(false);
  });

  it("shows a ban under the row on accept and stays on the page", async () => {
    renderPage({
      invitations: [invitation(9, "core-team")],
      accept: () => jsonResponse({ detail: "You are banned from this room" }, 403),
    });

    fireEvent.click(await screen.findByRole("button", { name: "Accept" }));

    const refusal = await screen.findByText("You are banned from this room");
    expect(row("core-team").contains(refusal)).toBe(true);
    expect(screen.queryByTestId("path")).toBeNull();
  });
});
