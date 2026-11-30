---
phase: 09
fixed_at: 2026-11-29T13:18:52.578Z
review_path: .planning/phases/09-jabber-client-access/09-REVIEW.md
iteration: 1
findings_in_scope: 4
fixed: 1
skipped: 3
status: partial
---

# Phase 09: Code Review Fix Report

**Fixed at:** 2026-11-29T13:18:52.578Z
**Source review:** .planning/phases/09-jabber-client-access/09-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 4
- Fixed: 1
- Skipped: 3

Verification ran in the main checkout (no worktree: other sessions share the tree, per dispatch rules). Gates: full backend pytest (992 passed), ruff check, ruff format --check, mypy app all pass.

## Fixed Issues

### WR-01: Reconcile reads the DB before ejabberd, so a concurrent change is undone or destroyed

**Files modified:** `backend/app/services/xmpp_sync.py`, `backend/tests/test_services/test_xmpp_sync.py`
**Commit:** 7b5ff8a
**Applied fix:** `reconcile_rosters` reads both ejabberd roster listings before `policy.messaging_username_pairs` and deletes stale items before adding missing ones. `reconcile_rooms` reads `online_rooms`, then options and outcast affiliations of every mirrored room, before `list_public` and `banned_usernames_by_room`. Writes are unchanged otherwise (destroy, create, title/description repair, outcast set before clear). Status: fixed: requires human verification (ordering logic).
New tests: pair banned during the ejabberd read is not re-added; stale item deleted before a failing add aborts the pass; outcast set during the ejabberd read is not reset to none. Each failed once with its order reverted, then passed after restore. The existing room test used hard-coded room id 9 with a substring assertion that collided with a generated id once the new tests shifted sequence values; it now uses id 99999 and compares the exact room argument.

## Skipped Issues

### WR-02: One failing ejabberd call aborts the whole reconcile and starves the room pass

**Reason:** Skipped per orchestrator triage. Whole-pass retry after XMPP_RECONCILE_RETRY_SECONDS is planned behaviour (plan 09-09); per-item isolation would cost one 5 s timeout per item during an outage. The safety half is covered by WR-01 (deletes before adds).

### WR-03: Per-username Jabber lockout lets anyone block a victim's Jabber login

**Reason:** Skipped per orchestrator triage. Accepted risk AR-09-01 / T-09-04 (user decision D-04); the README states the limit.

### WR-04: Extauth `isuser` reports "no such user" when the backend is unreachable

**Reason:** Skipped per orchestrator triage. The extauth protocol has no error reply, `auth` must stay fail-closed, and the failure is already logged to stderr (xmpp/ejabberd/extauth.py:23).

---

_Fixed: 2026-11-29T13:18:52.578Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
