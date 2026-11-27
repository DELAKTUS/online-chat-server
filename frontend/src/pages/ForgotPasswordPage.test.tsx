import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt, sentRequest } from "../test-utils";
import ForgotPasswordPage from "./ForgotPasswordPage";

const SENT = "If an account with that email exists, a reset link has been sent.";

function submit(email: string) {
  fireEvent.change(screen.getByLabelText("Enter your email to reset password"), {
    target: { value: email },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));
}

describe("ForgotPasswordPage", () => {
  it("renders the Appendix B heading, field and button", () => {
    renderAt(<ForgotPasswordPage />);

    expect(screen.getByRole("heading", { name: "Forgot password" })).toBeTruthy();
    expect(screen.getByLabelText("Enter your email to reset password")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Send reset link" })).toBeTruthy();
  });

  it("confirms and links to the inbox named by the response", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ inbox_url: "/mailpit/" }, 202));
    renderAt(<ForgotPasswordPage />);

    submit("a@x.com");

    expect(await screen.findByText(SENT)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open the mail inbox" }).getAttribute("href")).toBe(
      "/mailpit/",
    );
    expect(await sentRequest(0)).toMatchObject({
      url: expect.stringMatching(/\/api\/v1\/auth\/password-reset\/request$/),
      body: { email: "a@x.com" },
    });
  });

  it("shows no inbox link when the response has none", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ inbox_url: null }, 202));
    renderAt(<ForgotPasswordPage />);

    submit("a@x.com");

    expect(await screen.findByText(SENT)).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Open the mail inbox" })).toBeNull();
  });

  it("shows the server message on 429", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ detail: "Too many requests" }, 429));
    renderAt(<ForgotPasswordPage />);

    submit("a@x.com");

    expect(await screen.findByText("Too many requests")).toBeTruthy();
    expect(screen.queryByText(SENT)).toBeNull();
  });

  it("disables the button while the request is pending", async () => {
    vi.mocked(fetch).mockReturnValueOnce(new Promise(() => {}));
    renderAt(<ForgotPasswordPage />);

    submit("a@x.com");

    await waitFor(() =>
      expect(
        (screen.getByRole("button", { name: "Send reset link" }) as HTMLButtonElement).disabled,
      ).toBe(true),
    );
  });
});
