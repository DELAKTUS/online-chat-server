---
phase: 01-runnable-stack-and-accounts
plan: 10
subsystem: frontend
tags: [react, password-reset, mailpit, smoke-test, docker-compose]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: Sign in and Register screens, API client (plan 08); reset endpoints with inbox_url (plan 15)
provides:
  - Forgot password screen at /forgot-password (Appendix B) with a conditional inbox link
  - Reset password screen at /reset-password reading the token from the URL fragment
  - Sign in notice for reset=done
  - scripts/smoke.py, a stdlib reviewer-path check against a running stack
  - A recorded clean-clone run of docker compose up plus the smoke script
affects: [phase-08-readme, verify-work]

actuals:
  tokens: 10070
  tasks: 2
  commits: 3
plan_head_before: da76c7df87bb71784d2b29b279f8fa0913e34d6c
plan_head_after: 80f7a33bf72a46c413b4900036dc8878d88a845c

tech-stack:
  added: []
  patterns:
    - "a 404 from the confirm call is a returned outcome ('invalid'), not a thrown error, so the page swaps the form for the invalid-link message"
    - "inbox link is a plain anchor, not a router Link, because nginx serves /mailpit/"

key-files:
  created:
    - frontend/src/pages/ForgotPasswordPage.tsx
    - frontend/src/pages/ResetPasswordPage.tsx
    - frontend/src/pages/ForgotPasswordPage.test.tsx
    - frontend/src/pages/ResetPasswordPage.test.tsx
    - scripts/smoke.py
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/pages/LoginPage.tsx
    - frontend/src/pages/LoginPage.test.tsx
    - frontend/src/App.tsx

key-decisions:
  - "Forgot-password confirmation links the inbox only when the response's inbox_url is a string"
  - "/forgot-password and /reset-password sit inside GuestLayout but outside the guest-only guard, so a signed-in user opening a mailed link still reaches the form"
  - "Smoke script reads the reset mail via GET /mailpit/api/v1/messages then GET /mailpit/api/v1/message/{ID} (field Text)"

requirements-completed: [DEPL-01, DEPL-03, AUTH-07, UI-01]

duration: 5 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 10: Forgot and Reset Password Screens, Reviewer Smoke Run Summary

**Forgot password and Reset password screens (fragment token, single-use link, invalid-link path) plus a stdlib smoke script that walks the whole reviewer path green on a fresh clone with no .env.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-11-27T13:45:03Z
- **Completed:** 2026-11-27T13:50:00Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments

- Forgot password follows Appendix B (heading, "Enter your email to reset password", "Send reset link"); after a 202 it shows the generic sentence and an "Open the mail inbox" anchor only when inbox_url is a string.
- Reset password reads the token once from the fragment, validates length and match, posts to password-reset/confirm, and on 204 lands on Sign in with "Password changed. Sign in with your new password."; a 404 or a missing token shows "Reset link is invalid or has expired" with "Request a new link" and never triggers the 401 sign-out redirect.
- All Appendix B labels are present in the built bundle (verify loop printed no "missing label").
- scripts/smoke.py (stdlib only, `python3 -I scripts/smoke.py [BASE_URL]`) covers 34 checks: register, duplicate refusals in other case, 30-day HttpOnly SameSite=lax cookie versus session cookie, sessions list with one current and a forged X-Forwarded-For ignored, change password, reset mail from Mailpit, single-use confirm, all sessions ended, both rate limits.

## Clean-clone run

- **Tested commit:** `80f7a33bf72a46c413b4900036dc8878d88a845c` (clean working tree, no .env in the clone)
- **`docker compose up -d --wait` wall clock:** 13 s (Docker layer cache shared with the working tree; a reviewer's first run on an empty cache is slower and unmeasured, RESEARCH.md Open Question 3)
- **Mailpit single-message path confirmed with curl:** `GET /mailpit/api/v1/message/{ID}` returns JSON with a `Text` field holding the link; list is `GET /mailpit/api/v1/messages` (`messages[].To[].Address`)
- **Smoke output:** every step printed `ok` and the run ended with `SMOKE OK`, exit 0. The clone's stack and volume were removed afterwards.

## Task Commits

1. **Task 1 RED: failing tests** - `ca8f1e3` (test)
2. **Task 1 GREEN: forgot and reset password screens** - `9a77579` (feat)
3. **Task 2: smoke script** - `80f7a33` (feat)

**Plan metadata:** committed with this SUMMARY (docs: complete plan)

## Files Created/Modified

- `frontend/src/pages/ForgotPasswordPage.tsx` - request form and confirmation with conditional inbox link
- `frontend/src/pages/ResetPasswordPage.tsx` - set-new-password form reading the fragment token
- `frontend/src/pages/LoginPage.tsx` - reset=done notice
- `frontend/src/App.tsx` - two routes inside GuestLayout, outside the guest-only guard
- `frontend/src/api/schema.d.ts` - regenerated with the password-reset endpoints
- `frontend/src/pages/*.test.tsx` - 11 new vitest cases
- `scripts/smoke.py` - reviewer-path smoke check

## Decisions Made

See key-decisions. No departures from the plan's design.

## Deviations from Plan

**1. [Acceptance criterion] `grep -c 'reset=done' frontend/src/pages/LoginPage.tsx` prints 0, not at least 1**
- **Found during:** Task 1
- **Issue:** LoginPage reads the flag as `params.get("reset") === "done"`, so the literal string `reset=done` appears only in ResetPasswordPage (`navigate("/login?reset=done")`) and the tests.
- **Fix:** none; the behaviour the criterion targets is covered by the LoginPage test "shows the password-changed notice from the URL" and by the Reset page test that lands on Sign in with the notice. Contorting the code to satisfy a literal grep would add noise.
- **Files modified:** none

**2. [TDD gate] RED evidence is the vitest console, not a classifier record**
- **Found during:** Task 1 (tdd="true")
- **Issue:** Tests imported modules that did not exist yet, which is a load failure rather than a valid RED.
- **Fix:** the RED commit includes two empty-render stub pages so the 11 new tests failed on their own assertions (labels, text, links not found), then the GREEN commit implements them. `gsd_run check tdd-red-evidence` was not run.
- **Commit:** ca8f1e3, 9a77579

**3. [Lint] hook call inside a useState initializer**
- **Found during:** Task 1, biome useHookAtTopLevel
- **Fix:** read `useLocation().hash` at the top of the component, then derive the token in the initializer.

---

**Total deviations:** 3 (1 criterion literal, 1 TDD evidence form, 1 self-fixed lint error)
**Impact on plan:** none on behaviour or scope.

## Issues Encountered

None. Backend suite (118 passed), frontend suite (39 passed), biome and tsc build all green after the changes.

## Human checks not run

The plan's three `<human-check>` items (click through Mailpit and the mailed link; compare Sign in, Register and Forgot password with Appendix B; first-impression click-through on a fresh clone) need a browser and are left to the end-of-phase verifier. The working-tree stack is running again on http://localhost:8080 for them.

## Known Stubs

None.

## Threat Flags

None. The /mailpit/ exposure and fragment token were already in the plan's threat model (T-01-31, T-01-32).

## Next Phase Readiness

Phase 1 plans are complete once this lands; the phase is ready for verification. Phase 8 README should state the published port exposes the Mailpit inbox (T-01-31).

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*

## Self-Check: PASSED

- FOUND: frontend/src/pages/ForgotPasswordPage.tsx, frontend/src/pages/ResetPasswordPage.tsx, frontend/src/pages/ForgotPasswordPage.test.tsx, frontend/src/pages/ResetPasswordPage.test.tsx, scripts/smoke.py
- FOUND commits: ca8f1e3, 9a77579, 80f7a33
