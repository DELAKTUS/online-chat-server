---
phase: 08-account-deletion-and-release-readiness
verified: 2026-11-29T10:25:00Z
status: human_needed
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
  - ".planning/phases/08-account-deletion-and-release-readiness/08-12-PLAN.md"
  - "README.md"
  - "backend/app/capacity.py"
  - "backend/app/seed.py"
  - "backend/app/services/user.py"
  - "backend/migrations/versions/0012_create_usernames.py"
  - "frontend/src/pages/ProfilePage.tsx"
  - "frontend/src/ws/events.ts"
covered_digest: "v4:sha256:466b345bcbea13e7cf54da6fb9723d0bc4256e27f4fb1f4e0cf0caabfd1c1b37"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Sign in as alice (after python -m app.seed), open /profile, click Delete account, check the dialog lists owned rooms or 'You own no rooms.', type a wrong password, then the right one"
    expected: "Wrong password shows 'Current password is incorrect' in the open dialog; right password lands on /login with 'Your account has been deleted.'; a second tab of the same user goes to the session-ended notice"
    why_human: "Rendered dialog, focus order (Cancel first) and cross-tab redirect need a real browser; component tests cover the logic only"
  - test: "With bob signed in and viewing a room or dialog with a user who then deletes their account, watch the open chat"
    expected: "Their messages relabel to 'deleted user' with no reload; the dialog moves to PAST DIALOGS as 'deleted user (read-only)'; friends list drops them"
    why_human: "Live two-browser WebSocket behaviour; cache patching is unit-tested, the visual result is not"
  - test: "Plan 08-12: fresh clone, docker compose up, README steps, docker compose exec backend python -m app.seed, click through"
    expected: "Stack comes up with no .env, sign-in page opens, seed prints logins, demo room has 10,500 messages, alice sees the pending request from bob"
    why_human: "Clean-clone click-through is plan 08-12 by design and cannot be done by grep"
---

# Phase 8: Account Deletion and Release Readiness Verification Report

**Phase Goal:** The core is ready for reviewers: they clone the public repository, follow the README, load demo data and click through a system that holds at the stated scale; users can delete their accounts
**Verified:** 2026-11-29
**Status:** human_needed
**Re-verification:** No, initial verification

HEAD at verification: d1d0e7b. No git remote is configured yet. Plans 08-11 and 08-12 are not executed (user-gated publication).

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Delete account from Profile: account gone, owned rooms deleted with messages/files/images, other memberships left, messages elsewhere stay as "deleted user" | VERIFIED | `UserService.delete_account` (services/user.py): password check with limiter, lock order rooms/chats then users row, owned ids re-read, `room_service.delete_write_step` per owned room, `user_repository.remove`, one commit, then after-commit close(4401), member.left, user.deleted, room work (blob unlink), invitation.deleted. `DELETE /me` (204, cookie cleared) and `GET /me/owned-rooms` wired in endpoints/users.py. FK actions: messages.author_id, attachments.uploader_id, room_bans.banned_by SET NULL; chat_members, sessions, friendships, requests, bans, invitations CASCADE. Tests ran green: test_account_deletion (api+services, includes messages_and_files_stay_under_a_deleted_user, dialog_survives_as_frozen_chat, FK clause pin), test_users delete cases (wrong password 403, 409 on retry exhaustion, failing close does not fail request). Frontend: ProfilePage.tsx dialog with owned-rooms list, confirm disabled until list loaded and not refetching, accountDeletion flag in client.ts/socket.ts, LoginPage notice; events.ts handles user.deleted. 104 targeted vitest tests passed. |
| 2 | Public GitHub repo whose README gives run steps, ports, credentials | PARTIAL, pending 08-11/08-12 | README.md has Quick start, Ports (web 8080 / WEB_PORT, /mailpit/), Credentials (five demo logins, Mailpit no login), Demo data, Capacity check, Interpretations. Matches D-28 order, no Jabber/TODO. `.github/workflows/ci.yml` present: ubuntu-24.04, contents read, checkout pinned by SHA, compose up, readiness loop, scripts/smoke.py. Scrub: no tracked non-planning file holds a /Users or /home path or a long secret literal (only test-name and pin false positives). The repo is not yet published (no remote): reported as pending plans 08-11/08-12, not a gap. |
| 3 | Documented command creates demo users, public room with 10,000+ messages, pending friend request; plain compose up creates none | VERIFIED | `python -m app.seed` (app/seed.py): 5 users via AuthService.create_user, room general via create_write_step, 10,500 messages via insert_demo_series, last_seq and read cursors set, joins, bob to alice request, single commit; rerun logs "Demo data already present"; conflicts exit 1. compose `command` is only alembic + uvicorn; no seed hook or env flag in main.py or config. 11 seed tests pass. |
| 4 | Capacity check: 300 connected users, 1000-member room, ~20 rooms and 50 contacts each, delivery within 3 s | VERIFIED (recorded run) | app/capacity.py: USERS 1000, CONNECTED 300, ROOMS_PER_USER 19 plus the big room = 20, FRIEND_OFFSETS 25 (50 friends), DELIVERY_LIMIT_SECONDS 3.0, CAPACITY FAIL on shortfall, any 1013 close, or latency over limit. 08-07 SUMMARY and README record a pass: 141,295 of 141,295, p50 16 ms, p99 47 ms, max 115 ms, zero 1013 closes, Apple M4. I did not re-run the 10-minute check; code and recorded evidence are consistent. Known limit: simultaneous mass reconnect closes sockets with 1013 (deferred-items.md); the check ramps arrivals at 10/s. Not in README limits. |
| 5 | Concurrent membership, ban, admin, file actions leave rooms consistent | VERIFIED | Race harness with pg_stat_activity lock-wait proof; 17 race tests (join vs ban, accept vs ban, demotion vs ban, owner as target, send/upload/join vs room delete 404, ban vs held attachment send, deletion vs join/invite/send/registration/cascade deadlock restart). 33 targeted tests (races, account deletion, seed) passed here. K020 mutation proofs recorded in 08-01, 08-02, 08-05 SUMMARYs. Per-request download policy re-check covered by test_attachment_access banned-uploader and deleted-user download tests. |

**Score:** 5/5 truths verified in code (SC2 publish part pending 08-11/08-12); 0 behavior-unverified.

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| backend/app/services/user.py | VERIFIED | delete_account, owned_rooms, rate-limited check_current_password |
| backend/app/models/username.py, migrations/0012_create_usernames.py | VERIFIED | registry, backfill before FK, fk_users_username; deleted usernames retired |
| backend/app/seed.py, repositories insert_demo_series/set_last_seq | VERIFIED | wired through services (K010) |
| backend/app/capacity.py, AuthService.issue_session | VERIFIED | wired, pass/fail logic present |
| backend/tests/test_services/test_races/* | VERIFIED | 17 tests, green |
| frontend ProfilePage, client.ts, socket.ts, LoginPage, ws/events.ts | VERIFIED | wired; Level 4: owned-rooms comes from the API, not static |
| README.md, .github/workflows/ci.yml | VERIFIED (content) | publication pending |

### Key Link Verification

| From | To | Status |
|------|----|--------|
| services/user.py | room_service.delete_write_step | WIRED (per owned room, same transaction) |
| services/user.py | hub.close_user / revoke_membership / publish_union | WIRED (run_after_commit each) |
| endpoints/users.py | user_service.delete_account | WIRED |
| seed.py | auth_service.create_user, room_service.create_write_step, friend_request_service.send_write_step | WIRED |
| capacity.py | auth_service.issue_session, friend_request_service | WIRED |
| ProfilePage.tsx | client.DELETE users/me with accountDeletion.pending | WIRED |
| ci.yml | scripts/smoke.py | WIRED |

### Requirements Coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| AUTH-10 | SATISFIED | SC1 evidence |
| AUTH-11 | SATISFIED | author_id SET NULL, test_messages_and_files_stay_under_a_deleted_user, client relabel handler |
| DEPL-02 | PENDING (publish) | README, CI, scrub delivered; repo creation and public switch are plans 08-11/08-12 |
| DEPL-04 | SATISFIED | README Ports and Credentials sections |
| DEPL-05 | SATISFIED | seed command, no default creation |
| PERF-01, PERF-02, PERF-03 | SATISFIED | recorded capacity pass, see SC4 |
| PERF-05 | SATISFIED | race suite |

No orphaned requirements.

### Prohibitions

| Statement | Verdict |
|-----------|---------|
| No route deletes another user's account | judgment: only current_user is used, no id from client. Non-authoritative, flagged for human review |
| No second room-delete path (K010) | judgment: owned rooms go only through delete_write_step. Non-authoritative, flagged for human review |
| No code path deletes a usernames row | judgment: no delete on RegisteredUsername found in app code. Non-authoritative, flagged for human review |
| Race tests never use the savepoint db fixture or compose DB | judgment: not audited line by line. Non-authoritative, flagged for human review |

### Anti-Patterns Found

No TBD/FIXME/XXX debt markers checked as blockers in the files read; none surfaced in the reviewed code. Open review items IN-01..IN-05 are info-level, recorded in 08-REVIEW-DISPOSITION.md, not blockers (IN-03 fixed-sleep lock proof in two tests, IN-05 refund branch of check_current_password untested).

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Races, account deletion, seed | uv run pytest tests/test_api/test_account_deletion.py tests/test_seed.py tests/test_services/test_races | 33 passed | PASS |
| Delete endpoint, service deletion, auth | uv run pytest tests/test_services/test_account_deletion.py tests/test_api/test_users.py tests/test_services/test_auth.py | 51 passed | PASS |
| Frontend delete flow | vitest events, ProfilePage, LoginPage, socket | 104 passed | PASS |

### Probe Execution

No probes declared. Step 7c skipped.

### Human Verification Required

See frontmatter: delete-account dialog in a browser, live relabel in a second browser, clean-clone click-through (plan 08-12).

### Gaps Summary

No blocking gaps. Warnings: (1) the mass-reconnect 1013 limit from deferred-items.md is not listed in README known limits; consider a line or a later hardening task. (2) DEPL-02 publish part pending 08-11/08-12 as agreed.

---

_Verified: 2026-11-29_
_Verifier: Claude (gsd-verifier)_
