import type { Message } from "../chats/messages";
import type { PendingMessage } from "../state/chatStore";
import AttachmentView from "./AttachmentView";
import MessageActionsMenu from "./MessageActionsMenu";

const TIME = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const FULL = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "medium",
  hourCycle: "h23",
});

export function displayName(
  authorId: number | null,
  author: { username: string } | null,
  meId: number,
) {
  return !author ? "deleted user" : authorId === meId ? "You" : author.username;
}

export default function MessageRow({
  message,
  meId,
  onRetry,
  onReply,
  onEdit,
  onDelete,
  canDeleteAny,
}: {
  message: Message | PendingMessage;
  meId: number;
  canDeleteAny?: boolean;
  onRetry?: () => void;
  onReply?: (message: Message) => void;
  onEdit?: (message: Message) => void;
  onDelete?: (message: Message) => void;
}) {
  const confirmed = "seq" in message ? message : null;
  const created = confirmed && new Date(confirmed.created_at);
  const name = confirmed ? displayName(confirmed.author_id, confirmed.author, meId) : "You";
  const time = confirmed && created && (
    <>
      <time dateTime={confirmed.created_at} title={FULL.format(created)} className="text-sm">
        [{TIME.format(created)}]
      </time>{" "}
    </>
  );
  const reply = confirmed && confirmed.reply_to_seq !== null ? confirmed : null;
  const body = (
    <>
      {message.text}
      {confirmed?.edited_at && (
        <>
          {" "}
          <span className="text-gray-500">(edited)</span>
        </>
      )}
      {"status" in message &&
        (message.status === "sending" ? (
          <span className="ml-2 text-sm text-gray-500">sending</span>
        ) : (
          <>
            <span className="ml-2 text-sm text-red-600">Not sent</span>
            {message.error && <span className="ml-2 text-sm text-red-600">{message.error}</span>}{" "}
            <button type="button" onClick={onRetry}>
              Retry
            </button>
          </>
        ))}
    </>
  );

  return (
    <div className="group relative" data-seq={confirmed?.seq}>
      <div className="whitespace-pre-wrap px-3 py-0.5">
        {reply ? (
          <>
            <div>
              {time}
              {name}
              {reply.reply_to
                ? ` replied to ${displayName(reply.reply_to.author_id, reply.reply_to.author, meId)}:`
                : " replied:"}
            </div>
            <div className="text-gray-500">
              &gt; {reply.reply_to ? reply.reply_to.snippet : "message deleted"}
            </div>
            <div>{body}</div>
            {reply.attachment && <AttachmentView attachment={reply.attachment} />}
          </>
        ) : (
          <>
            {time}
            {name}: {body}
            {confirmed?.attachment && <AttachmentView attachment={confirmed.attachment} />}
          </>
        )}
      </div>
      {confirmed && onReply && (
        <MessageActionsMenu
          onReply={() => onReply(confirmed)}
          onEdit={onEdit && confirmed.author_id === meId ? () => onEdit(confirmed) : undefined}
          onDelete={
            onDelete && (canDeleteAny || confirmed.author_id === meId)
              ? () => onDelete(confirmed)
              : undefined
          }
        />
      )}
    </div>
  );
}
