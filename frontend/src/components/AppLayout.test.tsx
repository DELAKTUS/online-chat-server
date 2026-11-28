import { act, cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import { stopSocket } from "../ws/socket";
import AppLayout from "./AppLayout";

const ME = { id: 1, email: "a@x.com", username: "alice" };

const chat = (chatId: number, unreadCount: number) => ({
  chat_id: chatId,
  kind: "room",
  last_read_seq: 0,
  unread_count: unreadCount,
  room: {
    chat_id: chatId,
    name: `room${chatId}`,
    description: "",
    visibility: "public",
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

function renderLayout(counts: number[]) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse(ME, 200);
    if (pathname === "/api/v1/chats/") {
      return jsonResponse(
        counts.map((count, index) => chat(index + 1, count)),
        200,
      );
    }
    if (pathname === "/api/v1/presence/") return jsonResponse([], 200);
    throw new Error(`unexpected request ${pathname}`);
  });
  return renderAt(
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/sessions" element={<p>sessions page</p>} />
      </Route>
    </Routes>,
    "/sessions",
  );
}

const title = () => document.title;

afterEach(stopSocket);

describe("AppLayout tab title", () => {
  it("shows the unread total of all chats", async () => {
    renderLayout([3, 2]);

    await waitFor(() => expect(title()).toBe("(5) Chat"));
  });

  it("shows the plain title at zero", async () => {
    renderLayout([0, 0]);

    await screen.findByText("sessions page");
    await waitFor(() => expect(title()).toBe("Chat"));
  });

  it("caps the total at 99+ from 100", async () => {
    renderLayout([99, 0]);
    await waitFor(() => expect(title()).toBe("(99) Chat"));
    cleanup();

    renderLayout([60, 50]);
    await waitFor(() => expect(title()).toBe("(99+) Chat"));
  });

  it("follows count changes and removed chats", async () => {
    const queryClient = renderLayout([3, 2]);
    await waitFor(() => expect(title()).toBe("(5) Chat"));

    act(() => {
      queryClient.setQueryData(["chat-list"], [chat(2, 2)]);
    });

    await waitFor(() => expect(title()).toBe("(2) Chat"));
  });

  it("resets the title when the layout unmounts", async () => {
    renderLayout([3]);
    await waitFor(() => expect(title()).toBe("(3) Chat"));

    cleanup();

    expect(title()).toBe("Chat");
  });
});

describe("AppLayout file drag guard", () => {
  const drag = (types: string[]) => ({ dataTransfer: { types } });

  it("cancels window dragover and drop that carry files", async () => {
    renderLayout([0]);
    await screen.findByText("sessions page");

    expect(fireEvent.dragOver(window, drag(["Files"]))).toBe(false);
    expect(fireEvent.drop(window, drag(["Files"]))).toBe(false);
  });

  it("leaves drags without files alone", async () => {
    renderLayout([0]);
    await screen.findByText("sessions page");

    expect(fireEvent.dragOver(window, drag(["text/plain"]))).toBe(true);
    expect(fireEvent.drop(window, drag(["text/plain"]))).toBe(true);
  });

  it("stops guarding when the layout unmounts", async () => {
    renderLayout([0]);
    await screen.findByText("sessions page");

    cleanup();

    expect(fireEvent.drop(window, drag(["Files"]))).toBe(true);
  });
});
