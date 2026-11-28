import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import Composer, { type ComposerTarget } from "./Composer";

const PLACEHOLDER = "Enter to send, Shift+Enter for a new line";

function setup(target: ComposerTarget | null = null) {
  const onSend = vi.fn();
  const onCancelTarget = vi.fn();
  render(<Composer onSend={onSend} target={target} onCancelTarget={onCancelTarget} />);
  const field = screen.getByPlaceholderText(PLACEHOLDER) as HTMLTextAreaElement;
  const type = (value: string) => fireEvent.change(field, { target: { value } });
  const send = screen.getByRole("button", { name: "Send" }) as HTMLButtonElement;
  return { onSend, onCancelTarget, field, type, send };
}

const REPLY: ComposerTarget = { kind: "reply", seq: 4, name: "bob" };

describe("Composer reply target", () => {
  it("shows the chip and focuses the input", () => {
    const { field } = setup(REPLY);

    expect(screen.getByText("Replying to: bob")).toBeTruthy();
    expect(document.activeElement).toBe(field);
  });

  it("cancels on Esc in the input and prevents the default", () => {
    const { onCancelTarget, field } = setup(REPLY);

    const notPrevented = fireEvent.keyDown(field, { key: "Escape" });

    expect(onCancelTarget).toHaveBeenCalledTimes(1);
    expect(notPrevented).toBe(false);
  });

  it("ignores Esc without a target", () => {
    const { onCancelTarget, field } = setup();

    const notPrevented = fireEvent.keyDown(field, { key: "Escape" });

    expect(onCancelTarget).not.toHaveBeenCalled();
    expect(notPrevented).toBe(true);
  });

  it("ignores Esc during IME composition", () => {
    const { onCancelTarget, field } = setup(REPLY);

    fireEvent.keyDown(field, { key: "Escape", isComposing: true });

    expect(onCancelTarget).not.toHaveBeenCalled();
  });

  it("cancels on the Cancel reply button", () => {
    const { onCancelTarget } = setup(REPLY);

    fireEvent.click(screen.getByRole("button", { name: "Cancel reply" }));

    expect(onCancelTarget).toHaveBeenCalledTimes(1);
  });

  it("still sends on Enter", () => {
    const { onSend, field, type } = setup(REPLY);

    type("agreed");
    fireEvent.keyDown(field, { key: "Enter" });

    expect(onSend).toHaveBeenCalledExactlyOnceWith("agreed");
  });
});

describe("Composer", () => {
  it("disables Send for empty and whitespace-only input", () => {
    const { type, send } = setup();

    expect(send.disabled).toBe(true);
    type("   \n");
    expect(send.disabled).toBe(true);
    type("hi");
    expect(send.disabled).toBe(false);
  });

  it("sends on Enter and clears the field", () => {
    const { onSend, field, type } = setup();

    type("hi");
    fireEvent.keyDown(field, { key: "Enter" });

    expect(onSend).toHaveBeenCalledExactlyOnceWith("hi");
    expect(field.value).toBe("");
  });

  it("sends on the Send button", () => {
    const { onSend, type, send } = setup();

    type("hi");
    fireEvent.click(send);

    expect(onSend).toHaveBeenCalledExactlyOnceWith("hi");
  });

  it("does not send on Shift+Enter", () => {
    const { onSend, field, type } = setup();

    type("hi");
    const notPrevented = fireEvent.keyDown(field, { key: "Enter", shiftKey: true });

    expect(onSend).not.toHaveBeenCalled();
    expect(notPrevented).toBe(true);
  });

  it("does not send on Enter during IME composition", () => {
    const { onSend, field, type } = setup();

    type("hi");
    fireEvent.keyDown(field, { key: "Enter", isComposing: true });
    fireEvent.keyDown(field, { key: "Enter", keyCode: 229 });

    expect(onSend).not.toHaveBeenCalled();
  });

  it("shows no counter at 2,764 bytes and a counter at 2,950 bytes", () => {
    const { type } = setup();

    type("a".repeat(2764));
    expect(screen.queryByText(/bytes/)).toBeNull();
    type("a".repeat(2950));
    expect(screen.getByText("2,950 / 3,072 bytes")).toBeTruthy();
  });

  it("counts bytes, not characters: 768 emoji is 3,072 bytes and still sends", () => {
    const { onSend, field, type, send } = setup();

    type("😀".repeat(768));
    expect(screen.getByText("3,072 / 3,072 bytes").className).not.toContain("red");
    expect(send.disabled).toBe(false);
    fireEvent.keyDown(field, { key: "Enter" });

    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("goes red and refuses to send above 3,072 bytes", () => {
    const { onSend, field, type, send } = setup();

    type(`${"😀".repeat(768)}a`);

    expect(screen.getByText("3,073 / 3,072 bytes").className).toContain("text-red-600");
    expect(screen.getByText("Message is too long (max 3 KB)")).toBeTruthy();
    expect(send.disabled).toBe(true);
    fireEvent.keyDown(field, { key: "Enter" });
    expect(onSend).not.toHaveBeenCalled();
  });
});
