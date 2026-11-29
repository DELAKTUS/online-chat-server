import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { accountDeletion } from "../api/client";
import { jsonResponse, renderAt } from "../test-utils";
import { stopSocket } from "../ws/socket";
import ProfilePage from "./ProfilePage";

vi.mock("../ws/socket", () => ({ stopSocket: vi.fn() }));

const assign = vi.fn();
vi.stubGlobal("location", { ...window.location, assign });

afterEach(() => {
  assign.mockReset();
  vi.mocked(stopSocket).mockReset();
  accountDeletion.pending = false;
});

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

describe("ProfilePage delete account", () => {
  const respond = (rooms: unknown[], deleteResponse: () => Response) =>
    vi.mocked(fetch).mockImplementation(async (input) => {
      const { url, method } = input as Request;
      if (url.endsWith("/api/v1/users/me/owned-rooms")) return jsonResponse(rooms, 200);
      if (url.endsWith("/api/v1/users/me") && method === "DELETE") return deleteResponse();
      throw new Error(`unexpected request ${method} ${url}`);
    });

  const openDialog = async () => {
    renderAt(<ProfilePage />);
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Delete your account?" });
    await waitFor(() =>
      expect(
        (within(dialog).getByRole("button", { name: "Delete account" }) as HTMLButtonElement)
          .disabled,
      ).toBe(false),
    );
    return dialog;
  };

  it("shows a Delete account section below the change-password form", () => {
    renderAt(<ProfilePage />);

    expect(screen.getByRole("heading", { name: "Delete account" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Delete account" })).toBeTruthy();
  });

  it("opens a dialog with a password field and Cancel focused", async () => {
    respond([], () => new Response(null, { status: 204 }));

    const dialog = await openDialog();

    expect(within(dialog).getByLabelText("Current password")).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "Delete account" })).toBeTruthy();
    expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "Cancel" }));
  });

  it("lists the owned rooms with their member counts", async () => {
    respond(
      [
        { chat_id: 1, name: "aroom", member_count: 2 },
        { chat_id: 2, name: "asolo", member_count: 1 },
      ],
      () => new Response(null, { status: 204 }),
    );

    const dialog = await openDialog();

    expect(await within(dialog).findByText("#aroom — 2 members")).toBeTruthy();
    expect(within(dialog).getByText("#asolo — 1 member")).toBeTruthy();
    expect(within(dialog).getByText(/messages, files and images/)).toBeTruthy();
    expect(within(dialog).getByText(/show as "deleted user"/)).toBeTruthy();
  });

  it("says so when the user owns no rooms", async () => {
    respond([], () => new Response(null, { status: 204 }));

    const dialog = await openDialog();

    expect(await within(dialog).findByText("You own no rooms.")).toBeTruthy();
  });

  it("sends the password and loads the login page on 204", async () => {
    respond([], () => new Response(null, { status: 204 }));
    const dialog = await openDialog();

    fireEvent.change(within(dialog).getByLabelText("Current password"), {
      target: { value: "oldpassword" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete account" }));

    await waitFor(() => expect(assign).toHaveBeenCalledWith("/login?account=deleted"));
    const request = vi
      .mocked(fetch)
      .mock.calls.map(([input]) => input as Request)
      .find((r) => r.method === "DELETE") as Request;
    expect(await request.json()).toEqual({ current_password: "oldpassword" });
  });

  it("keeps confirm disabled and says so when the owned rooms fail to load", async () => {
    vi.mocked(fetch).mockImplementation(async () => jsonResponse({ detail: "boom" }, 500));
    renderAt(<ProfilePage />);
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Delete your account?" });

    expect(await within(dialog).findByText(/Could not load your rooms/)).toBeTruthy();
    expect(
      (within(dialog).getByRole("button", { name: "Delete account" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it("keeps confirm disabled while the owned rooms are loading", async () => {
    vi.mocked(fetch).mockImplementation(() => new Promise(() => {}));
    renderAt(<ProfilePage />);
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Delete your account?" });

    expect(
      (within(dialog).getByRole("button", { name: "Delete account" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it("keeps confirm disabled while a reopened dialog refetches the owned rooms", async () => {
    respond([], () => new Response(null, { status: 204 }));
    const first = await openDialog();
    fireEvent.click(within(first).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    vi.mocked(fetch).mockImplementation(() => new Promise(() => {}));

    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Delete your account?" });

    expect(
      (within(dialog).getByRole("button", { name: "Delete account" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it("keeps the dialog open and shows the server message on 403", async () => {
    respond([], () => jsonResponse({ detail: "Current password is incorrect" }, 403));
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "Delete account" }));

    expect(await within(dialog).findByText("Current password is incorrect")).toBeTruthy();
    expect(screen.getByRole("alertdialog", { name: "Delete your account?" })).toBeTruthy();
    expect(assign).not.toHaveBeenCalled();
  });

  it("leaves the socket and the session redirects armed after a wrong password", async () => {
    respond([], () => jsonResponse({ detail: "Current password is incorrect" }, 403));
    const dialog = await openDialog();

    fireEvent.click(within(dialog).getByRole("button", { name: "Delete account" }));

    await within(dialog).findByText("Current password is incorrect");
    expect(accountDeletion.pending).toBe(false);
    expect(stopSocket).not.toHaveBeenCalled();
    expect(assign).not.toHaveBeenCalled();
  });
});
