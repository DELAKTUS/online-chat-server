import type { components } from "../api/schema";

const GLYPH = { online: "●", afk: "◐", offline: "○" } as const;

const SUFFIX = { online: " online", afk: " (AFK)", offline: " (offline)" } as const;

export default function PresenceMarker({
  name,
  status,
  hideSuffix = false,
}: {
  name: string;
  status: components["schemas"]["PresenceStatus"];
  hideSuffix?: boolean;
}) {
  return (
    <span>
      <span aria-hidden="true">{GLYPH[status]}</span> {name}
      {hideSuffix || status === "online" ? (
        <span className="sr-only">{SUFFIX[status]}</span>
      ) : (
        SUFFIX[status]
      )}
    </span>
  );
}
