import {
  type ChangeEvent,
  type KeyboardEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";
import type { Upload } from "../chats/useUpload";
import { formatSize } from "./AttachmentView";
import EmojiButton from "./EmojiButton";

const MAX_BYTES = 3072;
const TYPING_SEND_MS = 3000;
const encoder = new TextEncoder();
type Attachment = components["schemas"]["Attachment"];

function pastedName(file: File) {
  if (file.name && !/^image\.[a-z0-9]+$/i.test(file.name)) return file;
  const ext = file.name.split(".").pop() || file.type.split("/")[1] || "bin";
  const now = new Date();
  const two = (value: number) => String(value).padStart(2, "0");
  const stamp = [
    now.getMonth() + 1,
    now.getDate(),
    now.getHours(),
    now.getMinutes(),
    now.getSeconds(),
  ]
    .map(two)
    .join("-");
  return new File([file], `pasted-${now.getFullYear()}-${stamp}.${ext}`, { type: file.type });
}

const isSendKey = (event: KeyboardEvent) =>
  event.key === "Enter" &&
  !event.shiftKey &&
  !event.nativeEvent.isComposing &&
  event.keyCode !== 229;

export type ComposerTarget =
  | { kind: "reply"; seq: number; name: string }
  | { kind: "edit"; seq: number; text: string; attachment?: Attachment | null };

export default function Composer({
  onSend,
  onSave,
  target,
  onCancelTarget,
  onTyping,
  upload,
}: {
  onSend: (text: string) => void;
  onSave: (text: string, comment?: string) => Promise<void>;
  target: ComposerTarget | null;
  onCancelTarget: () => void;
  onTyping?: () => void;
  upload: Upload;
}) {
  const [text, setText] = useState("");
  const [draft, setDraft] = useState("");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [seenTarget, setSeenTarget] = useState<ComposerTarget | null>(null);
  const [caret, setCaret] = useState<number | null>(null);
  const [editComment, setEditComment] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const lastTyping = useRef(0);
  const editing = target?.kind === "edit";
  const editingAttachment = target?.kind === "edit" && target.attachment != null;
  const bytes = encoder.encode(text).length;
  const tooLong = bytes > MAX_BYTES;
  const comment = editing ? editComment : (upload.pending?.comment ?? "");
  const commentTooLong = encoder.encode(comment.trim()).length > MAX_BYTES;
  const uploading = upload.pending !== null && upload.pending.attachment === null;
  const attached = upload.pending?.attachment != null;
  const canSend =
    !tooLong &&
    (editing
      ? !commentTooLong && (text.trim() !== "" || editingAttachment)
      : !uploading && !commentTooLong && (text.trim() !== "" || attached));

  if (target !== seenTarget) {
    setSeenTarget(target);
    setSaveError(null);
    const wasEditing = seenTarget?.kind === "edit";
    if (target?.kind === "edit") {
      if (!wasEditing) setDraft(text);
      setText(target.text);
      setEditComment(target.attachment?.comment ?? "");
    } else if (wasEditing) setText(draft);
  }

  useEffect(() => {
    if (target) field.current?.focus();
  }, [target]);

  useLayoutEffect(() => {
    if (caret === null) return;
    field.current?.focus();
    field.current?.setSelectionRange(caret, caret);
    setCaret(null);
  }, [caret]);

  function insertAtCaret(emoji: string) {
    const start = field.current?.selectionStart ?? text.length;
    const end = field.current?.selectionEnd ?? text.length;
    setText(`${text.slice(0, start)}${emoji}${text.slice(end)}`);
    setCaret(start + emoji.length);
  }

  function send() {
    if (!canSend) return;
    if (editing) {
      const save = editingAttachment ? onSave(text, editComment) : onSave(text);
      save.catch((error) => setSaveError(errorMessage(error)));
      return;
    }
    onSend(text);
    setText("");
  }

  function onPick(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) void upload.attach(file);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Escape" && target && !event.nativeEvent.isComposing) {
      event.preventDefault();
      onCancelTarget();
      return;
    }
    if (isSendKey(event)) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="border-t border-line px-3 py-2">
      {((!editing && upload.pending) || editingAttachment) && (
        <div className="mb-1">
          {!editing && upload.pending && (
            <div className="flex items-center gap-2 text-sm">
              <span>{upload.pending.file.name}</span>
              <span>{formatSize(upload.pending.file.size)}</span>
              {uploading && <span>Uploading…</span>}
              <button
                type="button"
                aria-label="Discard attachment"
                onClick={() => upload.discard()}
              >
                ×
              </button>
            </div>
          )}
          <input
            className="w-full border border-line px-2 py-1"
            placeholder="Comment (optional)"
            value={comment}
            onChange={(event) => {
              if (editing) setEditComment(event.target.value);
              else upload.setComment(event.target.value);
            }}
            onKeyDown={(event) => {
              if (isSendKey(event)) {
                event.preventDefault();
                send();
              }
            }}
          />
          {commentTooLong && <p className="text-sm text-red-600">Comment is too long (max 3 KB)</p>}
        </div>
      )}
      <div className="flex items-end gap-2">
        <div className="flex items-center gap-2 text-sm">
          <EmojiButton onPick={insertAtCaret} inputRef={field} />
          <input ref={picker} type="file" hidden aria-label="Attach file" onChange={onPick} />
          <button
            type="button"
            disabled={editing || upload.pending !== null}
            onClick={() => picker.current?.click()}
          >
            Attach
          </button>
          {target && (
            <>
              <span>{editing ? "Editing message" : `Replying to: ${target.name}`}</span>
              <button
                type="button"
                aria-label={editing ? "Cancel edit" : "Cancel reply"}
                onClick={onCancelTarget}
              >
                ×
              </button>
            </>
          )}
        </div>
        <div className="flex flex-1 flex-col items-end gap-1">
          <textarea
            ref={field}
            className="w-full border border-line px-2 py-1"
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
            onPaste={(event) => {
              const files = Array.from(event.clipboardData.files);
              if (files.length === 0 || editing) return;
              event.preventDefault();
              upload.attachFiles(files.map(pastedName));
            }}
          />
          <button type="button" onClick={send} disabled={!canSend}>
            {editing ? "Save" : "Send"}
          </button>
        </div>
      </div>
      {bytes > MAX_BYTES * 0.9 && (
        <p className={tooLong ? "text-sm text-red-600" : "text-sm"}>
          {bytes.toLocaleString("en-US")} / {MAX_BYTES.toLocaleString("en-US")} bytes
        </p>
      )}
      {tooLong && <p className="text-sm text-red-600">Message is too long (max 3 KB)</p>}
      {saveError && <p className="text-sm text-red-600">{saveError}</p>}
      {upload.error && (
        <p role="alert" className="text-sm text-red-600">
          {upload.error}
        </p>
      )}
    </div>
  );
}
