---
phase: "03"
slug: message-actions-and-history
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 3 Security

The ASVS level 1 review checked the planned controls against the Phase 3 source and tests at grep depth. All 30 planned threats are closed: 23 mitigated and 7 accepted. No flow was traced end to end.

## Trust Boundaries

| Boundary | Data crossing | Plan |
|----------|---------------|------|
| SPA -> POST `/api/v1/chats/{chat_id}/messages` | `reply_to_seq` and `text`, untrusted client input | 03-01, 03-06 |
| message rows -> other readers | quote shows the original's author and first line to every chat member | 03-01 |
| browser socket -> `/ws` receive loop | every client frame, untrusted | 03-02 |
| relay -> other members' sockets | relayed typing frame names a user to a chat audience | 03-02 |
| SPA -> GET `/api/v1/chats/{chat_id}/messages` | scroll-driven paging requests; re-read page requests after a reconnect | 03-03, 03-11 |
| SPA -> PATCH / DELETE `/api/v1/chats/{chat_id}/messages/{seq}` | `chat_id`, `seq` and `text` untrusted; actor from the session cookie | 03-04, 03-08, 03-09 |
| service -> other members' sockets | `message.updated` carries the new text; `message.deleted` carries ids only | 03-04 |
| API JSON -> React rows | text, snippet and usernames, all user-controlled | 03-05 |
| `message.updated` -> every tab | new text rendered in other users' browsers | 03-08 |
| `message.deleted` -> every tab | the removal must reach every holder of the text | 03-09 |
| `typing.started` -> React | usernames from other users | 03-10 |
| SPA -> `/ws` | typing frames from the browser | 03-10 |
| verification scripts -> compose database | scripts run against the reviewer-facing stack | 03-07 |
| SPA rendering | when the message list applies measured row heights; no new input or data path | 03-12 |
| check script -> local Chrome | DevTools endpoint on the developer's machine | 03-12 |
| replay scripts -> chat-uat3 database | test messages and deletes through the API | 03-12 |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Evidence | Status |
|-----------|----------|-----------|----------|-------------|----------|--------|
| T-03-01 | Information disclosure | reply_to relationship | high | mitigate | Control: the quote join is scoped to the reply's own chat, `backend/app/repositories/message.py:17-22` (`Message.chat_id == page.c.chat_id`). Sending is gated by `post_refusal`, `backend/app/services/message.py:25-27`. Test: no test covers a quote from another chat; the live quote is tested at `backend/tests/test_api/test_messages.py:70` | closed |
| T-03-02 | Information disclosure | quote of a deleted original | medium | mitigate | Control: live lateral join, no copy, `backend/app/repositories/message.py:17-22,52`. Tests: `backend/tests/test_api/test_messages.py:70,112,804`; `backend/tests/test_repositories/test_message.py:57` | closed |
| T-03-03 | Tampering | reply_to_seq input | medium | mitigate | Control: schema `ge=1`, `backend/app/schemas/message.py:57`. The range check runs after the chat row lock (`UPDATE … RETURNING`, `backend/app/repositories/chat.py:16-21`), in `backend/app/services/message.py:30-38`. DB CHECK at `backend/app/models/message.py:29-31` and `backend/migrations/versions/0006_add_messages_reply_to_seq.py:15`. Tests: `backend/tests/test_api/test_messages.py:90,97,144`; `backend/tests/test_schemas/test_message.py:44`; `backend/tests/test_api/test_id_bounds.py:43` | closed |
| T-03-04 | Spoofing | typing relay | high | mitigate | Control: identity comes from the session, `backend/app/realtime/ws.py:43-44`, and is relayed at `ws.py:111-117`. The frame model holds only `chat_id`, `backend/app/schemas/events.py:173-174`. Tests: `backend/tests/test_realtime/test_typing.py:44` (asserts the session user's id and name); `scripts/ws_smoke.py:193-194` | closed |
| T-03-05 | Information disclosure | typing for a foreign chat | medium | mitigate | Control: topic check at `backend/app/realtime/ws.py:97`, then `policy.can_post` at `ws.py:105-107`. Tests: `backend/tests/test_realtime/test_typing.py:86,103,189` | closed |
| T-03-06 | Denial of service | typing flood | medium | mitigate | Control: per (user, chat) throttle at `backend/app/realtime/ws.py:99-103`, before the first DB session at `:105`; interval at `backend/app/core/config.py:38`. Bounded queue at `backend/app/realtime/hub.py:28` (`maxsize=256`); overflow handling at `hub.py:119-122`. Tests: `backend/tests/test_realtime/test_typing.py:63`; `backend/tests/test_realtime/test_hub.py:54,69`. Deviation: see Notes | closed |
| T-03-07 | Tampering | malformed frames | low | mitigate | Control: `client_message_adapter` at `backend/app/schemas/events.py:201-202`, with bounded `chat_id` at `:174`. `ValidationError` is logged and skipped at `backend/app/realtime/ws.py:66-70`. Test: `backend/tests/test_realtime/test_typing.py:131` | closed |
| T-03-08 | Denial of service | startReached paging | low | mitigate | Control: no new request while one is pending or after a failure, `frontend/src/components/MessageList.tsx:161-163`; stops when `hasOlder` (from `has_more`) is false, `:131-133`; endpoint caps `limit` with `le=100`, `backend/app/api/v1/endpoints/messages.py:52`. Tests: `frontend/src/pages/ChatPage.test.tsx:451,463,481` | closed |
| T-03-09 | Elevation of privilege | edit/delete of someone else's message | high | mitigate | Control: author compared to the session user, `backend/app/policy.py:41,47`, on the locked row, `backend/app/services/message.py:100-106,144-151`. Tests: `backend/tests/test_api/test_messages.py:506,742`; `backend/tests/test_policy.py:182,202` | closed |
| T-03-10 | Elevation of privilege | ex-member edits or deletes old messages | high | mitigate | Control: `post_refusal` (`can_read_chat` plus `can_post`) runs first in edit and delete, `backend/app/services/message.py:97-99,141-143`; `can_post` is inside both policy functions, `backend/app/policy.py:41,47`. Tests: `backend/tests/test_api/test_messages.py:548` (edit after leaving); delete has only the non-member test, `:754` | closed |
| T-03-11 | Information disclosure | seq probing by non-members | medium | mitigate | Control: 403 before the row lookup, `backend/app/services/message.py:97-100,141-144`. Tests: `backend/tests/test_api/test_messages.py:519,754` (403 even for a missing seq) | closed |
| T-03-12 | Tampering | edit/delete race | medium | mitigate | Control: `with_for_update`, `backend/app/repositories/message.py:103-107`, used at `backend/app/services/message.py:100,144`; the loser gets 404 at `:101-102,145-146`. Tests: `backend/tests/test_services/test_message.py:99,134,164` | closed |
| T-03-13 | Denial of service | oversized edit | low | mitigate | Control: `MessageText` checks NUL and 3,072 bytes, `backend/app/schemas/message.py:28-38`; `MessageUpdate` inherits it, `:68`. Blank text refused at `backend/app/services/message.py:108-109`. DB check at `backend/app/models/message.py:28`. Tests: `backend/tests/test_api/test_messages.py:560,655,664,310` | closed |
| T-03-14 | Tampering | MessageRow quote and text | high | mitigate | Control: React text nodes, `frontend/src/components/MessageRow.tsx:55,85-92`. `git grep dangerouslySetInnerHTML\|innerHTML\|markdown` over `frontend/src` finds nothing. Tests: `frontend/src/pages/ChatPage.test.tsx:260,385` | closed |
| T-03-15 | Tampering | reply_to_seq from the client | low | accept | Accepted in `03-06-PLAN.md`: the server checks the range after taking the chat row lock and the DB CHECK backs it, so the client value is never trusted (confirmed by T-03-03) | closed |
| T-03-16 | Tampering | chip and menu labels | low | mitigate | Control: text interpolation only, `frontend/src/components/Composer.tsx:192` (chip), `frontend/src/pages/ChatPage.tsx:289-290` (delete dialog title), `frontend/src/components/MessageRow.tsx:22`. Test: none with markup (the plan promised none) | closed |
| T-03-17 | Tampering | `scripts/explain_plans.py` on the compose DB | medium | mitigate | Control: one session, rolled back in `finally`, `scripts/explain_plans.py:388-389,555-556`. `git grep "commit("` over the script and `backend/app/repositories` finds nothing. Count check in `03-07-PLAN.md:118`; result recorded in `03-07-SUMMARY.md:72` ("12 before and after") | closed |
| T-03-18 | Tampering | `scripts/ws_smoke.py` accounts and rooms | low | accept | Accepted in `03-07-PLAN.md`: throwaway users and one room per run, with unique names, on a local demo stack (names `wsa{RUN}` and `smoke-{RUN}` at `scripts/ws_smoke.py:79,97`) | closed |
| T-03-19 | Elevation of privilege | Edit item visibility | low | accept | Accepted in `03-08-PLAN.md`: the menu only controls display; the server policy refuses non-authors with 403 (confirmed by T-03-09) | closed |
| T-03-20 | Tampering | edited text rendering | medium | mitigate | Control: the edited row is patched into the cache, `frontend/src/chats/messages.ts:49-66`, and rendered as text nodes, `frontend/src/components/MessageRow.tsx:55,90`. Test: `frontend/src/pages/ChatPage.test.tsx:260` (same render path) | closed |
| T-03-21 | Information disclosure | deleted text lingering in tabs | medium | mitigate | Control: `removeMessage` drops the row and nulls quotes, `frontend/src/chats/messages.ts:69-81`, called from `frontend/src/ws/events.ts:33-34`. The deleted-seq record is kept at `frontend/src/state/chatStore.ts:73-78` and filters merges at `messages.ts:37-38,51,122-124`. Tests: `frontend/src/ws/events.test.ts:225`; `frontend/src/chats/messages.test.ts:92` | closed |
| T-03-22 | Elevation of privilege | Delete item visibility | low | accept | Accepted in `03-09-PLAN.md`: the menu only controls display; the server answers 403 to non-authors (`backend/app/services/message.py:148-151`) | closed |
| T-03-23 | Tampering | TypingLine names | medium | mitigate | Control: template string rendered as one text child, `frontend/src/components/TypingLine.tsx:6-11,24-29`. Test: `frontend/src/components/TypingLine.test.tsx:87` (markup in a username, no `<b>` element) | closed |
| T-03-24 | Denial of service | client typing frames | low | mitigate | Control: at most one signal per 3 s, `frontend/src/components/Composer.tsx:16,216-218`; nothing is sent while the socket is not open, `frontend/src/ws/socket.ts:102-103`; the server throttles again at `backend/app/realtime/ws.py:99-103`. Tests: `frontend/src/components/Composer.test.tsx:671,697`; `frontend/src/ws/socket.test.ts:345` | closed |
| T-03-25 | Information disclosure | late page resurrecting a deleted message | medium | mitigate | Control: the deleted-seq filter runs on every page, `frontend/src/chats/messages.ts:122-124` (re-read) and `:37-38` (merge). Test: `frontend/src/chats/messages.test.ts:92` (delete while a request is held) | closed |
| T-03-26 | Denial of service | re-read request volume | low | accept | Accepted in `03-11-PLAN.md` under D-08: about 100 requests one after another for 10,000 messages; reconnects are rare. The loop awaits each request, `frontend/src/chats/messages.ts:118-119`, and each passes the history policy, `backend/app/services/message.py:175-176` | closed |
| T-03-27 | Denial of service | MessageList row size handling in the ResizeObserver callback | low | mitigate | Control: `skipAnimationFrameInResizeObserver`, `frontend/src/components/MessageList.tsx:175`. Run evidence: `03-12-SUMMARY.md:84-95` (about 1 error per page, including runs at a 4x CPU throttle). No automated test, because jsdom cannot see the shift. See Notes | closed |
| T-03-28 | Tampering | replay scripts on the chat-uat3 database | low | accept | Accepted in `03-12-PLAN.md`: a local UAT stack with test accounts; a few sends and five deletes of the user's own messages through the normal API and policy; the default compose project is not touched | closed |
| T-03-29 | Information disclosure | `scripts/history_prepend_frames.mjs` DevTools endpoint and credentials | low | mitigate | Control: `--remote-debugging-port=0` with no `--remote-debugging-address`, so Chrome stays on loopback, `scripts/history_prepend_frames.mjs:85`. Fresh temporary profile at `:82`; Chrome killed and profile removed in `finally`, `:169-176`. Credentials come only from argv, `:10,43`; `git grep -i passw` finds no literal password | closed |
| T-03-SC | Tampering | npm/pip installs | low | accept | Accepted in `03-01-PLAN.md` through `03-12-PLAN.md`: the phase installs no package. None of the 60 phase-3 commits (`--grep '(03-'`) touch `frontend/package.json`, `frontend/package-lock.json`, `backend/pyproject.toml` or `backend/uv.lock` | closed |

## Accepted Risks

| Threat | Basis |
|--------|-------|
| T-03-15 | Accepted in `03-06-PLAN.md`: the server checks the range after taking the chat row lock and the DB CHECK backs it, so the client value is never trusted (confirmed by T-03-03) |
| T-03-18 | Accepted in `03-07-PLAN.md`: throwaway users and one room per run, with unique names, on a local demo stack (names `wsa{RUN}` and `smoke-{RUN}` at `scripts/ws_smoke.py:79,97`) |
| T-03-19 | Accepted in `03-08-PLAN.md`: the menu only controls display; the server policy refuses non-authors with 403 (confirmed by T-03-09) |
| T-03-22 | Accepted in `03-09-PLAN.md`: the menu only controls display; the server answers 403 to non-authors (`backend/app/services/message.py:148-151`) |
| T-03-26 | Accepted in `03-11-PLAN.md` under D-08: about 100 requests one after another for 10,000 messages; reconnects are rare. The loop awaits each request, `frontend/src/chats/messages.ts:118-119`, and each passes the history policy, `backend/app/services/message.py:175-176` |
| T-03-28 | Accepted in `03-12-PLAN.md`: a local UAT stack with test accounts; a few sends and five deletes of the user's own messages through the normal API and policy; the default compose project is not touched |
| T-03-SC | Accepted in `03-01-PLAN.md` through `03-12-PLAN.md`: the phase installs no package. None of the 60 phase-3 commits (`--grep '(03-'`) touch `frontend/package.json`, `frontend/package-lock.json`, `backend/pyproject.toml` or `backend/uv.lock` |

## Notes

Observations from the review. None leaves a threat open.

| Threat ID | Observation |
|-----------|-------------|
| T-03-06 | The plan says "1013 on overflow". The code drops a typing frame when the queue is full and keeps the socket open (`droppable=True`, `backend/app/realtime/ws.py:119`, `backend/app/realtime/hub.py:119-122`); other frames still close with 1013. The change came from a review fix, recorded in `03-REVIEW-FIX.iter2.md:48`, which is untracked. The queue stays bounded, so the threat stays closed. The register text is out of date |
| T-03-27 | The bound of 2 errors per measured page is a check the executor reads by eye (`03-12-PLAN.md:196`). The script's exit code does not enforce it: `scripts/history_prepend_frames.mjs:165` accepts any number of "ResizeObserver loop" errors |
| T-03-17 | `reset_dead_tuples` runs `VACUUM FULL` in autocommit mode on the compose DB (`scripts/explain_plans.py:274-281`). It changes no rows but takes exclusive table locks while it runs |
| T-03-01, T-03-10 | Missing tests: nothing tests a quote from another chat, and nothing tests a delete after leaving. Both controls exist in code |

## Security Audit Trail

| Date | Planned threats | Closed | Blocking open |
|------|-----------------|--------|---------------|
| 2026-11-29 | 30 | 30 | 0 |

## Security Audit 2026-11-29

| Metric | Count |
|---|---|
| Threats found | 30 |
| Closed | 30 |
| Open | 0 |
