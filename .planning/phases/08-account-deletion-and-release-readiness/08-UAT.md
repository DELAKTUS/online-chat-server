---
status: partial
phase: 08-account-deletion-and-release-readiness
source: [08-01-SUMMARY.md, 08-04-SUMMARY.md, 08-08-SUMMARY.md, 08-09-SUMMARY.md, 08-12-SUMMARY.md]
started: 2026-11-29T12:20:21.174Z
updated: 2026-11-29T12:20:21.174Z
---

## Current Test

number: 1
name: Delete-account dialog: wrong password and second tab
expected: |
  Wrong password shows "Current password is incorrect" in the open dialog; a second tab of the same user goes to the session-ended notice
awaiting: user response

## Tests

### 1. Delete-account dialog: wrong password and second tab
expected: Sign in as alice (after python -m app.seed), open /profile, click Delete account; the dialog lists owned rooms or "You own no rooms."; a wrong password shows "Current password is incorrect" in the open dialog; the right password lands on /login with "Your account has been deleted."; a second tab of the same user goes to the session-ended notice
result: [pending]
note: the 08-12 click-through covered the owned-rooms list, the right password and the login notice; the wrong password and the second tab were not part of it

### 2. Deleted dialog partner goes read-only
expected: With bob signed in and viewing a dialog with a user who then deletes their account, their messages relabel to "deleted user" with no reload; the dialog moves to PAST DIALOGS as "deleted user (read-only)"; the friends list drops them
result: [pending]
note: the 08-12 click-through covered the relabel in a room; the dialog and friends list were not part of it

### 3. Clean clone by the README
expected: Fresh clone, docker compose up, README steps, python -m app.seed, click through; stack comes up with no .env, seed prints logins, demo room has history, alice sees the pending request from bob
result: pass

## Summary

total: 3
passed: 1
issues: 0
pending: 2
skipped: 0
blocked: 0

## Gaps
