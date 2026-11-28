import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { errorMessage } from "../api/errors";

const MAX_BYTES = 3072;
const TYPING_SEND_MS = 3000;
const encoder = new TextEncoder();

export type ComposerTarget =
  | { kind: "reply"; seq: number; name: string }
  | { kind: "edit"; seq: number; text: string };

export default function Composer({
  onSend,
  onSave,
  target,
  onCancelTarget,
  onTyping,
}: {
  onSend: (text: string) => void;
  onSave: (text: string) => Promise<void>;
  target: ComposerTarget | null;
  onCancelTarget: () => void;
  onTyping?: () => void;
}) {
  const [text, setText] = useState("");
  const [draft, setDraft] = useState("");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [seenTarget, setSeenTarget] = useState<ComposerTarget | null>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const lastTyping = useRef(0);
  const editing = target?.kind === "edit";
  const bytes = encoder.encode(text).length;
  const tooLong = bytes > MAX_BYTES;
  const canSend = text.trim() !== "" && !tooLong;

  if (target !== seenTarget) {
    setSeenTarget(target);
    setSaveError(null);
    const wasEditing = seenTarget?.kind === "edit";
    if (target?.kind === "edit") {
      if (!wasEditing) setDraft(text);
      setText(target.text);
    } else if (wasEditing) setText(draft);
  }

  useEffect(() => {
    if (target) field.current?.focus();
  }, [target]);

  function send() {
    if (!canSend) return;
    if (editing) {
      onSave(text).catch((error) => setSaveError(errorMessage(error)));
      return;
    }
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
          <span>{editing ? "Editing message" : `Replying to: ${target.name}`}</span>
          <button
            type="button"
            aria-label={editing ? "Cancel edit" : "Cancel reply"}
            onClick={onCancelTarget}
          >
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
          onChange={(event) => {
            setText(event.target.value);
            setSaveError(null);
            if (
              !editing &&
              event.target.value.trim() !== "" &&
              Date.now() - lastTyping.current >= TYPING_SEND_MS
            ) {
              lastTyping.current = Date.now();
              onTyping?.();
            }
          }}
          onKeyDown={onKeyDown}
        />
        <button type="button" onClick={send} disabled={!canSend}>
          {editing ? "Save" : "Send"}
        </button>
      </div>
      {bytes > MAX_BYTES * 0.9 && (
        <p className={tooLong ? "text-sm text-red-600" : "text-sm"}>
          {bytes.toLocaleString("en-US")} / {MAX_BYTES.toLocaleString("en-US")} bytes
        </p>
      )}
      {tooLong && <p className="text-sm text-red-600">Message is too long (max 3 KB)</p>}
      {saveError && <p className="text-sm text-red-600">{saveError}</p>}
    </div>
  );
}
