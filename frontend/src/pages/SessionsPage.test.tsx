import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import SessionsPage from "./SessionsPage";

const session = (id: number, label: string, ip: string | null, isCurrent: boolean) => ({
  id,
  client_label: label,
  ip,
  created_at: "2026-11-27T10:00:00Z",
  expires_at: "2026-12-27T10:00:00Z",
  is_current: isCurrent,
});

const page = (items: ReturnType<typeof session>[]) => ({
  items,
  total: items.length,
  page: 1,
  size: items.length,
  pages: 1,
});

describe("SessionsPage", () => {
  it("lists each session and marks only the current one", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(
        page([
          session(1, "Chrome 130 on macOS", "10.0.0.1", true),
          session(2, "Firefox 131 on Linux", "10.0.0.2", false),
        ]),
        200,
      ),
    );
    renderAt(<SessionsPage />);

    expect(await screen.findByText("Chrome 130 on macOS")).toBeTruthy();
    expect(screen.getByText("Firefox 131 on Linux")).toBeTruthy();
    expect(screen.getByText("10.0.0.1")).toBeTruthy();
    expect(screen.getByText("10.0.0.2")).toBeTruthy();
    expect(screen.getAllByText("Current session")).toHaveLength(1);
    expect(screen.getByRole("columnheader", { name: "Signed in" })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Expires" })).toBeTruthy();
  });

  it("offers Log out on every row except the current one", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(
        page([
          session(1, "Chrome 130 on macOS", "10.0.0.1", true),
          session(2, "Firefox 131 on Linux", "10.0.0.2", false),
        ]),
        200,
      ),
    );
    renderAt(<SessionsPage />);

    await screen.findByText("Firefox 131 on Linux");
    expect(screen.getAllByRole("button", { name: "Log out" })).toHaveLength(1);
    const currentRow = screen.getByText("Chrome 130 on macOS").closest("tr") as HTMLElement;
    expect(within(currentRow).getByText("Current session")).toBeTruthy();
    expect(within(currentRow).queryByRole("button", { name: "Log out" })).toBeNull();
  });

  it("deletes the session without a dialog and drops the row after the refetch", async () => {
    const current = session(1, "Chrome 130 on macOS", "10.0.0.1", true);
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse(page([current, session(2, "Firefox 131 on Linux", "10.0.0.2", false)]), 200),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(jsonResponse(page([current]), 200));
    renderAt(<SessionsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "Log out" }));

    await waitFor(() => expect(screen.queryByText("Firefox 131 on Linux")).toBeNull());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("alertdialog")).toBeNull();
    const request = vi.mocked(fetch).mock.calls[1][0] as Request;
    expect(request.method).toBe("DELETE");
    expect(new URL(request.url).pathname).toBe("/api/v1/sessions/2");
  });

  it("shows the error and keeps the row when the delete fails", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse(
          page([
            session(1, "Chrome 130 on macOS", "10.0.0.1", true),
            session(2, "Firefox 131 on Linux", "10.0.0.2", false),
          ]),
          200,
        ),
      )
      .mockResolvedValueOnce(jsonResponse({ detail: "Session not found" }, 404));
    renderAt(<SessionsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "Log out" }));

    expect(await screen.findByText("Session not found")).toBeTruthy();
    expect(screen.getByText("Firefox 131 on Linux")).toBeTruthy();
  });

  it("says how many sessions are hidden when the list is truncated", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(
        { ...page([session(1, "Chrome 130 on macOS", "10.0.0.1", true)]), total: 150, pages: 2 },
        200,
      ),
    );
    renderAt(<SessionsPage />);

    expect(await screen.findByText("Showing 1 of 150 sessions")).toBeTruthy();
  });

  it("shows Unknown when the IP is missing", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(page([session(1, "Chrome 130 on macOS", null, true)]), 200),
    );
    renderAt(<SessionsPage />);

    expect(await screen.findByText("Unknown")).toBeTruthy();
  });
});
