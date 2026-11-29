---
status: complete
phase: 03-message-actions-and-history
source: [03-VERIFICATION.md]
started: 2026-11-28T04:01:32.622Z
updated: 2026-11-29T07:55:35.487Z
---

## Current Test

[testing complete]

## Tests

### 1. Open a room in two browser windows. In window A scroll up a few screens, send messages from window B, watch A. Scroll A to the bottom, send from B again. Send from A while scrolled up.
expected: A does not move while scrolled up and the pill reads 'New messages (N) ↓'; at the bottom A follows each new message; a send from A scrolls A to the bottom; clicking the pill jumps to the bottom and hides it; the list height never changes when the pill shows.
result: pass

### 2. Seed a room named long-history with 10,500 messages (SQL seed in 03-07 Task 2), open it, scroll up continuously to the very top.
expected: Pages of 50 load as the top is approached, no visible jump or flicker, quotes render, the top row ends with 'Beginning of #long-history'.
result: issue
reported: "Automated Chrome run on a 10,500-message room: pages of 50 load (209 requests), quotes render and the top row reads 'Beginning of #long-history', but each time an older page lands a visible row shifts 42 px. It returns after 1 to 2 frames; in one run it was still shifted after 500 ms on 67 of 209 pages."
severity: minor

### 3. Window A scrolled up in a room with many messages; delete a message that sits above A's visible rows from window B (own message).
expected: A's visible rows stay at the same screen position; at the bottom A stays at the bottom.
result: pass

### 4. With window A scrolled up, stop the backend container (or drop the network), edit and delete messages above A's view from window B after restoring B's access, then bring the backend back and let A reconnect.
expected: A shows the missed edits and deletes, its view does not move and no New messages pill appears.
result: pass

### 5. Reply flow in two windows: choose Reply on a message in A, send; delete the original in B.
expected: Window B sees 'replied to <name>:' with the quoted snippet; after the original is deleted both windows show '> message deleted'. Chip 'Replying to: <name>' clears on send, on x and on Esc.
result: pass

### 6. Edit flow in two windows (03-08 Task 2): Edit an own message in A, save.
expected: Both windows show the new text with a gray '(edited)'; the draft typed before Edit comes back in A; Esc cancels and restores the draft.
result: pass

### 7. Typing line (03-10 Task 2): type in window A, watch window B and A.
expected: B shows 'alice is typing…' in a gray fixed-height line under the list within about a second, A shows none for itself, the name clears 6 s after the last keystroke and at once when A's message arrives.
result: pass

### 8. Delete flow: Delete on an own message opens 'Delete message?' with Cancel focused.
expected: Confirm removes the row in every window; Cancel leaves it; menu shows Delete only on own messages.
result: pass

## Summary

total: 8
passed: 7
issues: 1
pending: 0
skipped: 0
blocked: 0

## Gaps

- gap_id: G-03-2
  truth: "Pages of 50 load as the top is approached, no visible jump or flicker, quotes render, the top row ends with 'Beginning of #long-history'."
  status: failed
  reason: "Observed in an automated Chrome run on a 10,500-message room: each time an older page lands a visible row shifts 42 px. It returns after 1 to 2 frames; in one run it was still shifted after 500 ms on 67 of 209 pages."
  severity: minor
  test: 2
  artifacts: []
  missing: []
