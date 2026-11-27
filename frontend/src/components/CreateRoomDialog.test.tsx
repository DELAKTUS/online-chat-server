import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Route, Routes, useLocation } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import Sidebar from "./Sidebar";

const room = (chatId: number, name: string, visibility: "public" | "private") => ({
  chat_id: chatId,
  name,
  description: "",
  visibility,
  owner_id: 1,
  owner: { id: 1, username: "alice" },
});

const listItem = (chatId: number, name: string) => ({
  chat_id: chatId,
  kind: "room",
  room: room(chatId, name, "public"),
});

function Probe() {
  return <p data-testid="path">{useLocation().pathname}</p>;
}

function renderSidebar(onCreate: () => Promise<Response> | Response) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { url, method } = input as Request;
    if (url.endsWith("/api/v1/chats/")) return jsonResponse([listItem(1, "zeta")], 200);
    if (url.endsWith("/api/v1/rooms/") && method === "POST") return onCreate();
    throw new Error(`unexpected request ${method} ${url}`);
  });
  renderAt(
    <Routes>
      <Route
        path="*"
        element={
          <>
            <Sidebar />
            <Probe />
          </>
        }
      />
    </Routes>,
  );
}

async function openDialog() {
  await screen.findByRole("link", { name: "# zeta" });
  fireEvent.click(screen.getByRole("button", { name: "Create room" }));
  return screen.findByRole("dialog");
}

const typeName = (value: string) =>
  fireEvent.change(screen.getByLabelText("Name"), { target: { value } });

const submit = () =>
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Create room" }));

async function postedBody() {
  const call = vi
    .mocked(fetch)
    .mock.calls.map(([input]) => input as Request)
    .find((request) => request.method === "POST");
  return call?.json();
}

describe("CreateRoomDialog", () => {
  it("opens with Name, Description and Public preselected", async () => {
    renderSidebar(() => jsonResponse(room(7, "eng-room", "public"), 201));

    const dialog = await openDialog();

    expect(within(dialog).getByRole("heading", { name: "Create room" })).toBeTruthy();
    expect(screen.getByLabelText("Name")).toBeTruthy();
    expect(screen.getByLabelText("Description")).toBeTruthy();
    expect((screen.getByRole("radio", { name: "Public" }) as HTMLInputElement).checked).toBe(true);
    expect((screen.getByRole("radio", { name: "Private" }) as HTMLInputElement).checked).toBe(
      false,
    );
  });

  it("lowercases the name as typed", async () => {
    renderSidebar(() => jsonResponse(room(7, "eng-room", "public"), 201));
    await openDialog();

    typeName("Eng-Room");

    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("eng-room");
  });

  it("posts a public room, adds it alphabetically and opens it", async () => {
    renderSidebar(() => jsonResponse(room(7, "eng-room", "public"), 201));
    await openDialog();

    typeName("Eng-Room");
    submit();

    expect(await screen.findByRole("link", { name: "# eng-room" })).toBeTruthy();
    expect(await postedBody()).toEqual({ name: "eng-room", description: "", visibility: "public" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getAllByRole("link").map((link) => link.textContent)).toEqual([
      "# eng-room",
      "# zeta",
    ]);
    await waitFor(() => expect(screen.getByTestId("path").textContent).toBe("/chats/7"));
  });

  it("posts a private room with its description", async () => {
    renderSidebar(() => jsonResponse(room(8, "core", "private"), 201));
    await openDialog();

    typeName("core");
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Core team" } });
    fireEvent.click(screen.getByRole("radio", { name: "Private" }));
    submit();

    expect(await screen.findByRole("link", { name: "# core" })).toBeTruthy();
    expect(await postedBody()).toEqual({
      name: "core",
      description: "Core team",
      visibility: "private",
    });
  });

  it("shows the taken-name message and keeps the dialog open on 409", async () => {
    renderSidebar(() => jsonResponse({ detail: "This room name is taken" }, 409));
    await openDialog();

    typeName("zeta");
    submit();

    expect(await screen.findByText("This room name is taken")).toBeTruthy();
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("shows the validation message on 422", async () => {
    renderSidebar(() =>
      jsonResponse({ detail: [{ msg: "String should have at least 3 characters" }] }, 422),
    );
    await openDialog();

    typeName("ab");
    submit();

    expect(await screen.findByText("String should have at least 3 characters")).toBeTruthy();
  });

  it("disables the submit button while the request is pending", async () => {
    renderSidebar(() => new Promise<Response>(() => {}));
    await openDialog();

    typeName("eng-room");
    submit();

    await waitFor(() =>
      expect(
        (
          within(screen.getByRole("dialog")).getByRole("button", {
            name: "Create room",
          }) as HTMLButtonElement
        ).disabled,
      ).toBe(true),
    );
  });
});
