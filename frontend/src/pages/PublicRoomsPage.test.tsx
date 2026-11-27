import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Navigate, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import PublicRoomsPage from "./PublicRoomsPage";

const room = (
  chatId: number,
  name: string,
  flags: { is_member?: boolean; is_banned?: boolean } = {},
) => ({
  chat_id: chatId,
  name,
  description: `about ${name}`,
  visibility: "public",
  owner_id: 1,
  owner: { id: 1, username: "alice" },
  member_count: 3,
  is_member: false,
  is_banned: false,
  ...flags,
});

const page = (items: ReturnType<typeof room>[], total = items.length) => ({
  items,
  total,
  page: 1,
  size: items.length,
  pages: 1,
});

function Probe() {
  return <p data-testid="path">{useLocation().pathname}</p>;
}

function mockApi(catalog: (url: URL) => Response, join?: () => Response) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    const parsed = new URL(url);
    if (parsed.pathname === "/api/v1/rooms/" && method === "GET") return catalog(parsed);
    if (parsed.pathname.endsWith("/join") && method === "POST" && join) return join();
    throw new Error(`unexpected request ${method} ${url}`);
  });
}

function renderPage(path = "/public-rooms") {
  renderAt(
    <Routes>
      <Route path="/public-rooms" element={<PublicRoomsPage />} />
      <Route path="/chats/:chatId" element={<Probe />} />
      <Route
        path="/"
        element={<Navigate to="/public-rooms" state={{ notice: "You left #engineering-room" }} />}
      />
    </Routes>,
    path,
  );
}

const catalogRequests = () =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => new URL((input as Request).url))
    .filter((url) => url.pathname === "/api/v1/rooms/");

describe("PublicRoomsPage", () => {
  it("shows name, description and member count with Open for members and Join for others", async () => {
    mockApi(() =>
      jsonResponse(page([room(1, "general", { is_member: true }), room(2, "random")]), 200),
    );
    renderPage();
    await screen.findByText("# general");
    expect(screen.getByText("about general")).toBeTruthy();
    expect(screen.getAllByText("Members: 3")).toHaveLength(2);
    const [general, random] = screen.getAllByRole("listitem");
    expect(within(general).getByRole("link", { name: "Open" }).getAttribute("href")).toBe(
      "/chats/1",
    );
    expect(within(general).queryByRole("button", { name: "Join" })).toBeNull();
    expect(within(random).getByRole("button", { name: "Join" })).toBeTruthy();
    expect(within(random).queryByRole("link", { name: "Open" })).toBeNull();
  });

  it("disables Join on a banned room and says why", async () => {
    mockApi(() => jsonResponse(page([room(1, "general", { is_banned: true })]), 200));
    renderPage();
    await screen.findByText("# general");
    expect(screen.getByText("You are banned from this room")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Join" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("loads the next 50 on Load more and hides it once everything is loaded", async () => {
    mockApi((url) =>
      url.searchParams.get("skip") === "50"
        ? jsonResponse(page([room(2, "second")], 60), 200)
        : jsonResponse(page([room(1, "first")], 60), 200),
    );
    renderPage();
    await screen.findByText("# first");
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    await screen.findByText("# second");
    expect(screen.getByText("# first")).toBeTruthy();
    const next = catalogRequests()[1];
    expect([next.searchParams.get("skip"), next.searchParams.get("limit")]).toEqual(["50", "50"]);
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  });

  it("joins a room and opens it", async () => {
    mockApi(
      () => jsonResponse(page([room(2, "random")]), 200),
      () => jsonResponse(room(2, "random"), 201),
    );
    renderPage();
    await screen.findByText("# random");
    fireEvent.click(screen.getByRole("button", { name: "Join" }));
    await waitFor(() => expect(screen.getByTestId("path").textContent).toBe("/chats/2"));
    const join = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .find((request) => request.method === "POST");
    expect(new URL(join?.url ?? "").pathname).toBe("/api/v1/rooms/2/join");
  });

  it("shows the server's message on the row when the join is refused", async () => {
    mockApi(
      () => jsonResponse(page([room(2, "random"), room(3, "other")]), 200),
      () => jsonResponse({ detail: "This room can be joined only by invitation" }, 403),
    );
    renderPage();
    await screen.findByText("# random");
    fireEvent.click(
      within(screen.getAllByRole("listitem")[0]).getByRole("button", { name: "Join" }),
    );
    const refused = await screen.findByText("This room can be joined only by invitation");
    expect(screen.getAllByRole("listitem")[0].contains(refused)).toBe(true);
    expect(screen.queryByTestId("path")).toBeNull();
  });

  it("reads 'No public rooms yet' for an empty catalog", async () => {
    mockApi(() => jsonResponse(page([]), 200));
    renderPage();
    await screen.findByText("No public rooms yet");
  });

  it("shows the notice passed in navigation state", async () => {
    mockApi(() => jsonResponse(page([room(1, "general")]), 200));
    renderPage("/");
    expect((await screen.findByRole("status")).textContent).toBe("You left #engineering-room");
  });

  describe("search", () => {
    const typeQuery = (value: string) =>
      fireEvent.change(screen.getByLabelText("Search rooms"), { target: { value } });
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    const queries = () => catalogRequests().map((url) => url.searchParams.get("q"));

    async function renderLoaded(catalog: (url: URL) => Response) {
      mockApi(catalog);
      renderPage();
      await screen.findByText("# general");
      vi.useFakeTimers();
    }

    afterEach(() => vi.useRealTimers());

    it("sends one request with the query after 300 ms and none before", async () => {
      await renderLoaded(() => jsonResponse(page([room(1, "general")]), 200));
      typeQuery("eng");
      await advance(299);
      expect(queries()).toEqual([""]);
      await advance(1);
      expect(queries()).toEqual(["", "eng"]);
    });

    it("trims the query and sends no filter for blank input", async () => {
      await renderLoaded(() => jsonResponse(page([room(1, "general")]), 200));
      typeQuery("  eng  ");
      await advance(300);
      expect(queries().at(-1)).toBe("eng");
      typeQuery("   ");
      await advance(300);
      expect(queries().at(-1)).toBe("");
    });

    it("limits the input to 100 characters", async () => {
      await renderLoaded(() => jsonResponse(page([room(1, "general")]), 200));
      expect((screen.getByLabelText("Search rooms") as HTMLInputElement).maxLength).toBe(100);
    });

    it("says so when the query matches no room", async () => {
      await renderLoaded((url) =>
        url.searchParams.get("q")
          ? jsonResponse(page([]), 200)
          : jsonResponse(page([room(1, "general")]), 200),
      );
      typeQuery("zzz");
      await advance(300);
      await vi.waitFor(() => expect(screen.getByText("No rooms match your search")).toBeTruthy());
      expect(screen.queryByText("No public rooms yet")).toBeNull();
    });
  });
});
