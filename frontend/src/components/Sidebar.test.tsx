import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import Sidebar from "./Sidebar";

const chat = (chatId: number, name: string, visibility: "public" | "private", unreadCount = 0) => ({
  chat_id: chatId,
  kind: "room",
  last_read_seq: 0,
  unread_count: unreadCount,
  room: {
    chat_id: chatId,
    name,
    description: "",
    visibility,
    owner_id: 1,
    owner: { id: 1, username: "alice" },
  },
});

const LIST = [chat(1, "zeta", "public"), chat(2, "alpha", "public"), chat(3, "core", "private")];

function renderSidebar(items: unknown[], path = "/") {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url } = input as Request;
    if (url.endsWith("/api/v1/chats/")) return jsonResponse(items, 200);
    throw new Error(`unexpected request ${url}`);
  });
  return renderAt(
    <Routes>
      <Route path="*" element={<Sidebar />} />
    </Routes>,
    path,
  );
}

const room = (name: string) => screen.queryByRole("link", { name: `# ${name}` });
const group = (name: string) => screen.getByRole("button", { name });
const isOpen = (name: string) => group(name).getAttribute("aria-expanded") === "true";

describe("Sidebar", () => {
  it("shows the sections in order with both groups open and rooms alphabetical", async () => {
    renderSidebar(LIST);

    expect(await screen.findByRole("link", { name: "# alpha" })).toBeTruthy();
    const text = screen.getByRole("navigation", { name: "Chats" }).textContent as string;
    const order = ["ROOMS", "Public Rooms", "Private Rooms", "CONTACTS", "Create room"].map(
      (label) => text.indexOf(label),
    );
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(order).not.toContain(-1);
    expect(screen.getByRole("searchbox", { name: "Search" }).getAttribute("placeholder")).toBe(
      "Search",
    );
    const links = screen.getAllByRole("link").map((link) => link.textContent);
    expect(links).toEqual(["# alpha", "# zeta", "# core"]);
    expect(isOpen("Public Rooms") && isOpen("Private Rooms")).toBe(true);
    expect(screen.getByText("No contacts yet")).toBeTruthy();
  });

  it("links each room to its chat", async () => {
    renderSidebar(LIST);

    expect((await screen.findByRole("link", { name: "# alpha" })).getAttribute("href")).toBe(
      "/chats/2",
    );
  });

  it("shows both empty texts for an empty list", async () => {
    renderSidebar([]);

    expect(await screen.findByText("No public rooms")).toBeTruthy();
    expect(screen.getByText("No private rooms")).toBeTruthy();
  });

  it("keeps only the active room's group open and compacts on each entry", async () => {
    renderSidebar(LIST, "/chats/3");

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(room("core")).toBeTruthy();
    expect(room("alpha")).toBeNull();

    fireEvent.click(group("Public Rooms"));
    fireEvent.click(await screen.findByRole("link", { name: "# alpha" }));

    await waitFor(() => expect(isOpen("Private Rooms")).toBe(false));
    expect(isOpen("Public Rooms")).toBe(true);
    expect(room("core")).toBeNull();
  });

  it("filters by name case-insensitively and forces matching groups open", async () => {
    renderSidebar(LIST, "/chats/3");
    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "ZE" },
    });

    expect(await screen.findByRole("link", { name: "# zeta" })).toBeTruthy();
    expect(room("alpha")).toBeNull();
    expect(room("core")).toBeNull();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), { target: { value: "" } });

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(room("core")).toBeTruthy();
  });

  it("shows the unread count in parentheses after the room name", async () => {
    renderSidebar([
      chat(1, "general", "public", 3),
      chat(2, "busy", "public", 100),
      chat(3, "quiet", "public", 0),
    ]);

    expect(await screen.findByRole("link", { name: "# general (3)" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "# busy (99+)" })).toBeTruthy();
    expect(room("quiet")).toBeTruthy();
  });

  it("lists rooms with unread messages in a collapsed group and hides the rest", async () => {
    renderSidebar(
      [chat(1, "zeta", "public", 2), chat(2, "alpha", "public"), chat(3, "core", "private")],
      "/chats/3",
    );

    await waitFor(() => expect(isOpen("Public Rooms")).toBe(false));
    expect(screen.getByRole("link", { name: "# zeta (2)" })).toBeTruthy();
    expect(room("alpha")).toBeNull();

    fireEvent.click(group("Public Rooms"));

    expect(await screen.findByRole("link", { name: "# alpha" })).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "# zeta (2)" })).toHaveLength(1);
  });
});
