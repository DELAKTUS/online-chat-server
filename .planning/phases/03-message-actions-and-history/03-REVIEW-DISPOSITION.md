---
phase: 03
review: 03-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "`skip` has no upper bound, a value of 2^63 or more answers 500"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "A committed edit answers 500 when the message is deleted before the re-read"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "Typing names of a chat that is not on screen are never pruned and show up stale when it is opened"
  - id: IN-01
    severity: info
    disposition: open
    title: "Publish order of concurrent edits is not tied to commit order"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Edit save resolves against a stale target and can cancel the user's newer reply/edit"
open: 1
total: 5
recorded: 2026-11-28T03:55:40.326Z
---

# Phase 03: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | fixed | 03-REVIEW-FIX.md |
| WR-02 | warning | fixed | 03-REVIEW-FIX.md |
| WR-03 | warning | fixed | 03-REVIEW-FIX.md |
| IN-01 | info | open | - |
| WR-04 | warning | fixed | 03-REVIEW-FIX.iter2.md (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
