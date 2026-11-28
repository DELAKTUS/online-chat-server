import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useChatStore } from "../state/chatStore";
import TypingLine from "./TypingLine";

const type = (chatId: number, userId: number, username: string) =>
  act(() => useChatStore.getState().noteTyping(chatId, userId, username, Date.now()));

beforeEach(() => {
  vi.useFakeTimers();
  useChatStore.setState({ typing: {} });
});

afterEach(() => {
  vi.useRealTimers();
});

describe("TypingLine", () => {
  it("names the typists in the order they started", () => {
    const { container } = render(<TypingLine chatId={7} />);

    type(7, 1, "alice");
    expect(container.textContent).toBe("alice is typing…");
    type(7, 2, "bob");
    expect(container.textContent).toBe("alice and bob are typing…");
    type(7, 3, "carol");
    expect(container.textContent).toBe("alice, bob and carol are typing…");
    type(7, 4, "dave");
    expect(container.textContent).toBe("Several people are typing…");
  });

  it("keeps a repeat typist in place and extends her expiry", () => {
    const { container } = render(<TypingLine chatId={7} />);

    type(7, 1, "alice");
    type(7, 2, "bob");
    act(() => vi.advanceTimersByTime(4000));
    type(7, 1, "alice");
    expect(container.textContent).toBe("alice and bob are typing…");

    act(() => vi.advanceTimersByTime(2500));
    expect(container.textContent).toBe("alice is typing…");
  });

  it("drops a name 6 s after its last event and not before", () => {
    const { container } = render(<TypingLine chatId={7} />);

    type(7, 1, "alice");
    act(() => vi.advanceTimersByTime(5900));
    expect(container.textContent).toBe("alice is typing…");

    act(() => vi.advanceTimersByTime(1100));
    expect(container.textContent).toBe("");
  });

  it("renders no name whose expiry has passed, even on the first render", () => {
    useChatStore.setState({
      typing: { 7: [{ user_id: 1, username: "alice", expiresAt: Date.now() - 1 }] },
    });

    const { container } = render(<TypingLine chatId={7} />);

    expect(container.textContent).toBe("");
  });

  it("shows only its own chat", () => {
    const { container } = render(<TypingLine chatId={7} />);

    type(8, 1, "alice");

    expect(container.textContent).toBe("");
  });

  it("keeps the empty line in the document with a fixed height and no status role", () => {
    const { container } = render(<TypingLine chatId={7} />);
    const line = container.firstElementChild as HTMLElement;

    expect(line.className).toContain("h-5");
    expect(line.textContent).toBe("");
    expect(screen.queryByRole("status")).toBeNull();

    type(7, 1, "alice");
    expect(container.firstElementChild?.className).toBe(line.className);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("renders a username with markup literally", () => {
    const { container } = render(<TypingLine chatId={7} />);

    type(7, 1, "<b>x</b>");

    expect(container.textContent).toBe("<b>x</b> is typing…");
    expect(container.querySelector("b")).toBeNull();
  });

  it("stops its timer when the list empties", () => {
    render(<TypingLine chatId={7} />);
    type(7, 1, "alice");
    act(() => vi.advanceTimersByTime(7000));

    expect(vi.getTimerCount()).toBe(0);
  });
});
