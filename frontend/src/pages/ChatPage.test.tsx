import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { VirtuosoMockContext } from "react-virtuoso";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { type Message, mergeMessages } from "../chats/messages";
import { jsonResponse, renderAt } from "../test-utils";
import ChatPage from "./ChatPage";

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
};

const message = (seq: number, text: string, createdAt: string, author: string | null = "bob") => ({
  chat_id: 7,
  seq,
  text,
  created_at: createdAt,
  author_id: author === "alice" ? 1 : author === null ? null : 2,
  author: author === null ? null : { id: author === "alice" ? 1 : 2, username: author },
  client_msg_id: null,
});

const at = (hhmm: string, day = "2026-11-27") => `${day}T${hhmm}:00`;

function Landing() {
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  return <p data-testid="landing">{notice}</p>;
}

type Page = { items: unknown[]; has_more: boolean };

function renderChat(pages: (query: URLSearchParams) => Page | Response, chats: unknown[] = [CHAT]) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url } = input as Request;
    const { pathname, searchParams } = new URL(url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/chats/") return jsonResponse(chats, 200);
    if (pathname === "/api/v1/chats/7/messages") {
      const result = pages(searchParams);
      return result instanceof Response ? result : jsonResponse(result, 200);
    }
    throw new Error(`unexpected request ${url}`);
  });
  return renderAt(
    <VirtuosoMockContext.Provider value={{ viewportHeight: 600, itemHeight: 30 }}>
      <Routes>
        <Route path="/chats/:chatId" element={<ChatPage />} />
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

beforeEach(() => {
  localStorage.clear();
  HTMLElement.prototype.scrollBy = vi.fn();
});

describe("ChatPage", () => {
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

  it("pages older messages in with Load older until has_more is false", async () => {
    renderChat((query) => {
      if (query.has("after_seq")) return quiet;
      if (query.get("before_seq") === "5") {
        return {
          items: [message(3, "older three", at("09:01")), message(4, "older four", at("09:02"))],
          has_more: false,
        };
      }
      return {
        items: [message(5, "newest five", at("09:05")), message(6, "newest six", at("09:06"))],
        has_more: true,
      };
    });

    fireEvent.click(await screen.findByRole("button", { name: "Load older" }));

    expect(await screen.findByText(/older three/)).toBeTruthy();
    expect(screen.getByText(/older four/)).toBeTruthy();
    expect(screen.getByText(/newest five/)).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole("button", { name: "Load older" })).toBeNull());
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

  it("remembers the open chat for the user", async () => {
    renderChat(() => quiet);

    await screen.findByRole("heading", { name: "# engineering-room" });
    expect(localStorage.getItem("lastChat:1")).toBe("7");
  });
});

describe("mergeMessages", () => {
  it("keeps one message per seq in ascending order", () => {
    const held = [message(3, "c", at("09:03")), message(1, "a", at("09:01"))] as Message[];
    const incoming = [message(2, "b", at("09:02")), message(3, "c", at("09:03"))] as Message[];

    expect(mergeMessages(held, incoming).map((item) => item.seq)).toEqual([1, 2, 3]);
  });
});
