import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Navigate, useParams } from "react-router";
import { errorMessage } from "../api/errors";
import { useMe } from "../auth/useMe";
import {
  fetchMessagePage,
  HttpError,
  type MessagesCache,
  messagesKey,
  PAGE_SIZE,
  resyncMessages,
} from "../chats/messages";
import { useChats } from "../chats/useChats";
import MessageList from "../components/MessageList";

export default function ChatPage() {
  const chatId = Number(useParams().chatId);
  const queryClient = useQueryClient();
  const { data: me } = useMe();
  const chats = useChats();
  const room = chats.data?.find((chat) => chat.chat_id === chatId)?.room;
  const inList = room !== undefined;
  const userId = me?.id;

  const messages = useQuery({
    queryKey: messagesKey(chatId),
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    retry: false,
    queryFn: async () => {
      const page = await fetchMessagePage(chatId, { limit: PAGE_SIZE });
      const newest: MessagesCache = { items: page.items, hasOlder: page.has_more };
      queryClient.setQueryData(messagesKey(chatId), newest);
      await resyncMessages(queryClient, chatId);
      return queryClient.getQueryData<MessagesCache>(messagesKey(chatId)) ?? newest;
    },
  });

  useEffect(() => {
    if (userId !== undefined && inList) localStorage.setItem(`lastChat:${userId}`, String(chatId));
  }, [userId, chatId, inList]);

  const lostAccess =
    (messages.error instanceof HttpError && [403, 404].includes(messages.error.status)) ||
    (chats.isSuccess && !chats.isFetching && !inList);
  if (lostAccess) {
    return (
      <Navigate
        to="/public-rooms"
        replace
        state={{ notice: "You no longer have access to this room" }}
      />
    );
  }

  return (
    <div className="flex h-full flex-col">
      {room && (
        <header className="border-b border-line px-3 py-2">
          <h1 className="font-semibold"># {room.name}</h1>
          {room.description && <p>{`"${room.description}"`}</p>}
        </header>
      )}
      {messages.isError && <p className="px-3 py-2 text-red-600">{errorMessage(messages.error)}</p>}
      {messages.data && me && (
        <MessageList key={chatId} chatId={chatId} cache={messages.data} meId={me.id} />
      )}
    </div>
  );
}
