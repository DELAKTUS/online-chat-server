import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Upload } from "../chats/useUpload";
import Composer, { type ComposerTarget } from "./Composer";

vi.mock("emoji-picker-react", () => ({
  default: ({ onEmojiClick }: { onEmojiClick: (data: { emoji: string }) => void }) => (
    <button type="button" onClick={() => onEmojiClick({ emoji: "😀" })}>
      Pick emoji
    </button>
  ),
}));

const PLACEHOLDER = "Enter to send, Shift+Enter for a new line";

const idleUpload = (overrides: Partial<Upload> = {}): Upload => ({
  pending: null,
  error: null,
  attach: vi.fn().mockResolvedValue(undefined),
  attachFiles: vi.fn(),
  setComment: vi.fn(),
  discard: vi.fn(),
  take: vi.fn(),
  ...overrides,
});

function setup(
  target: ComposerTarget | null = null,
  onSave = vi.fn().mockResolvedValue(undefined),
  upload: Upload = idleUpload(),
) {
  const onSend = vi.fn();
  const onCancelTarget = vi.fn();
  const onTyping = vi.fn();
  const view = render(
    <Composer
      onSend={onSend}
      onSave={onSave}
      target={target}
      onCancelTarget={onCancelTarget}
      onTyping={onTyping}
      upload={upload}
    />,
  );
  const retarget = (next: ComposerTarget | null) =>
    view.rerender(
      <Composer
        onSend={onSend}
        onSave={onSave}
        target={next}
        onCancelTarget={onCancelTarget}
        onTyping={onTyping}
        upload={upload}
      />,
    );
  const field = screen.getByPlaceholderText(PLACEHOLDER) as HTMLTextAreaElement;
  const type = (value: string) => fireEvent.change(field, { target: { value } });
  const send = screen.getByRole("button", { name: /^(Send|Save)$/ }) as HTMLButtonElement;
  return { onSend, onSave, onCancelTarget, onTyping, field, type, send, retarget };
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

describe("Composer edit mode", () => {
  const EDIT: ComposerTarget = { kind: "edit", seq: 4, text: "mine" };
  const EDIT_ATTACHMENT = {
    id: 51,
    original_name: "report.pdf",
    size: 2048,
    mime: "application/pdf",
    comment: "latest",
  };
  const EDIT_WITH_ATTACHMENT: ComposerTarget = {
    kind: "edit",
    seq: 4,
    text: "mine",
    attachment: EDIT_ATTACHMENT,
  };
  const saveButton = () => screen.getByRole("button", { name: "Save" }) as HTMLButtonElement;

  it("loads the message, shows the chip and Save, and focuses the input", () => {
    const { field } = setup(EDIT);

    expect(field.value).toBe("mine");
    expect(screen.getByText("Editing message")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Cancel edit" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Send" })).toBeNull();
    expect(document.activeElement).toBe(field);
  });

  it("sets the draft aside when editing starts and restores it when editing ends", () => {
    const { field, type, retarget } = setup();

    type("draft");
    retarget(EDIT);
    expect(field.value).toBe("mine");
    retarget(null);

    expect(field.value).toBe("draft");
    expect(screen.queryByText("Editing message")).toBeNull();
    expect(screen.getByRole("button", { name: "Send" })).toBeTruthy();
  });

  it("restores the draft when a reply replaces the edit, and sets it aside when an edit replaces a reply", () => {
    const { field, type, retarget } = setup();

    type("draft");
    retarget(EDIT);
    retarget({ kind: "reply", seq: 9, name: "bob" });
    expect(field.value).toBe("draft");
    expect(screen.getByText("Replying to: bob")).toBeTruthy();

    retarget(EDIT);
    expect(field.value).toBe("mine");
    expect(screen.queryByText("Replying to: bob")).toBeNull();
  });

  it("keeps the first draft when another edit replaces the edit", () => {
    const { field, type, retarget } = setup();

    type("draft");
    retarget(EDIT);
    retarget({ kind: "edit", seq: 5, text: "other" });
    expect(field.value).toBe("other");
    retarget(null);

    expect(field.value).toBe("draft");
  });

  it("saves the edited text on Enter and on Save, and never sends", () => {
    const { onSave, onSend, field, type } = setup(EDIT);

    type("mine!");
    fireEvent.keyDown(field, { key: "Enter" });
    fireEvent.click(saveButton());

    expect(onSave).toHaveBeenNthCalledWith(1, "mine!");
    expect(onSave).toHaveBeenCalledTimes(2);
    expect(onSend).not.toHaveBeenCalled();
  });

  it("cancels on Esc and on the Cancel edit button", () => {
    const { onCancelTarget, field } = setup(EDIT);

    fireEvent.keyDown(field, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Cancel edit" }));

    expect(onCancelTarget).toHaveBeenCalledTimes(2);
  });

  it("disables Save for blank text and above 3,072 bytes", () => {
    const { onSave, field, type } = setup(EDIT);

    type("  ");
    expect(saveButton().disabled).toBe(true);
    type("a".repeat(3073));
    expect(saveButton().disabled).toBe(true);
    expect(screen.getByText("Message is too long (max 3 KB)")).toBeTruthy();
    fireEvent.keyDown(field, { key: "Enter" });

    expect(onSave).not.toHaveBeenCalled();
  });

  it("keeps the text and shows the reason when the save is refused, then clears it on typing", async () => {
    const { field, type } = setup(
      EDIT,
      vi.fn().mockRejectedValue({ detail: "This message no longer exists" }),
    );

    type("mine!");
    fireEvent.click(saveButton());

    const reason = await screen.findByText("This message no longer exists");
    expect(reason.className).toContain("text-red-600");
    expect(field.value).toBe("mine!");
    expect(screen.getByText("Editing message")).toBeTruthy();
    type("mine!!");
    expect(screen.queryByText("This message no longer exists")).toBeNull();
  });

  it("edits an attachment comment and saves an empty message body", () => {
    const { onSave, field, retarget } = setup(EDIT_WITH_ATTACHMENT);
    const comment = screen.getByPlaceholderText("Comment (optional)") as HTMLInputElement;

    expect(comment.value).toBe("latest");
    fireEvent.change(field, { target: { value: "" } });
    expect(saveButton().disabled).toBe(false);
    fireEvent.change(comment, { target: { value: "final" } });
    fireEvent.keyDown(comment, { key: "Enter" });

    expect(onSave).toHaveBeenCalledExactlyOnceWith("", "final");
    retarget(null);
    expect(screen.queryByPlaceholderText("Comment (optional)")).toBeNull();
  });

  it("keeps text-only edit saves and the blank-text guard unchanged", () => {
    const { onSave, field } = setup(EDIT);

    expect(screen.queryByPlaceholderText("Comment (optional)")).toBeNull();
    fireEvent.change(field, { target: { value: "" } });
    expect(saveButton().disabled).toBe(true);
    fireEvent.change(field, { target: { value: "mine!" } });
    fireEvent.click(saveButton());

    expect(onSave).toHaveBeenCalledExactlyOnceWith("mine!");
  });

  it("checks the attachment edit comment byte limit", () => {
    const edit = {
      ...EDIT_WITH_ATTACHMENT,
      attachment: { ...EDIT_ATTACHMENT, comment: "a".repeat(3073) },
    };
    setup(edit);

    expect(screen.getByText("Comment is too long (max 3 KB)")).toBeTruthy();
    expect(saveButton().disabled).toBe(true);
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

describe("Composer emoji picker", () => {
  const open = async () => {
    fireEvent.click(screen.getByRole("button", { name: "Emoji" }));
    fireEvent.click(await screen.findByRole("button", { name: "Pick emoji" }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Pick emoji" })).toBeNull());
  };

  it("puts Emoji before Attach and replaces the selected text", async () => {
    const { field, type } = setup();
    type("ab cd");
    field.focus();
    field.setSelectionRange(2, 3);

    const buttons = screen.getAllByRole("button").map((button) => button.textContent);
    expect(buttons).toContain("😊");
    expect(buttons.indexOf("😊")).toBeLessThan(buttons.indexOf("Attach"));
    await open();

    expect(field.value).toBe("ab😀cd");
    expect(document.activeElement).toBe(field);
    expect(field.selectionStart).toBe(4);
    expect(screen.queryByRole("button", { name: "Pick emoji" })).toBeNull();
  });

  it("appends emoji at the caret and closes on Escape without changing the text", async () => {
    const { field, type } = setup();
    type("ab");
    field.focus();
    field.setSelectionRange(2, 2);

    await open();
    expect(field.value).toBe("ab😀");

    fireEvent.click(screen.getByRole("button", { name: "Emoji" }));
    await screen.findByRole("button", { name: "Pick emoji" });
    fireEvent.keyDown(document, { key: "Escape" });

    expect(field.value).toBe("ab😀");
    expect(screen.queryByRole("button", { name: "Pick emoji" })).toBeNull();
  });

  it("counts picked emoji by UTF-8 bytes", async () => {
    const { type } = setup();
    type("😀".repeat(767));

    await open();
    expect(screen.getByRole("button", { name: "Send" }).hasAttribute("disabled")).toBe(false);
    await open();

    expect(screen.getByRole("button", { name: "Send" }).hasAttribute("disabled")).toBe(true);
    expect(screen.getByText("Message is too long (max 3 KB)")).toBeTruthy();
  });
});

describe("Composer attachment", () => {
  const FILE = new File(["x".repeat(2048)], "report.pdf", { type: "application/pdf" });
  const STORED = {
    id: 51,
    original_name: "report.pdf",
    size: 2048,
    mime: "application/pdf",
    comment: null,
  };
  const uploading = (overrides: Partial<Upload> = {}) =>
    idleUpload({ pending: { file: FILE, attachment: null, comment: "" }, ...overrides });
  const uploaded = (overrides: Partial<Upload> = {}) =>
    idleUpload({ pending: { file: FILE, attachment: STORED, comment: "" }, ...overrides });
  const attachButton = () => screen.getByRole("button", { name: "Attach" }) as HTMLButtonElement;

  it("shows the name, the size and Uploading… and disables Send even with text", () => {
    const { type, send } = setup(null, undefined, uploading());

    type("hi");

    expect(screen.getByText("report.pdf")).toBeTruthy();
    expect(screen.getByText("2.0 KB")).toBeTruthy();
    expect(screen.getByText("Uploading…")).toBeTruthy();
    expect(send.disabled).toBe(true);
  });

  it("enables Send with an empty textarea once the upload finished", () => {
    const { send } = setup(null, undefined, uploaded());

    expect(screen.queryByText("Uploading…")).toBeNull();
    expect(send.disabled).toBe(false);
  });

  it("sends on Enter in the comment input but not on Shift+Enter", () => {
    const { onSend } = setup(null, undefined, uploaded());
    const comment = screen.getByPlaceholderText("Comment (optional)");

    fireEvent.keyDown(comment, { key: "Enter", shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();
    fireEvent.keyDown(comment, { key: "Enter" });

    expect(onSend).toHaveBeenCalledExactlyOnceWith("");
  });

  it("reports comment edits to the upload", () => {
    const setComment = vi.fn();
    setup(null, undefined, uploaded({ setComment }));

    fireEvent.change(screen.getByPlaceholderText("Comment (optional)"), {
      target: { value: "latest" },
    });

    expect(setComment).toHaveBeenCalledExactlyOnceWith("latest");
  });

  it("renders the upload error once as an alert", () => {
    setup(null, undefined, idleUpload({ error: "File is too large" }));

    expect(screen.getByRole("alert").textContent).toBe("File is too large");
  });

  it("calls discard once from the chip's Discard attachment button", () => {
    const discard = vi.fn();
    setup(null, undefined, uploaded({ discard }));

    fireEvent.click(screen.getByRole("button", { name: "Discard attachment" }));

    expect(discard).toHaveBeenCalledTimes(1);
  });

  it("shows a red comment error and disables Send above 3,072 bytes after trimming", () => {
    const { send } = setup(
      null,
      undefined,
      uploaded({
        pending: { file: FILE, attachment: STORED, comment: "a".repeat(3073) },
      }),
    );

    expect(screen.getByText("Comment is too long (max 3 KB)").className).toContain("text-red-600");
    expect(send.disabled).toBe(true);
  });

  it("keeps Send enabled for a 3,072-byte comment inside surrounding spaces", () => {
    const { send } = setup(
      null,
      undefined,
      uploaded({
        pending: { file: FILE, attachment: STORED, comment: `  ${"a".repeat(3072)}  ` },
      }),
    );

    expect(screen.queryByText("Comment is too long (max 3 KB)")).toBeNull();
    expect(send.disabled).toBe(false);
  });

  it("shows the reply target and the chip together", () => {
    setup(REPLY, undefined, uploaded());

    expect(screen.getByText("Replying to: bob")).toBeTruthy();
    expect(screen.getByText("report.pdf")).toBeTruthy();
  });

  it("disables Attach while a file is pending, and the picker has neither accept nor multiple", () => {
    setup(null, undefined, uploaded());
    const picker = screen.getByLabelText("Attach file");

    expect(attachButton().disabled).toBe(true);
    expect(picker.hasAttribute("accept")).toBe(false);
    expect(picker.hasAttribute("multiple")).toBe(false);
  });

  it("enables Attach with no pending file and starts the upload for the picked file", () => {
    const attach = vi.fn().mockResolvedValue(undefined);
    setup(null, undefined, idleUpload({ attach }));

    fireEvent.change(screen.getByLabelText("Attach file"), { target: { files: [FILE] } });

    expect(attachButton().disabled).toBe(false);
    expect(attach).toHaveBeenCalledExactlyOnceWith(FILE);
  });

  it("hides a pending upload during an edit and restores it unchanged afterwards", () => {
    const upload = uploading({ pending: { file: FILE, attachment: null, comment: "latest" } });
    const { retarget } = setup(
      { kind: "edit", seq: 4, text: "mine", attachment: STORED } as ComposerTarget,
      undefined,
      upload,
    );

    expect(screen.queryByText("report.pdf")).toBeNull();
    expect(attachButton().disabled).toBe(true);
    retarget(null);

    expect((screen.getByPlaceholderText("Comment (optional)") as HTMLInputElement).value).toBe(
      "latest",
    );
    expect(upload.setComment).not.toHaveBeenCalled();
  });
});

describe("Composer paste", () => {
  const NOW = new Date(2026, 10, 28, 9, 5, 7);
  const paste = (field: HTMLElement, files: File[], text = "") =>
    fireEvent.paste(field, {
      clipboardData: {
        files,
        types: files.length ? ["Files"] : ["text/plain"],
        getData: () => text,
      },
    });
  const attached = (attachFiles: ReturnType<typeof vi.fn>) =>
    attachFiles.mock.calls[0][0] as File[];

  afterEach(() => {
    vi.useRealTimers();
  });

  it("attaches a pasted file, prevents the default and inserts no text", () => {
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));
    const file = new File(["x"], "report.pdf", { type: "application/pdf" });

    const notPrevented = paste(field, [file], "clipboard text");

    expect(notPrevented).toBe(false);
    expect(attachFiles).toHaveBeenCalledExactlyOnceWith([file]);
    expect(field.value).toBe("");
  });

  it("leaves a text-only paste native and calls nothing", () => {
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    const notPrevented = paste(field, [], "hello");

    expect(notPrevented).toBe(true);
    expect(attachFiles).not.toHaveBeenCalled();
  });

  it("leaves a paste that carries a file native while editing", () => {
    const attachFiles = vi.fn();
    const { field } = setup(
      { kind: "edit", seq: 4, text: "mine" },
      undefined,
      idleUpload({ attachFiles }),
    );

    const notPrevented = paste(field, [new File(["x"], "report.pdf")]);

    expect(notPrevented).toBe(true);
    expect(attachFiles).not.toHaveBeenCalled();
  });

  it("names a pasted image.png from the local clock, keeping type and bytes", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: NOW });
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    paste(field, [new File(["png-bytes"], "image.png", { type: "image/png" })]);

    const [file] = attached(attachFiles);
    expect(file.name).toBe("pasted-2026-11-28-09-05-07.png");
    expect(file.type).toBe("image/png");
    expect(await file.text()).toBe("png-bytes");
  });

  it("matches the generic name in any letter case and keeps the extension as written", () => {
    vi.useFakeTimers({ toFake: ["Date"], now: NOW });
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    paste(field, [new File(["x"], "IMAGE.JPG", { type: "image/jpeg" })]);

    expect(attached(attachFiles)[0].name).toBe("pasted-2026-11-28-09-05-07.JPG");
  });

  it("names an empty-named image from its type", () => {
    vi.useFakeTimers({ toFake: ["Date"], now: NOW });
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    paste(field, [new File(["x"], "", { type: "image/jpeg" })]);

    expect(attached(attachFiles)[0].name).toBe("pasted-2026-11-28-09-05-07.jpeg");
  });

  it("falls back to bin for an empty name with no type", () => {
    vi.useFakeTimers({ toFake: ["Date"], now: NOW });
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    paste(field, [new File(["x"], "")]);

    expect(attached(attachFiles)[0].name).toBe("pasted-2026-11-28-09-05-07.bin");
  });

  it("keeps every other name exactly", () => {
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));
    const file = new File(["x"], "image.final.png", { type: "image/png" });

    paste(field, [file]);

    expect(attached(attachFiles)[0]).toBe(file);
  });

  it("passes several pasted files through so the one-file rule can refuse them", () => {
    const attachFiles = vi.fn();
    const { field } = setup(null, undefined, idleUpload({ attachFiles }));

    paste(field, [new File(["a"], "a.txt"), new File(["b"], "b.txt")]);

    expect(attached(attachFiles).map((file) => file.name)).toEqual(["a.txt", "b.txt"]);
  });
});

describe("Composer typing signal", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("signals on the first change and at most once per 3 s after that", () => {
    vi.useFakeTimers();
    const { onTyping, type } = setup();

    type("h");
    expect(onTyping).toHaveBeenCalledTimes(1);

    type("he");
    vi.advanceTimersByTime(2900);
    type("hel");
    expect(onTyping).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(100);
    type("hell");
    expect(onTyping).toHaveBeenCalledTimes(2);
  });

  it("does not signal for empty or whitespace-only text", () => {
    const { onTyping, type } = setup();

    type("");
    type("   ");

    expect(onTyping).not.toHaveBeenCalled();
  });

  it("does not signal while editing a message", () => {
    const { onTyping, type } = setup({ kind: "edit", seq: 4, text: "old" });

    type("older");

    expect(onTyping).not.toHaveBeenCalled();
  });
});
