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
  it("lists the sender and the text with Accept and Decline, and none on outgoing ones", async () => {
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
    expect(within(row("carol")).queryByRole("button", { name: "Accept" })).toBeNull();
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

describe("ContactsPage outgoing requests", () => {
  it("lists the recipient and the text with Cancel request, after the incoming block", async () => {
    renderPage({
      requests: [friendRequest(1, "bob", "alice"), friendRequest(2, "alice", "carol", "hello")],
    });

    const outgoing = await screen.findByText("carol: hello");
    const item = outgoing.closest("li") as HTMLElement;
    expect(within(item).getByRole("button", { name: "Cancel request" })).toBeTruthy();
    expect(screen.queryByText("bob", { exact: false })).toBeTruthy();
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "Incoming requests",
      "Outgoing requests",
    ]);
    expect(screen.queryByText("No outgoing requests")).toBeNull();
  });

  it("says so when nothing is outgoing", async () => {
    renderPage({ requests: [friendRequest(1, "bob", "alice")] });

    await screen.findByText("No outgoing requests");
  });

  it("cancels at once without a confirmation and drops the row", async () => {
    const confirm = vi.spyOn(window, "confirm");
    renderPage({
      requests: [friendRequest(2, "alice", "carol"), friendRequest(4, "alice", "dave")],
    });
    await screen.findByText("carol");

    fireEvent.click(within(row("carol")).getByRole("button", { name: "Cancel request" }));

    await waitFor(() => expect(screen.queryByText("carol")).toBeNull());
    expect(screen.getByText("dave")).toBeTruthy();
    expect(calls()).toContain("DELETE /api/v1/friend-requests/2");
    expect(confirm).not.toHaveBeenCalled();
  });
});

describe("ContactsPage crossing request", () => {
  const CROSSING = "bob has already sent you a friend request";

  async function sendTo(name: string) {
    fireEvent.change(await screen.findByLabelText("Add friend by username"), {
      target: { value: name },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send request" }));
  }

  const formOf = async (text: string) =>
    (await screen.findByText(text)).closest("form") as HTMLElement;

  it("offers Accept and Decline on bob's request and accepts that id", async () => {
    renderPage({
      requests: [friendRequest(6, "dave", "alice"), friendRequest(5, "bob", "alice")],
      send: () => jsonResponse({ detail: CROSSING }, 409),
    });
    await screen.findByText("bob");

    await sendTo("bob");

    const form = await formOf(CROSSING);
    fireEvent.click(within(form).getByRole("button", { name: "Accept" }));

    await waitFor(() => expect(calls()).toContain("POST /api/v1/friend-requests/5/accept"));
    expect(calls()).not.toContain("POST /api/v1/friend-requests/6/accept");
    await waitFor(() => expect(screen.queryByText(CROSSING)).toBeNull());
  });

  it("declines that same request", async () => {
    renderPage({
      requests: [friendRequest(6, "dave", "alice"), friendRequest(5, "bob", "alice")],
      send: () => jsonResponse({ detail: CROSSING }, 409),
    });
    await screen.findByText("bob");

    await sendTo("bob");

    fireEvent.click(within(await formOf(CROSSING)).getByRole("button", { name: "Decline" }));

    await waitFor(() => expect(calls()).toContain("DELETE /api/v1/friend-requests/5"));
    expect(calls()).not.toContain("DELETE /api/v1/friend-requests/6");
  });

  it("shows only the text when bob's request is not cached", async () => {
    renderPage({
      requests: [friendRequest(6, "dave", "alice")],
      send: () => jsonResponse({ detail: CROSSING }, 409),
    });
    await screen.findByText("dave");

    await sendTo("bob");

    const form = await formOf(CROSSING);
    expect(within(form).queryByRole("button", { name: "Accept" })).toBeNull();
    expect(within(form).queryByRole("button", { name: "Decline" })).toBeNull();
  });

  it.each([
    [409, "You are already friends with bob"],
    [409, "A friend request to bob is already pending"],
    [403, "You cannot send a friend request to this user"],
  ])("shows %s %s verbatim", async (status, detail) => {
    renderPage({ send: () => jsonResponse({ detail }, status) });

    await sendTo("bob");

    const form = await formOf(detail);
    expect(within(form).queryByRole("button", { name: "Accept" })).toBeNull();
  });
});
