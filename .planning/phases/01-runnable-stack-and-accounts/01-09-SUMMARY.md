---
phase: 01-runnable-stack-and-accounts
plan: 09
subsystem: infra
tags: [mailpit, smtp, aiosmtplib, nginx, docker-compose]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: compose stack, nginx proxy, Settings, aiosmtplib dependency (plans 01, 07)
provides:
  - Mailpit service in compose, inbox at /mailpit/ on the one published port
  - SMTP_*, PUBLIC_URL and COOKIE_SECURE pass-through from compose to the backend
  - MailClient.send_reset and MailUnavailable, sending to mailpit:1025 unless SMTP_* variables say otherwise
affects: [01-15-password-reset, phase-08-readme]

actuals:
  tokens: 9000
  tasks: 1
  commits: 1
plan_head_before: e3d1b12dfe438880401dc075893960d2efc11448
plan_head_after: a1ca5d4bcab7cba08e0b37959f88690b0c973cf7

tech-stack:
  added: []
  patterns:
    - "outbound client class copies address and timeout from settings and raises a domain exception"
    - "compose passes optional variables as empty defaults; env_ignore_empty makes empty equal unset"

key-files:
  created:
    - backend/app/services/mail_client.py
    - backend/tests/test_services/test_mail_client.py
  modified:
    - docker-compose.yml
    - frontend/nginx.conf
    - backend/app/core/config.py

key-decisions:
  - "Mailpit UI served under /mailpit/ on the one published port; real SMTP is the same SMTP_* variables, no separate switch"
  - "Mailpit's built-in healthcheck reports healthy under MP_WEBROOT, so no compose healthcheck override"

requirements-completed: [DEPL-03]

duration: 8 min
completed: 2026-11-27
status: complete

commits: 1

coverage:
  - id: D1
    description: "Mailpit runs in compose and its inbox opens at /mailpit/ on the published port"
    requirement: DEPL-03
    verification:
      - kind: e2e
        ref: "docker compose up -d --build --wait; curl http://localhost:8080/mailpit/ returns 200; mailpit reports healthy"
        status: pass
    human_judgment: false
  - id: D2
    description: "With no SMTP variables mail goes to mailpit:1025; SMTP_* variables select another server; empty variables count as unset; no AUTH without credentials"
    requirement: DEPL-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_mail_client.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "A failed SMTP send raises MailUnavailable, not a raw SMTP or socket error"
    requirement: DEPL-03
    verification:
      - kind: unit
        ref: "backend/tests/test_services/test_mail_client.py#test_failed_send_surfaces_as_mail_unavailable"
        status: pass
    human_judgment: false
---

# Phase 1 Plan 09: Mailpit and Mail Client Summary

**Mailpit behind nginx at /mailpit/ plus an aiosmtplib MailClient that targets Mailpit by default and any SMTP server through SMTP_* variables alone**

## Performance

- **Duration:** 8 min
- **Tasks:** 1
- **Files modified:** 5

## Accomplishments
- `mailpit` service (axllent/mailpit:v1.34.0, `MP_WEBROOT=/mailpit/`), `web` waits for it healthy; nginx proxies `/mailpit/` with WebSocket upgrade headers
- Backend receives PUBLIC_URL (follows WEB_PORT), COOKIE_SECURE and SMTP_* from compose, each empty by default so Settings defaults apply
- `MailClient.send_reset` builds a text plus HTML message with an escaped anchor, and maps `SMTPException`/`OSError` to `MailUnavailable`
- Verified on the running stack: a send from the backend container lands in Mailpit's inbox, container env shows empty SMTP vars and defaults host `mailpit` port `1025`

## Task Commits

1. **Task 1: Mailpit in the stack and an async mail client** - `a1ca5d4` (feat)

## Files Created/Modified
- `docker-compose.yml` - mailpit service, backend environment pass-through, web depends on mailpit
- `frontend/nginx.conf` - `location /mailpit/`
- `backend/app/core/config.py` - PUBLIC_URL, SMTP_*, PASSWORD_RESET_HOURS settings
- `backend/app/services/mail_client.py` - MailClient, MailUnavailable, mail_client singleton
- `backend/tests/test_services/test_mail_client.py` - defaults, empty variable, override, failure mapping (aiosmtplib.send mocked)

## Decisions Made
- Mailpit's image healthcheck (`/mailpit readyz`) passes under `MP_WEBROOT`; the plan's fallback compose healthcheck was not needed.

## Deviations from Plan

None - plan executed exactly as written. The TDD RED/GREEN split was folded into the single task commit the plan specifies.

## Issues Encountered
None

## Known Stubs
None

## Threat Flags
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plan 15 can call `mail_client.send_reset` and read `PASSWORD_RESET_HOURS` and `PUBLIC_URL`; callers map `MailUnavailable` to a warning log or 503.
- Full backend suite: 100 passed.

## Self-Check: PASSED
- Files exist, commit `a1ca5d4` is in HEAD, pytest/ruff/mypy exit 0, /mailpit/ answers 200.
