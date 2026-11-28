import { useEffect, useState } from "react";
import { client } from "../api/client";
import { errorMessage } from "../api/errors";
import type { components } from "../api/schema";

type Attachment = components["schemas"]["Attachment"];

const IMAGE_MAX_BYTES = 3145728;
const FILE_MAX_BYTES = 20971520;

export type PendingUpload = { file: File; attachment: Attachment | null; comment: string };

export type Upload = {
  pending: PendingUpload | null;
  error: string | null;
  attach: (file: File) => Promise<void>;
  attachFiles: (files: File[]) => void;
  discard: () => void;
  setComment: (comment: string) => void;
  take: () => { attachment_id: number; comment: string } | null;
};

export function useUpload(chatId: number): Upload {
  const [pending, setPending] = useState<PendingUpload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [seenChatId, setSeenChatId] = useState(chatId);
  const [running, setRunning] = useState<AbortController | null>(null);

  if (seenChatId !== chatId) {
    setSeenChatId(chatId);
    setRunning(null);
    setPending(null);
    setError(null);
  }

  useEffect(() => () => running?.abort(), [running]);

  async function attach(file: File) {
    const tooLarge = `${file.name} is larger than 20 MB`;
    if (file.type.startsWith("image/") && file.size > IMAGE_MAX_BYTES) {
      setError(`${file.name} is an image larger than 3 MB`);
      return;
    }
    if (file.size > FILE_MAX_BYTES) {
      setError(tooLarge);
      return;
    }
    const abort = new AbortController();
    setRunning(abort);
    setError(null);
    setPending({ file, attachment: null, comment: "" });
    const form = new FormData();
    form.append("chat_id", String(chatId));
    form.append("file", file);
    try {
      const {
        data,
        error: failure,
        response,
      } = await client.POST("/api/v1/attachments", {
        body: { chat_id: chatId, file: file.name },
        bodySerializer: () => form,
        signal: abort.signal,
      });
      if (abort.signal.aborted) return;
      if (data) {
        setPending((current) => current && { ...current, attachment: data });
        return;
      }
      setPending(null);
      const detail = (failure as { detail?: unknown } | undefined)?.detail;
      setError(
        response.status === 413 && typeof detail !== "string" ? tooLarge : errorMessage(failure),
      );
    } catch (thrown) {
      if (abort.signal.aborted) return;
      setPending(null);
      setError(errorMessage(thrown));
    }
  }

  function attachFiles(files: File[]) {
    if (files.length === 0) return;
    if (files.length > 1 || pending) setError("Attach one file per message");
    else void attach(files[0]);
  }

  function discard() {
    if (pending?.attachment) {
      const params = { path: { attachment_id: pending.attachment.id } };
      // a failed delete leaves a row the startup sweep removes
      client.DELETE("/api/v1/attachments/{attachment_id}", { params }).catch(() => {});
    } else running?.abort();
    setPending(null);
  }

  function setComment(comment: string) {
    setPending((current) => current && { ...current, comment });
  }

  function take() {
    setError(null);
    if (!pending?.attachment) return null;
    const taken = { attachment_id: pending.attachment.id, comment: pending.comment };
    setPending(null);
    return taken;
  }

  return { pending, error, attach, attachFiles, discard, setComment, take };
}
