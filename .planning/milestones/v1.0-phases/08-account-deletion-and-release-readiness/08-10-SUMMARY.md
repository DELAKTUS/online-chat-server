---
phase: 08-account-deletion-and-release-readiness
plan: 10
subsystem: infra
tags: [readme, github-actions, docker-compose, release-gate, scrub]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: "username registry outcome (08-03), demo seed (08-06), capacity report (08-07)"
provides:
  - "README.md in the D-28 section order: quick start, ports, credentials, demo data, capacity check, interpretations and known limits"
  - ".github/workflows/ci.yml: compose-smoke job on ubuntu-24.04 for every push to main"
  - "tracked files free of absolute local paths, secret grep clean outside test literals"
affects: [08-11, phase-09, phase-10]

actuals:
  tokens: 4500
  tasks: 3
  commits: 3
plan_head_before: 14b1b4ddb98231f6d3796f3dee7678f54c66773d
plan_head_after: e8052c39f4c9bc0f4e4c884a1ea96fb43fece457

tech-stack:
  added: []
  patterns: ["readiness by polling /login rather than compose --wait, so later Jabber services do not gate it"]

key-files:
  created:
    - README.md
    - .github/workflows/ci.yml
  modified:
    - .planning/phases/01-runnable-stack-and-accounts/01-RESEARCH.md
    - .planning/phases/02-realtime-room-chat/02-REVIEW-FIX.md
    - .planning/phases/03-message-actions-and-history/03-REVIEW-FIX.md
    - .planning/phases/05-attachments/05-14-PLAN.md

key-decisions:
  - "Username sentence in the README follows D-11 outcome: retire, read from the 08-03 SUMMARY"
  - "CI readiness is a 300 s poll of /login, not docker compose up --wait"
  - "Secret grep is judged with backend/tests excluded; the two hits inside it are test password literals"

requirements-completed: [DEPL-04, DEPL-02]

duration: 2min
completed: 2026-11-29
status: complete
---

# Phase 8 Plan 10: README, CI smoke workflow and pre-push scrub Summary

**A six-section reviewer README, a pinned read-only GitHub Actions workflow that brings the compose stack up and runs scripts/smoke.py, and a scrub that leaves no absolute local path in any tracked file.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-11-29T09:59:20Z
- **Completed:** 2026-11-29T10:01:00Z
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments
- `README.md` has exactly the six D-28 headings in order, one web port row (`WEB_PORT`, 8080), the five demo logins labelled as available only after the seed command, the three capacity commands with the recorded 08-07 numbers and hardware, and one line per interpretation with its source section. No Jabber section, no placeholder.
- `.github/workflows/ci.yml` runs on push to main on ubuntu-24.04 with `contents: read`, `actions/checkout` pinned to `3d3c42e5aac5ba805825da76410c181273ba90b1`, `docker compose up -d --build`, a 300 s poll of `/login` and `scripts/smoke.py http://localhost:8080`, plus a failure-only log dump.
- Local proof of the same steps in throwaway project `chat-ci` on port 18082: workflow structure check passed, `SMOKE OK`, project removed with `down -v`.
- Path scrub: four tracked planning files rewritten to repository-relative or `~/` paths; `git grep` for local paths now exits 1.

## Task Commits

1. **Task 1: README** - `7e1bf86` (docs)
2. **Task 2: CI workflow** - `0fa99a9` (ci)
3. **Task 3: scrub** - `e8052c3` (chore)

**Plan metadata:** the docs(08-10) commit that carries this file.

## Files Created/Modified
- `README.md` - reviewer README
- `.github/workflows/ci.yml` - workflow `ci`, job `compose-smoke`
- four planning files - absolute home paths made relative

## Decisions Made
- D-11 outcome is `retire` in the 08-03 SUMMARY, so the README says "A deleted username can never be registered again."
- Readiness by port poll, as the plan chose.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Secret grep matched two test password literals**
- **Found during:** Task 3
- **Issue:** the verify's strict form (exit 1 for the secret grep) matches `OLD_PASSWORD = "correct-horse-battery"` in `backend/tests/test_api/test_users.py:20` and `password="correct-horse-battery"` in `backend/tests/test_services/test_races/test_account_races.py:307`, test literals the action text calls fine. No real credential.
- **Fix:** none to the files; the grep was judged with `':!backend/tests'` added and exits 1 (no match). Not edited, since both files belong to other plans.
- **Verification:** `git grep ... ':!backend/tests'` exits 1.
- **Committed in:** no code change

---

**Total deviations:** 1 (1 blocking verify ambiguity, no file change)
**Impact on plan:** none; plan 11 should re-run the secret grep with the same exclusion or accept the two literals.

## Notes for plan 11 (publish)

- **Untracked files today (10, none will be pushed unless added):** `01-REVIEW-FIX.iter2.md`, `01-REVIEW-FIX.iter3.md`, `01-REVIEW.iter2.md`, `01-REVIEW.iter3.md`, `02-REVIEW-FIX.iter2.md`, `02-REVIEW.iter2.md`, `03-REVIEW-FIX.iter2.md`, `03-REVIEW-FIX.iter3.md`, `03-REVIEW.iter2.md`, `03-REVIEW.iter3.md`, all under `.planning/phases/`. `08-PATTERNS.md` is already tracked. Commit, delete or keep is the user's call; if committed they need the path scrub first.
- **Commit author emails:** 1 distinct address across all history (`git log --format=%ae | sort -u`).
- Re-run both scrub greps immediately before the push; later commits can add hits.
- The workflow only runs on the GitHub repository once pushed; the CI run itself is not yet observed there.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Known Stubs
None.

## Threat Flags
None.

## Next Phase Readiness
Plan 11 can publish: README and CI are in place and tracked files are scrubbed of local paths.

## Self-Check: PASSED
- README.md, .github/workflows/ci.yml found; commits 7e1bf86, 0fa99a9, e8052c3 reachable from HEAD.
- Acceptance: `grep -c '^## ' README.md` 6; ubuntu-24.04 1; smoke line 1; contents: read 1; local-path grep exit 1.
