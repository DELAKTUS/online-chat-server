import type { components } from "../api/schema";

const GLYPH = { online: "●", afk: "◐", offline: "○" } as const;

export default function PresenceMarker({
  name,
  status,
}: {
  name: string;
  status: components["schemas"]["PresenceStatus"];
}) {
  return (
    <span>
      <span aria-hidden="true">{GLYPH[status]}</span> {name}
      {status === "online" && <span className="sr-only"> online</span>}
      {status === "afk" && " (AFK)"}
      {status === "offline" && " (offline)"}
    </span>
  );
}
