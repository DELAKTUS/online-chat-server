import { Popover } from "radix-ui";
import { lazy, type RefObject, Suspense, useState } from "react";

const EmojiPicker = lazy(() => import("emoji-picker-react"));

export default function EmojiButton({
  onPick,
  inputRef,
}: {
  onPick: (emoji: string) => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
}) {
  const [open, setOpen] = useState(false);

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <button type="button" aria-label="Emoji">
          😊
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          className="border border-line bg-white"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            inputRef.current?.focus();
          }}
        >
          <Suspense fallback={<div className="h-[400px] w-[320px]" />}>
            <EmojiPicker
              cssLayer="epr"
              previewConfig={{ showPreview: false }}
              onEmojiClick={({ emoji }) => {
                onPick(emoji);
                setOpen(false);
              }}
            />
          </Suspense>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
