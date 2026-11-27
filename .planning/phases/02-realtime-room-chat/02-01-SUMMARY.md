---
phase: 02-realtime-room-chat
plan: 01
subsystem: frontend-dependencies
tags: [npm, radix-ui, react-virtuoso, zustand, lockfile, supply-chain, decision]

requires:
  - phase: 01-runnable-stack-and-accounts
    provides: frontend/package.json and frontend/package-lock.json baseline
provides:
  - exact pins for radix-ui 1.8.1, react-virtuoso 4.18.24 and zustand 5.1.0 in frontend/package.json
  - lockfile resolved with --package-lock-only --ignore-scripts, nothing installed
  - recorded human package approval, so plan 04 may run npm ci
  - recorded D-08 choice owner-id-column, so plan 05 may create the rooms table
affects: [02-04, 02-05]

actuals:
  tokens: 19300
  tasks: 3
  commits: 1
plan_head_before: 9e4ff28afbc2e8edd4abfb9d8f34dd3a0f244ce0
plan_head_after: bcd0cc7bb996c8f9ec2cd91387a6c4afa5e90428
commits: 1

tech-stack:
  added: [radix-ui 1.8.1, react-virtuoso 4.18.24, zustand 5.1.0]
  patterns:
    - "Exact version pins, lockfile resolved without running package code"

key-files:
  created: []
  modified:
    - frontend/package.json
    - frontend/package-lock.json

key-decisions:
  - "Package approval: human answered Approved to the Task 2 blocking-human checkpoint; plan 04 may run npm ci from the committed lockfile"
  - "D-08 confirmed by the human as owner-id-column: rooms.owner_id NOT NULL plus composite foreign key to chat_members"

requirements-completed: [UI-02, UI-03, ROOM-01, ROOM-07]

coverage:
  - id: D1
    description: "radix-ui, react-virtuoso and zustand pinned exactly and locked without installing"
    requirement: "UI-02"
    verification:
      - kind: other
        ref: "node lockfile pin check on frontend/package.json and frontend/package-lock.json (prints lockfile pins OK)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Human confirmed the three package names, publishers and versions before any npm ci"
    verification: []
    human_judgment: true
    rationale: "Package legitimacy is a human trust decision; recorded as the human's answer, not machine-verified"
  - id: D3
    description: "Room ownership storage D-08 confirmed as owner-id-column"
    verification: []
    human_judgment: true
    rationale: "One-way design decision selected by the human"

duration: 6min
completed: 2026-11-28
status: complete
---

# Phase 2 Plan 01: Package Pins and Ownership Gate Summary

**radix-ui 1.8.1, react-virtuoso 4.18.24 and zustand 5.1.0 pinned exactly with a script-free lockfile, plus the human package approval and the D-08 owner-id-column decision recorded.**

## Performance

- **Duration:** 6 min of active execution (plan waited on the human between Task 1 and Task 2)
- **Started:** 2026-11-27T21:57:00Z
- **Completed:** 2026-11-27T22:04:00Z
- **Tasks:** 3 (1 auto, 1 human-verify, 1 decision)
- **Files modified:** 2

## Accomplishments

- Three exact pins added to `dependencies` in frontend/package.json; lockfile regenerated with `npm --prefix frontend install --package-lock-only --ignore-scripts`, so no package code ran and nothing was installed.
- Human package-legitimacy checkpoint (Task 2, gate blocking-human) answered "Approved": plan 04 may run `npm ci` from the committed lockfile.
- D-08 checkpoint (Task 3) answered "owner-id-column" by the human (not an auto_select): `rooms.owner_id` NOT NULL plus composite foreign key `fk_rooms_owner_member` from `rooms(chat_id, owner_id)` to `chat_members(chat_id, user_id)`. Plan 05 builds migration 0005 on this.

## Human Approvals (recorded verbatim)

- **Task 2 package approval:** "Approved" (answered at 2026-11-27T21:59Z).
- **Task 3 D-08 choice:** "owner-id-column".

## Machine Checks (orchestrator evidence supplied before the human answered; not the human's own verification)

- The lockfile diff adds 76 package entries, all inside the dependency trees of the three pins.
- No existing entry changed version or integrity.
- None of the added entries has an install script (`"hasInstallScript": true` count in the diff is 0, re-checked here).
- All added entries resolve from registry.npmjs.org.
- Registry `dist.integrity` of radix-ui@1.8.1, react-virtuoso@4.18.24 and zustand@5.1.0 equals the lockfile integrity.
- Registry repositories: github.com/radix-ui/primitives, github.com/petyosi/react-virtuoso, github.com/pmndrs/zustand.

## Task Commits

1. **Task 1: Pin radix-ui, react-virtuoso and zustand, resolve lockfile without installing** - `bcd0cc7` (chore)
2. **Task 2: Human package-legitimacy check** - checkpoint, no commit; answered "Approved"
3. **Task 3: Confirm D-08 ownership storage** - checkpoint, no commit; answered "owner-id-column"

**Plan metadata:** docs commit (complete plan 02-01)

## Files Created/Modified

- `frontend/package.json` - three exact dependency pins
- `frontend/package-lock.json` - resolved graph including the three packages, optional peer immer absent

## Decisions Made

- Package approval and the D-08 choice as recorded above; the plan's own decisions (one consolidated package checkpoint, D-08 gated by a decision checkpoint) were followed as written.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Plan 02-02 committed to the same tree while this plan waited for the human; its commits sit after bcd0cc7 and are not counted here.

## User Setup Required

None - no external service configuration required.

## Threat Flags

None. T-02-SC (npm supply chain) mitigated by exact pins, `--ignore-scripts` lockfile resolution and the blocking-human check; T-02-01 (D-08) mitigated by the recorded decision.

## Next Phase Readiness

- Plan 04 may run `npm ci` against the reviewed lockfile.
- Plan 05 may create the `rooms` table with `owner_id` and the composite foreign key.

## Self-Check: PASSED

- frontend/package.json and frontend/package-lock.json present; node lockfile pin check prints "lockfile pins OK"; grep acceptance counts 3, 1, 0 as expected.
- Commit bcd0cc7 is an ancestor of HEAD.

---
*Phase: 02-realtime-room-chat*
*Completed: 2026-11-28*
