---
phase: 02-realtime-room-chat
plan: 04
subsystem: ui
tags: [react, radix-ui, dropdown-menu, tailwind-v4, theme, routing]
requires:
  - phase: 02-realtime-room-chat
    provides: radix-ui 1.8.1 pinned and approved in plan 01
provides:
  - classic top menu (ChatLogo, Public Rooms, Private Rooms, Contacts, Sessions, Profile dropdown, Sign out)
  - /profile page holding the change-password form
  - /private-rooms and /contacts placeholder routes
  - Tailwind v4 @theme tokens (font, 14/13 px sizes, accent, panel, line)
affects: [02-10, 02-11, 02-13, 02-14, public-rooms, sidebar, contacts]
actuals:
  tokens: 2960
  tasks: 2
  commits: 2
plan_head_before: e9747f3a834cbd58c96991c6068cd49e944de691
plan_head_after: fdcfaa47a0b2c979ce3cde93220370f2799f9a3e
tech-stack:
  added: []
  patterns:
    - "Radix DropdownMenu tested in jsdom with fireEvent.pointerDown"
    - "Theme tokens defined once in index.css and consumed as bg-panel, border-line, text-accent"
key-files:
  created:
    - frontend/src/pages/PlaceholderPage.tsx
  modified:
    - frontend/src/components/AppLayout.tsx
    - frontend/src/App.tsx
    - frontend/src/App.test.tsx
    - frontend/src/index.css
    - frontend/biome.json
    - frontend/src/pages/ProfilePage.tsx
    - frontend/src/pages/ProfilePage.test.tsx
key-decisions:
  - "Top menu stays inline in AppLayout (one call site); AppLayout body is a flex row with a centre column ready for the sidebar and right panel"
  - "Biome css.parser.tailwindDirectives enabled so @theme passes lint"
requirements-completed: [UI-02, UI-08]
duration: 2 min
completed: 2026-11-28
status: complete
coverage:
  - id: D1
    description: "Header reads ChatLogo, Public Rooms, Private Rooms, Contacts, Sessions, Profile ▼, Sign out in DOM order"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/App.test.tsx#lists the menu labels in order"
        status: pass
    human_judgment: false
  - id: D2
    description: "Profile ▼ dropdown shows the username and Change password, which opens /profile with the form"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/App.test.tsx#opens the Profile page through the dropdown"
        status: pass
    human_judgment: false
  - id: D3
    description: "/private-rooms and /contacts show one placeholder line; the old password route falls to the catch-all"
    requirement: UI-02
    verification:
      - kind: unit
        ref: "frontend/src/App.test.tsx#shows the placeholder line at %s"
        status: pass
      - kind: unit
        ref: "frontend/src/App.test.tsx#sends the removed password path to the home screen"
        status: pass
    human_judgment: false
  - id: D4
    description: "Flat classic look: tokens defined once with @theme, no shadows, avatars, cards or bubbles"
    requirement: UI-08
    verification:
      - kind: other
        ref: "npm --prefix frontend run build; generated CSS contains bg-panel, border-line, text-accent, --color-accent"
        status: pass
    human_judgment: true
    rationale: "Whether the result reads as a classic chat look is a visual judgment; the verifier checks it at end of phase"
---

# Phase 2 Plan 04: Top Menu, Profile Page and Theme Tokens Summary

**Classic top menu with a Radix Profile dropdown leading to a /profile page that holds the moved change-password form, two placeholder routes, and the flat blue-accent theme defined once with Tailwind v4 @theme.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-28T02:13Z
- **Completed:** 2026-11-28T02:15Z
- **Tasks:** 2
- **Files modified:** 10 (one created, two renamed)

## Accomplishments
- AppLayout renders the seven exact menu labels in order; "Profile ▼" opens a Radix DropdownMenu with the signed-in username and "Change password".
- ProfilePage (heading "Profile", section "Change password") replaces ChangePasswordPage by rename; the /change-password route and header links are gone.
- PlaceholderPage serves /private-rooms and /contacts; /public-rooms stays on the catch-all until plan 11.
- Theme tokens defined once in index.css; the menu bar uses `border-line`, `text-accent`, `bg-panel`.
- Sign-out keeps `dropOtherUsersData` and the `["me"]` cache reset (T-02-12).

## Task Commits

1. **Task 1: Top menu, Profile dropdown, Profile page and placeholder routes** - `fa67ce9` (feat)
2. **Task 2: Classic-look tokens and menu tests in rendered output** - `fdcfaa4` (feat)

**Plan metadata:** committed with this summary (docs)

## Files Created/Modified
- `frontend/src/components/AppLayout.tsx` - top menu, Profile dropdown, sign out, page frame with centre column
- `frontend/src/App.tsx` - /profile, /private-rooms, /contacts routes; /change-password removed
- `frontend/src/pages/ProfilePage.tsx` and `ProfilePage.test.tsx` - renamed from ChangePasswordPage, heading and section added
- `frontend/src/pages/PlaceholderPage.tsx` - one-line page taking `text`
- `frontend/src/index.css` - @theme tokens and body base rule
- `frontend/src/App.test.tsx` - label order, dropdown flow, placeholders, removed path
- `frontend/biome.json` - Tailwind directive parsing

## Decisions Made
- Top menu inline in AppLayout (one call site); the body row is ready for the sidebar (plan 10) and right panel (plan 14).
- Biome CSS parser option `tailwindDirectives` turned on instead of excluding index.css from lint.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Biome could not parse @theme**
- **Found during:** Task 2
- **Issue:** `biome check` failed on index.css with "Tailwind-specific syntax is disabled", so the plan's lint verify could not pass.
- **Fix:** Added `"css": { "parser": { "tailwindDirectives": true } }` to frontend/biome.json.
- **Files modified:** frontend/biome.json
- **Verification:** `npm --prefix frontend run lint` exits 0
- **Committed in:** fdcfaa4

**2. [Process - TDD RED not observable] Task 2 behaviors already held**
- **Found during:** Task 2
- **Issue:** Task 1 had already built the menu, dropdown and routes, so the new App tests passed on first run; no RED state existed.
- **Fix:** Proved the tests falsifiable by mutation (K020): swapping Contacts and Sessions failed "lists the menu labels in order"; pointing the item at "/" failed "opens the Profile page through the dropdown". Both reverted. Tests and tokens went in one commit.
- **Files modified:** none beyond the plan
- **Committed in:** fdcfaa4

---

**Total deviations:** 1 auto-fixed (1 blocking) plus 1 process note
**Impact on plan:** No scope change.

## Issues Encountered
None. `npm ci` printed an allowScripts warning for fsevents (optional macOS dependency), unrelated to this plan.

## Known Stubs
None. The two placeholder pages are planned placeholders (D-22) that Phases 6 and 7 replace.

## Threat Flags
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Menu links to /public-rooms resolve to the catch-all until plan 11 adds the route.
- AppLayout body row accepts the sidebar and right panel columns.

## TDD Gate Compliance
Task 2 carried `tdd="true"` but its behaviors were already implemented by Task 1, so no failing-test commit exists; see the deviation above for the mutation proof.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*

## Self-Check: PASSED
