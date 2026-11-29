---
phase: 09-jabber-client-access
reviewed: 2026-11-29T13:15:00Z
depth: standard
files_reviewed: 43
files_reviewed_list:
  - README.md
  - backend/app/api/internal.py
  - backend/app/core/config.py
  - backend/app/core/lifespan.py
  - backend/app/main.py
  - backend/app/policy.py
  - backend/app/repositories/friendship.py
  - backend/app/repositories/room_ban.py
  - backend/app/schemas/xmpp.py
  - backend/app/services/auth.py
  - backend/app/services/friend_request.py
  - backend/app/services/friendship.py
  - backend/app/services/room.py
  - backend/app/services/room_moderation.py
  - backend/app/services/user.py
  - backend/app/services/user_ban.py
  - backend/app/services/xmpp_client.py
  - backend/app/services/xmpp_sync.py
  - backend/pyproject.toml
  - backend/tests/conftest.py
  - backend/tests/test_api/test_xmpp_auth.py
  - backend/tests/test_api/test_xmpp_sessions.py
  - backend/tests/test_core/test_lifespan.py
  - backend/tests/test_services/test_friend_request.py
  - backend/tests/test_services/test_friendship.py
  - backend/tests/test_services/test_room.py
  - backend/tests/test_services/test_room_moderation.py
  - backend/tests/test_services/test_user_ban.py
  - backend/tests/test_services/test_xmpp_client.py
  - backend/tests/test_services/test_xmpp_sync.py
  - docker-compose.yml
  - xmpp/client/Dockerfile
  - xmpp/client/chat_xmpp/__init__.py
  - xmpp/client/chat_xmpp/client.py
  - xmpp/client/chat_xmpp/smoke.py
  - xmpp/client/pyproject.toml
  - xmpp/ejabberd/Dockerfile
  - xmpp/ejabberd/compile.sh
  - xmpp/ejabberd/ejabberd.yml
  - xmpp/ejabberd/entrypoint.sh
  - xmpp/ejabberd/extauth.py
  - xmpp/ejabberd/mod_local_friends_only.erl
findings:
  critical: 0
  warning: 4
  info: 6
  total: 10
  necessity: 0
status: issues_found
---

# Phase 09: Code Review Report

**Reviewed:** 2026-11-29T13:15:00Z
**Depth:** standard
**Files Reviewed:** 43
**Status:** issues_found

## Summary

Reviewed the Jabber access slice: extauth bridge and internal auth route, XmppClient and the reconcile worker, the post-commit roster and MUC hooks in the friend, ban, room and user services, the ejabberd image and config, the custom Erlang filter, the smoke client, and their tests. The layering follows the repo rules, the extauth wire handling is correct (password split with maxsplit, fail-closed on errors), the secret compare is constant time, and the internal route is not reachable through nginx. No data-loss or auth-bypass defect was found that is reachable in normal use. The real defects are in the reconcile worker (race-prone read order, no failure isolation) and in the Jabber auth throttle design. Nothing was executed against a live compose stack (not permitted); Erlang hook semantics and ejabberd API response shapes were judged from the code, the tests' recorded live fixtures and the smoke script. No structural findings block was provided. Necessity: no findings; necessity-review.md was not consulted because no candidate guard was found.

## Warnings

### WR-01: Reconcile reads the DB before ejabberd, so a concurrent change is undone or destroyed

**File:** `backend/app/services/xmpp_sync.py:29-37` and `backend/app/services/xmpp_sync.py:51-57`
**Issue:** Both passes take the source-of-truth snapshot first and read ejabberd second.
- Rosters: `messaging_username_pairs` runs, then `list_roster_items` runs. If a friendship is removed or a user ban commits and its `delete_rosteritem` post-commit call runs between those two reads, `allowed` still holds the pair and `both` no longer does. The worker re-adds the roster item with subs `both`. The banned or unfriended pair can then message each other over Jabber until the next pass (5 minutes). This breaks the D-21 promise that a ban stops all contact.
- Rooms: `desired` is read, then `muc_online_rooms`. A public room created and mirrored between the two reads is in `mirrored` but not in `desired`, so it is destroyed. It is not re-created for 5 minutes, and occupants are dropped.
The window is small, but the pass runs forever, and the damage in the ban case is a policy violation.
**Fix:** Read the ejabberd state first and the DB second. A stale ejabberd read then only produces idempotent adds and deletes of the current DB truth. For example, in `reconcile_rosters` call `local_roster_pairs("both")` and `("any")` before `policy.messaging_username_pairs(db)`, and in `reconcile_rooms` fetch `online_rooms()` before the `list_public` loop.

### WR-02: One failing ejabberd call aborts the whole reconcile and starves the room pass

**File:** `backend/app/services/xmpp_sync.py:28-37`, `backend/app/services/xmpp_sync.py:84-97`
**Issue:** Every ejabberd call in both passes is unguarded. Any `XmppUnavailable` or unexpected error (for example a `KeyError` on `options[option]`) ends the pass at that item. `run` then retries the full pass every 10 seconds. A single persistent bad item (one roster pair, one room whose options differ in shape) means every item after it is never reconciled, and a roster failure means `reconcile_rooms` never runs at all. The system degrades to "no repair" while looking like it is retrying.
**Fix:** Isolate failures per item and per pass, and re-raise once at the end so `run` still picks the short retry delay.
```python
async def reconcile(self, db: AsyncSession) -> None:
    errors: list[Exception] = []
    for step in (self.reconcile_rosters, self.reconcile_rooms):
        try:
            await step(db)
        except Exception as error:
            logger.exception("Jabber reconcile step %s failed", step.__name__)
            errors.append(error)
    if errors:
        raise errors[0]
```
Apply the same try/continue around each add, delete, create and affiliation call inside the loops.

### WR-03: Per-username Jabber lockout lets anyone block a victim's Jabber login

**File:** `backend/app/services/auth.py:72-93`
**Issue:** The throttle key is `xmpp|<username>` with no source component, and port 5222 is published to the host. Usernames are public (room member lists, friend requests). Five wrong passwords, repeated every 300 seconds, keep any named user locked out of Jabber indefinitely, and the legitimate user's correct password is refused (`retry_after` returns before verifying). A success clears the counter, but the victim cannot succeed while locked. README line 105 states the limit, but not that a third party can trigger it. The web limiter avoids this by keying on IP plus email; extauth sends no client IP, and D-04 chose to drop `mod_fail2ban`.
**Fix:** Do not let failures from unauthenticated callers fully block the correct password. Options: apply the lockout only as a delay or to attempts that fail, and always verify a correct password against a separate small-quota path; or have ejabberd pass the client address (custom auth wrapper or an `access`-based shaper on the c2s listener) and key on `xmpp|ip|username`. At minimum, state the denial-of-service property in the README limits.

### WR-04: Extauth `isuser` reports "no such user" when the backend is unreachable

**File:** `xmpp/ejabberd/extauth.py:19-22`, `xmpp/ejabberd/extauth.py:36`
**Issue:** Every failure (timeout, connection refused, 5xx, 403 on a secret mismatch) maps to `False`. For `auth` that is the right fail-closed answer. For `isuser` it tells ejabberd the account does not exist. During a backend restart or a secret mismatch, messages to existing users are bounced with service-unavailable instead of being stored offline, and presence and roster handling treat real users as missing. `auth_use_cache: false` means ejabberd asks for each such decision, so there is no cached answer to bridge the gap.
**Fix:** The extauth protocol has no error reply, so make the failure visible rather than silent: for `isuser` and `removeuser`, on a transport error exit the script (ejabberd restarts the pool member and logs the failure), or retry once with backoff before answering. At least log at error level so a secret mismatch (403) is not indistinguishable from "user not found".

## Info

### IN-01: Offset pagination over a changing set feeds a destructive diff

**File:** `backend/app/services/xmpp_sync.py:41-48`
**Issue:** `list_public` is paged with `skip=len(desired)` while rooms can be deleted or renamed. A deletion shifts rows left and the next page skips one. A skipped public room is then absent from `desired` but present in `mirrored`, so its live MUC is destroyed. This needs more than 500 public rooms and a concurrent change, but nothing covers it: `ROOM_PAGE_SIZE` appears in no test (K020).
**Fix:** Page by keyset on `chat_id`, or read the full public set in one query of ids, names and descriptions (it feeds only a dict). Add a test with `ROOM_PAGE_SIZE` patched to 2 and three rooms.

### IN-02: `LOCAL_FRIENDS_ONLY=false` is exposed on server A while reconcile deletes user-managed rosters

**File:** `docker-compose.yml:61`, `xmpp/ejabberd/entrypoint.sh:15-19`, `backend/app/services/xmpp_sync.py:34-36`
**Issue:** The switch unlocks client roster editing (`ROSTER_ACCESS=all`), but `reconcile_rosters` always removes every local pair not in the friend list (`present - allowed`). With the switch off on this stack, a user's roster additions disappear within 5 minutes. D-36 says server A always runs with the switch on. The switch is also undocumented in the README.
**Fix:** Remove the compose passthrough for server A until a second server needs it, or skip the delete half of the roster pass when the switch is off.

### IN-03: Unused values in `ASKED`

**File:** `xmpp/ejabberd/extauth.py:12`
**Issue:** `ASKED = {"auth": 2, "isuser": 0, "removeuser": 0}` is only used as a membership test; the integers are never read and suggest a meaning (expected field counts) the code does not use (K015).
**Fix:** `ASKED = frozenset({"auth", "isuser", "removeuser"})`.

### IN-04: Disabled client returns `None` from methods typed as returning lists, and reconcile still does DB work

**File:** `backend/app/services/xmpp_client.py:25-26`, `backend/app/services/xmpp_client.py:107-108`, `backend/app/services/xmpp_sync.py:84-91`
**Issue:** With `XMPP_API_ENABLED=false`, `call` returns `None`. `online_rooms` is annotated `list[str]` but returns `None`, and `room_options` would break `options[option]`; `xmpp_sync` papers over one of them with `or []`. The worker also still loads every friendship and every public room every 5 minutes for no effect (the capacity run uses this flag).
**Fix:** Skip the worker in the lifespan when `not settings.XMPP_API_ENABLED`, and make `online_rooms` return `await self.call(...) or []` so the annotation is true.

### IN-05: Same default literals and hostnames kept in several files

**File:** `docker-compose.yml:34,60`, `backend/app/core/config.py:36`, `xmpp/ejabberd/ejabberd.yml:2-3`, `docker-compose.yml:56-58`
**Issue:** The default secret `chat-xmpp-extauth-secret` is written in compose and in `Settings`; `a.chat.test` and `conference.a.chat.test` are written in the ejabberd macros, compose env, `Settings` and the smoke client; `EJABBERD_MACRO_AUTH_METHOD: external` repeats the yml default. Drift between copies breaks login with a 403 that looks like a wrong password. The default secret is also a known string: only compose-network peers can reach the route (nginx does not proxy `/internal`), so this is low risk, but any container on the network can use the password oracle.
**Fix:** Keep one source: drop the compose duplicates that equal the defaults (backend reads the default; ejabberd defaults come from the yml), and set `XMPP_AUTH_SECRET` only through the one env var that feeds both services.

### IN-06: Smoke run leaves accounts and a room in the stack, and the admin API trusts a whole private range

**File:** `xmpp/client/chat_xmpp/smoke.py:395-470` (main flow), `xmpp/ejabberd/ejabberd.yml:50-54`
**Issue:** Each `docker compose run --rm xmpp-smoke` registers two accounts and a public room (named `x<timestamp>`) and never deletes them. A reviewer who runs it before clicking through the app sees junk users and rooms, and two registrations count against the anonymous write limit per run. Separately, `api_permissions` allows destructive commands (`unregister`, `kick_user`, `destroy_room`) to any address in three private ranges, i.e. any container on the compose network, not just the backend.
**Fix:** End the smoke with web `DELETE` calls for the room and both accounts (the delete-account route already exists). Narrow the admin API grant to the backend with an `api_permissions` entry that requires credentials (for example an oauth or basic-auth admin) instead of an IP range.

---

_Reviewed: 2026-11-29T13:15:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
