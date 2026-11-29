---
phase: 08
review: 08-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Account deletion and password change verify the current password with no attempt limit"
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "Delete-account dialog lets the user confirm while the owned-rooms warning is loading or has failed"
  - id: WR-03
    severity: warning
    disposition: fixed
    title: "`Row[tuple[...]]` return annotations contradict SQLAlchemy 2.1's variadic `Row`"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Confirm re-enables on cached owned-rooms data, so the destruction warning can list stale rooms"
  - id: IN-01
    severity: info
    disposition: open
    title: "The delete dialog can be cancelled while the DELETE request is already in flight"
  - id: IN-02
    severity: info
    disposition: open
    title: "Ad-hoc attributes on `Aftermath` and `act() -> object` make the new tests fail Pyright"
  - id: IN-03
    severity: info
    disposition: open
    title: "Two concurrency tests prove \"waits for the lock\" with a fixed sleep"
  - id: IN-04
    severity: info
    disposition: open
    title: "`owned_summary` has no ORDER BY; `explain_plans.py` runs `VACUUM FULL` on whatever database it is pointed at"
  - id: IN-05
    severity: info
    disposition: open
    title: "The new refund branch in `check_current_password` has no test, and a pending load shows no indicator"
open: 5
total: 9
recorded: 2026-11-29T10:16:05.970Z
---

# Phase 08: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | fixed | 08-REVIEW-FIX.md |
| WR-02 | warning | fixed | 08-REVIEW-FIX.md |
| WR-03 | warning | fixed | 08-REVIEW-FIX.md |
| WR-04 | warning | fixed | 08-REVIEW-FIX.md |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
