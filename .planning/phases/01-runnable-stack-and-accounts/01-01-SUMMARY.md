---
phase: 01-runnable-stack-and-accounts
plan: 01
subsystem: infra
tags: [uv, npm, lockfile, supply-chain, python-3.13, fastapi, react, vite]

requires: []
provides:
  - backend/pyproject.toml with exact pins, ruff/mypy/pytest config
  - backend/uv.lock (64 packages, all from https://pypi.org/simple)
  - frontend/package.json with exact pins and scripts dev/build/test/lint/gen:api
  - frontend/package-lock.json (all entries from registry.npmjs.org)
  - .gitignore and .gitattributes (LF checkout)
  - human approval of both lockfiles before any install
affects: [01-02, backend, frontend, docker]

actuals:
  tokens: 59375
  tasks: 2
  commits: 1
plan_head_before: f7aa7ce2380740dd07a72c0939befcfab6d52c50
plan_head_after: 132619ae7d49f3c748aee1744c6b667524318129

tech-stack:
  added: [uv lockfile, npm lockfile]
  patterns:
    - "lockfiles resolved with uv lock and npm install --package-lock-only --ignore-scripts, no package code run"
    - "exact version pins, no range prefixes"

key-files:
  created:
    - .gitignore
    - .gitattributes
    - backend/pyproject.toml
    - backend/.python-version
    - backend/uv.lock
    - frontend/package.json
    - frontend/package-lock.json
  modified: []

key-decisions:
  - "python-multipart not installed in Phase 1 (JSON bodies only); Phase 5 adds it with uploads"
  - "argon2-cffi not a direct dependency; pwdlib[argon2] pulls it and uv.lock pins 25.1.0"
  - "tsc --noEmit with one tsconfig instead of tsc -b"

requirements-completed: [DEPL-01]

duration: 6min
completed: 2026-11-27
status: complete
---

# Phase 1 Plan 01: Dependency Pins and Lockfile Approval Summary

**Exact-pinned backend (uv, Python 3.13) and frontend (npm) dependency sets, both lockfiles resolved without running package code, and a human-approved package-legitimacy gate cleared before the first install.**

## Performance

- **Duration:** 6 min
- **Started:** 2026-11-27T12:24:22Z
- **Completed:** 2026-11-27T12:30:00Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments

- Backend manifest pins every runtime and dev dependency from `.claude/CLAUDE.md` with `==`; `requires-python = "==3.13.*"`; ruff selects `PLC0415` so function-level imports fail lint; per-file F401 ignores for `app/models/models.py` and `migrations/env.py`.
- `uv lock` resolved 64 packages, all from `https://pypi.org/simple`; `argon2-cffi` resolved to 25.1.0.
- Frontend manifest exact-pins 5 runtime and 13 dev packages; `typescript` held at 5.9.3; lockfile check confirms every manifest pin matches the locked version.
- `.gitignore` keeps `.env`, virtualenvs, `node_modules` and build output out; `.gitattributes` forces LF.
- No `node_modules` or `backend/.venv` exists: nothing was installed or executed.

## Human Approval (Task 2, checkpoint:human-verify, gate blocking-human)

Question shown: "Do you approve the resolved packages in backend/uv.lock and frontend/package-lock.json, so installs and builds can run?"

User response, verbatim: **"Approved"**

Shown to the user before answering:

- The direct backend and frontend packages with their pinned versions.
- All 64 Python packages resolve from `https://pypi.org/simple`; all npm entries resolve from `registry.npmjs.org`.
- `fsevents@2.3.3` is the only npm package with an install script.
- Transitive Python packages to note: `ast-serialize` 0.13.1 and `librt` 0.17.0 (via mypy), `ua-parser-builtins` 202610 (via ua-parser), `annotated-doc` 0.0.7 (via fastapi).
- Publisher and project pages of the direct packages (aiosmtplib and ua-parser in particular) were left for the human to check.

Installs and builds are cleared from this point; later plans use `uv sync --locked` and `npm ci` only.

## Task Commits

1. **Task 1: Pin backend and frontend dependencies and resolve both lockfiles without installing** - `132619a` (chore)
2. **Task 2: Human package-legitimacy check of both lockfiles** - no code change; approval recorded above

**Plan metadata:** committed with this SUMMARY (docs: complete plan)

## Files Created/Modified

- `.gitignore` - ignores .env, venvs, caches, node_modules, build output, generated openapi.json
- `.gitattributes` - `* text=auto eol=lf`
- `backend/pyproject.toml` - uv application project, pinned deps, pytest/ruff/mypy config
- `backend/.python-version` - `3.13`
- `backend/uv.lock` - locked backend graph
- `frontend/package.json` - exact-pinned deps and npm scripts
- `frontend/package-lock.json` - locked frontend graph

## Decisions Made

- `python-multipart` deferred to Phase 5 (uploads); `slixmpp` deferred to Phase 9.
- `argon2-cffi` arrives through the `pwdlib[argon2]` extra and is pinned by `uv.lock`.
- One tsconfig with `tsc --noEmit`, no project references.

## Deviations from Plan

**1. [Branch decision] Phase 1 commits live on `gsd/phase-01-runnable-stack-and-accounts`, not `main`**
- **Found during:** Task 1 commit
- **Issue:** The executor's commit guard refuses protected `main`; the repository was on main when the phase started.
- **Fix:** The earlier executor created `gsd/phase-01-runnable-stack-and-accounts` from main. The user then decided to keep all Phase 1 commits on this branch. No commit landed on main.
- **Files modified:** none
- **Commit:** n/a (applies to `132619a` and all later Phase 1 commits)

**Total deviations:** 1 (branch placement, user-approved). **Impact on plan:** none on content.

## Authentication Gates

None.

## Issues Encountered

None.

## Known Stubs

None.

## Threat Flags

None. T-01-SC mitigated (exact pins, resolution-only lockfiles, blocking-human approval before install); T-01-01 mitigated (`.env` ignored).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 02 opens the tracer slice and may install with `uv sync --locked` and `npm ci`.

## Self-Check: PASSED

- FOUND: .gitignore, .gitattributes, backend/pyproject.toml, backend/.python-version, backend/uv.lock, frontend/package.json, frontend/package-lock.json
- FOUND: 132619a (ancestor of HEAD)
- Acceptance criteria re-run: all grep counts 1; no node_modules, no backend/.venv; `uv --directory backend lock --locked` exit 0; node lockfile check prints "lockfile pins OK"

---
*Phase: 01-runnable-stack-and-accounts*
*Completed: 2026-11-27*
