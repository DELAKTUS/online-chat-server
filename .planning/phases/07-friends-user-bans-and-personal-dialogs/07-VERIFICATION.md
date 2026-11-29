---
phase: 07-friends-user-bans-and-personal-dialogs
verified: 2026-11-29T01:20:00Z
status: human_needed
score: 5/5 must-haves verified
covered_files: [".planning/phases/07-friends-user-bans-and-personal-dialogs/07-01-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-01-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-02-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-02-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-03-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-03-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-04-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-04-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-05-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-05-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-06-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-06-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-07-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-07-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-08-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-08-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-09-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-09-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-10-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-10-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-11-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-11-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-12-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-12-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-13-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-13-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-14-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-14-SUMMARY.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-15-PLAN.md",".planning/phases/07-friends-user-bans-and-personal-dialogs/07-15-SUMMARY.md","backend/app/api/v1/endpoints/friend_requests.py","backend/app/api/v1/endpoints/friends.py","backend/app/api/v1/endpoints/user_bans.py","backend/app/policy.py","backend/app/repositories/chat_member.py","backend/app/repositories/friend_request.py","backend/app/repositories/friendship.py","backend/app/repositories/user_ban.py","backend/app/services/friend_request.py","backend/app/services/friendship.py","backend/app/services/user_ban.py","backend/migrations/versions/0010_create_friend_requests.py","backend/migrations/versions/0011_create_friendships_and_user_bans.py","frontend/src/components/MemberMenu.tsx","frontend/src/components/RightPanel.tsx","frontend/src/components/Sidebar.tsx","frontend/src/pages/ChatPage.tsx","frontend/src/pages/ContactsPage.tsx","scripts/explain_plans.py","scripts/ws_smoke.py"]
covered_digest: "v4:sha256:2e413b54d05f6ddff34b5f3558f3e0e1a9c30c826d7c4daddde3403eb072f013"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Open http://localhost:8080 in two browsers as alice and bob. alice opens Contacts, sends bob a request with a message; bob sees \"Contacts (1)\", the Incoming row with the message, and accepts. Both see each other under CONTACTS with presence; bob goes idle over a minute and alice's row turns AFK. alice opens the dialog, sends text and an image; bob sees the unread count next to alice, opens it, replies, edits and deletes his own message, downloads alice's image. carol cannot open the dialog URL. bob, in a shared room, opens alice's name in the member list and sees only \"Send friend request\" and \"Ban user\". alice bans bob from the CONTACTS menu while bob has the dialog open."
    expected: "Each step shows in the other browser within about 2 s without reload. After the ban bob's composer becomes \"This conversation is read-only. You can no longer send messages here.\"; the dialog moves to PAST DIALOGS as \"alice (read-only)\" / \"bob (read-only)\"; both still read history and download the image; bob gets no ban notice and his friend request to alice shows \"You cannot send a friend request to this user\". alice's Banned users shows bob; Unban removes the row but the dialog stays read-only; a new request accepted by alice makes the dialog writable again with history."
    why_human: "Real browsers, live sockets, presence timing and layout; automated tests use jsdom and the ASGI transport. Plan 07-15 recorded this click-through as not run."
---

# Phase 7: Friends, User Bans and Personal Dialogs Verification Report

**Phase Goal:** Users build a friend list and chat one to one with friends, and a user-to-user ban blocks all contact and freezes the shared history
**Verified:** 2026-11-29T01:20:00Z
**Status:** human_needed
**Re-verification:** No, initial verification

## Goal Achievement

### Observable Truths

| # | Truth (ROADMAP success criterion) | Status | Evidence |
|---|---|---|---|
| 1 | Friend request with optional text to a username or from a room member list; recipient accepts or declines; only acceptance makes friends | VERIFIED | `friend_request.py` service: `send` (case-insensitive username lookup, pair lock, ban/friend/pending refusals, IntegrityError to 409 on `uq_friend_requests_pair`); `accept` claims the row with DELETE..RETURNING under pair lock, only then writes `friendships` and reuses or creates the dialog; decline = `DELETE /friend-requests/{id}` by participant. `MemberMenu.tsx` "Send friend request" posts to the same route. 181 backend tests in the touched area pass (run by verifier), plus 169 frontend tests for Contacts, Sidebar, MemberMenu, ChatPage, RightPanel |
| 2 | Contacts list in sidebar shows each friend with online/AFK/offline and an unread indicator; user can remove a friend | VERIFIED | `Sidebar.tsx` renders contacts with `PresenceMarker` and unread count from `chat.unread_count`; "Remove friend" and "Ban user" in the contact menu; `DELETE /friends/{user_id}` deletes the friendship under the pair lock and keeps dialog and history. Presence snapshot and dialog-topic presence covered by test_presence.py (pass) |
| 3 | Two-person dialog with room-equal message and attachment features, no admins; dialog attachment reachable only by its two participants | VERIFIED | Accept creates `chats` kind dm, one `dm_pairs` row, two `chat_members` with role member. Message and attachment services reuse the room code path; `attachment.open_download` and message history gate on `policy.can_read_chat` (membership, two rows only). test_dialogs.py: upload and download by both friends, stranger refused, no admin, nobody deletes the partner's message |
| 4 | After a ban the friendship ends; banned user cannot send personal messages, friend requests or room invitations; dialog stays visible to both, read-only | VERIFIED | `user_ban.ban_write_step` deletes the friendship, pending request and the banned user's invitations to the banner in one transaction under the pair lock. `policy.post_refusal` returns "This conversation is read-only" for dm when `messaging_allowed` fails (ban either way, no friendship, partner gone); used by message send/edit/delete, upload and WS typing. Friend request refused 403 for both ban directions; room invitation refused when invitee banned inviter. `can_post` computed in the chat list query so no stored flag. Dialog remains in the list (frozen) and readable. test_user_bans.py and test_dialogs.py pass |
| 5 | User lifts a ban they placed | VERIFIED | `DELETE /user-bans/{user_id}` removes only the banner's row, 404 otherwise; test_user_bans.py covers unban keeping the dialog read-only until a new accepted request |

**Score:** 5/5 truths verified by code and automated tests; no behavior-dependent truth lacks a test. Live two-browser behavior is unverified (see Human Verification).

### Required Artifacts

| Artifact | Status | Details |
|---|---|---|
| `backend/migrations/versions/0010_create_friend_requests.py`, `0011_create_friendships_and_user_bans.py` | VERIFIED | Pair-order CHECKs, cascades from users, `pk_user_bans`, `uq_dm_pairs_chat_id`, indexes |
| `services/friend_request.py`, `friendship.py`, `user_ban.py` | VERIFIED | Substantive, wired from `api/v1/api.py` routers |
| `repositories/friendship.py` (`messaging_allowed_clause`, `lock_pair`) | VERIFIED | Single predicate reused by policy and chat list SQL |
| `policy.py` (`post_refusal`, `messaging_allowed`, `banned_either_way`, `frozen_dialog_ids`) | VERIFIED | Consumed by message, attachment, ws, presence, invitation services |
| Frontend Sidebar, ContactsPage, MemberMenu, RightPanel, ChatPage | VERIFIED | Wired to server flags (`can_post`, `partner`), read-only notice and past-dialogs group present |

### Key Link Verification

| From | To | Status |
|---|---|---|
| `api.py` | `/friend-requests`, `/friends`, `/user-bans` routers | WIRED |
| services | `hub` after-commit publish to `user:{id}` only | WIRED (tests assert banned user hears nothing) |
| `chat_member.list_chats_for_user` | `messaging_allowed_clause` -> `can_post` -> ChatPage `readOnly` | WIRED |
| MemberMenu | `POST /api/v1/friend-requests/` and `/user-bans/` | WIRED |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Friends, dialogs, bans, invitations, presence, pair lock, attachment access | `uv --directory backend run pytest -q` on 11 phase-7 test files | 181 passed | PASS |
| Contacts, sidebar, member menu, chat page, right panel | `npm --prefix frontend test -- <5 files>` | 169 passed | PASS |
| Full suites (orchestrator, not re-run) | pytest 821, vitest 510, ruff/mypy/biome/build clean | reported green | NOT RE-RUN |

### Probe Execution

No declared probes. Step: SKIPPED. `scripts/explain_plans.py` and `scripts/ws_smoke.py` need the compose stack; plan 07-15 reports EXPLAIN OK and WS SMOKE OK, not re-run by the verifier.

### Requirements Coverage

Union of PLAN frontmatter `requirements:` equals the 12 roadmap IDs; none orphaned, none missing.

| Requirement | Status | Evidence |
|---|---|---|
| FRND-01 | SATISFIED (live view needs human check) | Sidebar contacts with presence; chat list dialog rows |
| FRND-02 | SATISFIED | username send with text, 201, refusals |
| FRND-03 | SATISFIED | MemberMenu dialog, same route |
| FRND-04 | SATISFIED | claim-then-friend under pair lock |
| FRND-05 | SATISFIED | DELETE /friends/{id} |
| FRND-06 | SATISFIED | ban transaction, request and invitation refusals |
| FRND-07 | SATISFIED | frozen dialog readable, post_refusal |
| FRND-08 | SATISFIED | DELETE /user-bans/{id} |
| FRND-09 | SATISFIED | `messaging_allowed_clause` friends and no ban |
| MSG-02 | SATISFIED | two-member dm chat, shared message/attachment path |
| NOTF-02 | SATISFIED (live view needs human check) | contact unread count from LATERAL unread query |
| PRES-01 | SATISFIED (live view needs human check) | presence through dialog topics and snapshot of friends; frozen dialogs excluded |

### Anti-Patterns Found

No TBD/FIXME/XXX/TODO/HACK in the phase's source files. Review (07-REVIEW.md): 0 critical, 5 warnings, 6 info, all dispositioned. 07-SECURITY.md: 44/44 threats closed.

| Item | Severity | Impact |
|---|---|---|
| WR-01 (deferred): `message.send` checks `post_refusal` without taking the pair lock, so a send that passed the check just before a ban commit can insert after it (`services/message.py:25`, `user_ban.py`) | Warning | Millisecond race window can add one message after the freeze; accepted and recorded in 07-REVIEW-DISPOSITION.md |
| WR-04 (deferred): friend-request and ban lists have no ORDER BY | Warning | Unstable list order, cosmetic |
| WR-03 (skipped): `assert dialog is not None` in remove/ban turns a violated invariant into a 500 | Warning | Invariant protected by accept transaction and cascades |
| IN-02..IN-06 | Info | Duplicate menu, ban field not cleared, empty-state wording, notice wording, VACUUM FULL in explain script |

### Human Verification Required

#### 1. Two-browser click-through of the Phase 7 success criteria

**Test:** see `human_verification` frontmatter (copied unmodified from the 07-15 plan human-check).
**Expected:** see frontmatter.
**Why human:** real browsers, live sockets, presence timing (AFK after one minute), layout of Contacts page, sidebar groups and dialog screen. 07-15-SUMMARY records it as deferred to this verifier; it has not been run.

### Gaps Summary

No code gaps. Every roadmap success criterion has a substantive, wired implementation and passing automated tests. The only open item is the human two-browser click-through, so status is human_needed. WR-01 is a known deferred race.

---

_Verified: 2026-11-29T01:20:00Z_
_Verifier: Claude (gsd-verifier)_
