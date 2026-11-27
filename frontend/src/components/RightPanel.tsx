import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { Virtuoso } from "react-virtuoso";
import { client } from "../api/client";
import type { components } from "../api/schema";
import { useChats } from "../chats/useChats";

type Member = components["schemas"]["Member"];

const byUsername = (a: Member, b: Member) =>
  a.username.localeCompare(b.username, undefined, { sensitivity: "base" });

const MemberRow = ({ member }: { member: Member }) => (
  <div className="flex gap-1">
    <span className="w-3" aria-hidden="true" />
    {member.username}
  </div>
);

export default function RightPanel({ chatId }: { chatId: number }) {
  const room = useChats().data?.find((chat) => chat.chat_id === chatId)?.room;
  const members = useQuery({
    queryKey: ["members", chatId],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/chats/{chat_id}/members", {
        params: { path: { chat_id: chatId } },
      });
      if (error) throw error;
      return data;
    },
  });

  const sorted = useMemo(() => [...(members.data ?? [])].sort(byUsername), [members.data]);
  const admins = sorted.filter((member) => member.role !== "member");

  return (
    <aside className="flex w-60 shrink-0 flex-col gap-3 border-l border-line bg-panel p-3">
      <section>
        <h2 className="font-semibold">Room info</h2>
        {room && (
          <>
            <p>{room.visibility === "public" ? "Public room" : "Private room"}</p>
            <p>Owner: {room.owner.username}</p>
          </>
        )}
      </section>
      <section>
        <h2 className="font-semibold">Admins</h2>
        <ul aria-label="Admins">
          {admins.map((member) => (
            <li key={member.user_id}>
              <MemberRow member={member} />
            </li>
          ))}
        </ul>
      </section>
      <section className="flex min-h-0 flex-1 flex-col">
        <h2 className="font-semibold">Members ({sorted.length})</h2>
        <Virtuoso
          data-testid="members-list"
          style={{ flex: 1 }}
          data={sorted}
          computeItemKey={(_, member) => member.user_id}
          itemContent={(_, member) => <MemberRow member={member} />}
        />
      </section>
    </aside>
  );
}
