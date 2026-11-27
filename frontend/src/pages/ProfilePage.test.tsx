import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import ProfilePage from "./ProfilePage";

const assign = vi.fn();
vi.stubGlobal("location", { ...window.location, assign });

afterEach(() => assign.mockReset());

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;

function fillAndSubmit(current: string, next: string, confirm: string) {
  fireEvent.change(field("Current password"), { target: { value: current } });
  fireEvent.change(field("New password"), { target: { value: next } });
  fireEvent.change(field("Confirm new password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
}

describe("ProfilePage", () => {
  it("shows the three labelled fields", () => {
    renderAt(<ProfilePage />);

    expect(screen.getByRole("heading", { name: "Profile" })).toBeTruthy();
    expect(field("Current password")).toBeTruthy();
    expect(field("New password")).toBeTruthy();
    expect(field("Confirm new password")).toBeTruthy();
  });

  it("refuses a mismatch without sending", () => {
    renderAt(<ProfilePage />);

    fillAndSubmit("oldpassword", "newpassword", "different1");

    expect(screen.getByText("Passwords do not match")).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("refuses a 7-character new password without sending", () => {
    renderAt(<ProfilePage />);

    fillAndSubmit("oldpassword", "short12", "short12");

    expect(screen.getByText("Password must be at least 8 characters")).toBeTruthy();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("shows the server message on 403 and does not end the session", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ detail: "Current password is incorrect" }, 403),
    );
    renderAt(<ProfilePage />);

    fillAndSubmit("wrongpass1", "newpassword", "newpassword");

    expect(await screen.findByText("Current password is incorrect")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Change password" })).toBeTruthy();
    expect(assign).not.toHaveBeenCalled();
  });

  it("confirms a 204 and empties the fields", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderAt(<ProfilePage />);

    fillAndSubmit("oldpassword", "newpassword", "newpassword");

    expect(
      await screen.findByText("Password changed. Your other sessions stay signed in."),
    ).toBeTruthy();
    await waitFor(() => expect(field("Current password").value).toBe(""));
    expect(field("New password").value).toBe("");
    expect(field("Confirm new password").value).toBe("");
  });
});
