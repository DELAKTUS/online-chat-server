import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import LoginPage from "./LoginPage";

const USER = { id: 1, email: "a@x.com", username: "alice" };

function renderPage(path = "/login") {
  renderAt(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<p>Home screen</p>} />
    </Routes>,
    path,
  );
}

function fillAndSubmit() {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@x.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "abcdefgh" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("LoginPage", () => {
  it("renders the Appendix B fields with the keep box checked", () => {
    renderPage();

    expect(screen.getByLabelText("Email")).toBeTruthy();
    expect(screen.getByLabelText("Password")).toBeTruthy();
    expect((screen.getByLabelText("Keep me signed in") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Forgot password?" })).toBeTruthy();
  });

  it("sends keep_signed_in true by default and lands on the home screen", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(USER, 200));
    renderPage();

    fillAndSubmit();

    expect(await screen.findByText("Home screen")).toBeTruthy();
    expect(await sentRequest(0)).toMatchObject({
      url: expect.stringMatching(/\/api\/v1\/auth\/login$/),
      body: { email: "a@x.com", password: "abcdefgh", keep_signed_in: true },
    });
  });

  it("drops cached per-user data when a user signs in", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(USER, 200));
    const queryClient = renderAt(<LoginPage />, "/login");
    queryClient.setQueryData(["sessions"], { items: [] });

    fillAndSubmit();

    await waitFor(() => expect(queryClient.getQueryData(["me"])).toEqual(USER));
    expect(queryClient.getQueryData(["sessions"])).toBeUndefined();
  });

  it("sends keep_signed_in false when the box is unchecked", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(USER, 200));
    renderPage();

    fireEvent.click(screen.getByLabelText("Keep me signed in"));
    fillAndSubmit();

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    expect((await sentRequest(0)).body.keep_signed_in).toBe(false);
  });

  it("shows the server message on 401 and stays on the screen", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ detail: "Invalid email or password" }, 401),
    );
    renderPage();

    fillAndSubmit();

    expect(await screen.findByText("Invalid email or password")).toBeTruthy();
    expect(screen.queryByText("Home screen")).toBeNull();
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeTruthy();
  });

  it("shows the ended-session notice from the URL", () => {
    renderPage("/login?session=ended");

    expect(screen.getByText("Your session has ended. Sign in again.")).toBeTruthy();
  });

  it("shows the account-created notice from the URL", () => {
    renderPage("/login?registered=1");

    expect(screen.getByText("Account created. Sign in to continue.")).toBeTruthy();
  });

  it("shows the password-changed notice from the URL", () => {
    renderPage("/login?reset=done");

    expect(screen.getByText("Password changed. Sign in with your new password.")).toBeTruthy();
  });

  it("shows the account-deleted notice from the URL", () => {
    renderPage("/login?account=deleted");

    expect(screen.getByText("Your account has been deleted.")).toBeTruthy();
  });

  it("shows no ended-session notice on a plain visit", () => {
    renderPage();

    expect(screen.queryByText("Your session has ended. Sign in again.")).toBeNull();
  });

  it("disables the button while the request is pending", async () => {
    vi.mocked(fetch).mockReturnValueOnce(new Promise(() => {}));
    renderPage();

    fillAndSubmit();

    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Sign in" }) as HTMLButtonElement).disabled).toBe(
        true,
      ),
    );
  });
});
