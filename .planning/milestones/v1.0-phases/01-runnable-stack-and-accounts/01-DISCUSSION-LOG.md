# Phase 1: Runnable Stack and Accounts - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 1-Runnable Stack and Accounts
**Areas discussed:** Login lifetime, What sign-up accepts

---

## Area selection

| Option | Description | Selected |
|--------|-------------|----------|
| Login lifetime | Lifetime of a "Keep me signed in" login, server-side end of an unchecked login, reset link validity | ✓ |
| What sign-up accepts | Username letter case, password minimum, odd email domains, reserved names | ✓ |
| Refusals and rate limits | Whether forgot-password reveals an email, limits for wrong passwords and reset requests, what a blocked user sees | |
| First screens, reviewer path | Landing after register, sign-in and reset; place of Sessions and Change password; host port; finding Mailpit | |

**User's choice:** Login lifetime, What sign-up accepts
**Notes:** The selection menu returned empty once and was dismissed twice, so the list was shown as plain text and the user replied "1, 2". The first question was also answered in plain text; the user then asked for menus again.

---

## Login lifetime

### With "Keep me signed in" checked, how long does the login last?

| Option | Description | Selected |
|--------|-------------|----------|
| 30 days from sign-in, fixed (recommended) | Never ended for inactivity, which matches SESS-03 to the letter; an active user signs in again once a month | ✓ |
| 30 days, sliding | Each visit extends it; a browser unused for 30 days is signed out, which is strictly a logout for inactivity | |
| 1 year from sign-in, fixed | Nobody sees it expire during the jam; dead rows stay in the Sessions list longer | |

**User's choice:** 30 days from sign-in, fixed

### With the box unchecked, when does the server-side session die?

| Option | Description | Selected |
|--------|-------------|----------|
| 24 hours, fixed (recommended) | Ghost rows leave the Sessions list within a day; a browser left open longer than a day signs in again | ✓ |
| Same 30 days | One lifetime, least code; a closed browser shows as an active session for up to 30 days | |
| 7 days, fixed | Middle ground | |

**User's choice:** 24 hours, fixed
**Notes:** Stated with the question as a known limit: Chrome with "Continue where you left off" restores session cookies.

### How long does a password reset link stay valid?

| Option | Description | Selected |
|--------|-------------|----------|
| 1 hour (recommended) | Long enough to find the mail in Mailpit, short enough to limit a leaked link | ✓ |
| 15 minutes | Tighter; a distracted reviewer must request a new link | |
| 24 hours | Most forgiving; a leaked link stays usable for a day | |

**User's choice:** 1 hour

### What does each row on the Sessions screen show?

| Option | Description | Selected |
|--------|-------------|----------|
| Browser, IP, signed in, expires (recommended) | Browser and OS label, IP at sign-in, sign-in time, expiry time, "current" mark; no write on later requests | ✓ |
| Also "last active" time | Shows which sessions are still in use; needs a throttled write on requests | |
| Browser and IP only | Exactly what SESS-01 names, plus the "current" mark | |

**User's choice:** Browser, IP, signed in, expires
**Notes:** The user first replied with a question: "why we not use JWT ?". Answer given: the Sessions screen must list sessions and end one at once (SESS-01, SESS-02, SESS-04); a stateless token needs a server-side table for that, which is a session table again; the decision is locked in PROJECT.md. The question was asked again and the user chose the recommended option.

---

## What sign-up accepts

### Someone types "Alice" as the username. What happens?

| Option | Description | Selected |
|--------|-------------|----------|
| Lowercase it in the field (recommended) | The field turns "Alice" into "alice" while typing and the server lowercases too; "ALICE" is refused as taken when "alice" exists | ✓ |
| Refuse with a message | "Use lowercase letters, digits, . _ -"; one more failed attempt for a reviewer | |
| Lowercase silently on the server | The form accepts "Alice"; the user later sees "alice" everywhere | |

**User's choice:** Lowercase it in the field

### What is the password rule at registration, change and reset?

| Option | Description | Selected |
|--------|-------------|----------|
| 8+ characters, nothing else (recommended) | Length only, no composition rules; checked on the server, mirrored in the form | ✓ |
| 6+ characters | Quicker for a reviewer typing throwaway passwords; weaker | |
| 8+ with a letter and a digit | Composition rule; more refusals, little real gain | |

**User's choice:** 8+ characters, nothing else

### How strict is the email check?

| Option | Description | Selected |
|--------|-------------|----------|
| Any name@domain shape (recommended) | a@b.test and me@chat.local pass; reviewers type throwaway addresses, and the project's own Jabber domains end in .test | ✓ |
| Standard validator rules | The stock email-validator refuses .test, .local and localhost domains | |

**User's choice:** Any name@domain shape

### Are some usernames closed to self-registration?

| Option | Description | Selected |
|--------|-------------|----------|
| Reserve a short list (recommended) | admin, administrator, root, system, support, postmaster and similar; keeps "admin" free for the site admin seeded in Phase 10 | ✓ |
| No reserved names | Anyone can register "admin"; the Phase 10 seed must cope with a taken name | |

**User's choice:** Reserve a short list

---

## Claude's Discretion

- Refusals and rate limits: offered as an area, not selected.
- First screens and the reviewer path: offered as an area, not selected.
- The exact reserved-name list and its refusal message.
- Maximum password length, message wording, and what the user sees when a login expires while the application is open.

## Deferred Ideas

None.
