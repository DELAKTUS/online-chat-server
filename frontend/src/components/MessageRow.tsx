import type { Message } from "../chats/messages";
import type { PendingMessage } from "../state/chatStore";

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

export default function MessageRow({
  message,
  meId,
  onRetry,
}: {
  message: Message | PendingMessage;
  meId: number;
  onRetry?: () => void;
}) {
  const confirmed = "seq" in message ? message : null;
  const created = confirmed && new Date(confirmed.created_at);
  const name = !confirmed
    ? "You"
    : !confirmed.author
      ? "deleted user"
      : confirmed.author_id === meId
        ? "You"
        : confirmed.author.username;

  return (
    <div className="whitespace-pre-wrap px-3 py-0.5">
      {confirmed && created && (
        <>
          <time dateTime={confirmed.created_at} title={FULL.format(created)} className="text-sm">
            [{TIME.format(created)}]
          </time>{" "}
        </>
      )}
      {name}: {message.text}
      {"status" in message &&
        (message.status === "sending" ? (
          <span className="ml-2 text-sm text-gray-500">sending</span>
        ) : (
          <>
            <span className="ml-2 text-sm text-red-600">Not sent</span>{" "}
            <button type="button" onClick={onRetry}>
              Retry
            </button>
          </>
        ))}
    </div>
  );
}
