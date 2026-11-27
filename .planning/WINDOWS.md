---
schema_version: 1
open_count: 1
waived_count: 0
fixed_count: 0
total_count: 1
last_updated: 2026-11-27T13:38:22.441Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 01 | unrun-verify | frontend/src/pages/SessionsPage.tsx |  | two-browser Sessions and Change password check not run; docker rebuild failed offline | open |  | 2026-11-27T13:38:22.441Z |  |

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
  }
]
````
