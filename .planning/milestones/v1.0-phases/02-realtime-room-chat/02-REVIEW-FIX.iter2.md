---
phase: 02-realtime-room-chat
fixed_at: 2026-11-28T00:00:00Z
review_path: /Users/razmik.zakharyan/Desktop/Chat/.planning/phases/02-realtime-room-chat/02-REVIEW.md
iteration: 1
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 02: Code Review Fix Report

**Fixed at:** 2026-11-28
**Source review:** .planning/phases/02-realtime-room-chat/02-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 5
- Fixed: 5
- Skipped: 0

Info findings (IN-01 to IN-06) are out of scope for `critical_warning` and remain in REVIEW.md.

**Verification:** run in the isolated worktree (dependencies installed there with `npm ci` and `uv sync`), then fast-forwarded onto the branch. Backend after CR-01: `pytest -q` 254 passed, `ruff check` clean, `ruff format --check` clean, `mypy app` clean. Frontend after WR-04: `vitest` 135 passed, `biome check` clean, `vite build` ok. Each new test was shown to fail with its fix reverted.

## Fixed Issues

### CR-01: WebSocket stays authorized after the session expires

**Files modified:** `backend/app/realtime/ws.py`, `backend/tests/test_realtime/test_ws.py`
**Commit:** 6a9b370
**Applied fix:** a `call_later` timer on the connection closes it with 4401 at session expiry (via `hub.close`); cancelled in the handler's `finally`. Test sets a session to expire in 0.5 s and expects the 4401 close; it times out if the timer is removed.

### WR-01: Sign-out stops the socket before the logout request succeeds

**Files modified:** `frontend/src/components/AppLayout.tsx`, `frontend/src/App.test.tsx`
**Commit:** 7b30fe4
**Applied fix:** fixed by the ruled alternative, not REVIEW.md's. `stopSocket()` stays first in `mutationFn` (plan 02-16, RESEARCH.md Pitfall 4); the mutation's `onError` restarts the socket with `startSocket`. Test: failing logout gives a second socket, the first closed with 1000, user still signed in.

### WR-02: Client store survives sign-out

**Files modified:** `frontend/src/auth/useMe.ts`, `frontend/src/App.test.tsx`
**Commit:** 2098f23
**Applied fix:** `dropOtherUsersData` also runs `useChatStore.setState(useChatStore.getInitialState())`, covering sign-in and sign-out. `revoked[chatId]` is not cleared on rejoin, per ruling. Test checks pending and revoked are empty after sign-out.

### WR-03: Failed catch-up after reconnect is swallowed

**Files modified:** `frontend/src/ws/socket.ts`, `frontend/src/ws/socket.test.ts`
**Commit:** 544a961
**Applied fix:** on resync failure the chat's messages query is reset with `queryClient.resetQueries({ queryKey: messagesKey(chatId), exact: true })`, so the active query refetches from scratch. Reset rather than `removeQueries` because the query is observed and removal would not trigger a reload. Test fails if the error is swallowed again.

### WR-04: Duplicate-send recovery can leave a message stuck in "sending"

**Files modified:** `frontend/src/pages/ChatPage.tsx`, `frontend/src/pages/ChatPage.test.tsx`
**Commit:** 9476095
**Applied fix:** fixed by the ruled alternative, not REVIEW.md's. The endpoint is unchanged (D-34 keeps 409 plus resync). After the 409 resync, `post()` removes that `client_msg_id` from the pending rows, since a 409 proves the message is stored. Test: 409 with a resync that returns nothing leaves no pending row.

---

_Fixed: 2026-11-28_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
