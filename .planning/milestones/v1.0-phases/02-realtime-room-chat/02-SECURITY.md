---
phase: "02"
slug: realtime-room-chat
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 2 Security

The ASVS level 1 review checked the planned controls against the current source at grep depth. All 44 planned threats are closed: 37 mitigated, 5 accepted and 2 transferred. No flow was traced end to end. Some controls have since been replaced by stricter successors from later phases (`post_refusal`, `fk_rooms_owner_admin`); the register cites the current code.

## Trust Boundaries

| Boundary | Data crossing | Plan |
|----------|---------------|------|
| browser -> `/ws` handshake (via nginx) | session cookie, Origin and Host headers | 02-02, 02-03 |
| hub -> member sockets | room messages and membership events | 02-02, 02-03, 02-07, 02-17 |
| SPA -> REST rooms, sessions, chats, messages | untrusted ids, names, descriptions, text, paging params | 02-05 to 02-08, 02-17, 02-18 |
| API JSON -> React | room names, descriptions, message text, usernames | 02-10, 02-11, 02-13 |
| npm registry -> build | radix-ui, react-virtuoso, zustand | 02-01, 02-04 |
| verification scripts -> compose database | seeded rows and throwaway accounts | 02-09 |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Evidence | Status |
|-----------|----------|-----------|----------|-------------|----------|--------|
| T-02-SC | Tampering | npm installs of radix-ui, react-virtuoso, zustand | high | mitigate | `frontend/package.json:16,20` exact pins; `frontend/Dockerfile:4` `RUN npm ci` against the reviewed lockfile | closed |
| T-02-01 | Tampering | D-08 ownership storage | medium | mitigate | D-08 recorded in `02-01-SUMMARY.md:14,38` (owner-id-column) | closed |
| T-02-02 | Spoofing | app/realtime/ws.py handshake | high | mitigate | `backend/app/realtime/ws.py:33-34` rejects a missing Origin or one whose netloc differs from Host | closed |
| T-02-04 | Information disclosure | socket subscriptions | high | mitigate | `backend/app/realtime/ws.py:54` topics from `policy.readable_chat_ids` | closed |
| T-02-08 | Information disclosure | hub.revoke_membership vs handshake | high | mitigate | `backend/app/realtime/hub.py:51` per-user `asyncio.Lock` | closed |
| T-02-09 | Spoofing | nginx Host forwarding | high | mitigate | `frontend/nginx.conf:16` `proxy_set_header Host $http_host` on `/ws` | closed |
| T-02-10 | Denial of service | dead or slow peers | low | mitigate | uvicorn default ws ping 20 s / timeout 20 s (no override); full queue closes with 1013, `backend/app/realtime/hub.py:122` | closed |
| T-02-11 | Denial of service | nginx read timeout | low | accept | `frontend/nginx.conf:21` `proxy_read_timeout 3600s`; see Accepted Risks | closed |
| T-02-12 | Information disclosure | sign-out in AppLayout | low | mitigate | `frontend/src/components/AppLayout.tsx:54` `dropOtherUsersData` on sign-out | closed |
| T-02-15 | Spoofing | room names | low | mitigate | `backend/migrations/versions/0005_create_rooms.py:24` `ck_rooms_name_format` `^[a-z0-9._-]{3,32}$`; schema validator `backend/app/schemas/room.py:23-30` | closed |
| T-02-16 | Tampering | ownership | medium | mitigate | `fk_rooms_owner_member` (`0005_create_rooms.py:30`), replaced by the stricter `fk_rooms_owner_admin` in `0008_pin_room_owner_admin.py` | closed |
| T-02-17 | Elevation of privilege | logged-out session's socket | high | mitigate | `backend/app/services/session.py:31` `hub.close_session(session_id, 4401)`; `backend/app/services/user.py:89` `hub.close_user(user_id, 4401)` | closed |
| T-02-18 | Information disclosure / Tampering | DELETE /sessions/{id} | high | mitigate | `backend/app/services/session.py:36` `get_for_user` scopes the delete by the caller | closed |
| T-02-19 | Spoofing | cross-site DELETE | low | accept | SameSite=Lax session cookie (Phase 1); see Accepted Risks | closed |
| T-02-20 | Elevation of privilege | join of private or banned room | high | mitigate | `backend/app/services/room.py:128` `policy.join_refusal` under `with_for_update(of=Room)`, `backend/app/repositories/room.py:33` | closed |
| T-02-21 | Information disclosure | leaver's open sockets | high | mitigate | `backend/app/services/room.py:159` `hub.revoke_membership(..., MembershipCause.left)` after commit | closed |
| T-02-22 | Tampering | owner leave | medium | mitigate | `backend/app/services/room.py:154` `policy.can_leave`; `backend/app/policy.py:120` | closed |
| T-02-23 | Tampering | join racing a future ban | medium | mitigate | `backend/app/repositories/room.py:33,47` `with_for_update` | closed |
| T-02-24 | Information disclosure | GET /chats/{id}/messages and /members | high | mitigate | `backend/app/services/chat.py:22,49` `policy.can_read_chat` before reads | closed |
| T-02-25 | Denial of service | history params | low | mitigate | `backend/app/api/v1/endpoints/messages.py:52` `limit ge=1, le=100` | closed |
| T-02-26 | Tampering | concurrent sends | medium | mitigate | `uq_messages_chat_seq`, `backend/migrations/versions/0004_create_chats.py:65`, `backend/app/models/message.py:26` | closed |
| T-02-27 | Information disclosure | event schemas in OpenAPI | low | accept | Public wire contract; see Accepted Risks | closed |
| T-02-28 | Tampering | scripts/explain_plans.py on the compose DB | medium | mitigate | `scripts/explain_plans.py:556` `await db.rollback()` | closed |
| T-02-29 | Tampering | scripts/ws_smoke.py accounts | low | accept | Throwaway accounts on a local demo stack; see Accepted Risks | closed |
| T-02-30 | Tampering | room names in the sidebar | low | mitigate | No `dangerouslySetInnerHTML` anywhere in `frontend/src` (grep: no match); server CHECK `ck_rooms_name_format` | closed |
| T-02-31 | Tampering | create room form | low | mitigate | Server re-validates the name, `backend/app/schemas/room.py:23-30` | closed |
| T-02-32 | Tampering | room descriptions | medium | mitigate | No `dangerouslySetInnerHTML` in `frontend/src`; descriptions render as React text | closed |
| T-02-33 | Denial of service | search requests | low | mitigate | `frontend/src/pages/PublicRoomsPage.tsx:8` `SEARCH_DELAY_MS = 300`, `:59` `maxLength={100}` | closed |
| T-02-34 | Elevation of privilege | session id in the request | low | transfer | Server-side scope, T-02-18 (`backend/app/services/session.py:36`) | closed |
| T-02-35 | Tampering | MessageRow text | high | mitigate | No `dangerouslySetInnerHTML` in `frontend/src`; `MessageRow` renders `{message.text}` in `whitespace-pre-wrap` | closed |
| T-02-36 | Information disclosure | lastChat:{userId} in localStorage | low | accept | Only a chat id per user; see Accepted Risks | closed |
| T-02-37 | Tampering | accidental leave | low | mitigate | `frontend/src/components/ConfirmDialog.tsx:43` `AlertDialog.Cancel` takes initial focus; UAT test 4 observed focus on Cancel | closed |
| T-02-38 | Elevation of privilege | hidden owner button | low | transfer | Server refuses the owner's leave, T-02-22 (`backend/app/services/room.py:154`) | closed |
| T-02-39 | Denial of service | oversized messages | low | mitigate | `frontend/src/components/Composer.tsx:15` `MAX_BYTES = 3072`; server CHECK `ck_messages_text_size` | closed |
| T-02-40 | Tampering | duplicate sends on retry | low | mitigate | Retry reuses `client_msg_id`; `uq_messages_client_msg` mapped to 409, `backend/app/services/message.py:76` | closed |
| T-02-41 | Information disclosure | ended session's tabs | high | mitigate | `frontend/src/ws/socket.ts:73` 4401 ends the session; 401 on the pre-reconnect check, `socket.ts:84` | closed |
| T-02-42 | Denial of service | reconnect storms | low | mitigate | `frontend/src/ws/socket.ts:31` backoff `min(30000, 500*2^n)` with jitter | closed |
| T-02-43 | Spoofing | socket URL | low | mitigate | `frontend/src/ws/socket.ts:62` URL from `window.location.origin` | closed |
| T-02-03 | Information disclosure | POST /chats/{id}/messages | high | mitigate | `backend/app/services/message.py:25-27` `policy.post_refusal` (successor of `can_post`) answers 403 | closed |
| T-02-05 | Tampering | message text | medium | mitigate | `ck_messages_text_size` `octet_length(text) <= 3072`, `backend/migrations/versions/0004_create_chats.py:67` | closed |
| T-02-06 | Denial of service | hub publish | medium | mitigate | `backend/app/realtime/hub.py:28` `asyncio.Queue(maxsize=256)`; full queue closes with 1013, `hub.py:122` | closed |
| T-02-07 | Tampering | duplicate sends on retry | low | mitigate | `uq_messages_client_msg`, `backend/app/models/message.py:27`; 409 mapping `backend/app/services/message.py:76` | closed |
| T-02-13 | Information disclosure | GET /rooms/ catalog | high | mitigate | `backend/app/repositories/room.py:13` `Room.visibility == "public"` in the catalog query | closed |
| T-02-14 | Denial of service | catalog search | medium | mitigate | `backend/app/repositories/room.py:17-18` `icontains(q, autoescape=True)`; `limit le=100`, `backend/app/api/v1/endpoints/rooms.py:99` | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (handled by another control)*

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-02-01 | T-02-11 | nginx read timeout 3600 s on `/ws`; the 20 s ping bounds dead connections | plan threat model | 2026-11-29 |
| AR-02-02 | T-02-19 | SameSite=Lax cookie is not sent on cross-site DELETE; no state change via GET | plan threat model | 2026-11-29 |
| AR-02-03 | T-02-27 | Event shapes in OpenAPI are the public wire contract the SPA already sees; no secrets | plan threat model | 2026-11-29 |
| AR-02-04 | T-02-29 | `scripts/ws_smoke.py` creates throwaway users and rooms with unique names on a local demo stack | plan threat model | 2026-11-29 |
| AR-02-05 | T-02-36 | `lastChat:{userId}` holds only a chat id; the server re-checks membership on open | plan threat model | 2026-11-29 |

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-29 | 44 | 44 | 0 | gsd-secure-phase (L1 short-circuit, no auditor) |

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-29
