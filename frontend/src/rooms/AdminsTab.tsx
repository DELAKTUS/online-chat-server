import { errorMessage } from "../api/errors";
import { byUsername, useMembers } from "../chats/useMembers";
import { rowActions, useRoleChange } from "./moderation";

export default function AdminsTab({
  chatId,
  viewerId,
  viewerIsOwner,
}: {
  chatId: number;
  viewerId: number;
  viewerIsOwner: boolean;
}) {
  const members = useMembers(chatId);
  const roleChange = useRoleChange(chatId);

  const rows = members.data ?? [];
  const owner = rows.find((member) => member.role === "owner");
  if (!owner) return null;
  const admins = rows.filter((member) => member.role === "admin").sort(byUsername);

  return (
    <div className="flex flex-col gap-2">
      <p>Current admins: {[owner, ...admins].map((member) => member.username).join(", ")}</p>
      <p>{owner.username} = owner (cannot lose admin rights)</p>
      {roleChange.isError && <p className="text-red-600">{errorMessage(roleChange.error)}</p>}
      <ul className="flex flex-col gap-1">
        {admins.map((member) => (
          <li key={member.user_id}>
            {member.username}
            {rowActions(member, viewerId, viewerIsOwner).includes("remove-admin") && (
              <button
                type="button"
                onClick={() => roleChange.mutate({ userId: member.user_id, role: "member" })}
                className="ml-2 rounded-sm border border-line px-2 py-0.5"
              >
                Remove admin
              </button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
