---
phase: 01
review: 01-REVIEW.md
titles: json
findings:
  - id: CR-01
    severity: critical
    disposition: open
    title: "Read schema re-runs the reserved-username check, so the Phase 10 `admin` account cannot be returned by any endpoint"
  - id: WR-01
    severity: warning
    disposition: open
    title: "Unauthenticated requests trigger a 64 MiB argon2 hash each, with no limit on register or reset-confirm"
  - id: WR-02
    severity: warning
    disposition: open
    title: "RateLimiter cap does not bound memory, and the sweep runs O(n) on every request once it is passed"
  - id: WR-03
    severity: warning
    disposition: open
    title: "Query cache survives sign-out and sign-in, so the next user in the same tab sees the previous user's sessions"
  - id: WR-04
    severity: warning
    disposition: open
    title: "Register succeeds but the follow-up login failure is reported as a register failure, and a retry shows a misleading 409"
  - id: WR-05
    severity: warning
    disposition: open
    title: "Session rows are never purged and the Sessions list silently truncates at 100"
  - id: WR-06
    severity: warning
    disposition: open
    title: "Mailpit inbox link is derived from a string compare against a literal host name"
  - id: WR-07
    severity: warning
    disposition: open
    title: "Reset request leaks account existence through response time"
  - id: IN-01
    severity: info
    disposition: open
    title: "Empty lifespan is a no-op hook"
  - id: IN-02
    severity: info
    disposition: open
    title: "Unused generic repository methods"
  - id: IN-03
    severity: info
    disposition: open
    title: "Module docstring in rate_limit.py"
  - id: IN-04
    severity: info
    disposition: open
    title: "Cookie lifetime and session expiry are computed in two places"
  - id: IN-05
    severity: info
    disposition: open
    title: "Container and edge hardening gaps"
  - id: IN-06
    severity: info
    disposition: open
    title: "Duplicated form markup, magic number 8, and missing autocomplete hints"
  - id: IN-07
    severity: info
    disposition: open
    title: "Sign-out failure is silent and change-password has no throttle"
open: 15
total: 15
recorded: 2026-11-27T14:05:59.855Z
---

# Phase 01: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| CR-01 | critical | open | - |
| WR-01 | warning | open | - |
| WR-02 | warning | open | - |
| WR-03 | warning | open | - |
| WR-04 | warning | open | - |
| WR-05 | warning | open | - |
| WR-06 | warning | open | - |
| WR-07 | warning | open | - |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |
| IN-06 | info | open | - |
| IN-07 | info | open | - |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
