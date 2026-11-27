import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { jsonResponse, renderAt } from "./test-utils";

const USER = { id: 1, email: "a@x.com", username: "alice" };

function answerMe(response: () => Response) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    if (url.endsWith("/api/v1/users/me")) return response();
    if (url.endsWith("/api/v1/chats/")) return jsonResponse([], 200);
    if (url.endsWith("/api/v1/auth/logout") && method === "POST")
      return new Response(null, { status: 204 });
    throw new Error(`unexpected request ${method} ${url}`);
  });
}

const guest = () => jsonResponse({ detail: "Not authenticated" }, 401);
const alice = () => jsonResponse(USER, 200);

describe("App routes", () => {
  it("sends a guest from / to the Sign in screen", async () => {
    answerMe(guest);
    renderAt(<App />, "/");

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Register" })).toBeTruthy();
  });

  it.each(["/login", "/register"])(
    "sends a signed-in user from %s to the home screen",
    async (path) => {
      answerMe(alice);
      renderAt(<App />, path);

      expect(await screen.findByText("Signed in as alice")).toBeTruthy();
      expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    },
  );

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

  it.each([
    ["/private-rooms", "Private rooms are listed in the sidebar under ROOMS."],
    ["/contacts", "No contacts yet"],
  ])("shows the placeholder line at %s", async (path, text) => {
    answerMe(alice);
    renderAt(<App />, path);

    expect((await screen.findByRole("main")).textContent).toBe(text);
  });

  it("sends the removed password path to the home screen", async () => {
    answerMe(alice);
    renderAt(<App />, "/change-password");

    expect(await screen.findByText("Signed in as alice")).toBeTruthy();
  });

  it("signs out and returns to the Sign in screen", async () => {
    answerMe(alice);
    renderAt(<App />, "/");

    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(screen.queryByText("Signed in as alice")).toBeNull();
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
