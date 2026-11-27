---
phase: "1"
slug: "runnable-stack-and-accounts"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-11-27"
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (throwaway `postgres:18-alpine`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1. Stack: stdlib `scripts/smoke.py` |
| **Config file** | `backend/pyproject.toml` `[tool.pytest.ini_options]` (plan 01); `frontend/vite.config.ts` `test` block and `frontend/src/test-setup.ts` (plan 03) |
| **Quick run command** | `uv --directory backend run pytest -x -q` ; `npm --prefix frontend test` |
| **Full suite command** | `uv --directory backend run pytest -q && uv --directory backend run ruff check . && uv --directory backend run mypy app && npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |
| **Estimated runtime** | ~90 seconds (backend container start dominates); clean-clone smoke several minutes (image builds) |

---

## Sampling Rate

- **After every task commit:** Run the task's own `<automated>` command (backend commands include ruff and mypy; frontend commands include lint and build where the task changes app code)
- **After every plan wave:** Run `uv --directory backend run pytest -q` and `npm --prefix frontend test`
- **Before `/gsd-verify-work`:** Full suite green and the plan 10 clean-clone smoke prints `SMOKE OK`
- **Max feedback latency:** 120 seconds for unit, API and component checks; the stack runs (plans 02, 09 and 13) and the clean-clone run (plan 10) exceed it because they build images

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 01-01-01 | 01 | 1 | DEPL-01 | T-01-SC / T-01-01 | Lockfiles resolved without running package code; `.env` ignored | static | `uv --directory backend lock --locked` + node lockfile pin check | ❌ W0 (task creates manifests) | ⬜ pending |
| 01-01-02 | 01 | 1 | DEPL-01 | T-01-SC | Human approves package names before any install | manual (blocking-human) | — | n/a | ⬜ pending |
| 01-02-01 | 02 | 2 | DEPL-01 | T-01-03 / T-01-SC | No service publishes a port; empty variables fall back to defaults | e2e tracer (stack) | `docker compose up -d --build --wait` then `psql` `to_regclass('public.users')` prints users; ruff + mypy | ❌ W0 | ⬜ pending |
| 01-11-01 | 11 | 3 | AUTH-02, AUTH-03 | T-01-05 | Migration matches the model, CHECK names included | migration drift | `uv --directory backend run pytest -x -q tests/test_migrations.py` | ❌ W0 | ⬜ pending |
| 01-11-02 | 11 | 3 | AUTH-02, AUTH-03 | T-01-05 | Database refuses upper-case emails and malformed usernames | repository | `uv --directory backend run pytest -x -q tests/test_repositories/test_user.py tests/test_migrations.py` | ❌ W0 | ⬜ pending |
| 01-12-01 | 12 | 4 | AUTH-01, AUTH-09 | T-01-04 | No password field in responses; Argon2id at rest | api | `uv --directory backend run pytest -x -q tests/test_api/test_auth.py` then full `pytest -q` | ❌ W0 | ⬜ pending |
| 01-13-01 | 13 | 5 | DEPL-01, AUTH-01, UI-01 | T-01-02 / T-01-35 | X-Forwarded-For overwritten; only `web` publishes a port | e2e (stack) | `docker compose up -d --build --wait` then `curl` POST `/api/v1/auth/register` and bundle grep for "Create account" | ❌ W0 | ⬜ pending |
| 01-03-01 | 03 | 6 | AUTH-01, AUTH-02, AUTH-03, AUTH-09 | T-01-06 / T-01-07 / T-01-08 / T-01-34 | Reserved names refused; case-insensitive uniqueness; password length bounded; special-use email relaxation confined to the app's Email type (plain validate_email and EmailStr still refuse .test) | schema + api | `uv --directory backend run pytest -x -q tests/test_schemas/test_user.py tests/test_api/test_auth.py` | ❌ W0 | ⬜ pending |
| 01-03-02 | 03 | 6 | UI-01 | T-01-10 | Server text rendered as text | component | `npm --prefix frontend test -- src/pages/RegisterPage.test.tsx` | ❌ W0 | ⬜ pending |
| 01-04-01 | 04 | 7 | AUTH-04, AUTH-05, SESS-03 | T-01-11 / T-01-12 / T-01-13 | HttpOnly SameSite=Lax cookie; digest at rest; one 401 message | api | `uv --directory backend run pytest -x -q tests/test_api/test_auth.py` | ❌ W0 | ⬜ pending |
| 01-14-01 | 14 | 8 | AUTH-06, SESS-03 | T-01-14 / T-01-15 | Expired sessions refused; no writes on read | api + service | `uv --directory backend run pytest -x -q tests/test_api/test_auth.py tests/test_api/test_users.py tests/test_services/test_session.py` | ❌ W0 | ⬜ pending |
| 01-05-01 | 05 | 9 | AUTH-04, AUTH-05, AUTH-06, UI-01 | T-01-16 / T-01-17 | No web storage, no raw HTML in `frontend/src` | build + human-check | `npm --prefix frontend run gen:api` + lint + build | ❌ W0 | ⬜ pending |
| 01-05-02 | 05 | 9 | UI-01, AUTH-05 | — | N/A | component | `npm --prefix frontend test -- src/pages/LoginPage.test.tsx src/pages/RegisterPage.test.tsx src/App.test.tsx` | ❌ W0 | ⬜ pending |
| 01-06-01 | 06 | 9 | SESS-01 | T-01-18 | Only the caller's sessions listed; no digest exposed | api | `uv --directory backend run pytest -x -q tests/test_api/test_sessions.py` | ❌ W0 | ⬜ pending |
| 01-06-02 | 06 | 9 | AUTH-08, SESS-04 | T-01-19 | Current password required; 403, never 401 | api | `uv --directory backend run pytest -x -q tests/test_api/test_users.py tests/test_api/test_sessions.py` | ❌ W0 | ⬜ pending |
| 01-07-01 | 07 | 9 | AUTH-12 | T-01-22 | Limiter memory bounded | unit | `uv --directory backend run pytest -x -q tests/test_core/test_rate_limit.py` | ❌ W0 | ⬜ pending |
| 01-07-02 | 07 | 9 | AUTH-12 | T-01-20 / T-01-21 | Throttle per (IP, email), checked before hashing | api | `uv --directory backend run pytest -x -q tests/test_api/test_auth.py tests/test_core/test_rate_limit.py` | ❌ W0 | ⬜ pending |
| 01-08-01 | 08 | 10 | SESS-01, AUTH-08 | T-01-23 | Label rendered as text | build + human-check | `npm --prefix frontend run gen:api` + lint + build | ❌ W0 | ⬜ pending |
| 01-08-02 | 08 | 10 | SESS-01, AUTH-08, SESS-04 | — | 403 never signs the user out | component | `npm --prefix frontend test -- src/pages/SessionsPage.test.tsx src/pages/ChangePasswordPage.test.tsx` | ❌ W0 | ⬜ pending |
| 01-09-01 | 09 | 10 | DEPL-03 | T-01-30 | Default mail goes only to Mailpit | unit + stack | `uv --directory backend run pytest -x -q tests/test_services/test_mail_client.py` ; `curl` `/mailpit/` = 200 | ❌ W0 | ⬜ pending |
| 01-15-01 | 15 | 11 | AUTH-07, AUTH-12 | T-01-24 / T-01-26 / T-01-27 / T-01-29 | Same 202 and body for any email; digest only; link from PUBLIC_URL; request limit; inbox_url set only while mail goes to Mailpit | api | `uv --directory backend run pytest -x -q tests/test_api/test_password_reset.py` | ❌ W0 | ⬜ pending |
| 01-15-02 | 15 | 11 | AUTH-07, SESS-04 | T-01-25 / T-01-28 | Single use under concurrency; every session ended | api + repository | `uv --directory backend run pytest -x -q tests/test_api/test_password_reset.py tests/test_repositories/test_password_reset.py` then full `pytest -q` | ❌ W0 | ⬜ pending |
| 01-10-01 | 10 | 12 | UI-01, AUTH-07, DEPL-03 | — | N/A | component + bundle labels | `npm --prefix frontend test` + build + Appendix B label loop over `frontend/dist/assets` | ❌ W0 | ⬜ pending |
| 01-10-02 | 10 | 12 | DEPL-01 (whole reviewer path) | T-01-31 | Only a committed tree is tested; forged X-Forwarded-For ignored end to end | smoke (clean clone) | clean-tree check + clean clone + `docker compose up -d --wait` + `python3 -I scripts/smoke.py` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Greenfield phase: no test infrastructure exists at HEAD. Each piece is created by the plan task that first needs it, before any verify command depends on it:

- [ ] Framework install: `uv --directory backend sync --locked` — plan 02 Task 1; `npm --prefix frontend ci` — plan 13 Task 1; both after the plan 01 Task 2 approval
- [ ] `backend/tests/__init__.py`, `backend/tests/conftest.py` (container, savepoint `db`, `client`) — plan 11 Task 1; `backend/tests/test_repositories/__init__.py` — plan 11 Task 2; `backend/tests/test_api/__init__.py` — plan 12 Task 1
- [ ] `backend/tests/test_schemas/__init__.py` — plan 03 Task 1; `backend/tests/test_services/__init__.py` — plan 14 Task 1; `backend/tests/test_core/__init__.py` — plan 07 Task 1
- [ ] conftest fixtures `user` (plan 04 Task 1), `signed_in_client` (plan 14 Task 1), autouse fresh limiters (plan 07 Task 2, extended in plan 15 Task 1)
- [ ] `frontend/vite.config.ts` test block and `frontend/src/test-setup.ts` — plan 03 Task 2
- [ ] `scripts/smoke.py` — plan 10 Task 2

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Package names and lockfiles are legitimate | DEPL-01 | Supply-chain trust needs a human | Plan 01 Task 2 (blocking-human checkpoint) |
| "Keep me signed in" checked survives quitting the browser; unchecked does not (browser without session restore, D-03) | AUTH-05 | Browser cookie behaviour on quit | Plan 05 Task 1 human-check |
| Two browsers: Sessions marks each one's current row; a password change keeps the other signed in | SESS-01, SESS-04 | Two real browsers with separate cookie jars | Plan 08 Task 1 human-check |
| Reset link clicked in the Mailpit web UI works once, then shows the invalid-link message | AUTH-07, DEPL-03 | Real Mailpit UI and mail link | Plan 10 Task 1 human-check |
| Sign in, Register and Forgot password screens match Appendix B | UI-01 | Visual comparison | Plan 10 Task 1 human-check |
| Fresh-clone first impression in a clean browser profile | DEPL-01 | Reviewer experience | Plan 10 Task 2 human-check |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < {N}s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** {pending / approved YYYY-MM-DD}
