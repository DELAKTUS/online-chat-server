---
status: testing
phase: 06-private-rooms-and-moderation
source: [06-VERIFICATION.md]
started: 2026-11-28T20:11:48.560Z
updated: 2026-11-28T20:11:48.560Z
---

## Current Test

number: 1
name: On a fresh docker compose up, as owner alice and member bob in a private room, open the room, click Manage room, walk the five tabs (Members, Admins, Banned users, Invitations, Settings), ban bob, unban him, invite him by username, accept as bob, then switch the room to public and back
expected: |
  Dialog layout follows the wireframe; every action takes effect without a page reload; bob's Private Rooms menu count and page update live; room made private keeps its members
awaiting: user response

## Tests

### 1. On a fresh docker compose up, as owner alice and member bob in a private room, open the room, click Manage room, walk the five tabs (Members, Admins, Banned users, Invitations, Settings), ban bob, unban him, invite him by username, accept as bob, then switch the room to public and back
expected: Dialog layout follows the wireframe; every action takes effect without a page reload; bob's Private Rooms menu count and page update live; room made private keeps its members
result: [pending]

### 2. With bob signed in on two browser tabs with the room open, have an admin ban, then remove, then delete a room in turn (through the stack served by nginx)
expected: Both of bob's tabs show the per-cause notice at once, the room leaves his sidebar, messages and file links answer 403 or 404, and he cannot rejoin after a ban
result: [pending]

### 3. As an admin, open the message menu on another member's message and on the owner's message
expected: A single Delete item appears, the confirm title reads "Delete <name>'s message?", the message disappears for everyone
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
