import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import ContactsPage from "./ContactsPage";

const ME = { id: 1, email: "a@x.com", username: "alice" };

const friendRequest = (
  id: number,
  sender: string,
  recipient: string,
  text: string | null = null,
) => {
  const user = (name: string) => ({ id: name === "alice" ? 1 : name.length, username: name });
  return {
    id,
    sender_id: user(sender).id,
    sender: user(sender),
    recipient_id: user(recipient).id,
    recipient: user(recipient),
    text,
  };
};

type Answers = {
  requests?: unknown[];
  send?: () => Response;
  accept?: () => Response;
  remove?: () => Response;
};

function renderPage({
  requests = [],
  send = () => jsonResponse(friendRequest(7, "alice", "bob"), 201),
  accept = () => new Response(null, { status: 204 }),
  remove = () => new Response(null, { status: 204 }),
}: Answers = {}) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/friend-requests/" && method === "GET")
      return jsonResponse(requests, 200);
    if (pathname === "/api/v1/friend-requests/" && method === "POST") return send();
    if (pathname.endsWith("/accept") && method === "POST") return accept();
    if (pathname.startsWith("/api/v1/friend-requests/") && method === "DELETE") return remove();
    throw new Error(`unexpected request ${method} ${url}`);
  });
  return renderAt(<ContactsPage />);
}

const calls = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => {
    const { url, method } = input as Request;
    return `${method} ${new URL(url).pathname}`;
  });

const row = (text: string) =>
  screen.getAllByRole("listitem").find((item) => item.textContent?.includes(text)) as HTMLElement;

afterEach(() => vi.restoreAllMocks());

describe("ContactsPage request form", () => {
  it("sends the lowercased username and the message and confirms", async () => {
    renderPage();
    fireEvent.change(await screen.findByLabelText("Add friend by username"), {
      target: { value: "Bob" },
    });
    fireEvent.change(screen.getByLabelText("Message (optional)"), { target: { value: "hi" } });
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));

    await screen.findByText("Friend request sent to bob");
    const post = calls().indexOf("POST /api/v1/friend-requests/");
    expect(await sentRequest(post)).toMatchObject({ body: { username: "bob", text: "hi" } });
    expect((screen.getByLabelText("Add friend by username") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("Message (optional)") as HTMLTextAreaElement).value).toBe("");
  });

  it("sends an empty message as null", async () => {
    renderPage();
    fireEvent.change(await screen.findByLabelText("Add friend by username"), {
      target: { value: "bob" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));

    await screen.findByText("Friend request sent to bob");
    const post = calls().indexOf("POST /api/v1/friend-requests/");
    expect((await sentRequest(post)).body.text).toBeNull();
  });

  it("shows the server's refusal under the form", async () => {
    renderPage({ send: () => jsonResponse({ detail: 'No user named "nobody"' }, 404) });
    fireEvent.change(await screen.findByLabelText("Add friend by username"), {
      target: { value: "nobody" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));

    await screen.findByText('No user named "nobody"');
    expect(screen.queryByText("Friend request sent to nobody")).toBeNull();
  });
});

describe("ContactsPage incoming requests", () => {
  it("lists the sender and the text with Accept and Decline, and leaves outgoing out", async () => {
    renderPage({
      requests: [
        friendRequest(1, "bob", "alice", "let's chat"),
        friendRequest(2, "alice", "carol"),
      ],
    });

    expect(await screen.findByRole("heading", { name: "Incoming requests" })).toBeTruthy();
    const incoming = await screen.findByText("bob: let's chat");
    const item = incoming.closest("li") as HTMLElement;
    expect(within(item).getByRole("button", { name: "Accept" })).toBeTruthy();
    expect(within(item).getByRole("button", { name: "Decline" })).toBeTruthy();
    expect(screen.queryByText("carol", { exact: false })).toBeNull();
    expect(screen.queryByText("No incoming requests")).toBeNull();
  });

  it("says so when nothing is incoming", async () => {
    renderPage({ requests: [friendRequest(2, "alice", "carol")] });

    await screen.findByText("No incoming requests");
  });

  it("accepts at once and drops the row", async () => {
    renderPage({ requests: [friendRequest(1, "bob", "alice"), friendRequest(3, "dave", "alice")] });
    await screen.findByText("bob");

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Accept" }));

    await waitFor(() => expect(screen.queryByText("bob")).toBeNull());
    expect(screen.getByText("dave")).toBeTruthy();
    expect(calls()).toContain("POST /api/v1/friend-requests/1/accept");
  });

  it("declines at once without a confirmation and drops the row", async () => {
    const confirm = vi.spyOn(window, "confirm");
    renderPage({ requests: [friendRequest(1, "bob", "alice")] });
    await screen.findByText("bob");

    fireEvent.click(screen.getByRole("button", { name: "Decline" }));

    await screen.findByText("No incoming requests");
    expect(calls()).toContain("DELETE /api/v1/friend-requests/1");
    expect(confirm).not.toHaveBeenCalled();
  });

  it("shows a refusal under that row", async () => {
    renderPage({
      requests: [friendRequest(1, "bob", "alice"), friendRequest(3, "dave", "alice")],
      accept: () => jsonResponse({ detail: "This friend request no longer exists" }, 404),
    });
    await screen.findByText("bob");

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Accept" }));

    const refusal = await screen.findByText("This friend request no longer exists");
    expect(row("bob").contains(refusal)).toBe(true);
    expect(row("dave").contains(refusal)).toBe(false);
  });

  it("renders request text as plain text", async () => {
    renderPage({ requests: [friendRequest(1, "bob", "alice", "<b>hi</b>")] });

    expect((await screen.findByText("bob: <b>hi</b>")).querySelector("b")).toBeNull();
  });
});
