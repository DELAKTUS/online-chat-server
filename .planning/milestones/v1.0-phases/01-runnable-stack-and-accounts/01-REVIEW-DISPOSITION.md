---
phase: 01
review: 01-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Sign-in attempts refused with 503 count as failed passwords"
  - id: IN-01
    severity: info
    disposition: open
    title: "Empty lifespan is a no-op hook"
  - id: IN-02
    severity: info
    disposition: open
    title: "Unused generic repository methods and a silent filter in update"
  - id: IN-03
    severity: info
    disposition: open
    title: "Module docstring in rate_limit.py"
  - id: IN-04
    severity: info
    disposition: open
    title: "Cookie lifetime and session expiry computed in two places"
  - id: IN-05
    severity: info
    disposition: open
    title: "Container and edge hardening gaps"
  - id: IN-06
    severity: info
    disposition: open
    title: "Duplicated form markup, magic number 8, missing autocomplete hints"
  - id: IN-07
    severity: info
    disposition: open
    title: "Sign-out failure is silent and change-password has no throttle"
  - id: IN-08
    severity: info
    disposition: open
    title: "Rate-limit defaults count successes, are shared by every client behind the proxy, and cannot be set from compose"
  - id: IN-09
    severity: info
    disposition: open
    title: "HTTPException raised from core/security.py"
  - id: IN-10
    severity: info
    disposition: open
    title: "Always-true assertion in schema test"
  - id: CR-01
    severity: critical
    disposition: fixed
    title: "Read schema re-runs the reserved-username check"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "Login is not bounded per IP, so unauthenticated traffic can starve every password hash behind the shared semaphore"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "Query cache survives sign-out and sign-in"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Register succeeds but login failure is reported as register failure"
  - id: WR-05
    severity: warning
    disposition: fixed
    title: "Session rows never purged, list truncates at 100"
  - id: WR-06
    severity: warning
    disposition: fixed
    title: "Mailpit inbox link derived from a literal host name"
  - id: WR-07
    severity: warning
    disposition: fixed
    title: "Reset request leaks account existence through response time"
open: 10
total: 18
recorded: 2026-11-27T14:23:05.001Z
---

# Phase 01: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | fixed | 01-REVIEW-FIX.md |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |
| IN-06 | info | open | - |
| IN-07 | info | open | - |
| IN-08 | info | open | - |
| IN-09 | info | open | - |
| IN-10 | info | open | - |
| CR-01 | critical | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |
| WR-02 | warning | fixed | 01-REVIEW-FIX.iter3.md (not in the current review) |
| WR-03 | warning | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |
| WR-04 | warning | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |
| WR-05 | warning | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |
| WR-06 | warning | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |
| WR-07 | warning | fixed | 01-REVIEW-FIX.iter2.md (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
