import { fireEvent, screen } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import LoginPage from "./LoginPage";
import ResetPasswordPage from "./ResetPasswordPage";

const assign = vi.fn();
vi.stubGlobal("location", { ...window.location, assign });

const INVALID = "Reset link is invalid or has expired";

function renderPage(path = "/reset-password#token=abc") {
  renderAt(
    <Routes>
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/login" element={<LoginPage />} />
    </Routes>,
    path,
  );
}

function fillAndSubmit(password: string, confirm: string) {
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: password } });
  fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Set new password" }));
}

describe("ResetPasswordPage", () => {
  it("sends the fragment token with the new password and lands on Sign in with a notice", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderPage();

    fillAndSubmit("newpassword", "newpassword");

    expect(
      await screen.findByText("Password changed. Sign in with your new password."),
    ).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeTruthy();
    expect(await sentRequest(0)).toMatchObject({
      url: expect.stringMatching(/\/api\/v1\/auth\/password-reset\/confirm$/),
      body: { token: "abc", new_password: "newpassword" },
    });
  });

  it("refuses a mismatch without sending", () => {
    renderPage();

    fillAndSubmit("newpassword", "different1");

    expect(screen.getByText("Passwords do not match")).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("refuses a 7-character password without sending", () => {
    renderPage();

    fillAndSubmit("short12", "short12");

    expect(screen.getByText("Password must be at least 8 characters")).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("shows the invalid-link message and a way out on 404, without leaving the page", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ detail: INVALID }, 404));
    renderPage();

    fillAndSubmit("newpassword", "newpassword");

    expect(await screen.findByText(INVALID)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Request a new link" }).getAttribute("href")).toBe(
      "/forgot-password",
    );
    expect(assign).not.toHaveBeenCalled();
  });

  it("shows the invalid-link message and no form when the link has no token", () => {
    renderPage("/reset-password");

    expect(screen.getByText(INVALID)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Request a new link" })).toBeTruthy();
    expect(screen.queryByLabelText("New password")).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });
});
