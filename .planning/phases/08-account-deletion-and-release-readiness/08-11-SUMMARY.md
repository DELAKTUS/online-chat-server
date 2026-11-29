---
phase: 08-account-deletion-and-release-readiness
plan: 11
subsystem: release
tags: [publication, github, release-gate]

requires:
  - phase: 08-account-deletion-and-release-readiness
    provides: "README, CI workflow and scrub (08-10)"
provides:
  - "main fast-forwarded to all finished phase work"
  - "private repository DELAKTUS/online-chat-server with main pushed"
affects: [08-12]

key-files:
  created: []
  modified:
    - .planning/phases/08-account-deletion-and-release-readiness/08-REVIEW-FIX.md

key-decisions:
  - "Origin uses HTTPS with the gh credential helper; the local SSH key signs in as another account"
  - "CI gate waived by the user: the run could not start because of DELAKTUS Actions billing"

requirements-completed: []

completed: 2026-11-29
status: complete
---

# Phase 8 Plan 11: Merge to main, private repository and push

**main holds all finished phase work and is pushed to the private repository DELAKTUS/online-chat-server; the CI gate was waived by the user because GitHub did not start the run (account billing).**

## Task 1 answers

Recorded in 08-PUBLICATION-ANSWERS.md: name online-chat-server, owner DELAKTUS, full history, untracked review iteration files stay untracked, publish after review, suites and verifier, UNFINISHED empty.

## Task 2

1. Scrub re-run: path grep found three absolute paths in 08-REVIEW-FIX.md written after the 08-10 scrub; made relative in d1d0e7b, grep then exited 1. Secret grep hits are the two known test password literals.
2. `git fetch . gsd/phase-01-runnable-stack-and-accounts:main`: f7aa7ce..c704616, fast-forward.
2b. Branch check:
```
on main: gsd/phase-01-runnable-stack-and-accounts
on main: gsd/phase-05-attachments
```
3. `gh repo create DELAKTUS/online-chat-server --private --source=. --remote=origin`: https://github.com/DELAKTUS/online-chat-server
4. `git push -u origin main` over SSH answered "Repository not found" (SSH key belongs to razmik-netizen). Origin switched to https://github.com/DELAKTUS/online-chat-server.git with repo-local credential helper `!gh auth git-credential`; push of c704616 succeeded.
5. CI run 46258296032 failed before any step: "The job was not started because recent account payments have failed or your spending limit needs to be increased." The user waived the CI gate ("for now lets pass CI part"). Re-run once billing is fixed: `gh run rerun 46258296032 -R DELAKTUS/online-chat-server`.

## Deviations

- HTTPS remote instead of the SSH remote gh created (account mismatch).
- Verify command's CI clause (`conclusion = success`) not met; waived by the user. The other clauses hold: branch check passes, visibility PRIVATE, origin/main = c704616.

## Self-Check: PASSED (CI clause waived)
