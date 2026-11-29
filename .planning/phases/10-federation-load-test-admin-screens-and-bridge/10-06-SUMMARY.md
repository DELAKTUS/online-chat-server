---
phase: 10-federation-load-test-admin-screens-and-bridge
plan: 06
subsystem: ui
tags: [react, radix-tabs, tanstack-query, admin, xmpp]

requires:
  - phase: 10-federation-load-test-admin-screens-and-bridge
    provides: GET /api/v1/admin/xmpp/connections and /federation, users.is_admin (plans 03, 05)
provides:
  - /admin page with Connection dashboard and Federation traffic info/statistics tabs
  - Admin top-menu link for the site admin
  - generated API types for is_admin and the admin endpoints
affects: [10-08 README, 10-09 verification]

actuals:
  tokens: 5092
  tasks: 2
  commits: 4
plan_head_before: f72c4cc57b61f3fa17806a89134f57f4441f56ef
plan_head_after: 8b8678da2a59669edae1a959f2d6354061983df3

tech-stack:
  added: []
  patterns:
    - "Per-tab useQuery inside Radix Tabs.Content so only the visible tab polls (refetchInterval 5000, retry false)"
    - "Failed refetch keeps query.data and shows a role=alert banner over it"

key-files:
  created:
    - frontend/src/pages/AdminPage.tsx
    - frontend/src/pages/AdminPage.test.tsx
  modified:
    - frontend/src/api/schema.d.ts
    - frontend/src/App.tsx
    - frontend/src/components/AppLayout.tsx
    - frontend/src/components/AppLayout.test.tsx

key-decisions:
  - "AdminPage returns null while /users/me is unresolved and Not allowed for non-admins, so tab queries need no enabled flag and no admin request is ever sent for non-admins"
  - "Connected for is formatted inline as h:mm:ss (single use, no helper)"

requirements-completed: [XMPP-08, XMPP-09]

duration: 3 min
completed: 2026-11-30
status: complete

coverage:
  - id: D1
    description: "Admin item in the top menu before Sign out, only for the site admin"
    requirement: XMPP-08
    verification:
      - kind: unit
        ref: "frontend/src/components/AppLayout.test.tsx#AppLayout Admin link"
        status: pass
    human_judgment: false
  - id: D2
    description: "/admin shows Not allowed to non-admins without sending an admin request"
    requirement: XMPP-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/AdminPage.test.tsx#AdminPage access"
        status: pass
    human_judgment: false
  - id: D3
    description: "Connection dashboard: connected clients table, server-to-server links, empty state, resources rendered as text"
    requirement: XMPP-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/AdminPage.test.tsx#AdminPage Connection dashboard"
        status: pass
    human_judgment: false
  - id: D4
    description: "Federation traffic info/statistics table per remote domain with s2s connection counts and empty state"
    requirement: XMPP-09
    verification:
      - kind: unit
        ref: "frontend/src/pages/AdminPage.test.tsx#AdminPage Federation traffic info/statistics"
        status: pass
    human_judgment: false
  - id: D5
    description: "5 second refresh with Jabber server unavailable banner over the last data"
    requirement: XMPP-08
    verification:
      - kind: unit
        ref: "frontend/src/pages/AdminPage.test.tsx#AdminPage refresh"
        status: pass
    human_judgment: false
  - id: D6
    description: "Admin screens look and read right against the live stack as admin@chat.test"
    verification: []
    human_judgment: true
    rationale: "Live ejabberd data and visual layout are checked in UAT"
---

# Phase 10 Plan 06: Admin Screens Summary

**Site admin gets an Admin menu item and an /admin page with Radix tabs for the Jabber connection dashboard and per-domain federation statistics, polled every 5 seconds with a banner over the last data when ejabberd is down.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-29T20:42:55Z
- **Completed:** 2026-11-29T20:45:30Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Admin link rendered only when `/users/me` says `is_admin`; `/admin` route inside the AppLayout route.
- Non-admins see Not allowed and no `/api/v1/admin/` request is sent.
- Connection dashboard: Connected clients (N), JID/Resource/IP address/Connection (TLS or Plain)/Connected for (h:mm:ss), Server-to-server links; empty state No Jabber clients connected.
- Federation statistics: two-row header (Messages in / Messages out over All time, Last hour, Last 5 minutes), one row per domain, s2s connection count line; empty state No federation traffic yet.
- `refetchInterval: 5000` per tab; a 503 refresh shows the Jabber server unavailable alert over the retained rows and the next success removes it.

## Task Commits

1. **Task 1: Admin menu item, /admin route and Not allowed page** - `1a625a7` (test), `ecf7b5b` (feat)
2. **Task 2: Both tabs live data, 5 s refresh, banner** - `7b4b236` (test), `8b8678d` (feat)

## Files Created/Modified
- `frontend/src/pages/AdminPage.tsx` - page, two tab components, banner
- `frontend/src/pages/AdminPage.test.tsx` - access, dashboard, statistics, refresh tests
- `frontend/src/components/AppLayout.tsx` - Admin link
- `frontend/src/components/AppLayout.test.tsx` - Admin link tests, `is_admin` in the fixture
- `frontend/src/App.tsx` - `/admin` route
- `frontend/src/api/schema.d.ts` - regenerated

## Decisions Made
- AdminPage waits for `/users/me` (cached after RequireAuth) instead of an `enabled` flag on each query.
- TLS/Plain, h:mm:ss and empty-state texts as fixed in the plan.

## Deviations from Plan

None - plan executed exactly as written.

## TDD Gate Compliance

RED evidence: Task 1 AppLayout Admin-link test failed on its assertion (link not found) and AdminPage tests failed to import the missing module; Task 2 seven of nine AdminPage tests failed on assertions against the empty tab contents. GREEN commits follow each RED commit.

## Issues Encountered

None.

## Known Stubs

None.

## Threat Flags

None. T-10-14 mitigated: JIDs, resources and IPs render as React text; `dangerouslySetInnerHTML` count is 0 and a test feeds `<b>evil</b>` as a resource.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
Admin screens ready for UAT against the running stack; README plan can reference the Admin menu item.

## Self-Check: PASSED

- Files present: AdminPage.tsx, AdminPage.test.tsx, schema.d.ts diff, App.tsx, AppLayout.tsx
- Commits 1a625a7, ecf7b5b, 7b4b236, 8b8678d are ancestors of HEAD
- `npm --prefix frontend test` (549 passed), `lint` and `build` pass
