# Phase 1: Runnable Stack and Accounts - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning

<domain>
## Phase Boundary

A reviewer runs `docker compose up` on a fresh clone with no `.env` file and gets a working application: register, sign in and out, reset a password through the mail catcher, change a password, and see a list of their active sessions. The phase covers DEPL-01, DEPL-03, AUTH-01 to AUTH-09, AUTH-12, SESS-01, SESS-03, SESS-04 and UI-01.

Not in this phase: logging out a selected session from the Sessions screen (SESS-02, Phase 2), the main chat layout and its top menu (Phase 2), account deletion (AUTH-10 and AUTH-11, Phase 8), demo data and the README (Phase 8), and everything Jabber (Phases 9 and 10).

</domain>

<decisions>
## Implementation Decisions

### Login lifetime
- **D-01:** With "Keep me signed in" checked, a login lasts 30 days from sign-in. The lifetime is fixed: use does not extend it, so no session is ever ended for inactivity (SESS-03).
- **D-02:** With the box unchecked, the browser gets a cookie that ends when the browser closes, and the server-side session ends 24 hours after sign-in, also fixed.
- **D-03:** Known limit, accepted: a browser set to restore the previous session (Chrome "Continue where you left off") also restores that cookie, so an unchecked login can survive a restart there. No workaround is built. Check the unchecked case in a browser without session restore.
- **D-04:** A password reset link is valid for 1 hour and works once (AUTH-07).
- **D-05:** Each row on the Sessions screen shows the browser and OS label, the IP address at sign-in, the sign-in time, the expiry time and a mark on the current session. There is no "last active" time, so a request never writes to the session row.
- **D-06:** Sessions stay server-side rows behind an opaque cookie. The user asked why JWT is not used. The reason given: the Sessions screen must list sessions and end one of them at once (SESS-01, SESS-02, SESS-04), which a stateless token cannot do without a server-side table. The user then answered the session questions on that basis, so the Key Decision in `.planning/PROJECT.md` stands.

### What sign-up accepts
- **D-07:** The username field lowercases the input while the user types ("Alice" becomes "alice" in the field), and the server lowercases the value again before it validates and stores it. "ALICE" is refused as taken when "alice" exists.
- **D-08:** A password must be at least 8 characters. There are no composition rules. The rule applies at registration, password change and password reset; the server enforces it and the forms mirror it.
- **D-09:** The email check accepts any `name@domain` shape, including special-use domains: `a@b.test` and `me@chat.local` must register. No verification mail is sent (AUTH-01), and reset mail reaches Mailpit whatever the domain. Research must confirm how the pinned `email-validator` behind Pydantic `EmailStr` treats such domains, because the project research reports that it refuses them.
- **D-10:** A short list of usernames is closed to self-registration: `admin`, `administrator`, `root`, `system`, `support`, `postmaster` and similar. `admin` must be on the list, so the name stays free for the site admin that Phase 10 creates from environment variables (XMPP-07).

### Carried forward (locked before this discussion)
- Server-side session rows behind an opaque HttpOnly SameSite=Lax cookie, in one backend process (`.planning/PROJECT.md` Key Decisions).
- "Keep me signed in" is checked by default (AUTH-05).
- Sign out ends only the current session (AUTH-06). A password reset logs out every session; a password change keeps the other sessions and asks for the current password (SESS-04, AUTH-08).
- A username is 3 to 32 characters from `a-z`, `0-9`, `.`, `_`, `-`, cannot be changed, and is unique regardless of letter case; so is the email (AUTH-02, AUTH-03).
- Reset mail goes to Mailpit by default and to real SMTP when its environment variables are set (DEPL-03).
- Backend code follows `.claude/rules/fastapi-service-architecture.md` and the `building-fastapi-services` skill. Where `.planning/research/` differs, the rule file wins.

### Claude's Discretion
- **Refusals and rate limits** (offered, not selected for discussion): whether forgot-password reveals that an email exists, the thresholds and windows for failed sign-ins and reset requests (AUTH-12), and what a blocked user sees. `.planning/research/PITFALLS.md` Pitfalls 21 and 29 give the research recommendation.
- **First screens and the reviewer path** (offered, not selected for discussion): where a user lands after registering, signing in and resetting a password while no chat screen exists; whether registration also signs the user in; where the Sessions list and Change password live before the Phase 2 top menu; which host port serves the application; how a reviewer finds the Mailpit inbox.
- The exact reserved-name list beyond the names in D-10, and the refusal message for a reserved name.
- The maximum password length, the wording of validation and error messages, and what the user sees when a login expires while the application is open.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.1 (accounts and authentication), §2.2.4 (active sessions), §3.5 (session behaviour), §5 (clarifications), §7 (submission rule) and Appendix B — the sign in, register and forgot-password wireframes that UI-01 follows
- `.planning/REQUIREMENTS.md` — DEPL-01, DEPL-03, AUTH-01 to AUTH-09, AUTH-12, SESS-01, SESS-03, SESS-04, UI-01, and the Out of Scope table
- `.planning/ROADMAP.md` — Phase 1 goal and its five success criteria
- `.planning/PROJECT.md` — Key Decisions and Constraints

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers, response and error contract, Auth, Config, Outbound calls, Tests and migrations
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates and checklists for endpoints, entities, migrations, settings and tests
- `AGENTS.md` — repository rules
- `.claude/CLAUDE.md` — pinned stack and versions

### Research
- `.planning/research/SUMMARY.md` — overall shape and the suggested foundation and auth phases
- `.planning/research/PITFALLS.md` — Pitfalls 1 (clean-clone failures), 15 (Jabber-safe identity), 20 (nginx proxy settings), 21 (reset links and mail catcher), 29 (auth hygiene)
- `.planning/research/ARCHITECTURE.md` — Pattern 7 (server-side sessions, cookie auth) and "Cross-cutting decisions that affect Phase 1"
- `.planning/research/FEATURES.md` — sections A (accounts and sessions) and H (delivery and reviewer experience)
- `.planning/research/STACK.md` — library choices and version compatibility

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None. The repository holds no application code: only agent rules, a hook under `.claude/hooks/` and the planning documents.

### Established Patterns
- `.claude/rules/fastapi-service-architecture.md` sets the backend shape before any code exists: every route depends on `current_user`, which resolves the session cookie through the `sessions` table; register, sign in, password reset and `/health` are the only routes without it; every environment variable is a typed `Settings` field whose default lets `docker compose up` work with no `.env` file; outbound mail is an async client class that raises a domain exception.
- `.claude/CLAUDE.md` pins the stack and versions for the backend, the frontend and the compose services.

### Integration Points
- This phase creates the compose stack, the backend and the frontend, so nothing existing is connected to.
- Later phases build on what this phase fixes: every later endpoint uses `current_user`; Phase 2 adds session logout that also closes open chat connections (SESS-02), on the session table defined here; Phase 9 uses the username as the Jabber address.

</code_context>

<specifics>
## Specific Ideas

- The sign in, register and forgot-password screens follow the Appendix B wireframes with their labels: "Sign in", "Register", "Email", "Username", "Password", "Confirm password", "Keep me signed in", "Forgot password?", "Create account", "Enter your email to reset password", "Send reset link".
- The numbers the user chose are exact: 30 days, 24 hours, 1 hour, 8 characters.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 1-Runnable Stack and Accounts*
*Context gathered: 2026-11-27*
