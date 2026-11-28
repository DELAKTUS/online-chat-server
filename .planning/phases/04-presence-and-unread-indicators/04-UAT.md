---
status: testing
phase: 04-presence-and-unread-indicators
source: [04-VERIFICATION.md]
started: 2026-11-28T14:32:17.229Z
updated: 2026-11-28T14:32:17.229Z
---

## Current Test

number: 1
name: Two tabs of user a and a watcher b on the compose stack (plan 04-06 human check 1): move the mouse in a's tab 1; leave both tabs untouched for more than 61 s; move the mouse in tab 2; close tab 1, then tab 2; reopen and reload a's tab
expected: |
  b sees online within 2 s; AFK never before 60 s and within 2 s after 61 s idle; online again within 2 s on tab 2 activity; still online after tab 1 closes; offline within 2 s after tab 2 closes; no offline flicker on reload
awaiting: user response

## Tests

### 1. Two tabs of user a and a watcher b on the compose stack (plan 04-06 human check 1): move the mouse in a's tab 1; leave both tabs untouched for more than 61 s; move the mouse in tab 2; close tab 1, then tab 2; reopen and reload a's tab
expected: b sees online within 2 s; AFK never before 60 s and within 2 s after 61 s idle; online again within 2 s on tab 2 activity; still online after tab 1 closes; offline within 2 s after tab 2 closes; no offline flicker on reload
result: [pending]

### 2. Right panel in a room with online, AFK and offline members (plan 04-06 human check 2)
expected: Room info, Public or Private room, Owner with marker, Admins, Members (N) ordered online, AFK, offline then by name; a status change re-sorts at once; no colour needed to read any status
result: [pending]

### 3. Visibility vs unread (plan 04-08 human check): tab 1 shown and scrolled up while b posts 3 messages; switch to tab 2 and b posts 2; minimise window, b posts 1, restore and switch back to tab 1
expected: No count and title Chat for the visible open chat; tab 2 shows general (2) and (2) Chat; after restore general (3); showing tab 1 clears count and title in both tabs together
result: [pending]

### 4. Sidebar and title across two tabs (plan 04-09 human check): a has two tabs on room other; b posts 3 messages in general (joined, not opened); a opens general in tab 1; a leaves general
expected: Both tabs show general (3), also with the Public Rooms group collapsed, and title (3) Chat; opening in tab 1 clears both together; after leaving the room is gone and the title is Chat
result: [pending]

### 5. Prohibition (judgment tier): no presence state or activity time is written to the database or session row
expected: Reviewer confirms; verifier grep of backend/app/models and backend/migrations for presence, last_activity, last_seen found nothing and the tracker holds state only in process memory, but this is a non-authoritative LLM-judge verdict: unverified-prohibition, human review recommended
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps
