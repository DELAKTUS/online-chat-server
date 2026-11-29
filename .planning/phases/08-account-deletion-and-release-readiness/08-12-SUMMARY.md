---
phase: 08-account-deletion-and-release-readiness
plan: 12
subsystem: release
tags: [publication, github, release-gate]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: "private repository with main pushed (08-11)"
provides:
  - "public repository https://github.com/DELAKTUS/online-chat-server"
affects: [phase-09, phase-10]

key-files:
  created: []
  modified: []

key-decisions:
  - "Clean clone over HTTPS with the gh credential helper (SSH key belongs to another account)"
  - "CI gate waived before the switch; CI re-run after the switch passed"

requirements-completed: [DEPL-02]

completed: 2026-11-29
status: complete
---

# Phase 8 Plan 12: Clean-clone release check and public switch

**A fresh clone of origin/main (c704616) built with --no-cache came up on port 18090, the seed loaded the demo data, the user approved the click-through, and with the user's second yes the repository went public; the CI run on main then passed.**

## Task 1: clean clone

- Clone of https://github.com/DELAKTUS/online-chat-server.git at c704616 into the session scratchpad (`gh repo clone` over SSH answered "Repository not found"; cloned over HTTPS).
- `docker compose -p chat-release build --no-cache`, then `WEB_PORT=18090 docker compose -p chat-release up -d --wait`: backend, db, mailpit healthy, web up, /login 200. The build took about 30 s, so BuildKit cache mounts were still warm; not a fully cold build.
- `docker compose -p chat-release exec backend python -m app.seed`: "Demo data created" with the five logins.
- The user ran the click-through (registration, own room with an image, #general, alice's history and pending request, account deletion with the owned-rooms list, relabel to "deleted user", image 404, Mailpit) and answered "approved".
- Cleanup: `docker compose -p chat-release down -v`, clone removed.

## Task 2: public switch

- The user's second yes, then `gh repo edit DELAKTUS/online-chat-server --visibility public --accept-visibility-change-consequences`. The CI-success pre-check was dropped because the user waived the CI gate in 08-11.
- `gh repo view`: PUBLIC.
- CI run 46258296032 re-run after the switch (public repositories need no paid minutes): attempt 2 concluded success; compose up, /login poll and scripts/smoke.py all passed.

## Deviations

- Switch ran without the same-command CI check (waived by the user); CI passed right after on the same commit c704616.

## Self-Check: PASSED
