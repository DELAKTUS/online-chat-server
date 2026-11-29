---
phase: 09
review: 09-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Reconcile reads the DB before ejabberd, so a concurrent change is undone or destroyed"
  - id: WR-02
    severity: warning
    disposition: skipped
    title: "One failing ejabberd call aborts the whole reconcile and starves the room pass"
  - id: WR-03
    severity: warning
    disposition: skipped
    title: "Per-username Jabber lockout lets anyone block a victim's Jabber login"
  - id: WR-04
    severity: warning
    disposition: skipped
    title: "Extauth `isuser` reports \"no such user\" when the backend is unreachable"
  - id: IN-01
    severity: info
    disposition: open
    title: "Offset pagination over a changing set feeds a destructive diff"
  - id: IN-02
    severity: info
    disposition: open
    title: "`LOCAL_FRIENDS_ONLY=false` is exposed on server A while reconcile deletes user-managed rosters"
  - id: IN-03
    severity: info
    disposition: open
    title: "Unused values in `ASKED`"
  - id: IN-04
    severity: info
    disposition: open
    title: "Disabled client returns `None` from methods typed as returning lists, and reconcile still does DB work"
  - id: IN-05
    severity: info
    disposition: open
    title: "Same default literals and hostnames kept in several files"
  - id: IN-06
    severity: info
    disposition: open
    title: "Smoke run leaves accounts and a room in the stack, and the admin API trusts a whole private range"
open: 6
total: 10
recorded: 2026-11-29T13:19:26.505Z
---

# Phase 09: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | fixed | 09-REVIEW-FIX.md |
| WR-02 | warning | skipped | 09-REVIEW-FIX.md |
| WR-03 | warning | skipped | 09-REVIEW-FIX.md |
| WR-04 | warning | skipped | 09-REVIEW-FIX.md |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |
| IN-06 | info | open | - |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
