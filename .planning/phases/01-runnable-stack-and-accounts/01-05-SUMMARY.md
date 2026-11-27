---
phase: 01-runnable-stack-and-accounts
plan: 05
subsystem: frontend-auth
tags: [react, react-router, tanstack-query, openapi-fetch, vitest]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: register page and SPA scaffold (plan 03), login, logout and GET /users/me (plans 04, 14)
provides:
  - Sign in screen per Appendix B with Keep me signed in checked by default
  - guest header, home screen "Signed in as {username}", Sign out
  - route guards for guests and signed-in users
  - 401 handler that reloads to /login?session=ended with a notice
  - sign-in straight after registration
affects: [01-10, phase-02-top-menu]

actuals:
  tokens: 9000
  tasks: 2
  commits: 2
plan_head_before: 918bbde9b587f5a20ed371dd450f2ca373a0c58d
plan_head_after: ac7abb0e6524de5f121795fa32ce31c3ffa4f793

tech-stack:
  added: []
  patterns:
    - "me query (key [\"me\"], null for a guest) is the single source of auth state; guards and layouts read it"
    - "openapi-fetch onResponse middleware turns a 401 on non-identity calls into a full reload to /login?session=ended"
    - "useLogin mutation shared by LoginPage and RegisterPage sets the me cache and navigates to /"

key-files:
  created:
    - frontend/src/auth/useMe.ts
    - frontend/src/auth/useLogin.ts
    - frontend/src/components/GuestLayout.tsx
    - frontend/src/components/AppLayout.tsx
    - frontend/src/pages/LoginPage.tsx
    - frontend/src/pages/HomePage.tsx
    - frontend/src/test-utils.tsx
    - frontend/src/pages/LoginPage.test.tsx
    - frontend/src/App.test.tsx
  modified:
    - frontend/src/api/client.ts
    - frontend/src/api/schema.d.ts
    - frontend/src/pages/RegisterPage.tsx
    - frontend/src/pages/RegisterPage.test.tsx
    - frontend/src/App.tsx

key-decisions:
  - "Login mutation lives in a shared useLogin hook because LoginPage and RegisterPage both need it (K008: two call sites)"
  - "RegisterPage chains register then login inside one mutation so the button stays disabled through both requests"
  - "Shared test helpers (jsonResponse, renderAt, sentRequest) in src/test-utils.tsx replace the per-file copies"

requirements-completed: [AUTH-04, AUTH-05, AUTH-06, UI-01]

coverage:
  - id: D1
    description: "Sign in screen with Email, Password, Keep me signed in (checked by default), Sign in button and Forgot password? link"
    requirement: UI-01
    verification:
      - kind: unit
        ref: "frontend/src/pages/LoginPage.test.tsx#renders the Appendix B fields with the keep box checked"
        status: pass
    human_judgment: false
  - id: D2
    description: "keep_signed_in is sent true by default and false when unchecked"
    requirement: AUTH-05
    verification:
      - kind: unit
        ref: "frontend/src/pages/LoginPage.test.tsx#sends keep_signed_in false when the box is unchecked"
        status: pass
    human_judgment: false
  - id: D3
    description: "Registering signs the user in with keep_signed_in true and lands on the home screen"
    requirement: AUTH-04
    verification:
      - kind: unit
        ref: "frontend/src/pages/RegisterPage.test.tsx#signs the new user in with keep_signed_in true after the 201"
        status: pass
    human_judgment: false
  - id: D4
    description: "Guest at / goes to Sign in; signed-in user at /login or /register goes to home; Sign out returns to Sign in"
    requirement: AUTH-06
    verification:
      - kind: unit
        ref: "frontend/src/App.test.tsx"
        status: pass
    human_judgment: false
  - id: D5
    description: "Unchecked Keep me signed in ends the login when the browser is quit; checked keeps it"
    requirement: AUTH-05
    verification: []
    human_judgment: true
    rationale: "Session-cookie behaviour on browser quit cannot be observed from jsdom or curl; the Set-Cookie header was checked (no Max-Age when unchecked)"
  - id: D6
    description: "A 401 on any call except sign-in and the identity check reloads to /login?session=ended; 403, 404 and 429 do not"
    requirement: AUTH-06
    verification: []
    human_judgment: true
    rationale: "window.location.assign is not implemented in jsdom; no automated test covers the middleware"

duration: 4min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 05: Sign in, home and route guards Summary

**Sign in screen per Appendix B with a default-checked Keep me signed in box, a home screen with Sign out, me-query route guards, a 401-to-/login?session=ended middleware, and sign-in right after registration**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-27T12:47:59Z
- **Completed:** 2026-11-27T12:51:30Z
- **Tasks:** 2
- **Files modified:** 14

## Accomplishments
- Sign in screen with the exact Appendix B labels, guest header with Sign in and Register links
- Home screen "Signed in as {username}" with a Sign out button that ends the current session and returns to /login
- Guards: guests go to /login, signed-in users leave /login and /register for /
- Registration signs the user in (keep_signed_in true) and lands on /
- 401 middleware excluding sign-in and the identity check; 403, 404 and 429 stay form errors
- 21 frontend tests green; every new behaviour test was mutation-checked (checkbox default, keep_signed_in body, pending disable, notice, both guards, sign-out cache reset, register keep flag)
- Stack rebuilt (docker compose up -d --build --wait); register, login with keep_signed_in false and /users/me checked through nginx: Set-Cookie is HttpOnly, SameSite=lax, no Max-Age

## Task Commits

1. **Task 1: Sign in, home, sign out and route guards in the SPA** - `a7e35b0` (feat)
2. **Task 2: Component tests for sign-in, sign-in after register, and route guards** - `ac7abb0` (test)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `frontend/src/api/client.ts` - 401 middleware
- `frontend/src/api/schema.d.ts` - regenerated, now has login, logout and users/me
- `frontend/src/auth/useMe.ts` - current-user query, null for a guest
- `frontend/src/auth/useLogin.ts` - shared sign-in mutation
- `frontend/src/components/GuestLayout.tsx`, `AppLayout.tsx` - guest header, signed-in header with Sign out
- `frontend/src/pages/LoginPage.tsx`, `HomePage.tsx` - screens
- `frontend/src/pages/RegisterPage.tsx` - signs in after the 201, Account created text removed
- `frontend/src/App.tsx` - routes and the two local guards
- `frontend/src/test-utils.tsx` - shared test helpers
- `frontend/src/pages/LoginPage.test.tsx`, `RegisterPage.test.tsx`, `App.test.tsx` - tests

## Decisions Made
- Extracted `useLogin` and `test-utils.tsx` because each has two or more call sites (K008); both are outside the plan's file list.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Shared hook and test helper files added**
- **Found during:** Task 1 and Task 2
- **Issue:** Sign-in after register would duplicate the login call, cache update and navigation in two pages; three test files would each copy jsonResponse and the render wrapper
- **Fix:** Added `frontend/src/auth/useLogin.ts` and `frontend/src/test-utils.tsx`
- **Files modified:** the two new files, RegisterPage.test.tsx
- **Committed in:** a7e35b0, ac7abb0

**2. [Plan note] Task 2 marked tdd but the implementation landed in Task 1**
- A fresh RED was not possible; K020 was satisfied by mutating each covered behaviour and watching its test fail, then restoring.

---

**Total deviations:** 1 auto-fixed (1 blocking/structure), 1 note
**Impact on plan:** No scope change.

## Issues Encountered
None

## Known Stubs
- `frontend/src/pages/LoginPage.tsx`: Forgot password? links to /forgot-password, which the catch-all sends to / until plan 10 adds the screen (stated in the plan)

## Threat Flags
None. Grep gate for localStorage, sessionStorage and dangerouslySetInnerHTML in frontend/src prints 0.

## User Setup Required
None - no external service configuration required.

## Human check pending
Task 1 human-check (cookie lifetime on browser quit, checked vs unchecked) is left for end-of-phase verification. The dev database now holds one throwaway user created by the curl check.

## Next Phase Readiness
Plan 10 adds /forgot-password. Phase 2 replaces the header with the full top menu.

## Self-Check: PASSED
