import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DATE_TIME } from "../dates";
import { usePresenceStore } from "../state/presenceStore";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import { handleServerEvent } from "../ws/events";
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

const USER_IDS: Record<string, number> = { bob: 2, carol: 3, dave: 4 };

const dialog = (chatId: number, name: string, canPost = true) => ({
  chat_id: chatId,
  kind: "dm",
  room: null,
  partner_id: USER_IDS[name],
  partner: { id: USER_IDS[name], username: name },
  can_post: canPost,
  last_read_seq: 0,
  unread_count: 0,
});

const userBan = (name: string, createdAt = "2026-11-27T09:05:00") => ({
  banned_id: USER_IDS[name],
  banned: { id: USER_IDS[name], username: name },
  created_at: createdAt,
});

type Answers = {
  requests?: unknown[];
  chats?: unknown[];
  bans?: unknown[];
  send?: () => Response;
  accept?: () => Response;
  remove?: () => Response;
  unfriend?: () => Response;
  ban?: () => Response;
  unban?: () => Response;
};

function Location() {
  return <output>{useLocation().pathname}</output>;
}

function renderPage({
  requests = [],
  chats = [],
  bans = [],
  send = () => jsonResponse(friendRequest(7, "alice", "bob"), 201),
  accept = () => new Response(null, { status: 204 }),
  remove = () => new Response(null, { status: 204 }),
  unfriend = () => new Response(null, { status: 204 }),
  ban = () => jsonResponse(userBan("bob"), 201),
  unban = () => new Response(null, { status: 204 }),
}: Answers = {}) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const { pathname } = new URL(url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/chats/") return jsonResponse(chats, 200);
    if (pathname === "/api/v1/user-bans/" && method === "GET") return jsonResponse(bans, 200);
    if (pathname === "/api/v1/user-bans/" && method === "POST") return ban();
    if (pathname.startsWith("/api/v1/user-bans/") && method === "DELETE") return unban();
    if (pathname.startsWith("/api/v1/friends/") && method === "DELETE") return unfriend();
    if (pathname === "/api/v1/friend-requests/" && method === "GET")
      return jsonResponse(requests, 200);
    if (pathname === "/api/v1/friend-requests/" && method === "POST") return send();
    if (pathname.endsWith("/accept") && method === "POST") return accept();
    if (pathname.startsWith("/api/v1/friend-requests/") && method === "DELETE") return remove();
    throw new Error(`unexpected request ${method} ${url}`);
  });
  return renderAt(
    <>
      <ContactsPage />
      <Location />
    </>,
  );
}

const calls = () =>
  vi.mocked(fetch).mock.calls.map(([input]) => {
    const { url, method } = input as Request;
    return `${method} ${new URL(url).pathname}`;
  });

const row = (text: string) =>
  screen.getAllByRole("listitem").find((item) => item.textContent?.includes(text)) as HTMLElement;

afterEach(() => {
  vi.restoreAllMocks();
  usePresenceStore.setState({ byUser: {} });
});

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

  it("drops a pending request at once when its sender's account is deleted", async () => {
    const queryClient = renderPage({ requests: [friendRequest(1, "erin", "alice", "hi")] });
    await screen.findByText("erin: hi");
    const before = calls().length;

    await act(async () =>
      handleServerEvent(queryClient, { type: "user.deleted", user: { id: "erin".length } }, 1),
    );

    await screen.findByText("No incoming requests");
    expect(screen.queryByText("erin: hi")).toBeNull();
    expect(calls()).toHaveLength(before);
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

describe("ContactsPage friends", () => {
  const friendsOf = async () =>
    (await screen.findByRole("heading", { name: "Friends" })).nextElementSibling as HTMLElement;

  it("orders the blocks as the form, Friends, Incoming, Outgoing and Banned users", async () => {
    renderPage();

    await screen.findByText("No friends yet");
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "Friends",
      "Incoming requests",
      "Outgoing requests",
      "Banned users",
    ]);
  });

  it("lists can_post dialogs by username with presence and the suffix", async () => {
    usePresenceStore.setState({ byUser: { 2: "online" } });
    renderPage({ chats: [dialog(12, "carol"), dialog(11, "bob"), dialog(13, "dave", false)] });

    await screen.findByText("bob", { exact: false });
    const rows = within(await friendsOf()).getAllByRole("listitem");
    expect(rows.map((item) => item.textContent)).toEqual([
      expect.stringContaining("● bob"),
      expect.stringContaining("○ carol (offline)"),
    ]);
    expect(screen.queryByText("dave", { exact: false })).toBeNull();
    expect(screen.queryByText("No friends yet")).toBeNull();
  });

  it("drops a friend at once when their account is deleted", async () => {
    const queryClient = renderPage({ chats: [dialog(11, "bob"), dialog(12, "carol")] });
    await screen.findByText("carol", { exact: false });
    const before = calls().length;

    await act(async () =>
      handleServerEvent(queryClient, { type: "user.deleted", user: { id: USER_IDS.carol } }, 1),
    );

    await waitFor(() => expect(screen.queryByText("carol", { exact: false })).toBeNull());
    expect(within(await friendsOf()).getAllByRole("listitem")).toHaveLength(1);
    expect(row("bob")).toBeTruthy();
    expect(calls()).toHaveLength(before);
  });

  it("shows the AFK suffix", async () => {
    usePresenceStore.setState({ byUser: { 2: "afk" } });
    renderPage({ chats: [dialog(11, "bob")] });

    await screen.findByText("bob", { exact: false });
    expect(row("bob").textContent).toContain("◐ bob (AFK)");
  });

  it("says so when there are no friends", async () => {
    renderPage({ chats: [dialog(13, "dave", false)] });

    await screen.findByText("No friends yet");
  });

  it("opens the dialog from Message", async () => {
    renderPage({ chats: [dialog(11, "bob")] });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Message" }));

    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("/chats/11"));
  });

  it("confirms Remove friend with the decided text and deletes the friendship", async () => {
    renderPage({ chats: [dialog(11, "bob")] });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Remove friend" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Remove bob from friends?")).toBeTruthy();
    expect(
      confirm.getByText(
        "Your conversation with bob becomes read-only. You can send a new friend request later.",
      ),
    ).toBeTruthy();
    expect(calls()).not.toContain("DELETE /api/v1/friends/2");
    fireEvent.click(confirm.getByRole("button", { name: "Remove friend" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls()).toContain("DELETE /api/v1/friends/2");
  });

  it("cancels Remove friend without a request", async () => {
    renderPage({ chats: [dialog(11, "bob")] });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Remove friend" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Cancel" }),
    );

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls().filter((call) => call.startsWith("DELETE"))).toEqual([]);
  });

  it("keeps the dialog open with the refusal when removing fails", async () => {
    renderPage({
      chats: [dialog(11, "bob")],
      unfriend: () => jsonResponse({ detail: "You are not friends with bob" }, 404),
    });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Remove friend" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Remove friend" }),
    );

    const confirm = within(await screen.findByRole("alertdialog"));
    await confirm.findByText("You are not friends with bob");
  });
});

describe("ContactsPage ban user", () => {
  const BAN_TEXT =
    "bob will no longer be able to message you, send you friend requests or invite you to rooms. Your friendship ends and your conversation becomes read-only. Unbanning does not restore the friendship.";

  it("confirms from a friend row and posts the username", async () => {
    renderPage({ chats: [dialog(11, "bob")] });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Ban user" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Ban bob?")).toBeTruthy();
    expect(confirm.getByText(BAN_TEXT)).toBeTruthy();
    expect(calls()).not.toContain("POST /api/v1/user-bans/");
    fireEvent.click(confirm.getByRole("button", { name: "Ban user" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const post = calls().indexOf("POST /api/v1/user-bans/");
    expect((await sentRequest(post)).body).toEqual({ username: "bob" });
  });

  it("confirms from an incoming request row", async () => {
    renderPage({ requests: [friendRequest(1, "bob", "alice")] });
    await screen.findByText("bob");

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Ban user" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Ban bob?")).toBeTruthy();
    fireEvent.click(confirm.getByRole("button", { name: "Ban user" }));

    await waitFor(() => expect(calls()).toContain("POST /api/v1/user-bans/"));
    const post = calls().indexOf("POST /api/v1/user-bans/");
    expect((await sentRequest(post)).body).toEqual({ username: "bob" });
  });

  it("keeps the dialog open with the server's refusal and clears it on cancel", async () => {
    renderPage({
      chats: [dialog(11, "bob")],
      ban: () => jsonResponse({ detail: "You have already banned bob" }, 409),
    });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Ban user" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Ban user" }),
    );

    await within(await screen.findByRole("alertdialog")).findByText("You have already banned bob");
    fireEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancel" }),
    );
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Ban user" }));
    const reopened = within(await screen.findByRole("alertdialog"));
    expect(reopened.queryByText("You have already banned bob")).toBeNull();
  });
});

describe("ContactsPage banned users", () => {
  const formOf = async () =>
    (await screen.findByLabelText("Ban by username")).closest("form") as HTMLElement;
  const typeName = async (name: string) =>
    fireEvent.change(await screen.findByLabelText("Ban by username"), { target: { value: name } });

  it("lists the username, the ban time and Unban, and says so when empty", async () => {
    renderPage({ bans: [userBan("bob", "2026-11-27T09:05:00")] });

    await screen.findByText("bob", { exact: false });
    const item = row("bob");
    expect(item.textContent).toContain(DATE_TIME.format(new Date("2026-11-27T09:05:00")));
    expect(within(item).getByRole("button", { name: "Unban" })).toBeTruthy();
    expect(screen.queryByText("No banned users")).toBeNull();
  });

  it("says so when nobody is banned", async () => {
    renderPage();

    await screen.findByText("No banned users");
  });

  it("unbans at once without a confirmation and drops the row", async () => {
    const confirm = vi.spyOn(window, "confirm");
    renderPage({ bans: [userBan("bob"), userBan("carol")] });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Unban" }));

    await waitFor(() => expect(screen.queryByText("bob", { exact: false })).toBeNull());
    expect(screen.getByText("carol", { exact: false })).toBeTruthy();
    expect(calls()).toContain("DELETE /api/v1/user-bans/2");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(confirm).not.toHaveBeenCalled();
  });

  it("keeps the row and shows the refusal when unbanning fails", async () => {
    renderPage({
      bans: [userBan("bob")],
      unban: () => jsonResponse({ detail: "No ban found" }, 404),
    });
    await screen.findByText("bob", { exact: false });

    fireEvent.click(within(row("bob")).getByRole("button", { name: "Unban" }));

    await screen.findByText("No ban found");
    expect(row("bob")).toBeTruthy();
  });

  it("confirms Ban by username with the lowercased name and posts it", async () => {
    renderPage();
    await typeName("Bob");
    expect((screen.getByLabelText("Ban by username") as HTMLInputElement).value).toBe("bob");

    fireEvent.click(within(await formOf()).getByRole("button", { name: "Ban user" }));

    const confirm = within(await screen.findByRole("alertdialog"));
    expect(confirm.getByText("Ban bob?")).toBeTruthy();
    expect(calls()).not.toContain("POST /api/v1/user-bans/");
    fireEvent.click(confirm.getByRole("button", { name: "Ban user" }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const post = calls().indexOf("POST /api/v1/user-bans/");
    expect((await sentRequest(post)).body).toEqual({ username: "bob" });
  });

  it.each([
    [422, "You cannot ban yourself", "alice"],
    [404, 'No user named "nobody"', "nobody"],
    [409, "You have already banned bob", "bob"],
  ])("shows %s %s in the open dialog", async (status, detail, name) => {
    renderPage({ ban: () => jsonResponse({ detail }, status) });
    await typeName(name);

    fireEvent.click(within(await formOf()).getByRole("button", { name: "Ban user" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Ban user" }),
    );

    await within(await screen.findByRole("alertdialog")).findByText(detail);
  });
});
