---
phase: 04
review: 04-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: skipped
    title: "`read` frames are not rate limited and each one opens a DB session"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "a DB error inside `mark_read` kills the WebSocket"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "one exception in a sweep permanently stops AFK and first-activity transitions"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "the plan check measures unread and cursor queries after the cursor was already moved"
  - id: IN-01
    severity: info
    disposition: open
    title: "a failed presence snapshot leaves stale statuses after a reconnect"
  - id: IN-02
    severity: info
    disposition: open
    title: "Sidebar unread badge has no accessible meaning"
  - id: IN-03
    severity: info
    disposition: open
    title: "constants duplicated between client and server"
  - id: IN-04
    severity: info
    disposition: open
    title: "duplicated presence publish and duplicated test helpers"
  - id: IN-05
    severity: info
    disposition: open
    title: "sleep-based synchronization in realtime tests"
open: 5
total: 9
recorded: 2026-11-28T17:47:25.765Z
---

# Phase 04: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | skipped | 04-REVIEW-FIX.md |
| WR-02 | warning | fixed | 04-REVIEW-FIX.md |
| WR-03 | warning | fixed | 04-REVIEW-FIX.md |
| WR-04 | warning | fixed | 04-REVIEW-FIX.md |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
