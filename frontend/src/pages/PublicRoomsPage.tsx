import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";

const PAGE_SIZE = 50;
const SEARCH_DELAY_MS = 300;

export default function PublicRoomsPage() {
  const notice = (useLocation().state as { notice?: string } | null)?.notice;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setQ(text.trim()), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text]);

  const catalog = useInfiniteQuery({
    queryKey: ["catalog", q],
    queryFn: async ({ pageParam }) => {
      const { data, error } = await client.GET("/api/v1/rooms/", {
        params: { query: { q, skip: pageParam, limit: PAGE_SIZE } },
      });
      if (error) throw error;
      return data;
    },
    initialPageParam: 0,
    getNextPageParam: (lastPage, _pages, skip) =>
      skip + PAGE_SIZE < lastPage.total ? skip + PAGE_SIZE : undefined,
  });

  const join = useMutation({
    mutationFn: async (chatId: number) => {
      const { error } = await client.POST("/api/v1/rooms/{chat_id}/join", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return chatId;
    },
    onSuccess: (chatId) => {
      queryClient.invalidateQueries({ queryKey: ["chat-list"] });
      navigate(`/chats/${chatId}`);
    },
  });

  const rooms = catalog.data?.pages.flatMap((page) => page.items);

  return (
    <main className="mx-auto mt-8 max-w-3xl p-4">
      <h1 className="mb-4 text-xl font-semibold">Public Rooms</h1>
      {notice && <p role="status">{notice}</p>}
      <input
        type="search"
        aria-label="Search rooms"
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
        className="mb-4 w-full border border-line px-2 py-1"
      />
      {catalog.isError && <p className="text-red-600">{errorMessage(catalog.error)}</p>}
      {rooms?.length === 0 && <p>{q ? "No rooms match your search" : "No public rooms yet"}</p>}
      <ul>
        {rooms?.map((room) => (
          <li key={room.chat_id} className="border-b border-gray-200 py-2">
            <div className="flex items-center justify-between gap-4">
              <div className="min-w-0">
                <p className="font-semibold"># {room.name}</p>
                <p>{room.description}</p>
                <p>Members: {room.member_count}</p>
              </div>
              {room.is_member ? (
                <Link to={`/chats/${room.chat_id}`}>Open</Link>
              ) : (
                <button
                  type="button"
                  disabled={room.is_banned || join.isPending}
                  onClick={() => join.mutate(room.chat_id)}
                >
                  Join
                </button>
              )}
            </div>
            {room.is_banned && <p>You are banned from this room</p>}
            {join.isError && join.variables === room.chat_id && (
              <p className="text-red-600">{errorMessage(join.error)}</p>
            )}
          </li>
        ))}
      </ul>
      {catalog.hasNextPage && (
        <button
          type="button"
          onClick={() => catalog.fetchNextPage()}
          disabled={catalog.isFetchingNextPage}
        >
          Load more
        </button>
      )}
    </main>
  );
}
