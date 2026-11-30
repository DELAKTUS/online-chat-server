---
phase: 10
review: 10-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "`include_name` type does not match Alembic's `IncludeNameFn`"
  - id: WR-02
    severity: warning
    disposition: skipped
    title: "Federation endpoint returns 500 when ejabberd's `archive` table does not exist, and the UI blames the Jabber server"
  - id: WR-03
    severity: warning
    disposition: skipped
    title: "Publicly known site-admin credentials are created on every fresh deployment with no warning"
  - id: WR-04
    severity: warning
    disposition: fixed
    title: "Jabber bridge ignores `XMPP_API_ENABLED`"
  - id: WR-05
    severity: warning
    disposition: fixed
    title: "Redundant policy pre-check in the inbound handler"
  - id: WR-06
    severity: warning
    disposition: fixed
    title: "Inbound handler loses the message silently on any non-`HTTPException` failure"
  - id: IN-01
    severity: info
    disposition: open
    title: "`remove_mam_for_user` after `unregister` is likely redundant, and noisy when the archive is off"
  - id: IN-02
    severity: info
    disposition: open
    title: "Direction detection in the federation query is a substring match on stored XML"
  - id: IN-03
    severity: info
    disposition: open
    title: "`assert` guards a post-commit path"
  - id: IN-04
    severity: info
    disposition: open
    title: "Same default value written in several places"
  - id: IN-05
    severity: info
    disposition: open
    title: "Refusal text is wrong for non-stranger refusals"
  - id: IN-06
    severity: info
    disposition: open
    title: "Load-test client helpers are brittle"
  - id: IN-07
    severity: info
    disposition: open
    title: "Base and subclass names are inverted"
open: 7
total: 13
recorded: 2026-11-30T07:17:56.970Z
---

# Phase 10: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | fixed | 10-REVIEW-FIX.md |
| WR-02 | warning | skipped | 10-REVIEW-FIX.md |
| WR-03 | warning | skipped | 10-REVIEW-FIX.md |
| WR-04 | warning | fixed | 10-REVIEW-FIX.md |
| WR-05 | warning | fixed | 10-REVIEW-FIX.md |
| WR-06 | warning | fixed | 10-REVIEW-FIX.md |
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
