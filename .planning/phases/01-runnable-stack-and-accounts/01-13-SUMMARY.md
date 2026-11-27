---
phase: 01-runnable-stack-and-accounts
plan: 13
subsystem: infra
tags: [docker-compose, nginx, vite, react, openapi-fetch, tanstack-query]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: POST /api/v1/auth/register endpoint (plan 12), db and backend compose services
provides:
  - web compose service serving the built SPA with nginx, the only published port (WEB_PORT, default 8080)
  - nginx /api/ proxy that overwrites X-Forwarded-For with the socket address
  - SPA shell (main, App, routes) and typed openapi-fetch client
  - Register screen posting through nginx to the register endpoint
affects: [01-03, 01-05, 01-09, frontend, deployment]

actuals:
  tokens: 2800
  tasks: 1
  commits: 1
plan_head_before: 608c0610254dd51dc301d530a36f4e829e223840
plan_head_after: 8aa18c85a8c6a34b97522b6f56f17309aa20e192

tech-stack:
  added: []
  patterns: [multi-stage node build into nginx, same-origin typed client with baseUrl empty, generated schema.d.ts committed]

key-files:
  created:
    - frontend/Dockerfile
    - frontend/.dockerignore
    - frontend/nginx.conf
    - frontend/index.html
    - frontend/vite.config.ts
    - frontend/tsconfig.json
    - frontend/src/main.tsx
    - frontend/src/App.tsx
    - frontend/src/index.css
    - frontend/src/api/client.ts
    - frontend/src/api/schema.d.ts
    - frontend/src/pages/RegisterPage.tsx
  modified:
    - docker-compose.yml

key-decisions:
  - "Host port is WEB_PORT with default 8080; web is the only service publishing a port"
  - "nginx sets X-Forwarded-For to $remote_addr (overwrite), never the appending variable"

patterns-established:
  - "Web depends_on backend service_healthy so nginx finds its upstream at start"

requirements-completed: [DEPL-01, AUTH-01, UI-01]

duration: 2 min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 13: Register through nginx and the SPA Summary

**`docker compose up` now serves the SPA and proxies /api/ through nginx, so the Register form at /register stores an account in PostgreSQL through the plan 12 endpoint.**

## Performance

- **Duration:** 2 min
- **Tasks:** 1
- **Files modified:** 13

## Accomplishments
- `web` compose service (node 24 build, nginx 1.30) is the only published port; db and backend stay on the compose network.
- nginx overwrites X-Forwarded-For with `$remote_addr`; the appending variable is absent.
- Register form with Email, Username, Password, Confirm password and Create account, wired by TanStack mutation to a typed openapi-fetch client; server `detail` shown as plain text.
- Verified from the repository root with no .env: compose build and start healthy, register through port 8080 returned 201 with the username and the users row exists, the served bundle contains "Create account".

## Task Commits

1. **Task 1: A visitor registers on /register through nginx and the SPA** - `8aa18c8` (feat)

## Files Created/Modified
- `docker-compose.yml` - adds the web service and WEB_PORT
- `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf` - build and serve the SPA, proxy /api/
- `frontend/index.html`, `vite.config.ts`, `tsconfig.json`, `src/index.css` - Vite, Tailwind and TypeScript setup
- `frontend/src/main.tsx`, `App.tsx` - providers and the /register route
- `frontend/src/api/client.ts`, `schema.d.ts` - typed client and generated paths
- `frontend/src/pages/RegisterPage.tsx` - Register screen

## Decisions Made
None beyond the plan: WEB_PORT default 8080, X-Forwarded-For overwrite.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
Register submit has no client-side validation and success shows a plain message; plan 03 adds the registration rules and plan 05 replaces the success behaviour.

## Threat Flags
None.

## Next Phase Readiness
Plans 03 and 05 can extend the Register screen and routes; plan 09 adds the /mailpit/ location to nginx.conf.

## Self-Check: PASSED
- Created files exist, commit 8aa18c8 is on the branch, both automated checks print 1, acceptance greps print 1 and 0, published-port set is ['web'].

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*
