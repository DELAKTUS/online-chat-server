---
phase: 08-account-deletion-and-release-readiness
verified: 2026-11-29T12:35:00Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - ".github/workflows/ci.yml"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-01-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-01-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-02-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-02-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-03-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-03-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-04-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-04-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-05-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-05-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-06-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-06-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-07-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-07-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-08-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-08-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-09-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-09-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-10-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-10-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-11-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-11-SUMMARY.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-12-PLAN.md"
  - ".planning/phases/08-account-deletion-and-release-readiness/08-12-SUMMARY.md"
  - "README.md"
  - "backend/app/capacity.py"
  - "backend/app/seed.py"
  - "backend/app/services/user.py"
  - "backend/migrations/versions/0012_create_usernames.py"
  - "frontend/src/pages/ProfilePage.tsx"
  - "frontend/src/ws/events.ts"
covered_digest: "v4:sha256:8fe47987096946bbe70d3c9f3af7e6981e2671a4a0bad9dfe93bd9c574ca0a4e"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: human_needed
  previous_score: 5/5
  gaps_closed: []
  gaps_remaining: []
  regressions: []
---

# Phase 8: Account Deletion and Release Readiness Verification Report

**Phase Goal:** The core is ready for reviewers: they clone the public repository, follow the README, load demo data and click through a system that holds at the stated scale; users can delete their accounts
**Verified:** 2026-11-29
**Status:** passed
**Re-verification:** Yes. The earlier report (human_needed, 5/5) went stale when Phase 9 commit 6e41ae3 changed `backend/app/services/user.py`. Plans 08-11 and 08-12 have since run and human UAT is complete (08-UAT.md: 3/3 passed).

## Re-verification focus: Phase 9 change to account deletion

Commit 6e41ae3 adds 17 lines to `UserService.delete_account` (read at HEAD, `user.py` has no uncommitted edits):

- `username = user.username` captured before the transaction.
- After the existing post-commit steps (close 4401, member.left, user.deleted, room work, invitation.deleted) it adds `run_after_commit(lambda: xmpp_client.unregister(username))` and a roster cleanup that lists roster items pointing at the deleted user and calls `delete_roster_item` per local owner.
- Every added step runs through `run_after_commit` (hub.py:158), which catches `Exception` and logs a warning, so an ejabberd failure cannot fail or roll back the deletion. `XmppClient.call` returns `None` when `XMPP_API_ENABLED` is false.
- The transaction body (password check, lock order, owned-room delete_write_step, user removal, single commit, 3-attempt deadlock retry, 409 on exhaustion) is unchanged. The Phase 8 behaviour is intact; the change is additive and after commit.

Live check against the throwaway stack on port 8088 (HEAD code, throwaway users):

| Step | Result |
|------|--------|
| Register, login, wrong password on DELETE /api/v1/users/me | 403 "Current password is incorrect" |
| GET /users/me/owned-rooms for a user owning a room | lists the room with member_count |
| Owner A (owns room, member of B's room) posts in B's room; other user C joins A's room and posts; DELETE /me as A with right password | 204 |
| C reads A's former room | 404 "Chat not found" (owned room deleted) |
| C reads B's room after A's deletion | 200, A's message still present with `author_id: null`, `author: null` (client renders "deleted user") |
| Session of deleted user, login as deleted user, register again with the freed username | 401 Not authenticated, 401 Invalid email or password, 409 Username already taken (retired) |

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Delete account from Profile: account gone, owned rooms deleted with messages/files/images, other memberships left, messages elsewhere stay as "deleted user" | VERIFIED | `delete_account` at HEAD, live API run above, FK actions (messages.author_id SET NULL; memberships, sessions, friendships cascade), ProfilePage dialog and user.deleted relabel in `events.ts`. UAT 1 and 2 passed in a real browser (wrong password in open dialog, second-tab session end, relabel without reload, dialog moves to PAST DIALOGS as "deleted user (read-only)", friends list drops user). Suites at HEAD feaa5c4 (supplied): backend 958 passed, frontend 538 passed. |
| 2 | Project in a public GitHub repo whose README gives run steps, ports, credentials | VERIFIED | `gh repo view`: `DELAKTUS/online-chat-server`, visibility PUBLIC (isPrivate false). `origin` = https://github.com/DELAKTUS/online-chat-server.git. README has Quick start, Ports, Credentials, Demo data, Capacity check, Interpretations. 08-12: fresh HTTPS clone of origin/main c704616 built and ran; CI rerun passed on the public repo. UAT 3 (clean clone by the README) passed. |
| 3 | Documented command creates demo users, public room with 10,000+ messages, pending friend request; plain compose up creates none | VERIFIED | `python -m app.seed` (5 users, room with 10,500 messages, bob to alice request); compose runs only alembic and uvicorn, no seed hook; seed tests pass; UAT 3 confirmed seed output, history and pending request. |
| 4 | Capacity check: 300 connected users, 1000-member room, ~20 rooms and 50 contacts each, delivery within 3 s | VERIFIED (recorded run) | `app/capacity.py` enforces the shape and a 3.0 s limit; recorded pass in 08-07 SUMMARY and README: 141,295 of 141,295 delivered, p99 47 ms, max 115 ms, zero 1013 closes. Not re-run here (about 10 minutes). |
| 5 | Concurrent membership, ban, admin, file actions leave rooms consistent | VERIFIED | Race harness (`tests/test_services/test_races`, committing fixture on a TRUNCATEd real engine, pg_stat_activity lock-wait proof) with account and room race tests; K020 mutation proofs recorded in 08-01, 08-02, 08-05 SUMMARYs; included in the green suite supplied for HEAD. |

**Score:** 5/5 truths verified; 0 behavior-unverified.

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| backend/app/services/user.py | VERIFIED | delete_account intact plus Phase 9 post-commit XMPP cleanup, fail-open |
| backend/migrations/versions/0012_create_usernames.py | VERIFIED | username registry; retired name refused (live 409) |
| backend/app/seed.py | VERIFIED | wired through services |
| backend/app/capacity.py | VERIFIED | pass/fail logic present, recorded pass |
| frontend ProfilePage.tsx, ws/events.ts | VERIFIED | wired, UAT-confirmed |
| README.md, .github/workflows/ci.yml | VERIFIED | content present; CI green on public repo |

### Key Link Verification

| From | To | Status |
|------|----|--------|
| endpoints/users.py DELETE /me | user_service.delete_account | WIRED (live 204) |
| services/user.py | room_service.delete_write_step (per owned room, same transaction) | WIRED; only other caller is room_service.delete_room |
| services/user.py | hub.close_user / revoke_membership / publish_union, xmpp_client (after commit) | WIRED, each isolated |
| ProfilePage.tsx | DELETE users/me with accountDeletion flag | WIRED (UAT) |
| ci.yml | scripts/smoke.py | WIRED |

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| AUTH-10 | SATISFIED | SC1 live run: owned room 404, memberships gone |
| AUTH-11 | SATISFIED | live run: message stays with author null; UAT 2 relabel |
| DEPL-02 | SATISFIED | repo PUBLIC per gh, README present |
| DEPL-04 | SATISFIED | README Ports and Credentials |
| DEPL-05 | SATISFIED | seed command, no default creation |
| PERF-01, PERF-02, PERF-03 | SATISFIED | recorded capacity pass |
| PERF-05 | SATISFIED | race suite |

All nine IDs declared across the plans (08-01 AUTH-10, 08-02 PERF-05, 08-04 AUTH-10/11, and the rest) match REQUIREMENTS.md. No orphaned requirements.

### Prohibitions (judgment tier, non-authoritative)

| Statement | Evidence | Flag |
|-----------|----------|------|
| No route deletes another user's account | only `DELETE /users/me` using `current_user`; no id from client | unverified-prohibition, human review recommended |
| No second room-delete path (K010) | callers of `delete_write_step`: `room_service.delete_room` and `UserService.delete_account` only | unverified-prohibition, human review recommended |
| No code path deletes a usernames row | grep for delete/remove on the registry in app code: none | unverified-prohibition, human review recommended |
| Race tests never use the savepoint db fixture | races conftest uses `race_engine` with TRUNCATE and own sessions | unverified-prohibition, human review recommended |

These are LLM-judge verdicts backed by grep, not a gate. Completion reads "complete with 4 flagged prohibitions".

### Anti-Patterns Found

None blocking. IN-01..IN-05 info items recorded in 08-REVIEW-DISPOSITION.md. 08-SECURITY.md: threats_open 0.

### Probe Execution

No probes declared. Skipped.

### Human Verification Required

None. The three former human items were covered by UAT (08-UAT.md, 3/3 passed).

### Gaps Summary

No blocking gaps.

Warnings, bookkeeping only (no code change needed):
1. `.planning/REQUIREMENTS.md` still shows DEPL-02 as `[ ]` and "Pending" in the traceability table; the requirement is satisfied. Tick it on phase completion.
2. `.planning/ROADMAP.md` still shows 08-11 and 08-12 unchecked ("10/12 plans executed") although both SUMMARYs are complete. Update on phase completion.
3. The mass-simultaneous-reconnect 1013 limit in deferred-items.md is not listed in README known limits. The capacity check ramps arrivals at 10/s and passes.
4. CI could not start while the repository was private (billing); the user waived the gate in 08-11 and the run passed after the public switch (08-12).

---

_Verified: 2026-11-29_
_Verifier: Claude (gsd-verifier)_
