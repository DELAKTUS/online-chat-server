---
phase: "06"
slug: private-rooms-and-moderation
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 6 Security

The ASVS level 1 review checked each planned control against the Phase 6 source and tests at grep depth. All 44 planned threats are closed: 40 mitigations have evidence in code or tests, and the 4 accepted risks are logged below. No high or critical threat remains open.

## Trust Boundaries

| Boundary | Data crossing |
|----------|---------------|
| Browser and moderation routes | Path ids, roles, removal causes and room settings; the actor comes from the session cookie |
| Browser and invitation routes | The invitee's username as free text and chat ids; the invitee is the session user |
| Service and realtime hub | Revocations, member, room and invitation events, published after the commit to member or user topics |
| Application and PostgreSQL | The owner pin, invitation keys and cascades, enforced by constraints for every writer |
| Server data and the DOM | User-chosen usernames, room names and descriptions in dialogs, tabs, notices and pages |
| Server and file system | Blob paths built only from storage keys read from the database |
| Browser cache and direct file requests | A cached download that could outlive a ban |
| Scripts and the compose database | EXPLAIN and smoke seeds that must roll back |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Evidence | Status |
|-----------|----------|-----------|----------|-------------|----------|--------|
| T-06-01 | Elevation of privilege | remove_member | high | mitigate | [policy.py:50](../../../backend/app/policy.py#L50), [policy.py:62](../../../backend/app/policy.py#L62), [room_moderation.py:25](../../../backend/app/services/room_moderation.py#L25) | closed |
| T-06-02 | Information disclosure | open sockets of a banned user | high | mitigate | [hub.py:142](../../../backend/app/realtime/hub.py#L142), [hub.py:51](../../../backend/app/realtime/hub.py#L51), [room_moderation.py:77](../../../backend/app/services/room_moderation.py#L77) | closed |
| T-06-03 | Tampering | join racing a ban (TOCTOU) | high | mitigate | [room_moderation.py:22](../../../backend/app/services/room_moderation.py#L22), [room.py:116](../../../backend/app/services/room.py#L116) | closed |
| T-06-04 | Elevation of privilege | an admin removes the owner | high | mitigate | [policy.py:63](../../../backend/app/policy.py#L63), [room.py:19](../../../backend/app/models/room.py#L19) | closed |
| T-06-05 | Repudiation | who banned whom | low | mitigate | [room_ban.py:16](../../../backend/app/models/room_ban.py#L16), [room_moderation.py:74](../../../backend/app/services/room_moderation.py#L74) | closed |
| T-06-SC | Tampering | npm/pip installs | low | accept | Accepted, see below | closed |
| T-06-06 | Elevation of privilege | owner's chat_members row | high | mitigate | [room.py:19](../../../backend/app/models/room.py#L19), [room.py:15](../../../backend/app/models/room.py#L15), [0008_pin_room_owner_admin.py:22](../../../backend/migrations/versions/0008_pin_room_owner_admin.py#L22) | closed |
| T-06-07 | Information disclosure | invitations outliving a user or room | low | mitigate | [room_invitation.py:15](../../../backend/app/models/room_invitation.py#L15) | closed |
| T-06-08 | Tampering | duplicate invitations | low | mitigate | [room_invitation.py:13](../../../backend/app/models/room_invitation.py#L13), [room_invitation.py:3](../../../backend/app/services/room_invitation.py#L3), [room_invitation.py:42](../../../backend/app/services/room_invitation.py#L42) | closed |
| T-06-09 | Elevation of privilege | change_role | high | mitigate | [member.py:21](../../../backend/app/schemas/member.py#L21), [policy.py:70](../../../backend/app/policy.py#L70), [room_moderation.py:89](../../../backend/app/services/room_moderation.py#L89) | closed |
| T-06-10 | Elevation of privilege | admin delete branch | high | mitigate | [policy.py:26](../../../backend/app/policy.py#L26), [policy.py:31](../../../backend/app/policy.py#L31), [chat_member.py:109](../../../backend/app/repositories/chat_member.py#L109) | closed |
| T-06-11 | Repudiation | who deleted a message | low | accept | Accepted, see below | closed |
| T-06-12 | Information disclosure | ban list | medium | mitigate | [room_moderation.py:36](../../../backend/app/services/room_moderation.py#L36), [room_moderation.py:25](../../../backend/app/services/room_moderation.py#L25), [room_ban.py:14](../../../backend/app/repositories/room_ban.py#L14) | closed |
| T-06-13 | Elevation of privilege | unban by a non-admin | high | mitigate | [room_moderation.py:46](../../../backend/app/services/room_moderation.py#L46), [test_room_bans.py:132](../../../backend/tests/test_api/test_room_bans.py#L132) | closed |
| T-06-14 | Denial of service | unbounded ban list | low | mitigate | [rooms.py:99](../../../backend/app/api/v1/endpoints/rooms.py#L99) | closed |
| T-06-15 | Information disclosure | username lookup | low | accept | Accepted, see below | closed |
| T-06-16 | Elevation of privilege | invite into a room the inviter does not belong to, or into a public room | high | mitigate | [policy.py:54](../../../backend/app/policy.py#L54), [room_invitation.py:35](../../../backend/app/services/room_invitation.py#L35), [room_invitation.py:32](../../../backend/app/services/room_invitation.py#L32) | closed |
| T-06-17 | Tampering | duplicate or banned invitee | medium | mitigate | [room_invitation.py:3](../../../backend/app/services/room_invitation.py#L3), [policy.py:34](../../../backend/app/policy.py#L34) | closed |
| T-06-18 | Information disclosure | invitation.created audience | medium | mitigate | [room_invitation.py:24](../../../backend/app/services/room_invitation.py#L24), [test_room_invitations.py:80](../../../backend/tests/test_api/test_room_invitations.py#L80) | closed |
| T-06-19 | Tampering | username input | low | mitigate | [user.py:10](../../../backend/app/schemas/user.py#L10), [user.py:34](../../../backend/app/schemas/user.py#L34) | closed |
| T-06-20 | Spoofing | accepting someone else's invitation | high | mitigate | [room_invitation.py:78](../../../backend/app/services/room_invitation.py#L78), [test_room_invitations.py:104](../../../backend/tests/test_api/test_room_invitations.py#L104) | closed |
| T-06-21 | Elevation of privilege | entering a private room without an invitation, or while banned | high | mitigate | [room_invitation.py:83](../../../backend/app/services/room_invitation.py#L83), [policy.py:44](../../../backend/app/policy.py#L44) | closed |
| T-06-22 | Tampering | accept racing a ban or a room delete | medium | mitigate | [room_invitation.py:32](../../../backend/app/services/room_invitation.py#L32) | closed |
| T-06-23 | Information disclosure | decline reported to the inviter | low | mitigate | [room_invitation.py:108](../../../backend/app/services/room_invitation.py#L108), [test_room_invitations.py:231](../../../backend/tests/test_api/test_room_invitations.py#L231) | closed |
| T-06-24 | Elevation of privilege | settings and delete by a non-owner | high | mitigate | [policy.py:82](../../../backend/app/policy.py#L82), [room.py:159](../../../backend/app/services/room.py#L159), [test_room_settings.py:61](../../../backend/tests/test_api/test_room_settings.py#L61) | closed |
| T-06-25 | Information disclosure | a deleted room still readable | high | mitigate | [chat.py:25](../../../backend/app/repositories/chat.py#L25), [room.py:150](../../../backend/app/services/room.py#L150), [test_room_settings.py:9](../../../backend/tests/test_api/test_room_settings.py#L9) | closed |
| T-06-26 | Denial of service | fan-out on delete of a 1000-member room | medium | mitigate | [hub.py:151](../../../backend/app/realtime/hub.py#L151) | closed |
| T-06-27 | Tampering | name and description input | low | mitigate | [room.py:45](../../../backend/app/schemas/room.py#L45) | closed |
| T-06-28 | Tampering | names in dialog titles, rows and notices (stored XSS) | medium | mitigate | No `dangerouslySetInnerHTML` anywhere under `frontend/src`; names render as React text | closed |
| T-06-29 | Elevation of privilege | hidden buttons only in the UI | high | mitigate | [refusal shown in the confirmation](../../../frontend/src/rooms/ManageRoomDialog.test.tsx#L245) and [server removal matrix](../../../backend/app/policy.py#L62) | closed |
| T-06-30 | Information disclosure | notice naming the acting admin | low | mitigate | [events.test.ts:63](../../../frontend/src/ws/events.test.ts#L63) | closed |
| T-06-31 | Tampering | names and descriptions rendered (XSS) | medium | mitigate | No `dangerouslySetInnerHTML` anywhere under `frontend/src`; names and descriptions render as React text | closed |
| T-06-32 | Elevation of privilege | Settings hidden only in the UI | high | mitigate | [owner-only delete refusal in the UI](../../../frontend/src/rooms/ManageRoomDialog.test.tsx#L749) and [can_manage_room](../../../backend/app/policy.py#L82) | closed |
| T-06-33 | Tampering | cross-site PUT/DELETE | low | mitigate | [auth.py:50](../../../backend/app/api/v1/endpoints/auth.py#L50) | closed |
| T-06-34 | Tampering | names on the Private Rooms page (XSS) | medium | mitigate | No `dangerouslySetInnerHTML` anywhere under `frontend/src`; room and inviter names render as React text | closed |
| T-06-35 | Spoofing | accepting another user's invitation | high | mitigate | [SPA sends only the chat id](../../../frontend/src/pages/PrivateRoomsPage.tsx#L25) and [invitee from the session](../../../backend/app/api/v1/endpoints/invitations.py#L4) | closed |
| T-06-36 | Elevation of privilege | Delete shown to admins only in the UI | high | mitigate | [policy.py:26](../../../backend/app/policy.py#L26) | closed |
| T-06-37 | Tampering | invite input | low | mitigate | [CreateRoomDialog.tsx:75](../../../frontend/src/components/CreateRoomDialog.tsx#L75), [room_invitation.py:6](../../../backend/app/schemas/room_invitation.py#L6) | closed |
| T-06-38 | Information disclosure | user enumeration through the invite form | low | accept | Accepted, see below | closed |
| T-06-39 | Tampering | compose database during EXPLAIN | low | mitigate | [explain_plans.py:400](../../../scripts/explain_plans.py#L400), [explain_plans.py:399](../../../scripts/explain_plans.py#L399) | closed |
| T-06-40 | Information disclosure | open sockets after a ban on the real stack | high | mitigate | [ws_smoke.py:296](../../../scripts/ws_smoke.py#L296) | closed |
| T-06-41 | Information disclosure | files of a room after a ban | high | mitigate | [attachment.py:151](../../../backend/app/services/attachment.py#L151), [attachments.py:54](../../../backend/app/api/v1/endpoints/attachments.py#L54), [test_room_files.py:88](../../../backend/tests/test_api/test_room_files.py#L88) | closed |
| T-06-42 | Information disclosure | files of a deleted room | high | mitigate | [attachment.py:50](../../../backend/app/models/attachment.py#L50), [room.py:215](../../../backend/app/services/room.py#L215), [attachment.py:141](../../../backend/app/services/attachment.py#L141) | closed |
| T-06-43 | Tampering | path traversal in unlink | medium | mitigate | [room.py:216](../../../backend/app/services/room.py#L216), [attachment.py:36](../../../backend/app/repositories/attachment.py#L36) | closed |

## Accepted Risks

| Threat | Basis |
|--------|-------|
| T-06-11 | D-13: a message delete is a hard delete and nothing in the room names the admin (S-24). [Plan 06-03](06-03-PLAN.md) |
| T-06-15 | D-26: usernames are already public (member lists, registration refusal); the route does one exact lookup per request, with no search or partial match. [Plan 06-05](06-05-PLAN.md) |
| T-06-38 | D-26 and D-25: one exact name per submit and no autocomplete, so the form reveals nothing the member lists do not. [Plan 06-11](06-11-PLAN.md) |
| T-06-SC | No plan in this phase installs a package; the lockfiles change only through the Phase 5 merge, whose packages Phase 5 approved. [Plans 06-01 to 06-13](06-01-PLAN.md) |

## Security Audit Trail

| Date | Planned threats | Closed | Blocking open |
|------|-----------------|--------|---------------|
| 2026-11-29 | 44 | 44 | 0 |
