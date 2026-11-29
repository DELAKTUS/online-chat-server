import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { jsonResponse } from "../test-utils";
import { accountDeletion, client } from "./client";

const realLocation = window.location;
const assign = vi.fn();

beforeEach(() => {
  vi.stubGlobal("location", { origin: "http://localhost:3000", assign });
  assign.mockReset();
  vi.mocked(fetch).mockResolvedValue(jsonResponse({ detail: "x" }, 401));
});

afterEach(() => {
  accountDeletion.pending = false;
  vi.stubGlobal("location", realLocation);
});

describe("client 401 handling", () => {
  it("sends a 401 to the session-ended notice", async () => {
    await client.GET("/api/v1/chats/");

    expect(assign).toHaveBeenCalledWith("/login?session=ended");
  });

  it("stays put on a 401 while the account is being deleted", async () => {
    accountDeletion.pending = true;

    await client.GET("/api/v1/chats/");

    expect(assign).not.toHaveBeenCalled();
  });
});
