---
status: testing
phase: 07-friends-user-bans-and-personal-dialogs
source: [07-VERIFICATION.md]
started: 2026-11-29T01:17:42.862Z
updated: 2026-11-29T01:17:42.862Z
---

## Current Test

number: 1
name: Open http://localhost:8080 in two browsers as alice and bob. alice opens Contacts, sends bob a request with a message; bob sees "Contacts (1)", the Incoming row with the message, and accepts. Both see each other under CONTACTS with presence; bob goes idle over a minute and alice's row turns AFK. alice opens the dialog, sends text and an image; bob sees the unread count next to alice, opens it, replies, edits and deletes his own message, downloads alice's image. carol cannot open the dialog URL. bob, in a shared room, opens alice's name in the member list and sees only "Send friend request" and "Ban user". alice bans bob from the CONTACTS menu while bob has the dialog open.
expected: |
  Each step shows in the other browser within about 2 s without reload. After the ban bob's composer becomes "This conversation is read-only. You can no longer send messages here."; the dialog moves to PAST DIALOGS as "alice (read-only)" / "bob (read-only)"; both still read history and download the image; bob gets no ban notice and his friend request to alice shows "You cannot send a friend request to this user". alice's Banned users shows bob; Unban removes the row but the dialog stays read-only; a new request accepted by alice makes the dialog writable again with history.
awaiting: user response

## Tests

### 1. Open http://localhost:8080 in two browsers as alice and bob. alice opens Contacts, sends bob a request with a message; bob sees "Contacts (1)", the Incoming row with the message, and accepts. Both see each other under CONTACTS with presence; bob goes idle over a minute and alice's row turns AFK. alice opens the dialog, sends text and an image; bob sees the unread count next to alice, opens it, replies, edits and deletes his own message, downloads alice's image. carol cannot open the dialog URL. bob, in a shared room, opens alice's name in the member list and sees only "Send friend request" and "Ban user". alice bans bob from the CONTACTS menu while bob has the dialog open.
expected: Each step shows in the other browser within about 2 s without reload. After the ban bob's composer becomes "This conversation is read-only. You can no longer send messages here."; the dialog moves to PAST DIALOGS as "alice (read-only)" / "bob (read-only)"; both still read history and download the image; bob gets no ban notice and his friend request to alice shows "You cannot send a friend request to this user". alice's Banned users shows bob; Unban removes the row but the dialog stays read-only; a new request accepted by alice makes the dialog writable again with history.
result: [pending]

## Summary

total: 1
passed: 0
issues: 0
pending: 1
skipped: 0
blocked: 0

## Gaps
