import { useEffect } from "react";
import { type Typist, useChatStore } from "../state/chatStore";

const NO_TYPING: Typist[] = [];

function label(names: string[]) {
  if (names.length === 0) return "";
  if (names.length === 1) return `${names[0]} is typing…`;
  if (names.length === 2) return `${names[0]} and ${names[1]} are typing…`;
  if (names.length === 3) return `${names[0]}, ${names[1]} and ${names[2]} are typing…`;
  return "Several people are typing…";
}

export default function TypingLine({ chatId }: { chatId: number }) {
  const typists = useChatStore((state) => state.typing[chatId]) ?? NO_TYPING;
  const active = typists.length > 0;

  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => useChatStore.getState().pruneTyping(chatId, Date.now()), 1000);
    return () => clearInterval(timer);
  }, [active, chatId]);

  return (
    <p aria-live="polite" className="h-5 px-3 text-sm text-gray-500">
      {label(
        typists.filter((typist) => typist.expiresAt > Date.now()).map((typist) => typist.username),
      )}
    </p>
  );
}
