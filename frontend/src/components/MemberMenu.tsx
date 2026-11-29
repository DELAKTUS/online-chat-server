import { Dialog, DropdownMenu } from "radix-ui";
import { type ReactNode, useRef, useState } from "react";
import BanUserDialog from "../contacts/BanUserDialog";
import FriendRequestForm from "../contacts/FriendRequestForm";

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
      <Dialog.Root open={dialog === "friend"} onOpenChange={(open) => !open && setDialog(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 bg-black/30" />
          <Dialog.Content
            aria-describedby={undefined}
            className="fixed top-1/4 left-1/2 w-96 -translate-x-1/2 border border-line bg-white p-4"
          >
            <div className="mb-3 flex items-start justify-between">
              <Dialog.Title className="text-lg font-semibold">
                Send friend request to {username}
              </Dialog.Title>
              <Dialog.Close aria-label="Close" className="rounded-sm border border-line px-2">
                X
              </Dialog.Close>
            </div>
            <FriendRequestForm username={username} />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <BanUserDialog
        username={dialog === "ban" ? username : null}
        onClose={() => setDialog(null)}
      />
    </>
  );
}
