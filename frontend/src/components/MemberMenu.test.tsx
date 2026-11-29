import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import MemberMenu from "./MemberMenu";

const BOB = { id: 2, username: "bob" };

const bobsRequest = {
  id: 5,
  sender_id: 2,
  sender: BOB,
  recipient_id: 1,
  recipient: { id: 1, username: "alice" },
  text: null,
};

function renderMenu({
  requests = [] as unknown[],
  send = () => jsonResponse({ ...bobsRequest, id: 7 }, 201),
} = {}) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/friend-requests/" && method === "GET")
      return jsonResponse(requests, 200);
    if (pathname === "/api/v1/friend-requests/" && method === "POST") return send();
    if (pathname.endsWith("/accept") && method === "POST")
      return new Response(null, { status: 204 });
    throw new Error(`unexpected request ${method} ${url}`);
  });
  renderAt(<MemberMenu username="bob">bob</MemberMenu>);
}

async function openDialog() {
  fireEvent.keyDown(screen.getByRole("button", { name: "bob" }), { key: "Enter" });
  fireEvent.click(await screen.findByRole("menuitem", { name: "Send friend request" }));
  return screen.findByRole("dialog", { name: "Send friend request to bob" });
}

const posts = () =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => input as Request)
    .filter((call) => call.method === "POST");

describe("MemberMenu friend request dialog", () => {
  it("opens a dialog with the message field and no username input", async () => {
    renderMenu();

    const dialog = await openDialog();

    expect(within(dialog).getByLabelText("Message (optional)")).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "Send request" })).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "Close" })).toBeTruthy();
    expect(within(dialog).queryByLabelText("Add friend by username")).toBeNull();
  });

  it("sends the request for bob with the message", async () => {
    renderMenu();
    const dialog = await openDialog();

    fireEvent.change(within(dialog).getByLabelText("Message (optional)"), {
      target: { value: "hi" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Send request" }));

    expect(await within(dialog).findByText("Friend request sent to bob")).toBeTruthy();
    const [request] = posts();
    expect(new URL(request.url).pathname).toBe("/api/v1/friend-requests/");
    expect(await request.json()).toEqual({ username: "bob", text: "hi" });
  });

  it.each([
    [409, "You are already friends with bob"],
    [403, "You cannot send a friend request to this user"],
  ])("shows the %i refusal text from the server", async (status, detail) => {
    renderMenu({ send: () => jsonResponse({ detail }, status) });
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "Send request" }));

    expect(await within(dialog).findByText(detail)).toBeTruthy();
    expect(within(dialog).queryByRole("button", { name: "Accept" })).toBeNull();
  });

  it("offers Accept and Decline on bob's own request when it crosses", async () => {
    const detail = "bob has already sent you a friend request";
    renderMenu({ requests: [bobsRequest], send: () => jsonResponse({ detail }, 409) });
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "Send request" }));
    expect(await within(dialog).findByText(detail)).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "Decline" })).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Accept" }));

    await waitFor(() =>
      expect(posts().map((call) => new URL(call.url).pathname)).toContain(
        "/api/v1/friend-requests/5/accept",
      ),
    );
  });
});
