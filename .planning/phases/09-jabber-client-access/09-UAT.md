---
status: complete
phase: 09-jabber-client-access
source: [09-VERIFICATION.md]
started: 2026-11-29T13:26:44.518Z
updated: 2026-11-29T15:03:17.069Z
---

## Current Test

[testing complete]

## Tests

### 1. Follow the README Jabber section with a real desktop client (Gajim or Profanity): log in as a demo user as <name>@a.chat.test with demo-pass, then try a wrong password, chat with a friend both ways, and join a public room at conference.a.chat.test
expected: Login works after accepting the self-signed certificate once; the wrong password is refused; friend messages arrive in both directions; the room is listed under its web name and can be joined
result: pass

### 2. Confirm the XMPP-03 reading: web and Jabber room histories are separate (a Jabber room shows only its own messages; web messages never appear in it), and the polarity of the other README known-limit lines
expected: The user accepts this meaning of 'public rooms can be joined from a Jabber client as multi-user chats'
result: pass

## Summary

total: 2
passed: 2
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps
