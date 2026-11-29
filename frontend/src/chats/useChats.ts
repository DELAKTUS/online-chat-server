import { type QueryClient, useQuery } from "@tanstack/react-query";
import { client } from "../api/client";
import type { components } from "../api/schema";
import { messagesKey } from "./messages";

export function dropChat(queryClient: QueryClient, chatId: number) {
  queryClient.setQueryData<components["schemas"]["ChatListItem"][]>(["chat-list"], (items) =>
    items?.filter((chat) => chat.chat_id !== chatId),
  );
  queryClient.removeQueries({ queryKey: messagesKey(chatId) });
  queryClient.removeQueries({ queryKey: ["members", chatId] });
}

type ChatItem = components["schemas"]["ChatListItem"];
export type RoomChat = ChatItem & { room: NonNullable<ChatItem["room"]> };

export function sortedRooms(chats: ChatItem[], visibility: "public" | "private") {
  return chats
    .filter(
      (chat): chat is RoomChat =>
        chat.kind === "room" && chat.room !== null && chat.room.visibility === visibility,
    )
    .sort((a, b) => a.room.name.localeCompare(b.room.name, undefined, { sensitivity: "base" }));
}

export function sortedDialogs(chats: ChatItem[]) {
  const name = (chat: ChatItem) => chat.partner?.username;
  return chats
    .filter((chat) => chat.kind === "dm")
    .sort((a, b) => {
      const [x, y] = [name(a), name(b)];
      if (x === undefined || y === undefined)
        return Number(x === undefined) - Number(y === undefined);
      return x.localeCompare(y, undefined, { sensitivity: "base" });
    });
}

export function useChats() {
  return useQuery({
    queryKey: ["chat-list"],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/chats/");
      if (error) throw error;
      return data;
    },
  });
}
