import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

export class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  url: string;
  closeCode: number | undefined;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  send() {}

  close(code?: number) {
    this.closeCode = code;
  }

  open() {
    this.onopen?.();
  }

  receive(event: unknown) {
    this.onmessage?.({ data: JSON.stringify(event) });
  }

  drop(code: number) {
    this.onclose?.({ code });
  }
}

vi.stubGlobal("fetch", vi.fn());
vi.stubGlobal("WebSocket", FakeWebSocket);

afterEach(() => {
  cleanup();
  FakeWebSocket.instances = [];
  vi.mocked(fetch).mockReset();
});
