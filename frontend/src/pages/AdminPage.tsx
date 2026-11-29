import { useQuery } from "@tanstack/react-query";
import { Tabs } from "radix-ui";
import { client } from "../api/client";
import { useMe } from "../auth/useMe";

const triggerClass =
  "border-b-2 border-transparent px-3 py-1 data-[state=active]:border-accent data-[state=active]:text-accent";
const headClass = "py-1 pr-3";
const cellClass = "py-1 pr-3";

function Banner({ failed }: { failed: boolean }) {
  return (
    failed && (
      <p role="alert" className="mb-2 text-red-600">
        Jabber server unavailable
      </p>
    )
  );
}

function ConnectionsTab() {
  const query = useQuery({
    queryKey: ["admin", "connections"],
    refetchInterval: 5000,
    retry: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/admin/xmpp/connections");
      if (error) throw error;
      return data;
    },
  });
  const { data } = query;

  return (
    <>
      <Banner failed={query.isError} />
      {data && (
        <>
          <h2 className="mb-2 font-semibold">Connected clients ({data.clients.length})</h2>
          {data.clients.length === 0 ? (
            <p className="mb-4">No Jabber clients connected</p>
          ) : (
            <table className="mb-6 w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-gray-300">
                  <th className={headClass}>JID</th>
                  <th className={headClass}>Resource</th>
                  <th className={headClass}>IP address</th>
                  <th className={headClass}>Connection</th>
                  <th className={headClass}>Connected for</th>
                </tr>
              </thead>
              <tbody>
                {data.clients.map((item) => (
                  <tr key={`${item.jid}/${item.resource}`} className="border-b border-gray-200">
                    <td className={cellClass}>{item.jid}</td>
                    <td className={cellClass}>{item.resource}</td>
                    <td className={cellClass}>{item.ip}</td>
                    <td className={cellClass}>{item.tls ? "TLS" : "Plain"}</td>
                    <td className={cellClass}>
                      {`${Math.floor(item.connected_seconds / 3600)}:${String(Math.floor((item.connected_seconds % 3600) / 60)).padStart(2, "0")}:${String(item.connected_seconds % 60).padStart(2, "0")}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h2 className="mb-2 font-semibold">Server-to-server links</h2>
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-gray-300">
                <th className={headClass}>Remote domain</th>
                <th className={headClass}>Direction</th>
                <th className={headClass}>Connections</th>
              </tr>
            </thead>
            <tbody>
              {data.links.map((link) => (
                <tr
                  key={`${link.remote_domain}/${link.direction}`}
                  className="border-b border-gray-200"
                >
                  <td className={cellClass}>{link.remote_domain}</td>
                  <td className={cellClass}>
                    {link.direction === "incoming" ? "Incoming" : "Outgoing"}
                  </td>
                  <td className={cellClass}>{link.connections}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}

function FederationTab() {
  const query = useQuery({
    queryKey: ["admin", "federation"],
    refetchInterval: 5000,
    retry: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/admin/xmpp/federation");
      if (error) throw error;
      return data;
    },
  });
  const { data } = query;

  return (
    <>
      <Banner failed={query.isError} />
      {data &&
        (data.domains.length === 0 ? (
          <p>No federation traffic yet</p>
        ) : (
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-gray-300">
                <th rowSpan={2} className={headClass}>
                  Remote domain
                </th>
                <th colSpan={3} className={headClass}>
                  Messages in
                </th>
                <th colSpan={3} className={headClass}>
                  Messages out
                </th>
              </tr>
              <tr className="border-b border-gray-300">
                {["in", "out"].flatMap((direction) =>
                  ["All time", "Last hour", "Last 5 minutes"].map((period) => (
                    <th key={`${direction}/${period}`} className={headClass}>
                      {period}
                    </th>
                  )),
                )}
              </tr>
            </thead>
            <tbody>
              {data.domains.map((row) => (
                <tr key={row.domain} className="border-b border-gray-200">
                  <td className={cellClass}>{row.domain}</td>
                  <td className={cellClass}>{row.in_all_time}</td>
                  <td className={cellClass}>{row.in_last_hour}</td>
                  <td className={cellClass}>{row.in_last_5_minutes}</td>
                  <td className={cellClass}>{row.out_all_time}</td>
                  <td className={cellClass}>{row.out_last_hour}</td>
                  <td className={cellClass}>{row.out_last_5_minutes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ))}
      {data && (
        <p className="mt-4">
          Server-to-server connections: {data.incoming_connections} incoming,{" "}
          {data.outgoing_connections} outgoing
        </p>
      )}
    </>
  );
}

export default function AdminPage() {
  const { data: me } = useMe();
  if (!me) return null;
  if (!me.is_admin) {
    return (
      <main className="mx-auto mt-8 max-w-3xl p-4">
        <p>Not allowed</p>
      </main>
    );
  }
  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Admin</h1>
      <Tabs.Root defaultValue="connections">
        <Tabs.List className="mb-4 flex gap-2 border-b border-line">
          <Tabs.Trigger value="connections" className={triggerClass}>
            Connection dashboard
          </Tabs.Trigger>
          <Tabs.Trigger value="federation" className={triggerClass}>
            Federation traffic info/statistics
          </Tabs.Trigger>
        </Tabs.List>
        <Tabs.Content value="connections">
          <ConnectionsTab />
        </Tabs.Content>
        <Tabs.Content value="federation">
          <FederationTab />
        </Tabs.Content>
      </Tabs.Root>
    </main>
  );
}
