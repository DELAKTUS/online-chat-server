import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { TableVirtuoso } from "react-virtuoso";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import { byUsername, STATUS_RANK, useMembers } from "../chats/useMembers";
import ConfirmDialog from "../components/ConfirmDialog";
import { usePresenceStore } from "../state/presenceStore";
import { type RowAction, rowActions, useRoleChange } from "./moderation";

type Member = components["schemas"]["Member"];
type Cause = "banned" | "removed";

const ROLE_LABEL = { owner: "Owner", admin: "Admin", member: "Member" } as const;
const STATUS_LABEL = { online: "online", afk: "AFK", offline: "offline" } as const;
const ACTION_LABEL: Record<RowAction, string> = {
  "make-admin": "Make admin",
  "remove-admin": "Remove admin",
  ban: "Ban",
  remove: "Remove from room",
};
const ROLE_RANK = { owner: 0, admin: 1, member: 2 } as const;
const CELL = "px-2 py-1 text-left";

export default function MembersTab({
  chatId,
  roomName,
  viewerId,
  viewerIsOwner,
}: {
  chatId: number;
  roomName: string;
  viewerId: number;
  viewerIsOwner: boolean;
}) {
  const queryClient = useQueryClient();
  const members = useMembers(chatId);
  const statuses = usePresenceStore((state) => state.byUser);
  const roleChange = useRoleChange(chatId);
  const [search, setSearch] = useState("");
  const [frozen, setFrozen] = useState<{ search: string; ids: number[] } | null>(null);
  const [removing, setRemoving] = useState<{ member: Member; cause: Cause } | null>(null);

  const removal = useMutation({
    mutationFn: async ({ member, cause }: { member: Member; cause: Cause }) => {
      const { error } = await client.DELETE("/api/v1/rooms/{chat_id}/members/{user_id}", {
        params: { path: { chat_id: chatId, user_id: member.user_id }, query: { cause } },
      });
      if (error) throw error;
    },
    onSuccess: (_, { member }) => {
      queryClient.setQueryData<Member[]>(["members", chatId], (old) =>
        old?.filter((row) => row.user_id !== member.user_id),
      );
      queryClient.invalidateQueries({ queryKey: ["bans", chatId] });
      setRemoving(null);
    },
  });

  const act = (member: Member, action: RowAction) => {
    if (action === "make-admin") roleChange.mutate({ userId: member.user_id, role: "admin" });
    else if (action === "remove-admin")
      roleChange.mutate({ userId: member.user_id, role: "member" });
    else {
      removal.reset();
      setRemoving({ member, cause: action === "ban" ? "banned" : "removed" });
    }
  };

  const rows = members.data ?? [];
  const needle = search.toLowerCase();
  const matches = (member: Member) => member.username.toLowerCase().includes(needle);
  if (members.data && frozen?.search !== search) {
    const rank = (member: Member) => STATUS_RANK[statuses[member.user_id] ?? "offline"];
    const ids = rows
      .filter(matches)
      .sort(
        (a, b) =>
          ROLE_RANK[a.role] - ROLE_RANK[b.role] ||
          rank(a) - rank(b) ||
          byUsername(a, b) ||
          a.user_id - b.user_id,
      )
      .map((member) => member.user_id);
    setFrozen({ search, ids });
  }
  const byId = new Map(rows.map((member) => [member.user_id, member]));
  const shown = [
    ...(frozen?.ids ?? []).flatMap((id) => byId.get(id) ?? []),
    ...rows.filter((member) => !frozen?.ids.includes(member.user_id) && matches(member)),
  ];

  return (
    <div className="flex flex-col gap-2">
      <label className="flex flex-col gap-1">
        Search member
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="rounded-sm border border-line px-2 py-1"
        />
      </label>
      {roleChange.isError && <p className="text-red-600">{errorMessage(roleChange.error)}</p>}
      <div className="h-80">
        <TableVirtuoso
          data={shown}
          computeItemKey={(_, member) => member.user_id}
          fixedHeaderContent={() => (
            <tr className="bg-panel">
              <th className={CELL}>Username</th>
              <th className={CELL}>Status</th>
              <th className={CELL}>Role</th>
              <th className={CELL}>Actions</th>
            </tr>
          )}
          itemContent={(_, member) => {
            const actions = rowActions(member, viewerId, viewerIsOwner);
            return (
              <>
                <td className={CELL}>{member.username}</td>
                <td className={CELL}>{STATUS_LABEL[statuses[member.user_id] ?? "offline"]}</td>
                <td className={CELL}>{ROLE_LABEL[member.role]}</td>
                <td className={CELL}>
                  {actions.length === 0
                    ? "--"
                    : actions.map((action) => (
                        <button
                          key={action}
                          type="button"
                          onClick={() => act(member, action)}
                          className="mr-2 rounded-sm border border-line px-2 py-0.5"
                        >
                          {ACTION_LABEL[action]}
                        </button>
                      ))}
                </td>
              </>
            );
          }}
        />
      </div>
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(next) => {
          if (!next) setRemoving(null);
        }}
        title={
          removing
            ? `${removing.cause === "banned" ? "Ban" : "Remove"} ${removing.member.username} from #${roomName}?`
            : ""
        }
        description={
          removing ? `${removing.member.username} cannot rejoin until unbanned.` : undefined
        }
        action={removing?.cause === "banned" ? "Ban" : "Remove from room"}
        onConfirm={() => removing && removal.mutate(removing)}
        pending={removal.isPending}
        error={removal.isError ? errorMessage(removal.error) : null}
      />
    </div>
  );
}
