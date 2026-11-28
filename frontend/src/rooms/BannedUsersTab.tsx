import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import { DATE_TIME } from "../dates";

const PAGE_SIZE = 50;
const CELL = "px-2 py-1 text-left";

export default function BannedUsersTab({ chatId }: { chatId: number }) {
  const queryClient = useQueryClient();

  const bans = useInfiniteQuery({
    queryKey: ["bans", chatId],
    queryFn: async ({ pageParam }) => {
      const { data, error } = await client.GET("/api/v1/rooms/{chat_id}/bans", {
        params: { path: { chat_id: chatId }, query: { skip: pageParam, limit: PAGE_SIZE } },
      });
      if (error) throw error;
      return data;
    },
    initialPageParam: 0,
    getNextPageParam: (lastPage, _pages, skip) =>
      skip + PAGE_SIZE < lastPage.total ? skip + PAGE_SIZE : undefined,
  });

  const unban = useMutation({
    mutationFn: async (userId: number) => {
      const { error } = await client.DELETE("/api/v1/rooms/{chat_id}/bans/{user_id}", {
        params: { path: { chat_id: chatId, user_id: userId } },
      });
      if (error) throw error;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bans", chatId] }),
  });

  const rows = bans.data?.pages.flatMap((page) => page.items);

  return (
    <div className="flex flex-col gap-2">
      {bans.isError && <p className="text-red-600">{errorMessage(bans.error)}</p>}
      {unban.isError && <p className="text-red-600">{errorMessage(unban.error)}</p>}
      {rows?.length === 0 && <p>No banned users</p>}
      {rows && rows.length > 0 && (
        <table>
          <thead>
            <tr className="bg-panel">
              <th className={CELL}>Username</th>
              <th className={CELL}>Banned by</th>
              <th className={CELL}>Date/time</th>
              <th className={CELL}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((ban) => (
              <tr key={ban.user_id}>
                <td className={CELL}>{ban.user.username}</td>
                <td className={CELL}>{ban.banned_by_user?.username ?? "deleted user"}</td>
                <td className={CELL}>{DATE_TIME.format(new Date(ban.created_at))}</td>
                <td className={CELL}>
                  <button
                    type="button"
                    disabled={unban.isPending}
                    onClick={() => unban.mutate(ban.user_id)}
                    className="rounded-sm border border-line px-2 py-0.5"
                  >
                    Unban
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {bans.hasNextPage && (
        <button
          type="button"
          onClick={() => bans.fetchNextPage()}
          disabled={bans.isFetchingNextPage}
          className="self-start rounded-sm border border-line px-3 py-1"
        >
          Load more
        </button>
      )}
    </div>
  );
}
