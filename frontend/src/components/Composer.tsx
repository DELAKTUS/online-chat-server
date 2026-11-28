import { type KeyboardEvent, useEffect, useRef, useState } from "react";

const MAX_BYTES = 3072;
const encoder = new TextEncoder();

export type ComposerTarget = { kind: "reply"; seq: number; name: string };

export default function Composer({
  onSend,
  target,
  onCancelTarget,
}: {
  onSend: (text: string) => void;
  target: ComposerTarget | null;
  onCancelTarget: () => void;
}) {
  const [text, setText] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const bytes = encoder.encode(text).length;
  const tooLong = bytes > MAX_BYTES;
  const canSend = text.trim() !== "" && !tooLong;

  useEffect(() => {
    if (target) field.current?.focus();
  }, [target]);

  function send() {
    if (!canSend) return;
    onSend(text);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Escape" && target && !event.nativeEvent.isComposing) {
      event.preventDefault();
      onCancelTarget();
      return;
    }
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing &&
      event.keyCode !== 229
    ) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="border-t border-line px-3 py-2">
      {target && (
        <div className="mb-1 flex items-center gap-2 text-sm">
          <span>Replying to: {target.name}</span>
          <button type="button" aria-label="Cancel reply" onClick={onCancelTarget}>
            ×
          </button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <textarea
          ref={field}
          className="flex-1 border border-line px-2 py-1"
          rows={2}
          value={text}
          placeholder="Enter to send, Shift+Enter for a new line"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <button type="button" onClick={send} disabled={!canSend}>
          Send
        </button>
      </div>
      {bytes > MAX_BYTES * 0.9 && (
        <p className={tooLong ? "text-sm text-red-600" : "text-sm"}>
          {bytes.toLocaleString("en-US")} / {MAX_BYTES.toLocaleString("en-US")} bytes
        </p>
      )}
      {tooLong && <p className="text-sm text-red-600">Message is too long (max 3 KB)</p>}
    </div>
  );
}
