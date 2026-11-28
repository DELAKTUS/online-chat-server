import { DropdownMenu } from "radix-ui";
import { useRef } from "react";

const ITEM = "cursor-pointer px-3 py-1 outline-none data-highlighted:bg-panel";

export default function MessageActionsMenu({
  onReply,
  onEdit,
  onDelete,
}: {
  onReply: () => void;
  onEdit?: () => void;
  onDelete?: () => void;
}) {
  const chosen = useRef<(() => void) | null>(null);

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        type="button"
        aria-label="Message actions"
        className="absolute top-0 right-2 border border-line bg-white px-1 opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 data-[state=open]:opacity-100 pointer-coarse:opacity-100"
      >
        ⋯
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          className="border border-line bg-white py-1"
          onCloseAutoFocus={(event) => {
            const action = chosen.current;
            chosen.current = null;
            if (!action) return;
            event.preventDefault();
            action();
          }}
        >
          {(
            [
              ["Reply", onReply],
              ["Edit", onEdit],
              ["Delete", onDelete],
            ] as const
          ).map(
            ([label, action]) =>
              action && (
                <DropdownMenu.Item
                  key={label}
                  className={ITEM}
                  onSelect={() => {
                    chosen.current = action;
                  }}
                >
                  {label}
                </DropdownMenu.Item>
              ),
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
