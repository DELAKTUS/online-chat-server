---
phase: 06
review: 06-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: open
    title: "invite() can fail the request after the invitation is committed"
  - id: WR-02
    severity: warning
    disposition: open
    title: "One failing post-commit step skips every later step in the same callback"
  - id: WR-03
    severity: warning
    disposition: open
    title: "Single-use write-step helpers split out of their only caller"
  - id: IN-01
    severity: info
    disposition: open
    title: "Row-id upper bound literal repeated eight times"
  - id: IN-02
    severity: info
    disposition: open
    title: "RoomUpdate departs from the schema rules"
  - id: IN-03
    severity: info
    disposition: open
    title: "EXPLAIN harness misses a new large-table query and has no environment guard"
  - id: IN-04
    severity: info
    disposition: open
    title: "Admins and Members tabs show nothing when the member list fails"
  - id: IN-05
    severity: info
    disposition: open
    title: "Invite form keeps a stale success or error line while typing"
  - id: IN-06
    severity: info
    disposition: open
    title: "Pending invitations have no defined order"
  - id: IN-07
    severity: info
    disposition: open
    title: "join answers 403 for a private room and 404 for a missing one"
open: 10
total: 10
recorded: 2026-11-28T20:09:05.001Z
---

# Phase 06: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | open | - |
| WR-02 | warning | open | - |
| WR-03 | warning | open | - |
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
