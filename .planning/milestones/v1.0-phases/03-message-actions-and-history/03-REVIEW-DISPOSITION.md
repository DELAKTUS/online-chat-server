---
phase: 03
review: 03-REVIEW.md
titles: json
findings:
  - id: WR-05
    severity: warning
    disposition: fixed
    title: "Missing or non-numeric pages argument exits 0 with \"ok\" and zero pages measured"
  - id: WR-06
    severity: warning
    disposition: fixed
    title: "A row that jumps out of the DOM is treated as \"no shift\""
  - id: WR-07
    severity: warning
    disposition: fixed
    title: "Uncaught exceptions and console errors are counted but never fail the check"
  - id: IN-02
    severity: info
    disposition: open
    title: "Chrome crash hangs the script; credentials go in argv; app constants are duplicated"
  - id: IN-03
    severity: info
    disposition: open
    title: "Check is hand-run only and needs a seeded stack that nothing states"
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Out-of-range `seq`, `before_seq` and `after_seq` return 500"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "A pending delete confirmation survives a chat switch and deletes the wrong message"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "A dropped typing event closes the client's socket"
  - id: IN-01
    severity: info
    disposition: open
    title: "Publish order of concurrent edits is not tied to commit order"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Edit save resolves against a stale target and can cancel the user's newer reply/edit"
open: 3
total: 10
recorded: 2026-11-29T09:32:38.657Z
---

# Phase 03: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-05 | warning | fixed | 03-REVIEW-FIX.md |
| WR-06 | warning | fixed | 03-REVIEW-FIX.md |
| WR-07 | warning | fixed | 03-REVIEW-FIX.md |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| WR-01 | warning | fixed | 03-REVIEW-FIX.iter3.md (not in the current review) |
| WR-02 | warning | fixed | 03-REVIEW-FIX.iter3.md (not in the current review) |
| WR-03 | warning | fixed | 03-REVIEW-FIX.iter2.md (not in the current review) |
| IN-01 | info | open | - (not in the current review) |
| WR-04 | warning | fixed | 03-REVIEW-FIX.iter2.md (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
