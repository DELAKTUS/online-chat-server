import type { components } from "../api/schema";

type Attachment = components["schemas"]["Attachment"];

const INLINE_IMAGES = ["image/png", "image/jpeg", "image/gif", "image/webp"];

export function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AttachmentView({ attachment }: { attachment: Attachment }) {
  const url = `/api/v1/attachments/${attachment.id}/file`;
  const comment = attachment.comment !== null && <div>comment: {attachment.comment}</div>;

  if (INLINE_IMAGES.includes(attachment.mime)) {
    return (
      <>
        <div className="h-[240px] max-w-[360px]">
          <a href={url} target="_blank" rel="noreferrer">
            <img
              src={url}
              alt={attachment.original_name}
              className="max-h-[240px] max-w-[360px] object-contain"
            />
          </a>
        </div>
        {comment}
      </>
    );
  }

  return (
    <div className="my-1 w-fit max-w-full border border-line px-2 py-1">
      <div>{attachment.original_name}</div>
      <div>{formatSize(attachment.size)}</div>
      {comment}
      <a href={url} download>
        Download
      </a>
    </div>
  );
}
