---
phase: 01-runnable-stack-and-accounts
verified: 2026-11-29T00:00:00Z
status: passed
score: 5/5 must-haves verified
covered_files:
  - .planning/phases/01-runnable-stack-and-accounts/01-01-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-01-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-02-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-02-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-03-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-03-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-04-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-04-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-05-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-05-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-06-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-06-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-07-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-07-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-08-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-08-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-09-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-09-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-10-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-10-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-11-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-11-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-12-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-12-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-13-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-13-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-14-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-14-SUMMARY.md
  - .planning/phases/01-runnable-stack-and-accounts/01-15-PLAN.md
  - .planning/phases/01-runnable-stack-and-accounts/01-15-SUMMARY.md
  - backend/app/api/dependencies.py
  - backend/app/api/v1/endpoints/auth.py
  - backend/app/api/v1/endpoints/sessions.py
  - backend/app/api/v1/endpoints/users.py
  - backend/app/core/config.py
  - backend/app/core/rate_limit.py
  - backend/app/core/security.py
  - backend/app/models/password_reset.py
  - backend/app/models/user.py
  - backend/app/models/user_session.py
  - backend/app/repositories/password_reset.py
  - backend/app/repositories/user_session.py
  - backend/app/schemas/auth.py
  - backend/app/schemas/user.py
  - backend/app/services/auth.py
  - backend/app/services/mail_client.py
  - backend/app/services/session.py
  - backend/app/services/user.py
  - backend/migrations/versions/0001_create_users.py
  - backend/migrations/versions/0002_create_sessions.py
  - backend/migrations/versions/0003_create_password_resets.py
  - docker-compose.yml
  - frontend/nginx.conf
  - frontend/src/App.tsx
  - frontend/src/pages/ForgotPasswordPage.tsx
  - frontend/src/pages/LoginPage.tsx
  - frontend/src/pages/ProfilePage.tsx
  - frontend/src/pages/RegisterPage.tsx
  - frontend/src/pages/ResetPasswordPage.tsx
  - frontend/src/pages/SessionsPage.tsx
  - scripts/smoke.py
covered_digest: "v4:sha256:6262c618c1f473d7142644d521a67bb0728d20e240f32cf50898d76d4e9d061b"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: human_needed
  previous_score: 5/5
  gaps_closed:
    - "Six human_needed items (fresh-clone render, wireframe match, Mailpit click-through, two-browser Sessions and Change password, D-03 browser close, Docker gateway IP): 01-UAT.md status complete, 6 of 6 passed on 2026-11-29"
  gaps_remaining: []
  regressions: []
---

# Phase 1: Runnable Stack and Accounts Verification Report

**Phase Goal:** A reviewer runs `docker compose up` on a fresh clone and can register, sign in and out, reset a password through the mail catcher, change a password and see their active sessions
**Verified:** 2026-11-29
**Status:** passed
**Re-verification:** Yes. Replaces the 2026-11-27 report (human_needed). Files it covered changed in Phases 2 and 5; every must-have was re-checked against HEAD 75a1b37.

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Fresh clone, no .env: `docker compose up` builds, starts, sign-in page opens | VERIFIED | `.env` is git-ignored and untracked (`git ls-files .env` empty, `git check-ignore .env` hit); `docker compose --env-file /dev/null config -q` exits 0; every compose variable has a `${VAR:-default}`. Running stack (compose project chat-p5) is healthy: db, mailpit, backend healthy, web up on :8081. UAT test 1 (fresh clone in Chrome) pass. |
| 2 | Wireframe screens; register with email, password, 3-32 char username; taken email/username refused in any case; username immutable; only hash in DB | VERIFIED | Smoke OK against the live stack. Backend tests green (see below). Pages Login, Register, Forgot, Reset present and routed in `App.tsx`. No route updates username or email (`users.py` has GET /me, POST /me/password). Argon2id hash stored (smoke and `test_api/test_auth.py`). DB CHECK and unique constraints covered by `test_migrations_match_models`. UAT test 2 pass. |
| 3 | Sign in; Keep me signed in persists, unchecked ends on close; sign out ends only current session; no inactivity logout; failed sign-ins rate limited | VERIFIED | Smoke: sixth wrong password returns 429 with integer Retry-After. `test_resolving_a_session_writes_nothing` and `test_logout_ends_only_the_current_session` pass (re-run: 30 passed across the four named test files). `SessionService.logout` still deletes one row only; later-phase edit adds `hub.close_session` after commit and does not widen the delete. UAT test 5 pass. |
| 4 | Reset mail via mail catcher link, once, expires, signs out every session; reset rate limited; change password keeps other sessions | VERIFIED | Smoke: second browser signed out after reset, old password refused, new accepted, fourth reset request 429. `AuthService.confirm_reset` still sets hash, `delete_by_user` sessions and reset tokens, commits; Phase 2 added `hub.close_user(..., 4401)` after commit only. `test_concurrent_consume_lets_exactly_one_through` passes. Change password lives in `ProfilePage.tsx` (moved by 02-04, reachable from the AppLayout profile menu), posts to `/api/v1/users/me/password` with the "Passwords do not match" and 8-character guards. UAT tests 3 and 4 pass. |
| 5 | Sessions screen lists active sessions with browser and IP, current marked | VERIFIED | `SessionsPage.tsx` renders browser, IP, signed-in, expires, "Current session"; `GET /api/v1/sessions/` unchanged in shape; Phase 2 added a per-row Log out button (`DELETE /sessions/{id}`, scoped to `user_id`, 404 otherwise) without removing any Phase 1 column. UAT test 4 and 6 pass. |

**Score:** 5/5 truths verified; 0 behavior-unverified.

### Changes since the last report (regression check)

| File | Change | Effect on Phase 1 truths |
|------|--------|--------------------------|
| `backend/app/services/session.py` | logout closes sockets after commit; `end_session` added | Additive; logout still single-row |
| `backend/app/services/auth.py` | closes user sockets after reset commit | Additive, after commit |
| `backend/app/api/v1/endpoints/sessions.py`, `repositories/user_session.py` | DELETE by id, `get_for_user` | Additive, owner-scoped |
| `backend/app/api/dependencies.py`, `core/config.py`, `schemas/user.py` | path-type aliases, presence/upload settings, `UserRef` | Unrelated additions; reset and rate-limit settings untouched |
| `docker-compose.yml`, `frontend/nginx.conf` | uploads volume, ws ping flags, `/ws` location, 21m body cap on /api/ | /api/ and /mailpit/ proxying and X-Forwarded-For overwrite intact |
| `frontend/src/App.tsx`, `ChangePasswordPage.tsx` removed | Chat routes; Change password merged into Profile | Feature still reachable and wired; ROADMAP Phase 2 SC1 specifies the Profile menu |
| `frontend/src/pages/SessionsPage.tsx` | Log out per row | Additive |

### Required Artifacts and Key Links

| Artifact / link | Status | Details |
|-----------------|--------|---------|
| `docker-compose.yml`, backend and frontend Dockerfiles, `nginx.conf` | VERIFIED | Config parses with no env file; /api/, /ws, /mailpit/ proxied; compose project healthy |
| Auth, sessions, users endpoints, services, repositories, models, migrations 0001-0003 | VERIFIED | Wired via api_router; `alembic upgrade head` runs in the backend command before uvicorn |
| `core/rate_limit.py`, `core/security.py`, `services/mail_client.py` | VERIFIED | Smoke exercises login and reset limits and live mail delivery |
| Frontend pages Login, Register, Forgot, Reset, Sessions, Profile (Change password) | VERIFIED | Routed in `App.tsx`; guarded by RequireAuth and guest layout |
| `scripts/smoke.py` | VERIFIED | Run against http://localhost:8081: SMOKE OK |
| reset confirm to sessions (`delete_by_user`) | WIRED | Smoke: second browser signed out |
| `/mailpit/` to mailpit:8025 | WIRED | Smoke reads reset mail through nginx |
| `current_user` to sessions table (expiry filter, no write) | WIRED | `test_resolving_a_session_writes_nothing` |

### Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| `SessionsPage` | `sessions.data.items` | GET /api/v1/sessions/ then `sessions` table query | Yes | FLOWING |
| `ForgotPasswordPage` | `inbox_url` | `settings.bundled_inbox_url` | Yes | FLOWING |
| `ProfilePage` change password | POST /users/me/password | `user_service` then password hash update | Yes (smoke: new password accepted) | FLOWING |

### Behavioral Spot-Checks and Test Evidence

| Check | Result | Status |
|-------|--------|--------|
| `python3 scripts/smoke.py http://localhost:8081` | SMOKE OK | PASS |
| `uv run pytest -q tests/test_services/test_session.py tests/test_api/test_auth.py tests/test_repositories/test_password_reset.py tests/test_migrations.py` | 30 passed | PASS |
| Orchestrator full runs (this worktree) | backend 569 passed, ruff and mypy clean; frontend 357 passed, biome clean, vite build ok | PASS |
| `docker compose --env-file /dev/null config -q` | exit 0 | PASS |

### Probe Execution

No `scripts/*/tests/probe-*.sh` exist and no plan declares one. The declared runnable check is `scripts/smoke.py`, run above.

### Requirements Coverage

All 16 requirement IDs in ROADMAP Phase 1 appear in at least one PLAN frontmatter and are checked and marked Complete in REQUIREMENTS.md. No orphans (AUTH-10 and AUTH-11 map to Phase 8, SESS-02 to Phase 2).

| Requirement | Source Plans | Status | Evidence |
|-------------|--------------|--------|----------|
| DEPL-01 | 01, 02, 10, 13 | SATISFIED | Compose config valid without env, stack healthy, smoke OK, UAT 1 |
| DEPL-03 | 09, 10 | SATISFIED | Smoke reads reset mail in Mailpit via /mailpit/; UAT 3 |
| AUTH-01 | 03, 12, 13 | SATISFIED | Smoke register 201, no verification step |
| AUTH-02 | 03, 11 | SATISFIED | Case-insensitive 409 in smoke; DB CHECK and unique constraints |
| AUTH-03 | 03, 11 | SATISFIED | Pattern CHECK, no update route |
| AUTH-04 | 04, 05 | SATISFIED | Smoke sign-in |
| AUTH-05 | 04, 05 | SATISFIED | Cookie Max-Age vs session cookie; UAT 5 |
| AUTH-06 | 05, 14 | SATISFIED | `test_logout_ends_only_the_current_session` |
| AUTH-07 | 10, 15 | SATISFIED | Smoke reset flow, single use; UAT 3 |
| AUTH-08 | 06, 08 | SATISFIED | Smoke change password, other session stays; UAT 4 |
| AUTH-09 | 03, 12 | SATISFIED | Argon2id hash only |
| AUTH-12 | 07, 15 | SATISFIED | Smoke 429 on sixth login and fourth reset request |
| SESS-01 | 06, 08 | SATISFIED | Sessions list; UAT 4, 6 |
| SESS-03 | 04, 14 | SATISFIED | `test_resolving_a_session_writes_nothing` |
| SESS-04 | 06, 08, 15 | SATISFIED | Reset ends all sessions; change keeps them (smoke) |
| UI-01 | 03, 05, 10, 13 | SATISFIED | Appendix B labels; UAT 2 |

### Anti-Patterns Found

Grep for TBD, FIXME, XXX, TODO, HACK, PLACEHOLDER over every implementation file in the fingerprint: no matches. No blockers. Open items weighed: 01-REVIEW.md lists ten Info findings (IN-01 to IN-10), none touches a success criterion; 01-SECURITY.md is verified with threats_open 0; 01-VALIDATION.md is still status draft (Nyquist validate-phase not run), advisory only.

### Human Verification Required

None open. The six items from the previous report were driven in Chrome against a fresh clone and judged by the user: 01-UAT.md, 6 of 6 passed, 2026-11-29.

### Gaps Summary

No gaps. Every roadmap success criterion and requirement ID holds at HEAD 75a1b37 after the Phase 2 and Phase 5 edits to shared files; edits are additive and the Phase 1 behaviors (single-row logout, reset ends all sessions, read-only session resolve, rate limits) are intact and test- and smoke-confirmed.

---

_Verified: 2026-11-29_
_Verifier: Claude (gsd-verifier)_
