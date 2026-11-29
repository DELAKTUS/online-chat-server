import { DropdownMenu } from "radix-ui";
import { type ReactNode, useRef, useState } from "react";
import BanUserDialog from "../contacts/BanUserDialog";

const ITEM = "cursor-pointer px-3 py-1 outline-none data-highlighted:bg-panel";

const ACTIONS = [
  ["Send friend request", "friend"],
  ["Ban user", "ban"],
] as const;

export default function MemberMenu({
  username,
  children,
}: {
  username: string;
  children: ReactNode;
}) {
  const [dialog, setDialog] = useState<"friend" | "ban" | null>(null);
  const chosen = useRef<(typeof ACTIONS)[number][1] | null>(null);

  return (
    <>
      <DropdownMenu.Root>
        <DropdownMenu.Trigger type="button" className="text-left hover:underline">
          {children}
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content
            align="start"
            className="border border-line bg-white py-1"
            onCloseAutoFocus={(event) => {
              const action = chosen.current;
              chosen.current = null;
              if (!action) return;
              event.preventDefault();
              setDialog(action);
            }}
          >
            {ACTIONS.map(([label, action]) => (
              <DropdownMenu.Item
                key={action}
                className={ITEM}
                onSelect={() => {
                  chosen.current = action;
                }}
              >
                {label}
              </DropdownMenu.Item>
            ))}
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
      <BanUserDialog
        username={dialog === "ban" ? username : null}
        onClose={() => setDialog(null)}
      />
    </>
  );
}
