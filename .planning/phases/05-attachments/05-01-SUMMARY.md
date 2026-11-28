---
phase: 05-attachments
plan: 01
subsystem: infra
tags: [python-multipart, emoji-picker-react, shipstyles, uv, npm, supply-chain]

requires: []
provides:
  - python-multipart 0.0.34 pinned exactly in backend/pyproject.toml and locked in backend/uv.lock
  - emoji-picker-react 5.1.4 (with shipstyles 1.0.0) pinned exactly in frontend/package.json and locked in frontend/package-lock.json
  - human legitimacy approval of python-multipart 0.0.34, unblocking later backend syncs
affects: [05-02, 05-03, 05-04, 05-05, 05-06, 05-07, 05-08, 05-09, 05-10, 05-11, 05-12, 05-13]

actuals:
  tokens: 1189
  tasks: 2
  commits: 1
plan_head_before: f5e378f6b9c471324dbe721e8dd14cb4cb4fc387
plan_head_after: deb5a8f2a9ee7bba576cc9ffd864f185bef68020

tech-stack:
  added: [python-multipart 0.0.34, emoji-picker-react 5.1.4, shipstyles 1.0.0]
  patterns: [lockfile-only pinning (uv add --no-sync, npm --package-lock-only --ignore-scripts) then a blocking human package check]

key-files:
  created: []
  modified:
    - backend/pyproject.toml
    - backend/uv.lock
    - frontend/package.json
    - frontend/package-lock.json

key-decisions:
  - "python-multipart 0.0.34 stays pinned after the human approval; no replacement version needed"
  - "emoji-picker-react and shipstyles get no human gate (rated OK in the audit); pinned here so later plans only run npm ci"

requirements-completed: []

coverage:
  - id: D1
    description: "python-multipart 0.0.34 pinned in the backend manifest and lockfile without installing anything"
    requirement: ATT-01
    verification:
      - kind: other
        ref: "uv --directory backend lock --check (exit 0); grep -c 'python-multipart==0.0.34' backend/pyproject.toml prints 1"
        status: pass
    human_judgment: false
  - id: D2
    description: "emoji-picker-react 5.1.4 and shipstyles 1.0.0 pinned in the frontend manifest and lockfile with no install script added"
    requirement: UI-06
    verification:
      - kind: other
        ref: "grep -c '\"node_modules/emoji-picker-react\"' frontend/package-lock.json prints 1; diff adds 0 hasInstallScript entries"
        status: pass
    human_judgment: false
  - id: D3
    description: "python-multipart 0.0.34 passed the human package-legitimacy gate"
    requirement: ATT-01
    verification: []
    human_judgment: true
    rationale: "Package legitimacy is a human trust decision; the human answered approved on 2026-11-28"

duration: 10min
completed: 2026-11-28
status: complete
---

# Phase 5 Plan 01: Attachment dependency pins Summary

**python-multipart 0.0.34 and emoji-picker-react 5.1.4 (plus shipstyles 1.0.0) pinned exactly and locked without running package code, with python-multipart human-approved before any sync**

## Performance

- **Duration:** about 10 min (Task 1 committed 2026-11-28T16:19:35Z; checkpoint approved and plan closed 2026-11-28T16:21Z)
- **Tasks:** 2 (1 auto, 1 human-verify checkpoint)
- **Files modified:** 4

## Accomplishments

- Pinned `python-multipart==0.0.34` and resolved `backend/uv.lock` with `uv add --no-sync`; `uv lock --check` passes (65 packages).
- Pinned `emoji-picker-react` 5.1.4 and resolved `frontend/package-lock.json` with `--package-lock-only --ignore-scripts`; added only `node_modules/emoji-picker-react` and `node_modules/shipstyles`, zero new `hasInstallScript` entries.
- Nothing was installed or executed: no `uv sync`, `uv run`, `npm ci` or plain `npm install` ran in this plan.

## Human Approval (Task 2)

The human answered "approved" at the blocking-human gate on 2026-11-28. python-multipart 0.0.34 stays pinned and no replacement version is needed. Supporting cross-check the orchestrator ran before the approval, using the PyPI JSON API (https://pypi.org/pypi/python-multipart/0.0.34/json):

- wheel sha256 `ebacd224bd686eee2f9aa1066a657affe07435a185834e05e5235e2e59173e91` and sdist sha256 `b998ae90ca6e1e363261ce2e0e230281b8af53867b757970abd69ee9edcd843a`, both equal to the values in `backend/uv.lock`
- both files hosted on files.pythonhosted.org
- release not yanked
- project URLs point to github.com/Kludex/python-multipart

## Task Commits

1. **Task 1: Pin python-multipart and emoji-picker-react in manifests and lockfiles only** - `deb5a8f` (chore)
2. **Task 2: Human package-legitimacy check of python-multipart 0.0.34** - no commit (checkpoint; approved)

**Plan metadata:** recorded in the docs(05-01) commit that holds this file.

## Files Created/Modified

- `backend/pyproject.toml` - exact pin for python-multipart
- `backend/uv.lock` - locked graph with python-multipart 0.0.34
- `frontend/package.json` - exact pin for emoji-picker-react
- `frontend/package-lock.json` - locked graph with emoji-picker-react and shipstyles

## Decisions Made

- python-multipart 0.0.34 approved by the human; later plans may sync it.
- emoji-picker-react and shipstyles need no gate (audit rating OK).

## Deviations from Plan

**1. [Acceptance criterion miscount] `grep -c 'name = "python-multipart"' backend/uv.lock` prints 3, not 1**
- **Found during:** Task 2 checkpoint
- **Issue:** uv writes the name in the `[[package]]` entry, the project dependency list and `requires-dist`, so the criterion's expected count of 1 cannot hold. The automated verify needs a count of at least 1 and passes.
- **Fix:** none needed; the lockfile is correct (`uv lock --check` exits 0).
- **Files modified:** none

**Total deviations:** 1 (criterion expectation wrong, no code impact).

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 02 and later backend plans may sync python-multipart 0.0.34. Requirements ATT-01 and UI-06 stay open until the other plans that declare them finish.

## Self-Check: PASSED

- `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package.json`, `frontend/package-lock.json` exist and carry the pins (verify counts 1, 3, 1, 1; `uv lock --check` exit 0)
- commit `deb5a8f` is an ancestor of HEAD; `git rev-list --count f5e378f..HEAD` is 1

---
*Phase: 05-attachments*
*Completed: 2026-11-28*
