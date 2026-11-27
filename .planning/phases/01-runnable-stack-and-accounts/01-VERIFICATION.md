---
phase: 01-runnable-stack-and-accounts
verified: 2026-11-27T14:27:00Z
status: human_needed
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
  - frontend/src/pages/ChangePasswordPage.tsx
  - frontend/src/pages/ForgotPasswordPage.tsx
  - frontend/src/pages/LoginPage.tsx
  - frontend/src/pages/RegisterPage.tsx
  - frontend/src/pages/ResetPasswordPage.tsx
  - frontend/src/pages/SessionsPage.tsx
  - scripts/smoke.py
covered_digest: "v4:sha256:5bf3702ca0d65cd8fe8e2c107bc47851902633fc45092e9f5e729a01f66f757c"
behavior_unverified: 0
overrides_applied: 0
human_verification:
  - test: "Fresh-clone first impression. In an empty directory run git clone of the repository, then docker compose up with no .env file, then open http://localhost:8080"
    expected: "Images build, all four containers become healthy, the Sign in page renders with the logo header, Sign in and Register links, Email, Password, Keep me signed in (checked), Sign in button and Forgot password? link"
    why_human: "The verifier built the committed tree (git archive, docker compose build) and ran the stack from the working tree, but did not look at a rendered page in a browser or do a real git clone from GitHub"
  - test: "Compare Sign in, Register and Forgot password screens with Appendix B of .planning/reference/requirements-v4.txt"
    expected: "Same fields, labels and buttons as the wireframes: Register has Email, Username, Password, Confirm password, Create account; Forgot password has Enter your email to reset password and Send reset link. Typing Alice in Username shows alice"
    why_human: "Visual fidelity to a wireframe cannot be checked by grep or curl; no UI-SPEC exists and the ui-phase skill was not run"
  - test: "Mailpit click-through. Register a user, sign out, click Forgot password?, enter the email, click Open the mail inbox, open the message in Mailpit, click the link"
    expected: "Inbox opens at /mailpit/ in the same origin with the message listed; the link opens Set a new password; the new password is accepted, the page goes to Sign in with a confirmation notice; opening the same link again says Reset link is invalid or has expired"
    why_human: "Mailpit web UI (WebSocket, CSP, link rendering) and the SPA reading the token from the URL fragment need a real browser"
  - test: "Two-browser Sessions and Change password check. Sign in as one user in browser A (Keep me signed in checked) and browser B (a different browser or a private window). In B open Change password and change it. Reload A. Open Sessions in A"
    expected: "A stays signed in after B changed the password. Sessions lists two rows with browser and OS label, IP address, Signed in time and Expires time; the A row shows Current session. Then request a reset from a third tab and finish it: both A and B are sent to Sign in with the Your session has ended notice on next navigation"
    why_human: "Cookie handling between two real browsers and the 401 redirect behaviour are not covered by the jsdom component tests or the urllib smoke script"
  - test: "Keep me signed in unchecked, D-03. In a browser without session restore (not Chrome with Continue where you left off) sign in with the box unchecked, quit the browser completely, reopen, open http://localhost:8080. Repeat with the box checked"
    expected: "Unchecked: asked to sign in again. Checked: still signed in. The server-side cookie has no Max-Age when unchecked (verified by smoke) and Max-Age 2592000 when checked (verified), so only browser behaviour is left"
    why_human: "Closing and reopening a browser cannot be automated here, and D-03 accepts that session-restore browsers keep the cookie"
  - test: "Check the IP shown on the Sessions screen from a real browser on the reviewer machine"
    expected: "An address is shown. On Docker Desktop it is the VM gateway (the verifier saw 192.168.65.1 for every request), not the host LAN address; confirm that is acceptable for SESS-01 IP details"
    why_human: "Whether a Docker gateway address counts as IP details for a reviewer is a product judgement"
---

# Phase 1: Runnable Stack and Accounts Verification Report

**Phase Goal:** A reviewer runs `docker compose up` on a fresh clone and can register, sign in and out, reset a password through the mail catcher, change a password and see their active sessions
**Verified:** 2026-11-27T14:27:00Z
**Status:** human_needed
**Re-verification:** No, initial verification. Code verified at HEAD 112590b (after the eleven fix(01) review commits), not as the SUMMARYs describe it.

## Goal Achievement

### Observable Truths (ROADMAP success criteria)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | On a fresh clone with no .env, docker compose up builds and starts the application and the sign-in page opens | VERIFIED (browser render is a human item) | `git archive HEAD` into a scratch directory then `docker compose config -q` and `docker compose build` both succeed (committed tree is self-sufficient; .env is git-ignored and nothing reads it). The working tree was rebuilt with `docker compose up -d --build --wait`: db, mailpit, backend, web all healthy. `curl http://localhost:8080/login` returns 200 text/html from nginx; `/mailpit/` returns 200; unauthenticated `/api/v1/users/me` returns 401. Every compose variable has a default (`${WEB_PORT:-8080}`, `${PUBLIC_URL:-...}`, empty SMTP vars treated as unset by `env_ignore_empty`). |
| 2 | Sign in, Register and Forgot password follow the wireframes (confirm-password on Register); register with email, password, 3-32 char username; taken email or username refused in any case; username immutable; DB holds only a password hash | VERIFIED (visual fidelity is a human item) | Labels in RegisterPage, LoginPage and ForgotPasswordPage match Appendix B text (Email, Username, Password, Confirm password, Create account, Keep me signed in, Forgot password?, Enter your email to reset password, Send reset link). Live API: `ADMIN` reserved 422, `ab` 422 username_format, 5-char password 422, `notanemail` 422, `V1@B.test` / `Verif_One` registers 201 and is stored as `v1@b.test` / `verif_one` (D-07, D-09 special-use domain, D-10). Smoke: duplicate email in upper case 409, duplicate username in upper case 409. DB row shows `$argon2id$` hash only. DB CHECK constraints `ck_users_email_lower`, `ck_users_username_format`, unique constraints `uq_users_email`, `uq_users_username`. No route updates username or email (users router has only GET /me and POST /me/password). |
| 3 | Sign in with email and password; Keep me signed in persists across browser restart, unchecked ends on close; sign out ends only the current session; never logged out for inactivity; repeated wrong passwords rate limited | VERIFIED (browser close/reopen is a human item) | Smoke: cookie for keep=true has Max-Age=2592000, HttpOnly, SameSite=lax; keep=false has no Max-Age or Expires. DB: session rows expire 30 days / 1 day after creation (D-01, D-02). `SessionService.resolve` only reads and `test_resolving_a_session_writes_nothing` passes, so there is no sliding expiry or last-active write (D-05, SESS-03). `test_logout_ends_only_the_current_session` passes. Smoke: five wrong passwords return 401 and the sixth returns 429 with an integer Retry-After. Per-IP limit (100 per 15 minutes), 503 refusal at queue 64 with refund of the attempt, and 429 tests all pass. |
| 4 | Forgot-password mails a link opened from the mail catcher inbox; link sets the password once, then expires, and signs out every session; reset requests rate limited; signed-in user changes password with the current one and other sessions stay | VERIFIED (Mailpit UI click-through is a human item) | Smoke against the rebuilt stack: reset request returns 202 with `{"inbox_url":"/mailpit/"}`; mail arrives in Mailpit with a `reset-password#token=...` link; confirm returns 204; second confirm returns 404 "Reset link is invalid or has expired"; both browsers then get 401; old password refused and new accepted; fourth reset request for one email returns 429. Code: token stored as SHA-256 digest, `DELETE ... RETURNING` consumes it atomically (`test_concurrent_consume_lets_exactly_one_through` passes), expiry from `PASSWORD_RESET_HOURS=1`, `delete_by_user` on sessions inside confirm (SESS-04). Change password: wrong current 403, correct 204, other session still 200 (smoke). Real SMTP: `inbox_url` is null when `SMTP_HOST` differs from `mailpit` (tested), mail client reads `SMTP_*` settings. |
| 5 | Sessions screen lists active sessions with browser and IP details, current marked | VERIFIED (two-browser look is a human item) | `GET /api/v1/sessions/` returns two items with exactly one `is_current` (smoke); `SessionsPage.tsx` renders Browser, IP address, Signed in, Expires and "Current session" from that response; expired and other users' sessions omitted (tests). Browser label comes from ua-parser at sign-in. |

**Score:** 5/5 truths verified by automated evidence; 0 present-but-behavior-unverified. The remaining browser-only checks are listed under Human Verification Required, so the overall status is human_needed.

### Locked Decisions D-01 to D-10 at HEAD

| Decision | Holds | Evidence |
|----------|-------|----------|
| D-01 30 days fixed | Yes | `SESSION_REMEMBER_DAYS=30`; DB lifetime 30 days; no extension code path |
| D-02 24 h fixed, session cookie | Yes | `SESSION_SHORT_HOURS=24`; DB lifetime 1 day; cookie max_age None |
| D-03 accepted limit | Not testable | Human item 5 |
| D-04 1 hour, once | Yes | `PASSWORD_RESET_HOURS=1`; single-use test and smoke |
| D-05 columns, no last active | Yes | SessionsPage columns; `UserSession` has no last-active column; resolve writes nothing |
| D-06 server-side rows, opaque cookie | Yes | `sessions` table with `token_hash`; token never stored (test) |
| D-07 lowercase client and server | Yes | RegisterPage lowercases on change; `UserCreate` validator lowercases before pattern and reserved checks; live ADMIN refused. After CR-01 fix the read schema `UserBase` no longer re-validates, `test_me_returns_a_reserved_username` covers it |
| D-08 min 8 characters, three flows | Yes | One `Password` type (min 8, max 128) used by UserCreate, PasswordChange.new_password, PasswordResetConfirm; forms mirror with a literal 8 (IN-06) |
| D-09 special-use domains | Yes | a@b.test registered live; tests for .test, .local, localhost |
| D-10 reserved names incl. admin | Yes | 13 names, case-insensitive; live ADMIN refused |

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| docker-compose.yml, backend/Dockerfile, frontend/Dockerfile, frontend/nginx.conf | VERIFIED | Build from clean archive; nginx proxies /api/ and /mailpit/, overwrites X-Forwarded-For with `$remote_addr` (smoke proves a forged header is ignored) |
| backend auth, sessions, users endpoints, services, repositories, models, migrations 0001-0003 | VERIFIED | Substantive, wired through api_router; `test_migrations_match_models` passes; app ran `alembic upgrade head` on start |
| backend/app/core/rate_limit.py, security.py | VERIFIED | Sliding window with 10,000 key cap and refund; hash concurrency 4 and queue 64 with 503 |
| backend/app/services/mail_client.py | VERIFIED | aiosmtplib, MailUnavailable mapped to a logged warning in the background task |
| Frontend pages (Login, Register, Forgot, Reset, Sessions, Change password), layouts, useMe, useLogin | VERIFIED | Routes wired in App.tsx; guards; cache dropped on sign-in and sign-out; 401 sends to /login?session=ended |
| scripts/smoke.py | VERIFIED | Ran against the rebuilt stack: SMOKE OK, 34 steps |

### Key Link Verification

| From | To | Status | Details |
|------|----|--------|---------|
| Browser to /api/ | nginx to backend:8000 | WIRED | Live requests succeed through :8080 |
| /mailpit/ | nginx to mailpit:8025 | WIRED | 200 through :8080; smoke reads the mail through it |
| endpoints to services to repositories | layered calls | WIRED | auth.py, sessions.py, users.py each call a service; no DB queries in endpoints |
| current_user to sessions table | cookie digest lookup, expiry filter | WIRED | `get_active_by_token_hash`; expired-session tests pass |
| reset request to Mailpit | BackgroundTasks to issue_reset_token to mail_client | WIRED | Mail seen in Mailpit by smoke |
| reset confirm to sessions | delete_by_user in same transaction | WIRED | Both smoke browsers got 401 |
| Register page to login | useLogin after register, falls back to /login?registered=1 | WIRED | RegisterPage.tsx |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| SessionsPage | sessions.data.items | GET /api/v1/sessions/ then DB query on `sessions` | Yes (smoke shows 2 rows with label, ip, times) | FLOWING |
| HomePage | me.username | GET /api/v1/users/me then `current_user` | Yes | FLOWING |
| ForgotPasswordPage | request.data.inbox_url | settings.bundled_inbox_url | Yes, "/mailpit/" live | FLOWING |

### Behavioral Spot-Checks and Test Evidence

| Check | Command | Result | Status |
|-------|---------|--------|--------|
| Backend tests | `uv run pytest -q` in backend/ | 133 passed (2 deprecation warnings from alembic config) | PASS |
| Backend lint | `uv run ruff check .` | All checks passed | PASS |
| Backend types | `uv run mypy app` | no issues in 37 source files | PASS |
| Frontend tests | `npm --prefix frontend test` | 7 files, 44 tests passed | PASS |
| Frontend lint | `npm --prefix frontend run lint` | biome: 30 files, no fixes | PASS |
| Frontend build | `npm --prefix frontend run build` | tsc and vite build ok | PASS |
| Rebuilt stack | `docker compose up -d --build --wait` | all services healthy | PASS |
| End to end | `python3 scripts/smoke.py` | SMOKE OK | PASS |
| Registration rules live | curl against :8080 | reserved, format, length, email shape 422; special-use email 201 | PASS |

### Probe Execution

No `scripts/*/tests/probe-*.sh` exist and no plan declares one. The declared runnable check is `scripts/smoke.py`, run above (SMOKE OK).

### Requirements Coverage

All 16 IDs are claimed by at least one PLAN frontmatter and marked Complete in REQUIREMENTS.md; no Phase 1 requirement is orphaned (AUTH-10, AUTH-11 map to Phase 8, SESS-02 to Phase 2).

| Requirement | Source Plans | Status | Evidence |
|-------------|--------------|--------|----------|
| DEPL-01 | 01, 02, 10, 13 | SATISFIED | Clean archive builds; stack healthy; smoke OK |
| DEPL-03 | 09, 10 | SATISFIED | Mail in Mailpit through /mailpit/; SMTP_* settings and inbox_url null for real SMTP (tests) |
| AUTH-01 | 03, 12, 13 | SATISFIED | Register 201, no verification mail |
| AUTH-02 | 03, 11 | SATISFIED | 409 for upper-case duplicates; DB unique and lower-case CHECK |
| AUTH-03 | 03, 11 | SATISFIED | Pattern, DB CHECK, no update route |
| AUTH-04 | 04, 05 | SATISFIED | Login 200 and cookie set |
| AUTH-05 | 04, 05 | SATISFIED (browser restart human item) | Cookie Max-Age or none; checkbox default checked |
| AUTH-06 | 05, 14 | SATISFIED | Logout deletes only the current row (test) |
| AUTH-07 | 10, 15 | SATISFIED | Smoke reset flow |
| AUTH-08 | 06, 08 | SATISFIED | 403 on wrong current, 204, other session alive |
| AUTH-09 | 03, 12 | SATISFIED | argon2id hash in DB |
| AUTH-12 | 07, 15 | SATISFIED | 429 at sixth login and fourth reset request; per-IP caps tested |
| SESS-01 | 06, 08 | SATISFIED | Sessions list |
| SESS-03 | 04, 14 | SATISFIED | No sliding expiry, read writes nothing |
| SESS-04 | 06, 08, 15 | SATISFIED | Reset ends all sessions; change keeps them |
| UI-01 | 03, 05, 10, 13 | SATISFIED in text, visual match is a human item | Labels match Appendix B |

### Anti-Patterns Found

None blocking. Grep for TBD, FIXME, XXX, TODO, HACK, PLACEHOLDER, console.log and print( in backend/app, frontend/src, scripts, compose and nginx finds only the two `print` calls in scripts/smoke.py, which is the script's output. No stubs, no empty handlers, no hard-coded empty data reaching render.

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| backend/app/services/auth.py | login | Per-IP limits count every request, not only failures; shared by all clients behind one Docker NAT address (open review IN-08) | Info | A reviewer who registers more than 20 accounts or signs in more than 100 times within 15 minutes gets 429; limits cannot be changed from compose (settings exist but compose does not pass them). A backend restart clears them (in-memory) |
| backend/app/services/auth.py | register | A 503 refusal from a full hash queue does not refund the register stamp (the login path does) | Info | Negligible at 300 users |
| backend/app/core/security.py | 3 | HTTPException raised from core (open review IN-09) | Info | Style only |
| frontend pages | n/a | Magic number 8, duplicated form markup (IN-06); sign-out failure is silent (IN-07) | Info | No effect on goal |

### Known Open Items Weighed

- 01-REVIEW.md: 10 open Info findings (IN-01 to IN-10), none touches a success criterion. Warning and Critical findings (CR-01, WR-01 to WR-07) are recorded as fixed; I confirmed each fix is present at HEAD in the diff from e6afd35 and covered by a passing test. The last fix commit fab17e2 (refund on 503) has not been re-reviewed; I read it and the refund logic is correct (`refund` pops the newest stamp for the key; under concurrent logins for the same key it could pop another request's stamp, which only loosens a limit by one).
- 01-SECURITY.md (threats_open 0) predates the fix commits. The fixes only add limits and reduce leakage, so no new threat is evident, but the audit was not re-run.
- 01-VALIDATION.md is still status draft, nyquist_compliant false. The Nyquist validate-phase step was not run. Test coverage was checked directly instead (133 backend and 44 frontend tests, plus smoke).
- WINDOWS.md lists four open unrun-verify items (ids 1 to 4). They are the same checks as human items 1 to 4 above; they remain open until a person runs them.
- No UI-SPEC exists; wireframe fidelity is therefore judged only by labels and field order.
- The stack from HEAD is left running at http://localhost:8080 with the verifier's smoke and probe users in the database.

### Human Verification Required

See the `human_verification` list in the frontmatter (six items): fresh-clone first impression, wireframe comparison, Mailpit click-through, two-browser Sessions and Change password check, unchecked Keep me signed in without session restore (D-03), and the Docker gateway IP shown on Sessions.

### Gaps Summary

No gaps. Every roadmap success criterion and every requirement ID is backed by code at HEAD, a passing automated suite, and a live smoke run against a stack rebuilt from HEAD. The phase is not marked passed only because the project's own browser-based checks (WINDOWS.md items 1 to 4, D-03) have never been run by a person.

---

_Verified: 2026-11-27T14:27:00Z_
_Verifier: Claude (gsd-verifier)_
