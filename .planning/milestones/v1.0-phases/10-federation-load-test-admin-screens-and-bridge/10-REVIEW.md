---
phase: 10-federation-load-test-admin-screens-and-bridge
reviewed: 2026-11-30T07:20:00Z
depth: standard
files_reviewed: 29
files_reviewed_list:
  - xmpp/ejabberd/ejabberd.yml
  - docker-compose.yml
  - xmpp/client/chat_xmpp/client.py
  - xmpp/client/chat_xmpp/smoke.py
  - xmpp/ejabberd/archive.yml
  - xmpp/ejabberd/entrypoint.sh
  - xmpp/ejabberd/Dockerfile
  - backend/migrations/env.py
  - backend/migrations/versions/0013_add_users_is_admin.py
  - backend/app/models/user.py
  - backend/app/schemas/user.py
  - backend/app/core/config.py
  - backend/app/services/auth.py
  - backend/app/core/lifespan.py
  - backend/app/services/xmpp_client.py
  - backend/app/services/user.py
  - backend/app/schemas/admin.py
  - backend/app/services/admin.py
  - backend/app/api/v1/endpoints/admin.py
  - backend/app/repositories/xmpp_archive.py
  - backend/app/policy.py
  - backend/app/api/v1/api.py
  - backend/app/loadtest_accounts.py
  - xmpp/client/chat_xmpp/loadtest.py
  - backend/app/services/xmpp_gateway.py
  - backend/app/services/xmpp_inbound.py
  - backend/pyproject.toml
  - backend/app/schemas/message.py
  - backend/app/services/message.py
findings:
  critical: 0
  warning: 6
  info: 7
  total: 13
  necessity: 2
status: issues_found
---

# Phase 10: Code Review Report

**Reviewed:** 2026-11-30T07:20:00Z
**Depth:** standard
**Files Reviewed:** 29 (source files from the config list; test files and the generated `schema.d.ts` read only to confirm behaviour)
**Status:** issues_found

## Summary

Reviewed the Phase 10 diff (base `ae335e9`) across the ejabberd federation config, the compose additions, the Jabber bridge (gateway component and inbound handler), the site-admin and admin-screen path, the federation-traffic query, the load-test tooling and the Alembic `include_name` change. No security blocker found: the admin endpoints enforce `is_admin` server-side, inbound Jabber senders are checked against the local domain and the DM policy, JIDs are built only from validated usernames, and there are no lazy imports, `noqa`, defensive `getattr`, or comment-rule violations in the diff.

Two items you asked about:

- **`migrations/env.py` `include_name` signature: confirmed.** Pyright reproduces the error at `env.py:23` and `env.py:33` (see WR-01). mypy does not cover `migrations/`, so it never sees it.
- **`xmpp_gateway.py` `send_dialog_message`: dismissed.** `author` is used at line 44 (log) and in `mfrom` at line 46 onward, `partner` builds `mto`, `text` is `mbody`, and `self` is used. Pyright reports no diagnostic for that file. The only genuinely unused parameter in the phase is `parent_names` in `env.py:13`, which is likely what was misattributed.

Probed: the `connection_failed`/`disconnected` reconnect handlers in `GatewayComponent` stack with slixmpp's own retry loop, but a 40 s run against a closed port showed one attempt every 2 s and no pile-up, so no finding.

## Warnings

### WR-01: `include_name` type does not match Alembic's `IncludeNameFn`

**File:** `backend/migrations/env.py:13`
**Issue:** `parent_names: Mapping[str, str | None]` is not accepted where Alembic expects `MutableMapping[Literal["schema_name", "table_name", "schema_qualified_table_name"], str | None]`. `Mapping` is invariant in its key type, so `Literal[...]` is not assignable to `str`. Pyright fails both `context.configure(... include_name=include_name)` calls (lines 23 and 33). The parameter is also never read. mypy is not run on `migrations/`, so CI would not catch it.
**Fix:** The parameter is unused, so type it loosely and drop the `Mapping` import:
```python
def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    return type_ != "table" or name in target_metadata.tables
```
(`type_: str` is fine: a wider parameter type is accepted.)

### WR-02: Federation endpoint returns 500 when ejabberd's `archive` table does not exist, and the UI blames the Jabber server

**File:** `backend/app/services/admin.py:66`, `backend/app/repositories/xmpp_archive.py:6`, `frontend/src/pages/AdminPage.tsx:11`
**Issue:** The query reads `archive`, a table ejabberd creates itself, and only when `XMPP_ARCHIVE=sql` (entrypoint default is `off`) and only after ejabberd has started. The backend starts first. If the admin opens the tab in that window, or the archive is off, `db.execute` raises `ProgrammingError: relation "archive" does not exist` and the endpoint returns 500. Nothing catches it. `Banner` then shows "Jabber server unavailable" for every error (403, 500, 503), so the real cause is hidden.
**Fix:** Catch the missing table in the repository or service and return an empty domain list, or raise a 503 with a distinct detail ("Message archive not available"). Show `error.detail` in the banner instead of a fixed string. Add a repository test with no `archive` table.

### WR-03: Publicly known site-admin credentials are created on every fresh deployment with no warning

**File:** `backend/app/core/config.py:39-40`, `backend/app/services/auth.py:113-128`
**Issue:** `ADMIN_PASSWORD` defaults to `admin12345` and `ADMIN_EMAIL` to `admin@chat.test`. Both are in the repo and the README. Any instance started without overriding them has a privileged account that exposes every connected user's JID and IP address through `/api/v1/admin/xmpp/connections`. The account can also sign in to Jabber. The README documents the defaults, so this is deliberate for the jam. Nothing at runtime tells an operator who forgot to override them.
**Fix:** In `ensure_site_admin`, log a warning when `settings.ADMIN_PASSWORD` equals the shipped default, and let the compose file pass `ADMIN_PASSWORD` through unchanged so reviewers can override it.

### WR-04: Jabber bridge ignores `XMPP_API_ENABLED`

**File:** `backend/app/core/lifespan.py:33`, `backend/app/services/xmpp_gateway.py:22-29`
**Issue:** `XMPP_API_ENABLED=false` turns off the whole ejabberd integration in `XmppClient.call`, and `xmpp_sync` rides on that. `xmpp_bridge.start` is called unconditionally. With the flag off and no ejabberd reachable (local dev, any test that runs the real lifespan), the component retries `ejabberd:5347` every 2 s for the life of the process and logs a warning each time. `grep` confirms the flag is read only in `xmpp_client.py:18`.
**Fix:**
```python
if settings.XMPP_API_ENABLED:
    xmpp_bridge.start(on_message=deliver_jabber_message)
```
`xmpp_bridge.stop()` already handles `component is None`.

### WR-05: Redundant policy pre-check in the inbound handler

**File:** `backend/app/services/xmpp_inbound.py:54-58`
**Category:** necessity
**Issue:** Already-defended-elsewhere. `message_service.send` calls `policy.post_refusal` first thing (`services/message.py:27-29`) and raises 403 on refusal. The handler already maps 403 to the same `policy-violation` refusal (`xmpp_inbound.py:62-63`). The pre-check runs the same query a second time and produces the same outcome. Only the `dialog is None` test is needed.
**Fix:**
```python
if dialog is None:
    refuse(msg, "policy-violation", STRANGER_REFUSAL)
    return
```
Drop the `policy` import. The 403 branch below keeps covering bans and ended friendships.

### WR-06: Inbound handler loses the message silently on any non-`HTTPException` failure

**File:** `backend/app/services/xmpp_inbound.py:45-68`
**Issue:** Only `HTTPException` is caught around `message_service.send`. A DB error, an `IntegrityError` that `send` re-raises, or a failure in the user lookups leaves the slixmpp handler task with an unhandled exception. The Jabber sender gets no stanza back and believes the message was delivered, which is worse than the explicit `internal-server-error` the handler already sends for HTTP errors.
**Fix:** Add an outer `except Exception` that logs with `logger.exception` and calls `refuse(msg, "internal-server-error", "The message could not be delivered")`. Keep the existing `HTTPException` branches.

## Info

### IN-01: `remove_mam_for_user` after `unregister` is likely redundant, and noisy when the archive is off

**File:** `backend/app/services/user.py:113`
**Category:** necessity
**Issue:** Likely already-defended-elsewhere, resting on judgment about ejabberd internals: unregistering through the API runs ejabberd's `remove_user` hook, which mod_mam uses to delete the user's archive. The repo does not prove it either way, and no test or smoke step shows archive rows surviving an `unregister`. When `XMPP_ARCHIVE=off`, `mod_mam` is not loaded (`ejabberd.yml` has none), so the call fails and `run_after_commit` logs a warning with a stack trace on every account deletion.
**Fix:** Confirm with a smoke step (delete an account, check `archive` rows). If the hook covers it, remove the call and the `remove_mam_for_user` entries in `xmpp_client.py` and `ejabberd.yml`.

### IN-02: Direction detection in the federation query is a substring match on stored XML

**File:** `backend/app/repositories/xmpp_archive.py:10`
**Issue:** `strpos(xml, ' from=''' || bare_peer) > 0` searches the whole stanza, body included. It also depends on ejabberd storing `from` with single quotes. The repository tests build the XML by hand (`test_xmpp_archive.py:30-33`), so they confirm the query against the author's assumption, not against ejabberd's output.
**Fix:** Restrict the match to the opening tag, for example `strpos(substring(xml from '^<message[^>]*>'), ' from=''' || bare_peer) > 0`, and confirm against a row ejabberd wrote (the smoke federation step already produces one).

### IN-03: `assert` guards a post-commit path

**File:** `backend/app/services/message.py:102`
**Issue:** `partner_id` is typed `int | None`. If the partner row vanished between commit and callback, the assert raises inside `bridge()`. `run_after_commit` swallows it, but the log shows an `AssertionError` stack instead of a clear reason. It is also stripped under `python -O`.
**Fix:** `if partner is None: return`.

### IN-04: Same default value written in several places

**File:** `docker-compose.yml:134,145`, `xmpp/client/chat_xmpp/loadtest.py:20`, `backend/app/core/config.py:55`, `xmpp/ejabberd/archive.yml:8,11`, `xmpp/ejabberd/ejabberd.yml:11`
**Issue:** `loadtest-pass-1` is the default in three files, and the gateway secret in `config.py`, `ejabberd.yml` and the compose fallback. `archive.yml` hard-codes the vhost `a.chat.test` (while `ejabberd.yml` makes the host a macro) and the Postgres credentials `chat/chat`. Changing one copy silently breaks the stack: the archive stops applying to a renamed host, and load-test logins fail if the backend and client defaults diverge.
**Fix:** Leave the compose value empty for the backend only if the client default is also empty-and-required, or pass the same `${LOADTEST_PASSWORD:-loadtest-pass-1}` to both services. Key `append_host_config` off the macro if ejabberd supports it, otherwise note the coupling next to the host macro.

### IN-05: Refusal text is wrong for non-stranger refusals

**File:** `backend/app/services/xmpp_inbound.py:57,63`
**Issue:** Every `policy-violation` carries "Messages from strangers are rejected", including bans, an ended friendship, or any other `post_refusal` reason. The Jabber user is told they are a stranger when they are blocked.
**Fix:** Use `exc.detail` from the 403 (or the `post_refusal` string) as the error text, and keep the stranger text only for `dialog is None`.

### IN-06: Load-test client helpers are brittle

**File:** `xmpp/client/chat_xmpp/client.py:76`, `xmpp/client/chat_xmpp/loadtest.py:92,110`
**Issue:** `'"code":10090' in body` depends on ejabberd's JSON having no space after the colon. `login()` catches only `AuthRefused`, `TimeoutError` and `OSError`; any other exception propagates out of `asyncio.gather` and aborts the run with every other session still open. `register_peer_account` uses blocking `urllib` inside the async `federation()` smoke step, which is harmless for one call.
**Fix:** Parse the body with `json.loads(body).get("code") == 10090`. Use `asyncio.gather(*tasks, return_exceptions=True)` and treat non-session results as failed logins.

### IN-07: Base and subclass names are inverted

**File:** `backend/app/schemas/message.py:55,68`
**Issue:** `BridgedMessageCreate` is the base class (optional `client_msg_id`), and the public API model `MessageCreate` extends it. A reader expects the API model to be the base and the bridge variant the specialization, and `MessageService.send` is typed to the "bridged" class for all callers.
**Fix:** Rename the base to something neutral such as `NewMessage` (or `MessageDraft`) and keep `MessageCreate` and the bridge call site as subclasses/users of it.

---

_Reviewed: 2026-11-30T07:20:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
