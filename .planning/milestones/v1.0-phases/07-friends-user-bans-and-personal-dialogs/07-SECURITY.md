---
phase: "07"
slug: friends-user-bans-and-personal-dialogs
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 7 Security

The ASVS level 1 review checked each planned control against the Phase 7 source and tests at grep depth. All 44 planned threats are closed: 39 mitigations have evidence in code or tests, and the 5 accepted risks are logged below. No high or critical threat remains open.

## Trust Boundaries

| Boundary | Data crossing |
|----------|---------------|
| Browser and friend, friendship and user-ban routes | Usernames as free text, request ids and user ids; the actor comes from the session cookie |
| Service and realtime hub | friend_request.*, friendship.* and user_ban.* events, published after the commit to user topics only |
| Presence tracker and dialog topics | Status changes routed through dialog topics; frozen dialogs are excluded from the publish set and the snapshot |
| Application and PostgreSQL | Pair-order checks, one pending request per pair, the advisory pair lock and the user cascades, enforced for every writer |
| Server data and the DOM | Usernames and request texts rendered as plain text |
| Scripts and the compose database | EXPLAIN and smoke seeds that must roll back |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Evidence | Status |
|-----------|----------|-----------|----------|-------------|----------|--------|
| T-07-01 | Elevation of privilege | DELETE /friend-requests/{id} (IDOR) | high | mitigate | [friend_request.py:43](../../../backend/app/repositories/friend_request.py#L43), [test_friend_requests.py:39](../../../backend/tests/test_api/test_friend_requests.py#L39) | closed |
| T-07-02 | Tampering | request text | medium | mitigate | [friend_request.py:15](../../../backend/app/schemas/friend_request.py#L15), [friend_request.py:19](../../../backend/app/schemas/friend_request.py#L19), [friend_request.py:26](../../../backend/app/models/friend_request.py#L26) | closed |
| T-07-03 | Information disclosure | friend_request.* audience | medium | mitigate | [friend_request.py:29](../../../backend/app/services/friend_request.py#L29) | closed |
| T-07-04 | Denial of service | request spam | low | accept | accepted risk (see below) | closed |
| T-07-05 | Information disclosure | username lookup | low | accept | accepted risk (see below) | closed |
| T-07-SC | Tampering | npm/pip installs | low | accept | accepted risk (see below) | closed |
| T-07-06 | Tampering | pair state races | high | mitigate | [friendship.py:34](../../../backend/app/repositories/friendship.py#L34), [friend_request.py:53](../../../backend/app/services/friend_request.py#L53), [user_ban.py:60](../../../backend/app/services/user_ban.py#L60), [friendship.py:46](../../../backend/app/services/friendship.py#L46) | closed |
| T-07-07 | Information disclosure | ban inference from refusals | medium | mitigate | [friend_request.py:56](../../../backend/app/services/friend_request.py#L56) | closed |
| T-07-08 | Elevation of privilege | messaging rule drift | high | mitigate | [friendship.py:11](../../../backend/app/repositories/friendship.py#L11), [policy.py:29](../../../backend/app/policy.py#L29), [chat_member.py:12](../../../backend/app/repositories/chat_member.py#L12) | closed |
| T-07-09 | Elevation of privilege | accept by a non-recipient (IDOR) | high | mitigate | [friend_request.py:35](../../../backend/app/repositories/friend_request.py#L35), [friend_request.py:19](../../../backend/app/repositories/friend_request.py#L19) | closed |
| T-07-10 | Information disclosure | dialog membership | high | mitigate | [friend_request.py:86](../../../backend/app/services/friend_request.py#L86), [policy.py:19](../../../backend/app/policy.py#L19) | closed |
| T-07-11 | Tampering | accept racing a ban | high | mitigate | [friend_request.py:53](../../../backend/app/services/friend_request.py#L53), [friend_request.py:54](../../../backend/app/services/friend_request.py#L54) | closed |
| T-07-12 | Elevation of privilege | admin rights in a dialog | medium | mitigate | [friend_request.py:12](../../../backend/app/services/friend_request.py#L12) | closed |
| T-07-13 | Information disclosure | chat list partner fields | medium | mitigate | [chat_member.py:51](../../../backend/app/repositories/chat_member.py#L51) | closed |
| T-07-14 | Tampering | client trusts can_post | low | accept | accepted risk (see below) | closed |
| T-07-15 | Denial of service | chat-list cost | medium | mitigate | [chat_member.py:40](../../../backend/app/repositories/chat_member.py#L40), [explain_plans.py:511](../../../scripts/explain_plans.py#L511) | closed |
| T-07-16 | Tampering | writes into a read-only dialog via edit, delete, upload or typing | high | mitigate | [policy.py:23](../../../backend/app/policy.py#L23), [message.py:25](../../../backend/app/services/message.py#L25), [attachment.py:103](../../../backend/app/services/attachment.py#L103), [ws.py:106](../../../backend/app/realtime/ws.py#L106) | closed |
| T-07-17 | Information disclosure | a third user reading a dialog or its files | high | mitigate | [attachment.py:152](../../../backend/app/services/attachment.py#L152), [test_dialogs.py:54](../../../backend/tests/test_api/test_dialogs.py#L54) | closed |
| T-07-18 | Elevation of privilege | room-only routes on a dialog id (join, invite, moderation) | high | mitigate | [test_dialogs.py:135](../../../backend/tests/test_api/test_dialogs.py#L135) | closed |
| T-07-19 | Information disclosure | ban inference from the read-only text | low | mitigate | [policy.py:30](../../../backend/app/policy.py#L30) | closed |
| T-07-20 | Tampering | remove another pair's friendship | medium | mitigate | [friendship.py:47](../../../backend/app/repositories/friendship.py#L47), [friendship.py:49](../../../backend/app/services/friendship.py#L49) | closed |
| T-07-21 | Elevation of privilege | banned user reaching the banner through invitations | high | mitigate | [policy.py:76](../../../backend/app/policy.py#L76), [room_invitation.py:43](../../../backend/app/services/room_invitation.py#L43) | closed |
| T-07-22 | Information disclosure | friendship.deleted audience | low | mitigate | [friendship.py:13](../../../backend/app/services/friendship.py#L13), [friendship.py:22](../../../backend/app/services/friendship.py#L22) | closed |
| T-07-23 | Information disclosure | ban leaked to the banned user | medium | mitigate | [user_ban.py:14](../../../backend/app/services/user_ban.py#L14), [user_ban.py:47](../../../backend/app/services/user_ban.py#L47) | closed |
| T-07-24 | Tampering | partial ban (friendship kept beside a ban) | high | mitigate | [user_ban.py:24](../../../backend/app/services/user_ban.py#L24), [user_ban.py:60](../../../backend/app/services/user_ban.py#L60) | closed |
| T-07-25 | Elevation of privilege | pending contact paths surviving a ban | high | mitigate | [user_ban.py:33](../../../backend/app/services/user_ban.py#L33), [user_ban.py:42](../../../backend/app/services/user_ban.py#L42) | closed |
| T-07-26 | Denial of service | ban scope too wide | medium | mitigate | [test_user_bans.py:16](../../../backend/tests/test_api/test_user_bans.py#L16) | closed |
| T-07-27 | Information disclosure | ban list | medium | mitigate | [user_ban.py:18](../../../backend/app/repositories/user_ban.py#L18) | closed |
| T-07-28 | Elevation of privilege | lifting someone else's ban | medium | mitigate | [user_ban.py:83](../../../backend/app/services/user_ban.py#L83) | closed |
| T-07-29 | Tampering | friendship beside a ban after a race | high | mitigate | [test_pair_lock.py:24](../../../backend/tests/test_services/test_pair_lock.py#L24), [friend_request.py:53](../../../backend/app/services/friend_request.py#L53), [user_ban.py:60](../../../backend/app/services/user_ban.py#L60) | closed |
| T-07-30 | Information disclosure | presence tracking by an ex-friend or a banned user | medium | mitigate | [presence.py:29](../../../backend/app/realtime/presence.py#L29), [policy.py:15](../../../backend/app/policy.py#L15), [presence.py:11](../../../backend/app/services/presence.py#L11) | closed |
| T-07-31 | Information disclosure | stale in-memory exclusion | low | mitigate | [friendship.py:18](../../../backend/app/services/friendship.py#L18), [friend_request.py:112](../../../backend/app/services/friend_request.py#L112), [ws.py:56](../../../backend/app/realtime/ws.py#L56) | closed |
| T-07-32 | Tampering | stored XSS through request text | medium | mitigate | no `dangerouslySetInnerHTML` under frontend/src (grep: 0 hits); React escaping renders text | closed |
| T-07-33 | Elevation of privilege | client-side acceptance decisions | low | accept | accepted risk (see below) | closed |
| T-07-34 | Repudiation | accidental ban or removal | low | mitigate | [BanUserDialog.tsx:4](../../../frontend/src/contacts/BanUserDialog.tsx#L4), [RemoveFriendDialog.tsx:4](../../../frontend/src/contacts/RemoveFriendDialog.tsx#L4) | closed |
| T-07-35 | Tampering | usernames and texts in the DOM | low | mitigate | no `dangerouslySetInnerHTML` under frontend/src (grep: 0 hits); React escaping renders text | closed |
| T-07-36 | Information disclosure | presence of former friends in the sidebar | low | mitigate | [Sidebar.tsx:173](../../../frontend/src/components/Sidebar.tsx#L173) | closed |
| T-07-37 | Tampering | usernames in the DOM | low | mitigate | no `dangerouslySetInnerHTML` under frontend/src (grep: 0 hits); React escaping renders text | closed |
| T-07-38 | Tampering | posting from a stale tab | low | mitigate | [MessageRow.tsx:68](../../../frontend/src/components/MessageRow.tsx#L68), [policy.py:30](../../../backend/app/policy.py#L30) | closed |
| T-07-39 | Information disclosure | partner presence after the freeze | low | mitigate | [ChatPage.tsx:51](../../../frontend/src/pages/ChatPage.tsx#L51), [RightPanel.tsx:112](../../../frontend/src/components/RightPanel.tsx#L112) | closed |
| T-07-40 | Information disclosure | friendship state leaking through the member list | low | mitigate | [MemberMenu.tsx:42](../../../frontend/src/components/MemberMenu.tsx#L42) | closed |
| T-07-41 | Elevation of privilege | room moderation from the user menu | medium | mitigate | [MemberMenu.tsx:42](../../../frontend/src/components/MemberMenu.tsx#L42), [MemberMenu.test.tsx:36](../../../frontend/src/components/MemberMenu.test.tsx#L36) | closed |
| T-07-42 | Tampering | demo rows left in the compose database | low | mitigate | [explain_plans.py:503](../../../scripts/explain_plans.py#L503), [explain_plans.py:401](../../../scripts/explain_plans.py#L401) | closed |
| T-07-43 | Denial of service | slow chat list or contact reads at scale | medium | mitigate | [explain_plans.py:40](../../../scripts/explain_plans.py#L40) | closed |

## Accepted Risks

| Threat | Basis |
|--------|-------|
| T-07-04 | uq_friend_requests_pair allows one pending request per pair; no rate limit was decided (RESEARCH threat table, K006). [Plan 07-01](07-01-PLAN.md) |
| T-07-05 | Usernames are already public (S-61); the route does one exact lookup per request, with no search or partial match. [Plan 07-01](07-01-PLAN.md) |
| T-07-SC | No plan in this phase installs a package (RESEARCH Package Legitimacy Audit: none new). [Plans 07-01 to 07-15](07-01-PLAN.md) |
| T-07-14 | can_post only drives the UI; every write path asks policy.post_refusal on the server (plan 07-05). [Plan 07-04](07-04-PLAN.md) |
| T-07-33 | Buttons only call the server; plans 07-01 to 07-03 enforce the recipient and participant checks. [Plan 07-10](07-10-PLAN.md) |

## Security Audit Trail

| Date | Planned threats | Closed | Blocking open |
|------|-----------------|--------|---------------|
| 2026-11-29 | 44 | 44 | 0 |
