import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { useChatStore } from "./state/chatStore";
import { FakeWebSocket } from "./test-setup";
import { jsonResponse, renderAt } from "./test-utils";
import { stopSocket } from "./ws/socket";

const USER = { id: 1, email: "a@x.com", username: "alice" };

const chat = (chatId: number, name: string, visibility: "public" | "private") => ({
  chat_id: chatId,
  kind: "room",
  room: {
    chat_id: chatId,
    name,
    description: "",
    visibility,
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

function answerMe(response: () => Response, chats: unknown[] = []) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/users/me") return response();
    if (pathname === "/api/v1/chats/") return jsonResponse(chats, 200);
    if (pathname === "/api/v1/invitations/") return jsonResponse([], 200);
    if (pathname === "/api/v1/friend-requests/") return jsonResponse([], 200);
    if (pathname === "/api/v1/rooms/")
      return jsonResponse({ items: [], total: 0, page: 1, size: 0, pages: 1 }, 200);
    if (/^\/api\/v1\/chats\/\d+\/messages$/.test(pathname))
      return jsonResponse({ items: [], has_more: false }, 200);
    if (url.endsWith("/api/v1/auth/logout") && method === "POST")
      return new Response(null, { status: 204 });
    throw new Error(`unexpected request ${method} ${url}`);
  });
}

const guest = () => jsonResponse({ detail: "Not authenticated" }, 401);
const alice = () => jsonResponse(USER, 200);

describe("App routes", () => {
  beforeEach(() => localStorage.clear());
  afterEach(stopSocket);

  it("sends a guest from / to the Sign in screen", async () => {
    answerMe(guest);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Register" })).toBeTruthy();
  });

  it.each(["/login", "/register"])(
    "sends a signed-in user from %s through the landing to the catalog",
    async (path) => {
      answerMe(alice);
      renderAt(<App />, path);

      expect(await screen.findByRole("heading", { name: "Public Rooms" })).toBeTruthy();
      expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    },
  );

  it("opens the stored last chat when it is still in the list", async () => {
    localStorage.setItem("lastChat:1", "7");
    answerMe(alice, [chat(5, "alpha", "public"), chat(7, "stored-room", "private")]);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "# stored-room" })).toBeTruthy();
  });

  it("opens the first public room in sidebar order when the stored chat is gone", async () => {
    localStorage.setItem("lastChat:1", "99");
    answerMe(alice, [
      chat(1, "zeta", "public"),
      chat(2, "alpha", "public"),
      chat(3, "core", "private"),
    ]);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "# alpha" })).toBeTruthy();
  });

  it("opens the only private room when there are no public rooms", async () => {
    answerMe(alice, [chat(3, "core", "private")]);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "# core" })).toBeTruthy();
  });

  it("opens the Public Rooms catalog when the user has no rooms", async () => {
    answerMe(alice);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "Public Rooms" })).toBeTruthy();
  });

  it("lists the menu labels in order", async () => {
    answerMe(alice);
    renderAt(<App />, "/sessions");

    const header = (await screen.findByRole("banner")) as HTMLElement;
    const labels = [...header.querySelectorAll("a, button")].map((item) => item.textContent);

    expect(labels).toEqual([
      "ChatLogo",
      "Public Rooms",
      "Private Rooms",
      "Contacts",
      "Sessions",
      "Profile ▼",
      "Sign out",
    ]);
  });

  it("opens the Profile page through the dropdown", async () => {
    answerMe(alice);
    renderAt(<App />, "/");

    fireEvent.pointerDown(await screen.findByRole("button", { name: "Profile ▼" }), {
      button: 0,
      ctrlKey: false,
      pointerType: "mouse",
    });
    expect(await screen.findByText("alice")).toBeTruthy();
    fireEvent.click(screen.getByRole("menuitem", { name: "Change password" }));

    expect(await screen.findByRole("heading", { name: "Profile" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Change password" })).toBeTruthy();
  });

  it("opens the Contacts page at /contacts", async () => {
    answerMe(alice);
    renderAt(<App />, "/contacts");

    expect(await screen.findByLabelText("Add friend by username")).toBeTruthy();
  });

  it("opens the Private Rooms page at /private-rooms", async () => {
    answerMe(alice);
    renderAt(<App />, "/private-rooms");

    const main = await screen.findByRole("main");
    expect(within(main).getByRole("heading", { name: "Private Rooms" })).toBeTruthy();
    expect(await within(main).findByText("No pending invitations")).toBeTruthy();
  });

  it("sends the removed password path through the landing", async () => {
    answerMe(alice);
    renderAt(<App />, "/change-password");

    expect(await screen.findByRole("heading", { name: "Public Rooms" })).toBeTruthy();
  });

  it("signs out and returns to the Sign in screen", async () => {
    answerMe(alice);
    renderAt(<App />, "/");

    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  });

  it("opens one socket for the signed-in user and closes it before the logout request", async () => {
    answerMe(alice);
    const answer = vi.mocked(fetch).getMockImplementation() as typeof fetch;
    let closeCodeAtLogout: number | undefined;
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      if ((input as Request).url.endsWith("/api/v1/auth/logout"))
        closeCodeAtLogout = FakeWebSocket.instances[0].closeCode;
      return answer(input, init);
    });
    renderAt(<App />, "/");

    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(closeCodeAtLogout).toBe(1000);
  });

  it("restarts the socket and stays signed in when the logout request fails", async () => {
    answerMe(alice);
    const answer = vi.mocked(fetch).getMockImplementation() as typeof fetch;
    vi.mocked(fetch).mockImplementation(async (input, init) =>
      (input as Request).url.endsWith("/api/v1/auth/logout")
        ? jsonResponse({ detail: "down" }, 500)
        : answer(input, init),
    );
    renderAt(<App />, "/");

    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    await waitFor(() => expect(FakeWebSocket.instances).toHaveLength(2));
    expect(FakeWebSocket.instances[0].closeCode).toBe(1000);
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  });

  it("resets the chat store on sign out", async () => {
    answerMe(alice);
    renderAt(<App />, "/");
    await screen.findByRole("button", { name: "Sign out" });
    useChatStore.setState({
      pending: {
        7: [{ client_msg_id: "x", text: "secret", reply_to_seq: null, status: "failed" }],
      },
      revoked: { 7: "You left" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(useChatStore.getState().pending).toEqual({});
    expect(useChatStore.getState().revoked).toEqual({});
  });

  it("drops cached per-user data on sign out", async () => {
    answerMe(alice);
    const queryClient = renderAt(<App />, "/");
    queryClient.setQueryData(["sessions"], { items: [] });

    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(queryClient.getQueryData(["sessions"])).toBeUndefined();
  });
});
