import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { jsonResponse, renderAt } from "../test-utils";
import AdminPage from "./AdminPage";

const ME = { id: 1, email: "admin@chat.test", username: "admin", is_admin: true };

type Routes = Record<string, () => Response>;

function serve(me: unknown, routes: Routes = {}) {
  vi.mocked(fetch).mockImplementation(async (input) => {
    const { pathname } = new URL((input as Request).url);
    if (pathname === "/api/v1/users/me") return jsonResponse(me, 200);
    const route = routes[pathname];
    if (route) return route();
    throw new Error(`unexpected request ${pathname}`);
  });
}

const CONNECTIONS = "/api/v1/admin/xmpp/connections";
const FEDERATION = "/api/v1/admin/xmpp/federation";

const client = (jid: string, resource: string, tls: boolean, connectedSeconds: number) => ({
  jid,
  resource,
  ip: "172.18.0.5",
  tls,
  connected_seconds: connectedSeconds,
});

const connections = (clients: ReturnType<typeof client>[]) => ({
  clients,
  links: [
    { remote_domain: "b.chat.test", direction: "incoming", connections: 1 },
    { remote_domain: "b.chat.test", direction: "outgoing", connections: 1 },
  ],
});

const traffic = (domains: unknown[]) => ({
  domains,
  incoming_connections: 2,
  outgoing_connections: 1,
});

const rowOf = (text: string) => screen.getByText(text).closest("tr") as HTMLElement;
const cellTexts = (row: HTMLElement) =>
  within(row)
    .getAllByRole("cell")
    .map((cell) => cell.textContent);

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

describe("AdminPage Connection dashboard", () => {
  it("lists every connected client with its connection details", async () => {
    serve(ME, {
      [CONNECTIONS]: () =>
        jsonResponse(
          connections([
            client("alice@a.chat.test", "Gajim.x1", true, 3725),
            client("bob@a.chat.test", "<b>evil</b>", false, 9),
          ]),
          200,
        ),
    });
    renderAt(<AdminPage />);

    expect(await screen.findByText("Connected clients (2)")).toBeTruthy();
    for (const name of ["JID", "Resource", "IP address", "Connection", "Connected for"]) {
      expect(screen.getByRole("columnheader", { name })).toBeTruthy();
    }
    expect(cellTexts(rowOf("alice@a.chat.test"))).toEqual([
      "alice@a.chat.test",
      "Gajim.x1",
      "172.18.0.5",
      "TLS",
      "1:02:05",
    ]);
    expect(cellTexts(rowOf("bob@a.chat.test"))).toEqual([
      "bob@a.chat.test",
      "<b>evil</b>",
      "172.18.0.5",
      "Plain",
      "0:00:09",
    ]);
    expect(document.querySelector("main b")).toBeNull();
  });

  it("lists the server-to-server links", async () => {
    serve(ME, { [CONNECTIONS]: () => jsonResponse(connections([]), 200) });
    renderAt(<AdminPage />);

    expect(await screen.findByText("Server-to-server links")).toBeTruthy();
    for (const name of ["Remote domain", "Direction", "Connections"]) {
      expect(screen.getByRole("columnheader", { name })).toBeTruthy();
    }
    expect(screen.getAllByText("b.chat.test")).toHaveLength(2);
    expect(screen.getByText("Incoming").closest("tr")?.textContent).toBe("b.chat.testIncoming1");
    expect(screen.getByText("Outgoing").closest("tr")?.textContent).toBe("b.chat.testOutgoing1");
  });

  it("says so when no client is connected", async () => {
    serve(ME, { [CONNECTIONS]: () => jsonResponse(connections([]), 200) });
    renderAt(<AdminPage />);

    expect(await screen.findByText("Connected clients (0)")).toBeTruthy();
    expect(screen.getByText("No Jabber clients connected")).toBeTruthy();
  });
});

describe("AdminPage Federation traffic info/statistics", () => {
  const openTab = async () => {
    const tab = await screen.findByRole("tab", { name: "Federation traffic info/statistics" });
    fireEvent.mouseDown(tab, { button: 0 });
  };

  it("shows the message counts per remote domain and the server-to-server connections", async () => {
    serve(ME, {
      [CONNECTIONS]: () => jsonResponse(connections([]), 200),
      [FEDERATION]: () =>
        jsonResponse(
          traffic([
            {
              domain: "b.chat.test",
              in_all_time: 40,
              out_all_time: 30,
              in_last_hour: 20,
              out_last_hour: 10,
              in_last_5_minutes: 5,
              out_last_5_minutes: 3,
            },
          ]),
          200,
        ),
    });
    renderAt(<AdminPage />);
    await openTab();

    expect(await screen.findByText("b.chat.test")).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Messages in" })).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Messages out" })).toBeTruthy();
    expect(screen.getAllByRole("columnheader", { name: "All time" })).toHaveLength(2);
    expect(screen.getAllByRole("columnheader", { name: "Last hour" })).toHaveLength(2);
    expect(screen.getAllByRole("columnheader", { name: "Last 5 minutes" })).toHaveLength(2);
    expect(cellTexts(rowOf("b.chat.test"))).toEqual([
      "b.chat.test",
      "40",
      "20",
      "5",
      "30",
      "10",
      "3",
    ]);
    expect(screen.getByText("Server-to-server connections: 2 incoming, 1 outgoing")).toBeTruthy();
  });

  it("says so when there is no federation traffic", async () => {
    serve(ME, {
      [CONNECTIONS]: () => jsonResponse(connections([]), 200),
      [FEDERATION]: () => jsonResponse(traffic([]), 200),
    });
    renderAt(<AdminPage />);
    await openTab();

    expect(await screen.findByText("No federation traffic yet")).toBeTruthy();
  });
});

describe("AdminPage refresh", () => {
  it("keeps the last data under a banner while a refresh fails and drops it after the next success", async () => {
    let answer: () => Response = () =>
      jsonResponse(connections([client("alice@a.chat.test", "Gajim.x1", true, 5)]), 200);
    serve(ME, { [CONNECTIONS]: () => answer() });
    const queryClient = renderAt(<AdminPage />);
    await screen.findByText("alice@a.chat.test");
    expect(screen.queryByRole("alert")).toBeNull();

    answer = () => jsonResponse({ detail: "Jabber server unavailable" }, 503);
    await queryClient.refetchQueries();
    expect((await screen.findByRole("alert")).textContent).toBe("Jabber server unavailable");
    expect(screen.getByText("alice@a.chat.test")).toBeTruthy();

    answer = () =>
      jsonResponse(connections([client("alice@a.chat.test", "Gajim.x1", true, 5)]), 200);
    await queryClient.refetchQueries();
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(screen.getByText("alice@a.chat.test")).toBeTruthy();
  });

  it("polls the visible tab every 5 seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      serve(ME, { [CONNECTIONS]: () => jsonResponse(connections([]), 200) });
      renderAt(<AdminPage />);
      await screen.findByText("Connected clients (0)");
      const polls = () =>
        vi
          .mocked(fetch)
          .mock.calls.filter(([input]) => (input as Request).url.endsWith(CONNECTIONS)).length;
      expect(polls()).toBe(1);

      await vi.advanceTimersByTimeAsync(5000);

      await waitFor(() => expect(polls()).toBe(2));
    } finally {
      vi.useRealTimers();
    }
  });
});
