import { beforeEach, describe, expect, it } from "vitest";
import { TYPING_TTL_MS, useChatStore } from "./chatStore";

beforeEach(() => {
  useChatStore.setState({ typing: {} });
});

describe("noteTyping", () => {
  it("drops the expired names of that chat when it stores a new one", () => {
    const { noteTyping } = useChatStore.getState();
    noteTyping(7, 1, "alice", 1000);
    noteTyping(8, 3, "carol", 1000);

    noteTyping(7, 2, "bob", 1000 + TYPING_TTL_MS);

    const { typing } = useChatStore.getState();
    expect(typing[7].map((typist) => typist.username)).toEqual(["bob"]);
    expect(typing[8].map((typist) => typist.username)).toEqual(["carol"]);
  });
});
