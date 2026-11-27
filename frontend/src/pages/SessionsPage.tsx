import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

export default function SessionsPage() {
  const queryClient = useQueryClient();
  const sessions = useQuery({
    queryKey: ["sessions"],
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/sessions/", {
        params: { query: { skip: 0, limit: 100 } },
      });
      if (error) throw error;
      return data;
    },
  });

  const logOut = useMutation({
    mutationFn: async (sessionId: number) => {
      const { error } = await client.DELETE("/api/v1/sessions/{session_id}", {
        params: { path: { session_id: sessionId } },
      });
      if (error) throw error;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["sessions"] }),
  });

  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Sessions</h1>
      {sessions.isError && <p className="text-red-600">{errorMessage(sessions.error)}</p>}
      {sessions.data && sessions.data.total > sessions.data.size && (
        <p className="mb-2">
          Showing {sessions.data.size} of {sessions.data.total} sessions
        </p>
      )}
      {sessions.data && (
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-gray-300">
              <th className="py-1">Browser</th>
              <th className="py-1">IP address</th>
              <th className="py-1">Signed in</th>
              <th className="py-1">Expires</th>
              <th className="py-1" />
            </tr>
          </thead>
          <tbody>
            {sessions.data.items.map((item) => (
              <tr key={item.id} className="border-b border-gray-200">
                <td className="py-1">{item.client_label}</td>
                <td className="py-1">{item.ip ?? "Unknown"}</td>
                <td className="py-1">{new Date(item.created_at).toLocaleString()}</td>
                <td className="py-1">{new Date(item.expires_at).toLocaleString()}</td>
                <td className="py-1">
                  {item.is_current ? (
                    <span className="font-semibold">Current session</span>
                  ) : (
                    <button
                      type="button"
                      className="underline disabled:opacity-50"
                      disabled={logOut.isPending && logOut.variables === item.id}
                      onClick={() => logOut.mutate(item.id)}
                    >
                      Log out
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {logOut.isError && <p className="mt-2 text-red-600">{errorMessage(logOut.error)}</p>}
    </main>
  );
}
