import { type KeyboardEvent, useState } from "react";

const MAX_BYTES = 3072;
const encoder = new TextEncoder();

export default function Composer({ onSend }: { onSend: (text: string) => void }) {
  const [text, setText] = useState("");
  const bytes = encoder.encode(text).length;
  const tooLong = bytes > MAX_BYTES;
  const canSend = text.trim() !== "" && !tooLong;

  function send() {
    if (!canSend) return;
    onSend(text);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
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
      <div className="flex items-end gap-2">
        <textarea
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
