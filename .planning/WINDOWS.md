---
schema_version: 1
open_count: 7
waived_count: 0
fixed_count: 0
total_count: 7
last_updated: 2026-11-29T01:03:49.753Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 01 | unrun-verify | frontend/src/pages/SessionsPage.tsx |  | two-browser Sessions and Change password check not run; docker rebuild failed offline | open |  | 2026-11-27T13:38:22.441Z |  |
| 2 | 01 | unrun-verify | frontend/src/pages/ForgotPasswordPage.tsx |  | Plan 01-10 human-check: click through Mailpit and the mailed reset link in a browser | open |  | 2026-11-27T13:50:15.752Z |  |
| 3 | 01 | unrun-verify | frontend/src/pages/LoginPage.tsx |  | Plan 01-10 human-check: compare Sign in, Register and Forgot password with Appendix B wireframes | open |  | 2026-11-27T13:50:15.828Z |  |
| 4 | 01 | unrun-verify | scripts/smoke.py |  | Plan 01-10 human-check: fresh-clone first-impression click-through in a real browser | open |  | 2026-11-27T13:50:15.897Z |  |
| 5 | 03 | unrun-verify | frontend/src/components/MessageList.tsx |  | 03-09 Task 3 human-check (scrolled-up reader view stays put after a delete in another tab) not run | open |  | 2026-11-28T03:01:25.507Z |  |
| 6 | 03 | unrun-verify | frontend/src/components/Composer.tsx |  | 03-10 task 2 human-check (multi-window typing line on the compose stack) not run | open |  | 2026-11-28T03:04:51.508Z |  |
| 7 | 07 | unrun-verify | scripts/ws_smoke.py |  | 07-15 two-browser click-through human-check not run; deferred to the phase verifier | open |  | 2026-11-29T01:03:49.753Z |  |

````json
[
  {
    "id": 1,
    "kind": "unrun-verify",
    "phase": "01",
    "file": "frontend/src/pages/SessionsPage.tsx",
    "line": null,
    "description": "two-browser Sessions and Change password check not run; docker rebuild failed offline",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-27T13:38:22.441Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 2,
    "kind": "unrun-verify",
    "phase": "01",
    "file": "frontend/src/pages/ForgotPasswordPage.tsx",
    "line": null,
    "description": "Plan 01-10 human-check: click through Mailpit and the mailed reset link in a browser",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-27T13:50:15.752Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 3,
    "kind": "unrun-verify",
    "phase": "01",
    "file": "frontend/src/pages/LoginPage.tsx",
    "line": null,
    "description": "Plan 01-10 human-check: compare Sign in, Register and Forgot password with Appendix B wireframes",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-27T13:50:15.828Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 4,
    "kind": "unrun-verify",
    "phase": "01",
    "file": "scripts/smoke.py",
    "line": null,
    "description": "Plan 01-10 human-check: fresh-clone first-impression click-through in a real browser",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-27T13:50:15.897Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 5,
    "kind": "unrun-verify",
    "phase": "03",
    "file": "frontend/src/components/MessageList.tsx",
    "line": null,
    "description": "03-09 Task 3 human-check (scrolled-up reader view stays put after a delete in another tab) not run",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-28T03:01:25.507Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 6,
    "kind": "unrun-verify",
    "phase": "03",
    "file": "frontend/src/components/Composer.tsx",
    "line": null,
    "description": "03-10 task 2 human-check (multi-window typing line on the compose stack) not run",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-28T03:04:51.508Z",
    "resolved_at": null,
    "milestone": null
  },
  {
    "id": 7,
    "kind": "unrun-verify",
    "phase": "07",
    "file": "scripts/ws_smoke.py",
    "line": null,
    "description": "07-15 two-browser click-through human-check not run; deferred to the phase verifier",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-11-29T01:03:49.753Z",
    "resolved_at": null,
    "milestone": null
  }
]
````
