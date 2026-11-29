import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import AdminPage from "./AdminPage";

const ME = { id: 1, email: "admin@chat.test", username: "admin", is_admin: true };

function serve(me: unknown) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse(me, 200);
    return jsonResponse({}, 200);
  });
}

const adminRequests = () =>
  vi
    .mocked(fetch)
    .mock.calls.filter(([input]) =>
      new URL((input as Request).url).pathname.startsWith("/api/v1/admin/"),
    );

describe("AdminPage access", () => {
  it("refuses a user who is not the site admin and sends no admin request", async () => {
    serve({ ...ME, is_admin: false });
    renderAt(<AdminPage />);

    expect(await screen.findByText("Not allowed")).toBeTruthy();
    expect(screen.queryByRole("tab")).toBeNull();
    expect(adminRequests()).toHaveLength(0);
  });

  it("shows both tabs to the site admin", async () => {
    serve(ME);
    renderAt(<AdminPage />);

    expect(await screen.findByRole("tab", { name: "Connection dashboard" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Federation traffic info/statistics" })).toBeTruthy();
    expect(screen.queryByText("Not allowed")).toBeNull();
  });
});
