---
phase: 05
review: 05-REVIEW.md
titles: json
findings:
  - id: WR-02
    severity: warning
    disposition: open
    title: "EXPLAIN gate re-executes mutating statements, so the plans it reports are not those of the real call"
  - id: WR-03
    severity: warning
    disposition: open
    title: "`capped` heuristic hides row-estimate violations whenever the planner underestimates"
  - id: WR-04
    severity: warning
    disposition: open
    title: "`3 in parameters.values()` does not prove the page limit is bound"
  - id: WR-05
    severity: warning
    disposition: open
    title: "Orphan key lookup count is printed but never enforced"
  - id: IN-01
    severity: info
    disposition: open
    title: "Unscoped delete in test"
  - id: IN-02
    severity: info
    disposition: open
    title: "Script runs on import"
  - id: IN-03
    severity: info
    disposition: open
    title: "`VACUUM FULL` on touched tables of whatever DB the engine points at"
  - id: CR-01
    severity: critical
    disposition: fixed
    title: "Blob cleanup assumes a database commit outcome is known"
  - id: WR-01
    severity: warning
    disposition: skipped
    title: "Completed upload is abandoned when its chat changes"
open: 7
total: 9
recorded: 2026-11-28T19:36:15.635Z
---

# Phase 05: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-02 | warning | open | - |
| WR-03 | warning | open | - |
| WR-04 | warning | open | - |
| WR-05 | warning | open | - |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| CR-01 | critical | fixed | `08853fb` retains blobs across an uncertain upload commit. The regression test passed. The existing startup sweep reconciles orphan files, including files from a discard whose commit acknowledgment was lost. (not in the current review) |
| WR-01 | warning | skipped | Plan 05-08 explicitly leaves completed unsent uploads to the startup sweep when the user switches chats. Immediate deletion is tied to Discard attachment. (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
