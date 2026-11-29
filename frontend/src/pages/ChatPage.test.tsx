import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Link, Route, Routes, useLocation } from "react-router";
import { VirtuosoMockContext } from "react-virtuoso";
import { afterEach, beforeEach, describe, expect, it, type MockInstance, vi } from "vitest";
import { type Message, mergeMessages, resyncMessages } from "../chats/messages";
import { useChatStore } from "../state/chatStore";
import { usePresenceStore } from "../state/presenceStore";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import { handleServerEvent } from "../ws/events";
import { sendFrame } from "../ws/socket";
import ChatPage from "./ChatPage";

vi.mock("../ws/socket", () => ({ sendFrame: vi.fn(), sendTyping: vi.fn() }));

const ME = { id: 1, email: "a@x.com", username: "alice" };

const CHAT = {
  chat_id: 7,
  kind: "room",
  room: {
    chat_id: 7,
    name: "engineering-room",
    description: "Ship it",
    visibility: "public",
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
  last_read_seq: 0,
  unread_count: 0,
};

const message = (seq: number, text: string, createdAt: string, author: string | null = "bob") => ({
  chat_id: 7,
  seq,
  text,
  created_at: createdAt,
  author_id: author === "alice" ? 1 : author === null ? null : 2,
  author: author === null ? null : { id: author === "alice" ? 1 : 2, username: author },
  client_msg_id: null,
  snippet: text.split("\n")[0],
  edited_at: null,
  reply_to_seq: null,
  reply_to: null,
  attachment: null,
});

const at = (hhmm: string, day = "2026-11-27") => `${day}T${hhmm}:00`;

const OTHER_CHAT = {
  ...CHAT,
  chat_id: 8,
  room: { ...CHAT.room, chat_id: 8, name: "other-room" },
};

function Landing() {
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  return <p data-testid="landing">{notice}</p>;
}

type Page = { items: unknown[]; has_more: boolean };

type Post = (request: Request) => Response | Promise<Response>;
type Patch = (request: Request) => Response | Promise<Response>;
type Remove = (request: Request) => Response | Promise<Response>;

function renderChat(
  pages: (query: URLSearchParams) => Page | Response | Promise<Page | Response>,
  chats: unknown[] = [CHAT],
  post: Post = () => {
    throw new Error("unexpected POST");
  },
  patch: Patch = () => {
    throw new Error("unexpected PATCH");
  },
  remove: Remove = () => {
    throw new Error("unexpected DELETE");
  },
  upload: Post = () => {
    throw new Error("unexpected upload");
  },
  role: "owner" | "admin" | "member" = "member",
) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url } = input as Request;
    const { pathname, searchParams } = new URL(url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/chats/") return jsonResponse(chats, 200);
    if (pathname === "/api/v1/chats/8/messages") return jsonResponse(quiet, 200);
    if (pathname === "/api/v1/chats/7/members")
      return jsonResponse(
        [{ chat_id: 7, user_id: 1, username: "alice", role, joined_at: "2026-11-27T09:00:00" }],
        200,
      );
    if (pathname === "/api/v1/attachments" && (input as Request).method === "POST")
      return upload(input as Request);
    if ((input as Request).method === "DELETE" && pathname.startsWith("/api/v1/attachments/"))
      return new Response(null, { status: 204 });
    if ((input as Request).method === "DELETE" && pathname.startsWith("/api/v1/chats/7/messages/"))
      return remove(input as Request);
    if ((input as Request).method === "PATCH" && pathname.startsWith("/api/v1/chats/7/messages/"))
      return patch(input as Request);
    if (pathname === "/api/v1/chats/7/messages") {
      if ((input as Request).method === "POST") return post(input as Request);
      const result = await pages(searchParams);
      return result instanceof Response ? result : jsonResponse(result, 200);
    }
    throw new Error(`unexpected request ${url}`);
  });
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route
          path="/chats/:chatId"
          element={
            <>
              <Link to="/chats/8">Go to other</Link>
              <Link to="/chats/7">Go back</Link>
              <ChatPage />
            </>
          }
        />
        <Route path="/public-rooms" element={<Landing />} />
      </Routes>
    </VirtuosoMockContext.Provider>,
    "/chats/7",
  );
}

const quiet = { items: [], has_more: false };
const rowOf = async (text: string | RegExp) => (await screen.findByText(text)) as HTMLElement;
const timeOf = async (label: string) => (await screen.findByText(label)) as HTMLElement;
const messageRequests = () =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => new URL((input as Request).url))
    .filter((url) => url.pathname.endsWith("/messages"));

const posts = () =>
  Promise.all(
    vi
      .mocked(fetch)
      .mock.calls.map(([input], index) => ({ method: (input as Request).method, index }))
      .filter(({ method }) => method === "POST")
      .map(({ index }) => sentRequest(index)),
  );

const compose = (text: string) => {
  const field = screen.getByPlaceholderText("Enter to send, Shift+Enter for a new line");
  fireEvent.change(field, { target: { value: text } });
  fireEvent.keyDown(field, { key: "Enter" });
  return field;
};

let visibility: MockInstance<() => DocumentVisibilityState>;

beforeEach(() => {
  localStorage.clear();
  useChatStore.setState({
    pending: {},
    revoked: {},
    deleted: {},
    status: "open",
    openChatId: null,
    typing: {},
  });
  HTMLElement.prototype.scrollBy = vi.fn();
  vi.mocked(sendFrame).mockClear();
  visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
});

afterEach(() => visibility.mockRestore());

describe("ChatPage", () => {
  it("opens a dialog chat that has no room instead of leaving for the catalog", async () => {
    const dialog = {
      chat_id: 7,
      kind: "dm",
      room: null,
      partner_id: 2,
      partner: { id: 2, username: "bob" },
      can_post: true,
      last_read_seq: 0,
      unread_count: 0,
    };
    const queryClient = renderChat(() => quiet, [dialog]);

    expect(await screen.findByText("Beginning of conversation")).toBeTruthy();
    await waitFor(() => expect(queryClient.getQueryState(["chat-list"])?.status).toBe("success"));
    expect(screen.getByPlaceholderText("Enter to send, Shift+Enter for a new line")).toBeTruthy();
    expect(screen.queryByTestId("landing")).toBeNull();
  });

  it("shows the room name with the description in quotes", async () => {
    renderChat(() => quiet);

    expect((await screen.findByRole("heading", { name: "# engineering-room" })).textContent).toBe(
      "# engineering-room",
    );
    expect(screen.getByText('"Ship it"')).toBeTruthy();
  });

  it("renders [HH:MM] Name: text with You and deleted user", async () => {
    renderChat((query) =>
      query.has("after_seq")
        ? quiet
        : {
            items: [
              message(1, "hello", at("09:05")),
              message(2, "mine", at("09:06"), "alice"),
              message(3, "gone", at("09:07"), null),
            ],
            has_more: false,
          },
    );

    expect((await timeOf("[09:05]")).parentElement?.textContent).toBe("[09:05] bob: hello");
    expect((await timeOf("[09:06]")).parentElement?.textContent).toBe("[09:06] You: mine");
    expect((await timeOf("[09:07]")).parentElement?.textContent).toBe("[09:07] deleted user: gone");
    expect((await timeOf("[09:05]")).getAttribute("title")).toContain("27 Nov 2026");
  });

  it("relabels a message author as deleted user the moment user.deleted arrives", async () => {
    const queryClient = renderChat((query) =>
      query.has("after_seq")
        ? quiet
        : { items: [message(1, "hi", at("09:07"))], has_more: false },
    );
    expect((await timeOf("[09:07]")).parentElement?.textContent).toBe("[09:07] bob: hi");

    await act(async () =>
      handleServerEvent(queryClient, { type: "user.deleted", user: { id: 2 } }, 1),
    );

    expect((await timeOf("[09:07]")).parentElement?.textContent).toBe("[09:07] deleted user: hi");
  });

  it("shows a file box with a download link and an image with its file name as alt", async () => {
    renderChat(() => ({
      items: [
        {
          ...message(1, "see attached", at("09:05")),
          attachment: {
            id: 41,
            original_name: "specs.pdf",
            size: 2048,
            mime: "application/pdf",
            comment: "latest requirements",
          },
        },
        {
          ...message(2, "", at("09:06")),
          attachment: {
            id: 42,
            original_name: "shot.png",
            size: 100,
            mime: "image/png",
            comment: null,
          },
        },
      ],
      has_more: false,
    }));

    const pdfRow = (await timeOf("[09:05]")).closest("[data-seq]") as HTMLElement;
    expect(within(pdfRow).getByText("Download").getAttribute("href")).toBe(
      "/api/v1/attachments/41/file",
    );
    expect(within(pdfRow).getByText("comment: latest requirements")).toBeTruthy();
    const pngRow = (await timeOf("[09:06]")).closest("[data-seq]") as HTMLElement;
    expect(within(pngRow).getByAltText("shot.png").getAttribute("src")).toBe(
      "/api/v1/attachments/42/file",
    );
    expect(within(pngRow).queryByText(/comment:/)).toBeNull();
  });
  it("keeps line breaks and renders markup as plain text", async () => {
    renderChat((query) =>
      query.has("after_seq")
        ? quiet
        : {
            items: [
              message(1, "line one\nline two", at("09:05")),
              message(2, "<img src=x onerror=alert(1)>", at("09:06")),
            ],
            has_more: false,
          },
    );

    const row = await rowOf(/line one/);
    expect(row.textContent).toContain("line one\nline two");
    expect(row.className).toContain("whitespace-pre-wrap");
    expect((await rowOf(/<img src=x/)).textContent).toContain("<img src=x onerror=alert(1)>");
    expect(document.querySelector("img")).toBeNull();
  });

  describe("replies and edits", () => {
    const quoteOf = (original: ReturnType<typeof message>, snippet = original.snippet) => ({
      seq: original.seq,
      author_id: original.author_id,
      author: original.author,
      snippet,
    });
    const reply = (
      seq: number,
      text: string,
      createdAt: string,
      author: string | null,
      replyToSeq: number,
      replyTo: ReturnType<typeof quoteOf> | null,
    ) => ({
      ...message(seq, text, createdAt, author),
      reply_to_seq: replyToSeq,
      reply_to: replyTo,
    });
    const original = message(1, "Hello team\nsecond line", at("10:20"));

    it("shows the quote of a live original and the deleted note of a deleted one", async () => {
      renderChat((query) =>
        query.has("after_seq")
          ? quiet
          : {
              items: [
                original,
                reply(2, "agreed", at("10:25"), "carol", 1, quoteOf(original)),
                reply(3, "what was that", at("10:26"), "carol", 9, null),
              ],
              has_more: false,
            },
      );

      expect((await timeOf("[10:25]")).parentElement?.textContent).toBe(
        "[10:25] carol replied to bob:",
      );
      expect(await screen.findByText("> Hello team")).toBeTruthy();
      expect((await timeOf("[10:26]")).parentElement?.textContent).toBe("[10:26] carol replied:");
      expect(await screen.findByText("> message deleted")).toBeTruthy();
      expect(screen.getByText("agreed")).toBeTruthy();
    });

    it("names the viewer You in the header and the quote", async () => {
      const mine = message(5, "mine", at("10:30"), "alice");
      renderChat((query) =>
        query.has("after_seq")
          ? quiet
          : {
              items: [mine, reply(6, "again", at("10:31"), "alice", 5, quoteOf(mine))],
              has_more: false,
            },
      );

      expect((await timeOf("[10:31]")).parentElement?.textContent).toBe(
        "[10:31] You replied to You:",
      );
    });

    it("shows a gray (edited) after the text only when edited_at is set", async () => {
      renderChat((query) =>
        query.has("after_seq")
          ? quiet
          : {
              items: [
                { ...message(1, "hello", at("09:05")), edited_at: at("09:10") },
                message(2, "plain", at("09:06")),
              ],
              has_more: false,
            },
      );

      expect((await timeOf("[09:05]")).parentElement?.textContent).toBe(
        "[09:05] bob: hello (edited)",
      );
      expect(screen.getByText("(edited)").className).toContain("text-gray-500");
      expect(screen.getAllByText("(edited)")).toHaveLength(1);
      expect((await timeOf("[09:06]")).parentElement?.textContent).toBe("[09:06] bob: plain");
    });

    it("puts (edited) after the text of a reply, not after the header or quote", async () => {
      renderChat((query) =>
        query.has("after_seq")
          ? quiet
          : {
              items: [
                original,
                {
                  ...reply(2, "agreed", at("10:25"), "carol", 1, quoteOf(original)),
                  edited_at: at("10:27"),
                },
              ],
              has_more: false,
            },
      );

      expect((await screen.findByText("(edited)")).parentElement?.textContent).toBe(
        "agreed (edited)",
      );
      expect((await timeOf("[10:25]")).parentElement?.textContent).toBe(
        "[10:25] carol replied to bob:",
      );
    });

    it("renders markup in a snippet as plain text", async () => {
      const hostile = "<img src=x onerror=alert(1)>";
      renderChat((query) =>
        query.has("after_seq")
          ? quiet
          : {
              items: [
                original,
                reply(2, "ok", at("10:25"), "carol", 1, quoteOf(original, hostile)),
              ],
              has_more: false,
            },
      );

      expect(await screen.findByText(`> ${hostile}`)).toBeTruthy();
      expect(document.querySelector("img")).toBeNull();
    });
  });

  it("separates days with a centred date line", async () => {
    renderChat((query) =>
      query.has("after_seq")
        ? quiet
        : {
            items: [
              message(1, "late", at("23:30", "2026-11-26")),
              message(2, "early", at("00:10", "2026-11-27")),
            ],
            has_more: false,
          },
    );

    expect(await screen.findByText("— 27 Nov 2026 —")).toBeTruthy();
    expect(screen.queryByText("— 26 Nov 2026 —")).toBeNull();
  });

  it("catches up from the newest seq after the first page and merges without duplicates", async () => {
    renderChat((query) =>
      query.get("after_seq") === "2"
        ? {
            items: [message(2, "second", at("09:06")), message(3, "third", at("09:07"))],
            has_more: false,
          }
        : {
            items: [message(1, "first", at("09:05")), message(2, "second", at("09:06"))],
            has_more: false,
          },
    );

    expect(await screen.findByText(/third/)).toBeTruthy();
    expect(screen.getAllByText(/second/)).toHaveLength(1);
    expect(messageRequests().some((url) => url.searchParams.get("after_seq") === "2")).toBe(true);
  });

  describe("older history", () => {
    const newest = {
      items: [message(5, "newest five", at("09:05")), message(6, "newest six", at("09:06"))],
      has_more: true,
    };
    const older = {
      items: [message(3, "older three", at("09:01")), message(4, "older four", at("09:02"))],
      has_more: false,
    };
    const olderRequests = () =>
      messageRequests().filter((url) => url.searchParams.has("before_seq"));

    it("shows Loading older messages… and sends one request while a page is pending", async () => {
      renderChat((query) => {
        if (query.has("after_seq")) return quiet;
        if (query.has("before_seq")) return new Promise<Page>(() => {});
        return newest;
      });

      expect(await screen.findByText("Loading older messages…")).toBeTruthy();
      await waitFor(() => expect(olderRequests()).toHaveLength(1));
      expect(olderRequests()[0].searchParams.get("before_seq")).toBe("5");
    });

    it("renders older rows above the newer ones and ends with the beginning label", async () => {
      renderChat((query) => {
        if (query.has("after_seq")) return quiet;
        return query.get("before_seq") === "5" ? older : newest;
      });

      expect(await screen.findByText(/older three/)).toBeTruthy();
      expect(screen.getByText(/older four/)).toBeTruthy();
      expect(
        screen.getByText(/older four/).compareDocumentPosition(screen.getByText(/newest five/)) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      expect(await screen.findByText("Beginning of #engineering-room")).toBeTruthy();
      expect(screen.queryByText("Loading older messages…")).toBeNull();
      expect(screen.queryByRole("button", { name: "Load older" })).toBeNull();
      expect(olderRequests()).toHaveLength(1);
    });

    it("shows Couldn't load older messages. with Retry, and Retry sends one new request", async () => {
      let attempt = 0;
      renderChat((query) => {
        if (query.has("after_seq")) return quiet;
        if (!query.has("before_seq")) return newest;
        attempt += 1;
        return attempt === 1 ? jsonResponse({ detail: "boom" }, 500) : older;
      });

      expect(await screen.findByText("Couldn't load older messages.")).toBeTruthy();
      expect(olderRequests()).toHaveLength(1);

      fireEvent.click(screen.getByRole("button", { name: "Retry" }));

      expect(await screen.findByText(/older three/)).toBeTruthy();
      expect(olderRequests()).toHaveLength(2);
      expect(screen.queryByText("Couldn't load older messages.")).toBeNull();
    });

    it("shows the beginning label and no new-messages pill in an empty room", async () => {
      renderChat(() => quiet);

      expect(await screen.findByText("Beginning of #engineering-room")).toBeTruthy();
      expect(screen.queryByText(/New messages/)).toBeNull();
    });
  });

  it("lands on the catalog with a notice after a 403 on the messages", async () => {
    renderChat(() => jsonResponse({ detail: "Forbidden" }, 403));

    expect((await screen.findByTestId("landing")).textContent).toBe(
      "You no longer have access to this room",
    );
  });

  it("lands on the catalog when the loaded chat list lacks the chat", async () => {
    renderChat(() => quiet, []);

    expect((await screen.findByTestId("landing")).textContent).toBe(
      "You no longer have access to this room",
    );
  });

  it("lands with the recorded notice when the room was revoked by an event", async () => {
    useChatStore.setState({ revoked: { 7: "You left #engineering-room" } });
    renderChat(() => quiet, []);

    expect((await screen.findByTestId("landing")).textContent).toBe("You left #engineering-room");
  });

  it("shows a reconnecting bar above the composer while the socket is down", async () => {
    useChatStore.setState({ status: "reconnecting" });
    renderChat(() => quiet);

    expect((await screen.findByRole("status")).textContent).toBe("Reconnecting…");
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).disabled).toBe(false);
  });

  it("remembers the open chat for the user", async () => {
    renderChat(() => quiet);

    await screen.findByRole("heading", { name: "# engineering-room" });
    expect(localStorage.getItem("lastChat:1")).toBe("7");
  });
});

describe("ChatPage read state", () => {
  const three = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [
            message(1, "first", at("09:05")),
            message(2, "second", at("09:06")),
            message(3, "third", at("09:07")),
          ],
          has_more: false,
        };
  const chatWith = (last_read_seq: number, unread_count: number) => ({
    ...CHAT,
    last_read_seq,
    unread_count,
  });
  const reads = () =>
    vi
      .mocked(sendFrame)
      .mock.calls.map(([frame]) => frame)
      .filter((frame) => frame.type === "read");
  const readOf = (seq: number) => ({ type: "read", read: { chat_id: 7, seq } });
  const cached = (queryClient: ReturnType<typeof renderChat>) =>
    (queryClient.getQueryData(["chat-list"]) as (typeof CHAT)[])[0];
  const setVisibility = (state: DocumentVisibilityState) =>
    act(() => {
      visibility.mockReturnValue(state);
      document.dispatchEvent(new Event("visibilitychange"));
    });
  const arrive = (queryClient: ReturnType<typeof renderChat>, seq: number) =>
    act(() =>
      handleServerEvent(
        queryClient,
        {
          type: "message.created",
          message: message(seq, `arrival ${seq}`, at("09:10")),
        } as Parameters<typeof handleServerEvent>[1],
        1,
      ),
    );

  it("reads the newest seq once the first page has loaded and clears the count at once", async () => {
    const queryClient = renderChat(three, [chatWith(0, 3)]);

    await waitFor(() => expect(reads()).toEqual([readOf(3)]));
    expect(cached(queryClient)).toMatchObject({ unread_count: 0, last_read_seq: 3 });
  });

  it("sends no read when the newest seq is not after the cursor", async () => {
    renderChat(three, [chatWith(3, 0)]);

    await rowOf(/third/);
    expect(reads()).toEqual([]);
  });

  it("reads every arrival while visible and never shows a count", async () => {
    const queryClient = renderChat(three, [chatWith(0, 3)]);
    await waitFor(() => expect(reads()).toHaveLength(1));
    const counts: number[] = [];
    queryClient.getQueryCache().subscribe(() => counts.push(cached(queryClient).unread_count));

    arrive(queryClient, 4);

    await waitFor(() => expect(reads()).toEqual([readOf(3), readOf(4)]));
    expect(counts.every((count) => count === 0)).toBe(true);
    expect(cached(queryClient)).toMatchObject({ unread_count: 0, last_read_seq: 4 });
  });

  it("keeps arrivals unread while the page is hidden and reads once it is visible again", async () => {
    const queryClient = renderChat(three, [chatWith(3, 0)]);
    await rowOf(/third/);
    setVisibility("hidden");

    arrive(queryClient, 4);

    await screen.findByText(/arrival 4/);
    expect(reads()).toEqual([]);
    expect(cached(queryClient).unread_count).toBe(1);

    setVisibility("visible");

    await waitFor(() => expect(reads()).toEqual([readOf(4)]));
    expect(cached(queryClient)).toMatchObject({ unread_count: 0, last_read_seq: 4 });
  });

  it("sends no read while the socket is down and sends it when the socket opens", async () => {
    useChatStore.setState({ status: "reconnecting" });
    const queryClient = renderChat(three, [chatWith(0, 3)]);
    await rowOf(/third/);
    expect(reads()).toEqual([]);
    expect(cached(queryClient).unread_count).toBe(3);

    act(() => useChatStore.getState().setStatus("open"));

    await waitFor(() => expect(reads()).toEqual([readOf(3)]));
  });

  it("records the shown chat as open and clears it on unmount", async () => {
    renderChat(three, [CHAT, OTHER_CHAT]);
    await waitFor(() => expect(useChatStore.getState().openChatId).toBe(7));

    fireEvent.click(screen.getByText("Go to other"));
    await waitFor(() => expect(useChatStore.getState().openChatId).toBe(8));

    cleanup();
    expect(useChatStore.getState().openChatId).toBeNull();
  });
});

describe("ChatPage sending", () => {
  const stored = (seq: number, text: string, clientMsgId: string) => ({
    ...message(seq, text, at("09:30"), "alice"),
    client_msg_id: clientMsgId,
  });
  const lostPost: Post = () => {
    throw new TypeError("Failed to fetch");
  };

  it("shows the message at once as sending after the confirmed rows and replaces it on the 201", async () => {
    let answer: (response: Response) => void = () => {};
    renderChat(
      (query) =>
        query.has("after_seq")
          ? quiet
          : { items: [message(1, "first", at("09:05"))], has_more: false },
      [CHAT],
      () => new Promise((resolve) => (answer = resolve)),
    );
    await rowOf(/first/);

    compose("hello");

    const pendingRow = await rowOf(/hello/);
    expect(pendingRow.textContent).toBe("You: hellosending");
    expect((await screen.findByText("sending")).className).toContain("text-gray-500");
    expect(
      (await rowOf(/first/)).compareDocumentPosition(pendingRow) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const [{ url, body }] = await posts();
    expect(new URL(url).pathname).toBe("/api/v1/chats/7/messages");
    expect(body.text).toBe("hello");
    expect(body.client_msg_id).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
    );

    answer(jsonResponse(stored(2, "hello", body.client_msg_id), 201));

    await waitFor(() => expect(screen.queryByText("sending")).toBeNull());
    expect(screen.getAllByText(/hello/)).toHaveLength(1);
    expect((await timeOf("[09:30]")).parentElement?.textContent).toBe("[09:30] You: hello");
  });

  it("keeps two pending rows with the same text apart", async () => {
    const errors = vi.spyOn(console, "error").mockImplementation(() => {});
    const answers: ((response: Response) => void)[] = [];
    renderChat(
      () => quiet,
      [CHAT],
      () => new Promise((resolve) => answers.push(resolve)),
    );
    await screen.findByRole("heading", { name: "# engineering-room" });

    compose("same");
    compose("same");
    await waitFor(() => expect(screen.getAllByText("sending")).toHaveLength(2));
    const [first] = await posts();
    answers[0](jsonResponse(stored(1, "same", first.body.client_msg_id), 201));

    await waitFor(() => expect(screen.getAllByText("sending")).toHaveLength(1));
    expect(screen.getAllByText(/same/)).toHaveLength(2);
    expect(errors).not.toHaveBeenCalled();
    errors.mockRestore();
  });

  it("marks a failed send Not sent and Retry resends the same client_msg_id", async () => {
    let attempt = 0;
    renderChat(
      () => quiet,
      [CHAT],
      async (request) => {
        attempt += 1;
        if (attempt === 1) throw new TypeError("Failed to fetch");
        const { client_msg_id } = await request.clone().json();
        return jsonResponse(stored(1, "hello", client_msg_id), 201);
      },
    );
    await screen.findByRole("heading", { name: "# engineering-room" });

    compose("hello");

    expect((await screen.findByText("Not sent")).className).toContain("text-red-600");
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));

    expect(await timeOf("[09:30]")).toBeTruthy();
    expect(screen.queryByText("Not sent")).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
    expect(screen.getAllByText(/hello/)).toHaveLength(1);
    const [firstTry, retry] = await posts();
    expect(retry.body).toEqual(firstTry.body);
  });

  it("resyncs after a 409 on retry and the stored message replaces the pending row", async () => {
    let sentId = "";
    let attempt = 0;
    renderChat(
      (query) =>
        query.get("after_seq") === "0" && sentId
          ? { items: [stored(1, "hello", sentId)], has_more: false }
          : quiet,
      [CHAT],
      async (request) => {
        attempt += 1;
        sentId = (await request.clone().json()).client_msg_id;
        if (attempt === 1) throw new TypeError("Failed to fetch");
        return jsonResponse({ detail: "Message already sent" }, 409);
      },
    );
    await screen.findByRole("heading", { name: "# engineering-room" });
    compose("hello");
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));

    expect(await timeOf("[09:30]")).toBeTruthy();
    expect(screen.queryByText("Not sent")).toBeNull();
    expect(screen.queryByText("sending")).toBeNull();
    expect(screen.getAllByText(/hello/)).toHaveLength(1);
    expect(messageRequests().some((url) => url.searchParams.get("after_seq") === "0")).toBe(true);
  });

  it("drops the pending row after a 409 even when the resync does not return the message", async () => {
    renderChat(
      () => quiet,
      [CHAT],
      () => jsonResponse({ detail: "Message already sent" }, 409),
    );
    await screen.findByRole("heading", { name: "# engineering-room" });
    compose("hello");

    await waitFor(() => expect(useChatStore.getState().pending[7]).toEqual([]));
    expect(screen.queryByText("sending")).toBeNull();
    expect(screen.queryByText("Not sent")).toBeNull();
  });

  it("drops a pending row when any resync page carries its client_msg_id", async () => {
    let sentId = "";
    const queryClient = renderChat(
      (query) =>
        query.get("after_seq") === "0" && sentId
          ? { items: [stored(1, "hello", sentId)], has_more: false }
          : quiet,
      [CHAT],
      async (request) => {
        sentId = (await request.clone().json()).client_msg_id;
        return lostPost(request);
      },
    );
    await screen.findByRole("heading", { name: "# engineering-room" });
    compose("hello");
    await screen.findByText("Not sent");

    await act(() => resyncMessages(queryClient, 7));

    expect(await timeOf("[09:30]")).toBeTruthy();
    expect(screen.queryByText("Not sent")).toBeNull();
    expect(screen.getAllByText(/hello/)).toHaveLength(1);
    expect(useChatStore.getState().pending[7]).toEqual([]);
  });

  it("puts the composer under the list, outside the scrolling area", async () => {
    renderChat(() => ({ items: [message(1, "first", at("09:05"))], has_more: false }));

    const row = await rowOf(/first/);
    const field = screen.getByPlaceholderText("Enter to send, Shift+Enter for a new line");

    expect(row.compareDocumentPosition(field) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(row.closest("[data-virtuoso-scroller]")?.contains(field)).toBe(false);
  });
});

describe("ChatPage attachments", () => {
  const ATTACHMENT = {
    id: 51,
    original_name: "specs.pdf",
    size: 2048,
    mime: "application/pdf",
    comment: null,
  };
  const pick = () =>
    fireEvent.change(screen.getByLabelText("Attach file"), {
      target: { files: [new File(["pdf"], "specs.pdf", { type: "application/pdf" })] },
    });
  const sentRequests = () => vi.mocked(fetch).mock.calls.map(([input]) => input as Request);
  const uploadRequest = () =>
    sentRequests().find(
      (request) =>
        request.method === "POST" && new URL(request.url).pathname === "/api/v1/attachments",
    );
  const messagePost = () =>
    sentRequest(
      sentRequests().findIndex(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === "/api/v1/chats/7/messages",
      ),
    );
  const sendButton = () => screen.getByRole("button", { name: "Send" }) as HTMLButtonElement;

  it("uploads from Attach, sends the attachment with a comment and no text, and shows the file box", async () => {
    let answerUpload: (response: Response) => void = () => {};
    renderChat(
      () => quiet,
      [CHAT],
      async (request) => {
        const { client_msg_id } = await request.clone().json();
        return jsonResponse(
          {
            ...message(1, "", at("09:30"), "alice"),
            client_msg_id,
            attachment: { ...ATTACHMENT, comment: "latest" },
          },
          201,
        );
      },
      undefined,
      undefined,
      () => new Promise((resolve) => (answerUpload = resolve)),
    );
    await screen.findByRole("heading", { name: "# engineering-room" });

    pick();

    expect(await screen.findByText("Uploading…")).toBeTruthy();
    expect(screen.getByText("specs.pdf")).toBeTruthy();
    expect(screen.getByText("3 B")).toBeTruthy();
    expect(uploadRequest()?.headers.get("content-type")).toMatch(/^multipart\/form-data/);
    expect(sendButton().disabled).toBe(true);
    answerUpload(jsonResponse(ATTACHMENT, 201));
    await waitFor(() => expect(screen.queryByText("Uploading…")).toBeNull());
    fireEvent.change(screen.getByPlaceholderText("Comment (optional)"), {
      target: { value: "latest" },
    });
    expect(sendButton().disabled).toBe(false);
    fireEvent.click(sendButton());

    await waitFor(() => expect(screen.queryByPlaceholderText("Comment (optional)")).toBeNull());
    const { body } = await messagePost();
    expect(body).toMatchObject({ text: "", attachment_id: 51, comment: "latest" });
    expect((await screen.findByText("Download")).getAttribute("href")).toBe(
      "/api/v1/attachments/51/file",
    );
    expect(screen.getByText("comment: latest")).toBeTruthy();
  });

  it("stacks the typing line, the reconnecting bar, the chip and the bar", async () => {
    useChatStore.setState({
      status: "reconnecting",
      typing: { 7: [{ user_id: 2, username: "bob", expiresAt: Date.now() + 60000 }] },
    });
    renderChat(
      () => quiet,
      [CHAT],
      undefined,
      undefined,
      undefined,
      () => new Promise(() => {}),
    );
    await screen.findByRole("heading", { name: "# engineering-room" });

    pick();

    const stack = [
      await screen.findByText("bob is typing…"),
      screen.getByText("Reconnecting…"),
      screen.getByText("Uploading…"),
      screen.getByPlaceholderText("Comment (optional)"),
      screen.getByRole("button", { name: "Attach" }),
    ];
    stack.slice(1).forEach((below, index) => {
      expect(stack[index].compareDocumentPosition(below) & Node.DOCUMENT_POSITION_FOLLOWING).toBe(
        Node.DOCUMENT_POSITION_FOLLOWING,
      );
    });
  });
});

describe("ChatPage reply", () => {
  const conversation = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [
            message(1, "hello", at("09:05")),
            message(2, "mine", at("09:06"), "alice"),
            message(3, "gone", at("09:07"), null),
          ],
          has_more: false,
        };
  const openMenu = async (text: RegExp) => {
    const row = (await rowOf(text)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
  };
  const replyTo = async (text: RegExp) => {
    await openMenu(text);
    fireEvent.click(await screen.findByRole("menuitem", { name: "Reply" }));
  };
  const input = () => screen.getByPlaceholderText("Enter to send, Shift+Enter for a new line");

  it("gives every confirmed row a Message actions button and no pending row", async () => {
    renderChat(conversation, [CHAT], () => new Promise(() => {}));
    await rowOf(/hello/);

    compose("queued");

    const pendingRow = (await rowOf(/queued/)).parentElement as HTMLElement;
    expect(within(pendingRow).queryByRole("button", { name: "Message actions" })).toBeNull();
    expect(await screen.findAllByRole("button", { name: "Message actions" })).toHaveLength(3);
  });

  it("lists only Reply for another user's message", async () => {
    renderChat(conversation);

    await openMenu(/hello/);

    expect((await screen.findAllByRole("menuitem")).map((item) => item.textContent)).toEqual([
      "Reply",
    ]);
  });

  it("shows the chip with the author's name and focuses the input", async () => {
    renderChat(conversation);

    await replyTo(/hello/);

    expect(await screen.findByText("Replying to: bob")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Cancel reply" })).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(input()));
  });

  it("names the viewer You and a null author deleted user in the chip", async () => {
    renderChat(conversation);

    await replyTo(/mine/);
    expect(await screen.findByText("Replying to: You")).toBeTruthy();

    await replyTo(/gone/);
    expect(await screen.findByText("Replying to: deleted user")).toBeTruthy();
  });

  it("replaces the chip when Reply is chosen on another message", async () => {
    renderChat(conversation);

    await replyTo(/hello/);
    await screen.findByText("Replying to: bob");
    await replyTo(/mine/);

    expect(await screen.findByText("Replying to: You")).toBeTruthy();
    expect(screen.queryByText("Replying to: bob")).toBeNull();
    expect(screen.getAllByRole("button", { name: "Cancel reply" })).toHaveLength(1);
  });

  it("posts reply_to_seq of the target and clears the chip", async () => {
    renderChat(conversation, [CHAT], () => new Promise(() => {}));
    await replyTo(/hello/);
    await screen.findByText("Replying to: bob");

    compose("agreed");

    const [{ body }] = await posts();
    expect(body).toEqual({ text: "agreed", client_msg_id: body.client_msg_id, reply_to_seq: 1 });
    expect(screen.queryByText("Replying to: bob")).toBeNull();
  });

  it("posts reply_to_seq null without a target", async () => {
    renderChat(conversation, [CHAT], () => new Promise(() => {}));
    await rowOf(/hello/);

    compose("plain");

    const [{ body }] = await posts();
    expect(body.reply_to_seq).toBeNull();
  });

  it("cancels the chip from the button and from Esc, and the next send is not a reply", async () => {
    renderChat(conversation, [CHAT], () => new Promise(() => {}));
    await replyTo(/hello/);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel reply" }));
    expect(screen.queryByText("Replying to: bob")).toBeNull();

    await replyTo(/hello/);
    await screen.findByText("Replying to: bob");
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(screen.queryByText("Replying to: bob")).toBeNull();

    compose("plain");
    const [{ body }] = await posts();
    expect(body.reply_to_seq).toBeNull();
  });

  it("keeps reply_to_seq when a failed reply is retried", async () => {
    let attempt = 0;
    renderChat(conversation, [CHAT], async (request) => {
      attempt += 1;
      if (attempt === 1) throw new TypeError("Failed to fetch");
      const { client_msg_id } = await request.clone().json();
      return jsonResponse({ ...message(4, "agreed", at("09:30"), "alice"), client_msg_id }, 201);
    });
    await replyTo(/hello/);
    await screen.findByText("Replying to: bob");
    compose("agreed");

    await screen.findByText("Not sent");
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));

    await waitFor(() => expect(screen.queryByText("Not sent")).toBeNull());
    const [firstTry, retry] = await posts();
    expect(firstTry.body.reply_to_seq).toBe(1);
    expect(retry.body).toEqual(firstTry.body);
  });

  it("clears the chip when another chat opens and does not restore it on return", async () => {
    renderChat(conversation, [CHAT, OTHER_CHAT]);
    await replyTo(/hello/);
    await screen.findByText("Replying to: bob");

    fireEvent.click(screen.getByText("Go to other"));
    expect(await screen.findByRole("heading", { name: "# other-room" })).toBeTruthy();
    expect(screen.queryByText("Replying to: bob")).toBeNull();

    fireEvent.click(screen.getByText("Go back"));
    await rowOf(/hello/);
    expect(screen.queryByText("Replying to: bob")).toBeNull();
  });
});

describe("ChatPage drop", () => {
  const ATTACHMENT = {
    id: 51,
    original_name: "specs.pdf",
    size: 3,
    mime: "application/pdf",
    comment: null,
  };
  const PDF = new File(["pdf"], "specs.pdf", { type: "application/pdf" });
  const filesDrag = (files: File[] = []) => ({ dataTransfer: { types: ["Files"], files } });
  const overlay = () => screen.queryByText("Drop file to attach");
  const heading = () => screen.findByRole("heading", { name: "# engineering-room" });
  const ready = async () => {
    await screen.findByPlaceholderText("Enter to send, Shift+Enter for a new line");
    return heading();
  };
  const uploadCalls = () =>
    vi
      .mocked(fetch)
      .mock.calls.filter(
        ([input]) =>
          (input as Request).method === "POST" &&
          new URL((input as Request).url).pathname === "/api/v1/attachments",
      );

  it("shows the overlay while a file drag is over the chat and hides it when the drag leaves", async () => {
    renderChat(() => quiet);
    const title = await ready();

    fireEvent.dragEnter(title, filesDrag());
    expect(overlay()).toBeTruthy();

    fireEvent.dragLeave(title, filesDrag());
    expect(overlay()).toBeNull();
  });

  it("keeps the overlay while the pointer crosses child elements", async () => {
    renderChat(() => quiet);
    const title = await ready();
    const header = title.parentElement as HTMLElement;

    fireEvent.dragEnter(header, filesDrag());
    fireEvent.dragEnter(title, filesDrag());
    fireEvent.dragLeave(header, filesDrag());
    expect(overlay()).toBeTruthy();

    fireEvent.dragLeave(title, filesDrag());
    expect(overlay()).toBeNull();
  });

  it("shows nothing for a drag without files and does not accept it", async () => {
    renderChat(() => quiet);
    const title = await ready();
    const text = { dataTransfer: { types: ["text/plain"], files: [] } };

    fireEvent.dragEnter(title, text);

    expect(overlay()).toBeNull();
    expect(fireEvent.dragOver(title, text)).toBe(true);
    expect(fireEvent.dragOver(title, filesDrag())).toBe(false);
  });

  it("uploads a single dropped file and hides the overlay", async () => {
    renderChat(
      () => quiet,
      [CHAT],
      undefined,
      undefined,
      undefined,
      async () => jsonResponse(ATTACHMENT, 201),
    );
    const title = await ready();

    fireEvent.dragEnter(title, filesDrag());
    fireEvent.drop(title, filesDrag([PDF]));

    await waitFor(() => expect(uploadCalls()).toHaveLength(1));
    expect(overlay()).toBeNull();
    expect(await screen.findByText("specs.pdf")).toBeTruthy();
  });

  it("refuses two dropped files with the one-file text and posts nothing", async () => {
    renderChat(() => quiet);
    const title = await ready();

    fireEvent.drop(title, filesDrag([PDF, new File(["b"], "b.txt")]));

    expect((await screen.findByRole("alert")).textContent).toBe("Attach one file per message");
    expect(uploadCalls()).toHaveLength(0);
  });

  it("does nothing when the messages did not load and no composer is shown", async () => {
    renderChat(() => new Promise(() => {}));
    const title = await heading();
    const root = (title.parentElement as HTMLElement).parentElement as HTMLElement;

    fireEvent.dragEnter(root, filesDrag());
    fireEvent.drop(root, filesDrag([PDF]));

    expect(overlay()).toBeNull();
    expect(uploadCalls()).toHaveLength(0);
  });
});

describe("ChatPage edit", () => {
  const conversation = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [message(1, "hello", at("09:05")), message(2, "mine", at("09:06"), "alice")],
          has_more: false,
        };
  const input = () =>
    screen.getByPlaceholderText("Enter to send, Shift+Enter for a new line") as HTMLTextAreaElement;
  const openMenu = async (text: RegExp) => {
    const row = (await rowOf(text)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
  };
  const choose = async (text: RegExp, item: string) => {
    await openMenu(text);
    fireEvent.click(await screen.findByRole("menuitem", { name: item }));
  };
  const patches = () =>
    Promise.all(
      vi
        .mocked(fetch)
        .mock.calls.map(([request], index) => ({ method: (request as Request).method, index }))
        .filter(({ method }) => method === "PATCH")
        .map(({ index }) => sentRequest(index)),
    );
  const accept: Patch = async (request) =>
    jsonResponse(
      {
        ...message(2, (await request.clone().json()).text, at("09:06"), "alice"),
        edited_at: at("09:20"),
      },
      200,
    );
  const conversationWithAttachment = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [
            message(1, "hello", at("09:05")),
            {
              ...message(2, "mine", at("09:06"), "alice"),
              attachment: {
                id: 51,
                original_name: "report.pdf",
                size: 2048,
                mime: "application/pdf",
                comment: "latest",
              },
            },
          ],
          has_more: false,
        };

  it("lists Reply then Edit on the viewer's own message", async () => {
    renderChat(conversation);

    await openMenu(/mine/);

    expect((await screen.findAllByRole("menuitem")).map((item) => item.textContent)).toEqual([
      "Reply",
      "Edit",
      "Delete",
    ]);
  });

  it("loads the message into the input with the chip, Save and focus, keeping the draft aside", async () => {
    renderChat(conversation);
    await rowOf(/mine/);
    fireEvent.change(input(), { target: { value: "draft" } });

    await choose(/mine/, "Edit");

    expect(await screen.findByText("Editing message")).toBeTruthy();
    expect(input().value).toBe("mine");
    expect(screen.getByRole("button", { name: "Save" })).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(input()));
  });

  it("patches the text, shows (edited) and brings the draft back", async () => {
    renderChat(conversation, [CHAT], undefined, accept);
    await rowOf(/mine/);
    fireEvent.change(input(), { target: { value: "draft" } });
    await choose(/mine/, "Edit");
    await screen.findByText("Editing message");

    fireEvent.change(input(), { target: { value: "mine!" } });
    fireEvent.keyDown(input(), { key: "Enter" });

    expect((await screen.findByText("(edited)")).parentElement?.textContent).toBe(
      "[09:06] You: mine! (edited)",
    );
    const [{ url, body }] = await patches();
    expect(new URL(url).pathname).toBe("/api/v1/chats/7/messages/2");
    expect(body).toEqual({ text: "mine!" });
    expect(screen.queryByText("Editing message")).toBeNull();
    expect(screen.getByRole("button", { name: "Send" })).toBeTruthy();
    expect(input().value).toBe("draft");
  });

  it("patches an attachment edit with its changed comment", async () => {
    renderChat(conversationWithAttachment, [CHAT], undefined, accept);
    await choose(/mine/, "Edit");
    const comment = await screen.findByPlaceholderText("Comment (optional)");

    fireEvent.change(comment, { target: { value: "final" } });
    fireEvent.keyDown(comment, { key: "Enter" });

    expect((await patches())[0].body).toEqual({ text: "mine", comment: "final" });
  });

  it("cancels on Esc and on Cancel edit, restores the draft and sends nothing", async () => {
    renderChat(conversation);
    await rowOf(/mine/);
    fireEvent.change(input(), { target: { value: "draft" } });

    await choose(/mine/, "Edit");
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(input().value).toBe("draft");

    await choose(/mine/, "Edit");
    fireEvent.click(await screen.findByRole("button", { name: "Cancel edit" }));
    expect(input().value).toBe("draft");
    expect(await patches()).toEqual([]);
  });

  it("keeps the edited text and shows the server's reason when the message was deleted", async () => {
    renderChat(conversation, [CHAT], undefined, () =>
      jsonResponse({ detail: "This message no longer exists" }, 404),
    );
    await choose(/mine/, "Edit");
    await screen.findByText("Editing message");

    fireEvent.change(input(), { target: { value: "mine!" } });
    fireEvent.keyDown(input(), { key: "Enter" });

    expect(await screen.findByText("This message no longer exists")).toBeTruthy();
    expect(input().value).toBe("mine!");
    expect(screen.getByText("Editing message")).toBeTruthy();
  });

  it("keeps a reply started while a save is in flight", async () => {
    let finish!: (response: Response) => void;
    renderChat(
      conversation,
      [CHAT],
      undefined,
      () => new Promise<Response>((resolve) => (finish = resolve)),
    );
    await choose(/mine/, "Edit");
    await screen.findByText("Editing message");
    fireEvent.change(input(), { target: { value: "mine!" } });
    fireEvent.keyDown(input(), { key: "Enter" });
    await waitFor(() => expect(finish).toBeDefined());

    await choose(/hello/, "Reply");
    await screen.findByText("Replying to: bob");
    finish(
      jsonResponse({ ...message(2, "mine!", at("09:06"), "alice"), edited_at: at("09:20") }, 200),
    );

    expect(await screen.findByText("(edited)")).toBeTruthy();
    expect(screen.getByText("Replying to: bob")).toBeTruthy();
  });

  it("ends the edit when Reply is chosen, and ends the reply when Edit is chosen", async () => {
    renderChat(conversation);
    await rowOf(/mine/);
    fireEvent.change(input(), { target: { value: "draft" } });

    await choose(/mine/, "Edit");
    await screen.findByText("Editing message");
    await choose(/hello/, "Reply");

    expect(await screen.findByText("Replying to: bob")).toBeTruthy();
    expect(screen.queryByText("Editing message")).toBeNull();
    expect(input().value).toBe("draft");

    await choose(/mine/, "Edit");
    expect(await screen.findByText("Editing message")).toBeTruthy();
    expect(screen.queryByText("Replying to: bob")).toBeNull();
  });

  it("turns dropping off while a message is edited", async () => {
    renderChat(conversation);
    await rowOf(/mine/);
    await choose(/mine/, "Edit");
    await screen.findByText("Editing message");
    const drag = { dataTransfer: { types: ["Files"], files: [new File(["x"], "x.txt")] } };

    fireEvent.dragEnter(input(), drag);
    fireEvent.drop(input(), drag);

    expect(screen.queryByText("Drop file to attach")).toBeNull();
    expect(
      vi.mocked(fetch).mock.calls.filter(([request]) => (request as Request).method === "POST"),
    ).toHaveLength(0);
  });
});

describe("ChatPage delete", () => {
  const original = message(1, "hello", at("09:05"));
  const conversation = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [
            original,
            message(2, "mine", at("09:06"), "alice"),
            {
              ...message(3, "agreed", at("09:07")),
              reply_to_seq: 1,
              reply_to: {
                seq: 1,
                author_id: 2,
                author: original.author,
                snippet: "hello",
              },
            },
          ],
          has_more: false,
        };
  const chooseDelete = async (text: RegExp) => {
    const row = (await rowOf(text)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Delete" }));
  };
  const confirm = async () =>
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Delete" }),
    );
  const removals = () =>
    vi
      .mocked(fetch)
      .mock.calls.map(([request]) => request as Request)
      .filter((request) => request.method === "DELETE");
  const accept = () => new Response(null, { status: 204 });

  it("offers Delete on the viewer's own message and not on another user's", async () => {
    renderChat(conversation);

    const row = (await rowOf(/bob: hello/)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });

    expect((await screen.findAllByRole("menuitem")).map((item) => item.textContent)).toEqual([
      "Reply",
    ]);
  });

  const menuOf = async (text: RegExp) => {
    const row = (await rowOf(text)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    return screen.findAllByRole("menuitem");
  };
  const labelsOf = (items: HTMLElement[]) => items.map((item) => item.textContent);
  const asRoomAdmin = (role: "owner" | "admin", pages = conversation) =>
    renderChat(pages, [CHAT], undefined, undefined, accept, undefined, role);

  it.each(["admin", "owner"] as const)(
    "offers a room %s Delete on another user's message and Edit only on their own",
    async (role) => {
      asRoomAdmin(role);

      await waitFor(async () =>
        expect(labelsOf(await menuOf(/bob: hello/))).toEqual(["Reply", "Delete"]),
      );
      fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
      await waitFor(() => expect(screen.queryByRole("menuitem")).toBeNull());

      expect(labelsOf(await menuOf(/You: mine/))).toEqual(["Reply", "Edit", "Delete"]);
    },
  );

  it("keeps Delete off other users' messages for a plain member", async () => {
    renderChat(conversation, [CHAT], undefined, undefined, accept, undefined, "member");
    await screen.findByText(/bob: hello/);

    expect(labelsOf(await menuOf(/bob: hello/))).toEqual(["Reply"]);
  });

  it("names the author in the admin's confirmation and deletes through the same route", async () => {
    asRoomAdmin("admin");

    await chooseDelete(/bob: hello/);
    const dialog = await screen.findByRole("alertdialog", { name: "Delete bob's message?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(screen.queryByText(/bob: hello/)).toBeNull());
    expect(removals().map((request) => new URL(request.url).pathname)).toEqual([
      "/api/v1/chats/7/messages/1",
    ]);
  });

  it("keeps Delete message? on the admin's own message", async () => {
    asRoomAdmin("admin");

    await chooseDelete(/You: mine/);

    expect(await screen.findByRole("alertdialog", { name: "Delete message?" })).toBeTruthy();
  });

  it("names a deleted author as deleted user", async () => {
    asRoomAdmin("admin", () => ({
      items: [message(1, "gone", at("09:05"), null)],
      has_more: false,
    }));

    await chooseDelete(/deleted user: gone/);

    expect(
      await screen.findByRole("alertdialog", { name: "Delete deleted user's message?" }),
    ).toBeTruthy();
  });

  it("opens Delete message? with Cancel focused, and Cancel sends nothing", async () => {
    renderChat(conversation);

    await chooseDelete(/mine/);

    const dialog = await screen.findByRole("alertdialog", { name: "Delete message?" });
    await waitFor(() =>
      expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "Cancel" })),
    );
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(screen.getByText(/mine/)).toBeTruthy();
    expect(removals()).toEqual([]);
  });

  it("sends DELETE on confirm, closes the dialog and removes the row", async () => {
    renderChat(conversation, [CHAT], undefined, undefined, accept);
    await chooseDelete(/mine/);

    await confirm();

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(screen.queryByText(/mine/)).toBeNull();
    const [request] = removals();
    expect(new URL(request.url).pathname).toBe("/api/v1/chats/7/messages/2");
  });

  it("keeps the dialog open and shows the server's reason on failure", async () => {
    renderChat(conversation, [CHAT], undefined, undefined, () =>
      jsonResponse({ detail: "This message no longer exists" }, 404),
    );
    await chooseDelete(/mine/);

    await confirm();

    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("This message no longer exists")).toBeTruthy();
    expect(screen.getByText(/mine/)).toBeTruthy();
  });

  it("closes the dialog when the route switches chats, so confirming cannot delete there", async () => {
    renderChat(conversation, [CHAT, OTHER_CHAT], undefined, undefined, accept);
    await chooseDelete(/mine/);
    await screen.findByRole("alertdialog");

    fireEvent.click(screen.getByText("Go to other"));

    await screen.findByText("Beginning of #other-room");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(removals()).toEqual([]);
  });

  it("shows no stale failure when a later dialog opens after a chat switch", async () => {
    renderChat(conversation, [CHAT, OTHER_CHAT], undefined, undefined, () =>
      jsonResponse({ detail: "This message no longer exists" }, 404),
    );
    await chooseDelete(/mine/);
    await confirm();
    await screen.findByText("This message no longer exists");
    fireEvent.click(screen.getByText("Go to other"));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    fireEvent.click(screen.getByText("Go back"));

    await chooseDelete(/mine/);

    await screen.findByRole("alertdialog");
    expect(screen.queryByText("This message no longer exists")).toBeNull();
  });

  it("keeps the reply chip when its original is deleted and still sends reply_to_seq", async () => {
    const queryClient = renderChat(conversation, [CHAT], () => new Promise(() => {}));
    const row = (await rowOf(/bob: hello/)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Reply" }));
    await screen.findByText("Replying to: bob");

    act(() =>
      handleServerEvent(
        queryClient,
        { type: "message.deleted", message: { chat_id: 7, seq: 1, author_id: 2 } },
        1,
      ),
    );

    await waitFor(() => expect(screen.queryByText(/bob: hello/)).toBeNull());
    expect(screen.getAllByText("> message deleted")).toHaveLength(1);
    expect(screen.getByText("Replying to: bob")).toBeTruthy();
    compose("still here");
    const [{ body }] = await Promise.all(
      vi
        .mocked(fetch)
        .mock.calls.map(([input], index) => ({ method: (input as Request).method, index }))
        .filter(({ method }) => method === "POST")
        .map(({ index }) => sentRequest(index)),
    );
    expect(body.reply_to_seq).toBe(1);
  });
});

describe("ChatPage dialog", () => {
  const DIALOG = {
    chat_id: 7,
    kind: "dm",
    room: null,
    partner_id: 2,
    partner: { id: 2, username: "bob" },
    can_post: true,
    last_read_seq: 0,
    unread_count: 0,
  };
  const FROZEN = { ...DIALOG, can_post: false };
  const NOTICE = "This conversation is read-only. You can no longer send messages here.";
  const READ_ONLY = "This conversation is read-only";
  const conversation = (query: URLSearchParams) =>
    query.has("after_seq")
      ? quiet
      : {
          items: [message(1, "hello", at("09:05")), message(2, "mine", at("09:06"), "alice")],
          has_more: false,
        };
  const input = () =>
    screen.queryByPlaceholderText(
      "Enter to send, Shift+Enter for a new line",
    ) as HTMLElement | null;
  const actionButtons = () => screen.queryAllByRole("button", { name: "Message actions" });
  const menuOf = async (text: RegExp) => {
    const row = (await rowOf(text)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    return (await screen.findAllByRole("menuitem")).map((item) => item.textContent);
  };
  const deleted = (queryClient: ReturnType<typeof renderChat>) =>
    act(() =>
      handleServerEvent(
        queryClient,
        { type: "friendship.deleted", friendship: { chat_id: 7, partner_id: 2 } },
        1,
      ),
    );
  const created = (queryClient: ReturnType<typeof renderChat>) =>
    act(() =>
      handleServerEvent(
        queryClient,
        {
          type: "friendship.created",
          friendship: { chat_id: 7, partner: { id: 2, username: "bob", status: "online" } },
        },
        1,
      ),
    );
  const readOnlyRefusal: Post = () => jsonResponse({ detail: READ_ONLY }, 403);

  beforeEach(() => usePresenceStore.setState({ byUser: {} }));

  it("names the partner with the presence marker and suffix and has no description", async () => {
    usePresenceStore.getState().apply({ user_id: 2, status: "afk" });
    renderChat(() => quiet, [DIALOG]);

    const heading = await screen.findByRole("heading", { level: 1 });
    expect(heading.textContent).toBe("◐ @bob (AFK)");
    expect(heading.parentElement?.textContent).toBe("◐ @bob (AFK)");
  });

  it("adds the screen-reader word to an online partner", async () => {
    usePresenceStore.getState().apply({ user_id: 2, status: "online" });
    renderChat(() => quiet, [DIALOG]);

    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("● @bob online");
  });

  it("drops the marker in a read-only dialog and names a deleted partner", async () => {
    usePresenceStore.getState().apply({ user_id: 2, status: "online" });
    renderChat(() => quiet, [FROZEN]);
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("@bob (read-only)");
    cleanup();

    renderChat(() => quiet, [{ ...FROZEN, partner_id: null, partner: null }]);
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe(
      "deleted user (read-only)",
    );
  });

  it("offers Reply on every row and Edit and Delete only on the viewer's own", async () => {
    renderChat(conversation, [DIALOG]);

    expect(await menuOf(/bob: hello/)).toEqual(["Reply"]);
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
    expect(await menuOf(/mine/)).toEqual(["Reply", "Edit", "Delete"]);
    expect(input()).toBeTruthy();
  });

  it("replaces the composer with the notice and hides the row menus in a read-only dialog", async () => {
    renderChat(conversation, [FROZEN]);

    expect(await screen.findByText(NOTICE)).toBeTruthy();
    await rowOf(/bob: hello/);
    expect(input()).toBeNull();
    expect(screen.queryByRole("button", { name: "Attach" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Emoji" })).toBeNull();
    expect(actionButtons()).toHaveLength(0);
  });

  it("shows the beginning of an empty read-only dialog with the notice", async () => {
    renderChat(() => quiet, [FROZEN]);

    expect(await screen.findByText("Beginning of conversation")).toBeTruthy();
    expect(screen.getByText(NOTICE)).toBeTruthy();
  });

  it("turns read-only in place: the notice replaces the composer, the draft and the edit end", async () => {
    const queryClient = renderChat(conversation, [DIALOG]);
    const row = (await rowOf(/mine/)).parentElement as HTMLElement;
    const trigger = await within(row).findByRole("button", { name: "Message actions" });
    trigger.focus();
    fireEvent.keyDown(trigger, { key: "Enter" });
    fireEvent.click(await screen.findByRole("menuitem", { name: "Edit" }));
    await screen.findByText("Editing message");
    fireEvent.change(input() as HTMLElement, { target: { value: "half-edited" } });

    await deleted(queryClient);

    expect(await screen.findByText(NOTICE)).toBeTruthy();
    expect(screen.queryByText("Editing message")).toBeNull();
    expect(input()).toBeNull();
    expect(actionButtons()).toHaveLength(0);

    await created(queryClient);

    await waitFor(() => expect(input()).toBeTruthy());
    expect((input() as HTMLTextAreaElement).value).toBe("");
    expect(screen.queryByText("Editing message")).toBeNull();
    expect(screen.queryByText(NOTICE)).toBeNull();
  });

  it("freezes an open dialog with a deleted partner and names them deleted user", async () => {
    const queryClient = renderChat(conversation, [DIALOG]);
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("○ @bob (offline)");
    await rowOf(/bob: hello/);

    await act(async () =>
      handleServerEvent(queryClient, { type: "user.deleted", user: { id: 2 } }, 1),
    );

    expect(await screen.findByText(NOTICE)).toBeTruthy();
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe(
      "deleted user (read-only)",
    );
    expect(input()).toBeNull();
  });

  it("shows Not sent with the server text when the post is refused", async () => {
    renderChat(() => quiet, [DIALOG], readOnlyRefusal);
    await screen.findByRole("heading", { level: 1 });

    compose("hi");

    expect(await screen.findByText("Not sent")).toBeTruthy();
    expect(screen.getByText(READ_ONLY)).toBeTruthy();
  });

  it("keeps a send in flight through the freeze and ends it as Not sent with the server text", async () => {
    let answer: (response: Response) => void = () => {};
    const queryClient = renderChat(
      () => quiet,
      [DIALOG],
      () => new Promise((resolve) => (answer = resolve)),
    );
    await screen.findByRole("heading", { level: 1 });
    compose("hello");
    const pendingRow = await rowOf(/hello/);
    expect(pendingRow.textContent).toBe("You: hellosending");

    await deleted(queryClient);

    expect(await screen.findByText(NOTICE)).toBeTruthy();
    expect(pendingRow.isConnected).toBe(true);
    expect(screen.getByText("sending")).toBeTruthy();
    answer(jsonResponse({ detail: READ_ONLY }, 403));

    expect(await screen.findByText("Not sent")).toBeTruthy();
    expect(screen.getByText(READ_ONLY)).toBeTruthy();
    expect(screen.getByText(/hello/)).toBeTruthy();
  });

  it("discards a pending upload when the dialog turns read-only", async () => {
    const queryClient = renderChat(
      () => quiet,
      [DIALOG],
      undefined,
      undefined,
      undefined,
      () =>
        jsonResponse(
          { id: 7, original_name: "specs.pdf", size: 3, mime: "application/pdf", comment: null },
          201,
        ),
    );
    await screen.findByRole("heading", { level: 1 });
    fireEvent.change(screen.getByLabelText("Attach file"), {
      target: { files: [new File(["pdf"], "specs.pdf", { type: "application/pdf" })] },
    });
    await screen.findByRole("button", { name: "Discard attachment" });
    await waitFor(() => expect(screen.queryByText("Uploading…")).toBeNull());

    await deleted(queryClient);

    await waitFor(() =>
      expect(
        vi
          .mocked(fetch)
          .mock.calls.map(([request]) => request as Request)
          .some(
            (request) =>
              request.method === "DELETE" &&
              new URL(request.url).pathname === "/api/v1/attachments/7",
          ),
      ).toBe(true),
    );

    await created(queryClient);

    await waitFor(() => expect(input()).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Discard attachment" })).toBeNull();
  });
});

describe("mergeMessages", () => {
  it("keeps one message per seq in ascending order", () => {
    const held = [message(3, "c", at("09:03")), message(1, "a", at("09:01"))] as Message[];
    const incoming = [message(2, "b", at("09:02")), message(3, "c", at("09:03"))] as Message[];

    expect(mergeMessages(held, incoming).map((item) => item.seq)).toEqual([1, 2, 3]);
  });
});
