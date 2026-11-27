import type { Message } from "../chats/messages";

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

export default function MessageRow({ message, meId }: { message: Message; meId: number }) {
  const created = new Date(message.created_at);
  const name = !message.author
    ? "deleted user"
    : message.author_id === meId
      ? "You"
      : message.author.username;

  return (
    <div className="whitespace-pre-wrap px-3 py-0.5">
      <time dateTime={message.created_at} title={FULL.format(created)} className="text-sm">
        [{TIME.format(created)}]
      </time>{" "}
      {name}: {message.text}
    </div>
  );
}
