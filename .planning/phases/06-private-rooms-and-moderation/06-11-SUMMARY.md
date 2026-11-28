---
phase: 06-private-rooms-and-moderation
plan: 11
subsystem: frontend
tags: [react, radix-dialog, tanstack-query, invitations, moderation]
requires:
  - phase: 06-private-rooms-and-moderation
    provides: "plan 05 invitations route; plan 03 admin delete on the message route; plan 09 Manage room tabs; plan 10 invitations cache"
provides:
  - "InviteForm: invite by username, lowercased field, server-side resolution, refusal text under the field"
  - "Invitations tab in the Manage room dialog; public rooms point to the catalog"
  - "Invite user button and dialog in the right panel of private rooms, for every member"
  - "canDeleteAny: admins see Delete on every message of the room; confirmation names the author"
affects: [06-12, 06-13]
actuals:
  tokens: 5520
  tasks: 2
  commits: 4
plan_head_before: 919cbbf3cb9100488955717706941b113b5c2746
plan_head_after: 358989d84a821311f707d188c8234928383d6cb4
tech-stack:
  added: []
  patterns:
    - "one form component shared by a tab and a small dialog"
    - "viewer role read from the members query the right panel already loads"
key-files:
  created:
    - frontend/src/rooms/InviteForm.tsx
  modified:
    - frontend/src/rooms/ManageRoomDialog.tsx
    - frontend/src/components/RightPanel.tsx
    - frontend/src/components/MessageRow.tsx
    - frontend/src/components/MessageList.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/rooms/ManageRoomDialog.test.tsx
    - frontend/src/components/RightPanel.test.tsx
    - frontend/src/pages/ChatPage.test.tsx
key-decisions:
  - "Invite user dialog title repeats the button text"
  - "Invitation sent to <name>. uses the submitted, lowercased name"
  - "Admin check for Delete reads the members list; rooms only"
requirements-completed:
  - ROOM-06
  - UI-07
  - MOD-04
coverage:
  - id: D1
    description: "Invite by username from the Invitations tab and from the right-panel Invite user dialog on private rooms"
    requirement: ROOM-06
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#Invitations tab"
        status: pass
      - kind: unit
        ref: "frontend/src/components/RightPanel.test.tsx#RightPanel invite user"
        status: pass
    human_judgment: false
  - id: D2
    description: "Manage room dialog holds Members, Admins, Banned users, Invitations and Settings (Settings owner only)"
    requirement: UI-07
    verification:
      - kind: unit
        ref: "frontend/src/rooms/ManageRoomDialog.test.tsx#lists the five tabs to the owner and the first four to a non-owner admin"
        status: pass
    human_judgment: false
  - id: D3
    description: "Admins delete any message of the room from the message menu; the confirmation names the author"
    requirement: MOD-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#ChatPage delete"
        status: pass
    human_judgment: false
duration: 3min
completed: 2026-11-28
status: complete
---

# Phase 6 Plan 11: Invite form and admin Delete Summary

**Invite-by-username form shared by the Invitations tab and a right-panel Invite user dialog, plus room-admin Delete on every message with an author-named confirmation**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-28T16:59:22Z
- **Completed:** 2026-11-28T17:02:30Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments
- InviteForm posts the lowercased username to `/api/v1/rooms/{chat_id}/invitations`, clears on success and shows "Invitation sent to bob."; refusals render under the field and keep the typed name.
- Manage room dialog gains the Invitations tab between Banned users and Settings; a public room shows "Public rooms are joined from the catalog." instead of the field.
- Right panel shows Invite user on private rooms only, for every member, opening a small dialog with the same form.
- ChatPage derives `canDeleteAny` from the viewer's members row (owner or admin, rooms only); MessageRow offers Delete on every message, Edit stays own-only.
- Delete confirmation reads "Delete bob's message?" for another's message, "Delete message?" for one's own, "Delete deleted user's message?" for a null author.

## Task Commits

1. **Task 1: Invite form in the Invitations tab and behind Invite user** - `7d773db` (test), `1e7fe2f` (feat)
2. **Task 2: Admin Delete on every message, titled with the author** - `85c3611` (test), `358989d` (feat)

## Files Created/Modified
- `frontend/src/rooms/InviteForm.tsx` - invite-by-username form
- `frontend/src/rooms/ManageRoomDialog.tsx` - Invitations tab
- `frontend/src/components/RightPanel.tsx` - InviteUser dialog on private rooms
- `frontend/src/components/MessageRow.tsx`, `MessageList.tsx` - canDeleteAny prop
- `frontend/src/pages/ChatPage.tsx` - admin detection, `deleting: Message | null`, per-author title
- three test files extended

## Decisions Made
- Followed the plan's recorded decisions (dialog title, submitted-name confirmation, members-list admin check).

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## Verification
- `npm --prefix frontend test`: 24 files, 352 tests pass
- `npm --prefix frontend run lint` and `run build` exit 0; all six labels found in `frontend/dist/assets`
- Acceptance greps: `Invite by username` 1, `Public rooms are joined from the catalog.` 1, `InviteForm` in RightPanel 2, `canDeleteAny` in MessageRow 3, `'s message?` in ChatPage 1, `useMembers` in ChatPage 2

## Known Stubs

None.

## Threat Flags

None. T-06-36 holds: the server's admin branch decides; the menu only mirrors role. T-06-37: field is lowercased, the server validates and resolves the name, errors render as text.

## Next Phase Readiness
Plans 06-12 and 06-13 remain.

## Self-Check: PASSED
