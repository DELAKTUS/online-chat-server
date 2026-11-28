import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { client } from "../api/client";
import { jsonResponse } from "../test-utils";
import { useUpload } from "./useUpload";

const FILE = new File(["hello"], "notes.txt", { type: "text/plain" });
const STORED = { id: 51, original_name: "notes.txt", size: 5, mime: "text/plain", comment: null };

const sized = (name: string, type: string, size: number) =>
  new File([new Uint8Array(size)], name, { type });

const setup = () => renderHook(() => useUpload(7));

function hangUntilAborted() {
  const signals: AbortSignal[] = [];
  vi.spyOn(client, "POST").mockImplementation(((
    _path: string,
    options: { signal: AbortSignal },
  ) => {
    signals.push(options.signal);
    return new Promise((_, reject) =>
      options.signal.addEventListener("abort", () =>
        reject(new DOMException("Aborted", "AbortError")),
      ),
    );
  }) as unknown as typeof client.POST);
  return signals;
}

describe("useUpload", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("posts once to /api/v1/attachments with chat_id and the File in the serialized form", async () => {
    const post = vi.spyOn(client, "POST").mockReturnValue(new Promise(() => {}));
    const { result } = setup();

    act(() => {
      void result.current.attach(FILE);
    });

    expect(post).toHaveBeenCalledTimes(1);
    const [path, options] = post.mock.calls[0] as unknown as [
      string,
      { bodySerializer: () => FormData },
    ];
    const form = options.bodySerializer();
    expect(path).toBe("/api/v1/attachments");
    expect(form.get("chat_id")).toBe("7");
    expect(form.get("file")).toBe(FILE);
  });

  it("holds the pending file with no attachment while uploading, then the answer", async () => {
    let answer: (response: Response) => void = () => {};
    vi.mocked(fetch).mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const { result } = setup();

    act(() => {
      void result.current.attach(FILE);
    });
    expect(result.current.pending).toEqual({ file: FILE, attachment: null, comment: "" });

    await act(async () => answer(jsonResponse(STORED, 201)));

    expect(result.current.pending?.attachment).toEqual(STORED);
  });

  it("drops the pending upload and sets the error on a 500", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse({ detail: "boom" }, 500));
    const { result } = setup();

    await act(() => result.current.attach(FILE));

    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBe("boom");
  });

  it("sets the network error text when the request throws", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("Failed to fetch"));
    const { result } = setup();

    await act(() => result.current.attach(FILE));

    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBe("Network error. Try again.");
  });

  it("clears the error on the next attach", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ detail: "boom" }, 500));
    const { result } = setup();
    await act(() => result.current.attach(FILE));
    expect(result.current.error).toBe("boom");

    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    act(() => {
      void result.current.attach(FILE);
    });

    expect(result.current.error).toBeNull();
  });

  it("take returns the attachment id and comment and clears pending and error", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(STORED, 201));
    const { result } = setup();
    await act(() => result.current.attach(FILE));
    act(() => result.current.setComment("latest"));

    let taken: ReturnType<typeof result.current.take> = null;
    act(() => {
      taken = result.current.take();
    });

    expect(taken).toEqual({ attachment_id: 51, comment: "latest" });
    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("take returns null and clears the error when nothing is pending", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse({ detail: "boom" }, 500));
    const { result } = setup();
    await act(() => result.current.attach(FILE));

    let taken: ReturnType<typeof result.current.take> = null;
    act(() => {
      taken = result.current.take();
    });

    expect(taken).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("take returns null while the upload is still running", () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    const { result } = setup();
    act(() => {
      void result.current.attach(FILE);
    });

    let taken: ReturnType<typeof result.current.take> = null;
    act(() => {
      taken = result.current.take();
    });

    expect(taken).toBeNull();
    expect(result.current.pending?.file).toBe(FILE);
  });

  it("discard while the upload runs aborts it, clears pending and shows no error", async () => {
    const signals = hangUntilAborted();
    const { result } = setup();
    act(() => {
      void result.current.attach(FILE);
    });

    await act(async () => result.current.discard());

    expect(signals[0].aborted).toBe(true);
    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("discard after the upload sends one DELETE for the attachment and clears pending", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(STORED, 201));
    const remove = vi
      .spyOn(client, "DELETE")
      .mockResolvedValue({ response: new Response(null, { status: 204 }) } as never);
    const { result } = setup();
    await act(() => result.current.attach(FILE));

    act(() => result.current.discard());

    expect(remove).toHaveBeenCalledExactlyOnceWith("/api/v1/attachments/{attachment_id}", {
      params: { path: { attachment_id: 51 } },
    });
    expect(result.current.pending).toBeNull();
  });

  it("shows nothing when the DELETE fails", async () => {
    vi.mocked(fetch).mockResolvedValue(jsonResponse(STORED, 201));
    vi.spyOn(client, "DELETE").mockRejectedValue(new TypeError("Failed to fetch"));
    const { result } = setup();
    await act(() => result.current.attach(FILE));

    await act(async () => result.current.discard());

    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("aborts a running upload and clears pending and error when the chat changes", async () => {
    const signals = hangUntilAborted();
    const { result, rerender } = renderHook(({ id }) => useUpload(id), {
      initialProps: { id: 7 },
    });
    act(() => {
      void result.current.attach(FILE);
    });

    await act(async () => rerender({ id: 8 }));

    expect(signals[0].aborted).toBe(true);
    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("ignores a late answer for the chat it left", async () => {
    let answer: (response: Response) => void = () => {};
    vi.mocked(fetch).mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const { result, rerender } = renderHook(({ id }) => useUpload(id), {
      initialProps: { id: 7 },
    });
    act(() => {
      void result.current.attach(FILE);
    });
    rerender({ id: 8 });

    await act(async () => answer(jsonResponse({ detail: "boom" }, 500)));

    expect(result.current.pending).toBeNull();
    expect(result.current.error).toBeNull();
  });

  it("aborts a running upload on unmount", () => {
    const signals = hangUntilAborted();
    const { result, unmount } = setup();
    act(() => {
      void result.current.attach(FILE);
    });

    unmount();

    expect(signals[0].aborted).toBe(true);
  });

  it("refuses an image over 3 MB before any request and uploads one of exactly 3 MB", async () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    const { result } = setup();

    await act(() => result.current.attach(sized("big.png", "image/png", 3145729)));

    expect(result.current.error).toBe("big.png is an image larger than 3 MB");
    expect(result.current.pending).toBeNull();
    expect(fetch).not.toHaveBeenCalled();

    act(() => {
      void result.current.attach(sized("ok.png", "image/png", 3145728));
    });

    expect(result.current.error).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("refuses any file over 20 MB before any request and uploads one of exactly 20 MB", async () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));
    const { result } = setup();

    await act(() => result.current.attach(sized("huge.bin", "application/octet-stream", 20971521)));

    expect(result.current.error).toBe("huge.bin is larger than 20 MB");
    expect(fetch).not.toHaveBeenCalled();

    act(() => {
      void result.current.attach(sized("ok.bin", "application/octet-stream", 20971520));
    });

    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("names an image over 20 MB an image, not just a large file", async () => {
    const { result } = setup();

    await act(() => result.current.attach(sized("huge.png", "image/png", 20971521)));

    expect(result.current.error).toBe("huge.png is an image larger than 3 MB");
  });

  it("shows the detail of a 413 answer with a JSON body", async () => {
    vi.mocked(fetch).mockResolvedValue(
      jsonResponse({ detail: "x.png is an image larger than 3 MB" }, 413),
    );
    const { result } = setup();

    await act(() => result.current.attach(FILE));

    expect(result.current.error).toBe("x.png is an image larger than 3 MB");
  });

  it("maps a 413 answer without a JSON body to the 20 MB text for the file", async () => {
    vi.mocked(fetch).mockResolvedValue(
      new Response("<html>413 Request Entity Too Large</html>", {
        status: 413,
        headers: { "Content-Type": "text/html" },
      }),
    );
    const { result } = setup();

    await act(() => result.current.attach(FILE));

    expect(result.current.error).toBe("notes.txt is larger than 20 MB");
    expect(result.current.pending).toBeNull();
  });

  describe("attachFiles", () => {
    const A = new File(["a"], "a.txt", { type: "text/plain" });
    const B = new File(["b"], "b.txt", { type: "text/plain" });

    it("refuses two files with the one-file text and sends no request", () => {
      const post = vi.spyOn(client, "POST").mockReturnValue(new Promise(() => {}));
      const { result } = setup();

      act(() => result.current.attachFiles([A, B]));

      expect(result.current.error).toBe("Attach one file per message");
      expect(result.current.pending).toBeNull();
      expect(post).not.toHaveBeenCalled();
    });

    it("refuses a file while one is pending and leaves the pending upload as it was", () => {
      const post = vi.spyOn(client, "POST").mockReturnValue(new Promise(() => {}));
      const { result } = setup();
      act(() => result.current.attachFiles([A]));
      const before = result.current.pending;

      act(() => result.current.attachFiles([B]));

      expect(result.current.error).toBe("Attach one file per message");
      expect(result.current.pending).toBe(before);
      expect(post).toHaveBeenCalledTimes(1);
    });

    it("attaches exactly one file when nothing is pending", () => {
      const post = vi.spyOn(client, "POST").mockReturnValue(new Promise(() => {}));
      const { result } = setup();

      act(() => result.current.attachFiles([A]));

      expect(post).toHaveBeenCalledTimes(1);
      expect(result.current.pending?.file).toBe(A);
      expect(result.current.error).toBeNull();
    });

    it("does nothing for an empty list", () => {
      const post = vi.spyOn(client, "POST").mockReturnValue(new Promise(() => {}));
      const { result } = setup();

      act(() => result.current.attachFiles([]));

      expect(post).not.toHaveBeenCalled();
      expect(result.current.error).toBeNull();
    });
  });
});
