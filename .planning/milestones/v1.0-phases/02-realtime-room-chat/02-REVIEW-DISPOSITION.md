---
phase: 02
review: 02-REVIEW.md
titles: json
findings:
  - id: IN-01
    severity: info
    disposition: open
    title: "Scaffolding with no reader or writer in this phase"
  - id: IN-02
    severity: info
    disposition: open
    title: "Redundant guards and wrappers"
  - id: IN-03
    severity: info
    disposition: open
    title: "Account deletion will be blocked by room ownership"
  - id: IN-04
    severity: info
    disposition: open
    title: "Unordered list queries"
  - id: IN-05
    severity: info
    disposition: open
    title: "`removePending` allocates on every event"
  - id: IN-06
    severity: info
    disposition: open
    title: "Authenticated client frames are unbounded and private-room existence is distinguishable"
  - id: CR-01
    severity: critical
    disposition: fixed
    title: "WebSocket stays authorized after the session expires"
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Sign-out stops the socket before the logout request succeeds"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "Client store survives sign-out"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "Failed catch-up after reconnect is swallowed"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Duplicate-send recovery can leave a message stuck in \"sending\""
open: 6
total: 11
recorded: 2026-11-27T23:23:02.178Z
---

# Phase 02: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |
| IN-06 | info | open | - |
| CR-01 | critical | fixed | 02-REVIEW-FIX.md (not in the current review) |
| WR-01 | warning | fixed | 02-REVIEW-FIX.md (not in the current review) |
| WR-02 | warning | fixed | 02-REVIEW-FIX.md (not in the current review) |
| WR-03 | warning | fixed | 02-REVIEW-FIX.md (not in the current review) |
| WR-04 | warning | fixed | 02-REVIEW-FIX.md (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
