---
status: testing
phase: 02-realtime-room-chat
source: [02-VERIFICATION.md]
started: 2026-11-27T23:26:39.150Z
updated: 2026-11-27T23:26:39.150Z
---

## Current Test

number: 1
name: Open the app in two real browsers (also via http://127.0.0.1:8080) in the same public room; A sends a multiline message with emoji
expected: |
  Appears in B within 3 s, in order, line breaks and emoji intact
awaiting: user response

## Tests

### 1. Open the app in two real browsers (also via http://127.0.0.1:8080) in the same public room; A sends a multiline message with emoji
expected: Appears in B within 3 s, in order, line breaks and emoji intact
result: [pending]

### 2. With B open run docker compose stop backend, wait ~10 s, docker compose start backend
expected: B shows Reconnecting..., then every missed message exactly once; a send during the outage ends Not sent and Retry works after reconnect
result: [pending]

### 3. Close every B tab; A sends 3 messages; B opens the app
expected: B sees all 3 once
result: [pending]

### 4. Enter a room, then Leave via the dialog; open another tab of the same user
expected: Only the entered room's accordion group stays open; dialog has Cancel focused; room drops from every tab; the open tab shows You left #name
result: [pending]

### 5. From A's Sessions screen log out B's session
expected: B's tabs load /login?session=ended with the session-ended notice within a second; the tab that signs itself out does not show it
result: [pending]

### 6. Look at the main chat screen
expected: Dense, flat classic web chat: top menu, left list, centre messages, bottom input, right members panel; no avatars, bubbles, cards or shadows
result: [pending]

## Summary

total: 6
passed: 0
issues: 0
pending: 6
skipped: 0
blocked: 0

## Gaps
