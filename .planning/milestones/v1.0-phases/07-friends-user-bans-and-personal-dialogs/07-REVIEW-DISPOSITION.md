---
phase: 07
review: 07-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: deferred
    title: "A message can be committed after the ban/unfriend that should have frozen the dialog"
  - id: WR-02
    severity: warning
    disposition: skipped
    title: "Authorization decisions live in a service and in repository SQL, not in `policy.py`"
  - id: WR-03
    severity: warning
    disposition: skipped
    title: "Friendship-implies-dialog invariant is code-only, and the `assert` turns a violation into a 500 that blocks banning"
  - id: WR-04
    severity: warning
    disposition: deferred
    title: "Friend-request and ban lists have no ORDER BY"
  - id: WR-05
    severity: warning
    disposition: skipped
    title: "Ban, unfriend and send-request mutations update the UI only through the WebSocket event"
  - id: IN-01
    severity: info
    disposition: skipped
    title: "A refused friend request reveals who banned whom"
  - id: IN-02
    severity: info
    disposition: deferred
    title: "Contact action menu duplicated in Sidebar and MemberMenu"
  - id: IN-03
    severity: info
    disposition: deferred
    title: "Ban-by-username field keeps its text after a successful ban"
  - id: IN-04
    severity: info
    disposition: deferred
    title: "Sidebar shows \"No contacts yet\" while a search hides existing contacts"
  - id: IN-05
    severity: info
    disposition: deferred
    title: "DM that disappears from the chat list redirects with a room-worded notice"
  - id: IN-06
    severity: info
    disposition: deferred
    title: "`explain_plans.py` runs `VACUUM FULL` on whichever database `DATABASE_URL` points at"
open: 0
total: 11
recorded: 2026-11-29T01:14:34.252Z
---

# Phase 07: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | deferred | A send that races the ban commits like a message sent just before it; nothing posts after the ban commit |
| WR-02 | warning | skipped | Same user-scoped atomic claim as Phase 6 invitations (room_invitation.py:25); a separate policy read would add a TOCTOU window |
| WR-03 | warning | skipped | mypy narrowing as in message.py:78 and room_invitation.py:69; accept writes friendship and dm_pair in one transaction and the cascades remove both |
| WR-04 | warning | deferred | Row order is left to discretion (07-CONTEXT.md line 136) and not pinned without a consumer |
| WR-05 | warning | skipped | D-12: events drive the lists; the reconnect refetch in plans 07-10 and 07-11 repairs missed events |
| IN-01 | info | skipped | By design: invitations follow S-38 in one direction (D-29) |
| IN-02 | info | deferred | Info: outside the critical and warning fix scope |
| IN-03 | info | deferred | Info: outside the critical and warning fix scope |
| IN-04 | info | deferred | Info: outside the critical and warning fix scope |
| IN-05 | info | deferred | Info: outside the critical and warning fix scope |
| IN-06 | info | deferred | Info: the script runs in the compose backend container against the compose database |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
