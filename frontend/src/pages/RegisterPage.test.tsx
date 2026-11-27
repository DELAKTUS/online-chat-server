import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import RegisterPage from "./RegisterPage";

const USERNAME_MESSAGE = "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen";

function renderPage() {
  renderAt(
    <Routes>
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/" element={<p>Home screen</p>} />
    </Routes>,
    "/register",
  );
}

function fill(
  values: Partial<Record<"Email" | "Username" | "Password" | "Confirm password", string>>,
) {
  const defaults = {
    Email: "a@x.com",
    Username: "alice",
    Password: "abcdefgh",
    "Confirm password": "abcdefgh",
  };
  for (const [label, value] of Object.entries({ ...defaults, ...values })) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
}

function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
}

describe("RegisterPage", () => {
  it("renders the four labelled fields and the button", () => {
    renderPage();

    for (const label of ["Email", "Username", "Password", "Confirm password"]) {
      expect(screen.getByLabelText(label)).toBeTruthy();
    }
    expect(screen.getByRole("button", { name: "Create account" })).toBeTruthy();
  });

  it("shows the username in lower case while typing", () => {
    renderPage();

    fireEvent.change(screen.getByLabelText("Username"), {
      target: { value: "Alice" },
    });

    expect((screen.getByLabelText("Username") as HTMLInputElement).value).toBe("alice");
  });

  it.each([
    ["mismatched passwords", { "Confirm password": "abcdefgX" }, "Passwords do not match"],
    [
      "a short password",
      { Password: "abcdefg", "Confirm password": "abcdefg" },
      "Password must be at least 8 characters",
    ],
    ["a short username", { Username: "ab" }, USERNAME_MESSAGE],
  ])("blocks submission on %s", (_name, values, message) => {
    renderPage();

    fill(values);
    submit();

    expect(screen.getByText(message)).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("signs the new user in with keep_signed_in true after the 201", async () => {
    const user = { id: 1, email: "a@x.com", username: "alice" };
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(user, 201))
      .mockResolvedValueOnce(jsonResponse(user, 200));
    renderPage();

    fill({});
    submit();

    expect(await screen.findByText("Home screen")).toBeTruthy();
    expect(await sentRequest(1)).toMatchObject({
      url: expect.stringMatching(/\/api\/v1\/auth\/login$/),
      method: "POST",
      body: { email: "a@x.com", password: "abcdefgh", keep_signed_in: true },
    });
  });

  it("sends the user to Sign in when the account exists but the follow-up sign-in fails", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse({ id: 1, email: "a@x.com", username: "alice" }, 201))
      .mockResolvedValueOnce(jsonResponse({ detail: "Too many sign-in attempts." }, 429));
    renderAt(
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/login" element={<p>Sign in screen</p>} />
      </Routes>,
      "/register",
    );

    fill({});
    submit();

    expect(await screen.findByText("Sign in screen")).toBeTruthy();
  });

  it("shows the server conflict message", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ detail: "Email already registered" }, 409),
    );
    renderPage();

    fill({});
    submit();

    expect(await screen.findByText("Email already registered")).toBeTruthy();
  });

  it("shows the first message of a 422 detail list", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ detail: [{ msg: "This username is reserved" }, { msg: "other" }] }, 422),
    );
    renderPage();

    fill({ Username: "admin" });
    submit();

    expect(await screen.findByText("This username is reserved")).toBeTruthy();
  });

  it("shows a network error and keeps the typed values", async () => {
    vi.mocked(fetch).mockRejectedValueOnce(new TypeError("Failed to fetch"));
    renderPage();

    fill({});
    submit();

    expect(await screen.findByText("Network error. Try again.")).toBeTruthy();
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("a@x.com");
  });

  it("disables the button while pending so a double click sends one request", async () => {
    vi.mocked(fetch).mockReturnValueOnce(new Promise(() => {}));
    renderPage();

    fill({});
    submit();
    submit();

    expect(
      (
        screen.getByRole("button", {
          name: "Create account",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
