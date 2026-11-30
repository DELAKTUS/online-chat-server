# Phase 6: Private Rooms and Moderation - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Room owners and admins run their rooms. A private room stays out of the catalog. Any member invites a user by username, and the invitee accepts or declines on the Private Rooms page. The right panel gains [Invite user] and [Manage room]. The "Manage room" dialog holds the tabs Members, Admins, Banned users, Invitations and Settings. The owner edits name, description and visibility and deletes the room, which removes its messages, files and images for good. Admins grant and remove admin rights (never the owner's), delete any message in the room, remove or ban members, view the ban list with who banned each user and when, and unban. A user who is removed, banned or loses the room to deletion loses it at once in the interface, in REST, in file downloads and on open sockets, and the open tab names the cause. The phase covers ROOM-05, ROOM-06, ROOM-08, ROOM-09, MOD-01 to MOD-09 and UI-07.

The phase also fixes conventions later phases reuse: the right-panel member menu slot and the room-ban versus user-ban separation (Phase 7), the username lookup and its refusal policy (Phase 7), the pending-items inbox pattern (Phase 7), and the per-cause lost-access notice (Phase 8).

Not in this phase: room creation, the catalog, join, leave, the ownership column and the generic lost-access landing (Phase 2); message delete mechanics, the reply placeholder and the message action menu itself (Phase 3); presence states, unread counts and member order in the right panel (Phase 4); attachment storage, the download route and file fate on message deletion (Phase 5); friend requests, the Contacts surface, user-to-user bans and their menu items and policy branches (Phase 7); account deletion, demo data and concurrency tests for ban, admin and membership races (Phase 8); mirroring rooms, bans or deletions to XMPP (Phase 9).

</domain>

<decisions>
## Implementation Decisions

### Admin and owner powers
- **D-01:** Row actions follow one matrix. The owner sees "--" on the owner row, [Remove admin] [Ban] on admin rows, and [Make admin] [Ban] [Remove from room] on member rows. A non-owner admin sees "--" on the owner row and on their own row, only [Remove admin] on other admin rows, and [Make admin] [Ban] [Remove from room] on member rows. Nobody acts on the owner. The server enforces the same matrix in `app/policy.py`, whatever the UI hides. [MOD-01, MOD-02, MOD-03, MOD-05, MOD-06]
- **D-02:** Only the owner bans or removes an admin. The owner's [Ban] on an admin row takes the admin out of the room. The membership row and its admin role go in the same transaction, so a user who is unbanned and rejoins is a plain member. A non-owner admin may still demote another admin and then ban them as a member, because both steps are listed admin powers. §2.4.7 does not say whether an admin may ban another admin. The rule rests on the owner-only clause "remove any admin" and on the wireframe row "dave Admin [Remove admin] [Ban]", which can only be the owner's view. [MOD-03, MOD-05, MOD-06]
- **D-03:** Server refusals for role and moderation actions: 403 "Only room admins can do this", 403 "Only the owner can ban an admin", 403 "The owner cannot lose admin rights", 403 "You cannot remove your own admin rights", 404 "bob is not a member of this room", 409 "bob is already an admin". [MOD-01, MOD-02, MOD-03]
- **D-04:** [Make admin] and [Remove admin] act at once, with no confirmation. They are already performed inside the Manage room modal, and they cut nobody's access. The change reaches every member's tabs through `member.updated` on `chat:{id}`. It carries the full member row under the key `member`, in the shape of `member.joined`: `chat_id`, `user_id`, `username`, `role` (`owner`, `admin` or `member`) and `joined_at` (`02-CONTEXT.md` D-42, D-48). It updates the right panel's Admins list and the Members and Admins tabs. [MOD-02, MOD-03, UI-07]
- **D-05:** [Manage room] shows only to the owner and admins. The owner sees all five tabs. A non-owner admin sees Members, Admins, Banned users and Invitations; Settings is not rendered. A plain member has no [Manage room] and invites through [Invite user]. Settings changes and room delete are owner-only in policy and answer 403 "Only the owner can change room settings" and 403 "Only the owner can delete the room". [UI-07, ROOM-08, ROOM-09]
- **D-06:** When an open dialog's viewer loses admin rights, the `member.updated` event replaces the dialog's tabs with one line, "You are no longer an admin of #engineering-room.", and only [X] remains. When the viewer is banned or removed, or the room is deleted, the lost-access path (Phase 2 D-38) drops the room and the dialog goes with it. An action sent from a stale view answers 403, and the confirmation modal shows the error (Phase 2 D-36). [MOD-03, MOD-09]

### Member menus and the Manage room dialog
- **D-07:** Room moderation lives only in the Manage room dialog, plus admin "Delete" in the message menu (D-13). Right-panel member rows carry no moderation menu. Phase 6 builds no right-panel member menu. §4.5 "available from menus" is met this way: the right-panel [Manage room] entry and the dialog's tab bar lead to ban and unban, remove member, manage admins, view banned users and delete room; the Phase 3 message menu leads to delete messages. Each of these actions runs inside the modal dialog, and those that cut access or delete data confirm in a modal. [UI-07, MOD-02, MOD-03, MOD-05, MOD-06] [S-37]
- **D-08:** The right-panel member menu that Phase 7 builds opens on a click on the username, as a Radix DropdownMenu that also opens by keyboard (Enter, Space, ArrowDown). A row with no items renders plain text, so the user's own row has no trigger. The menu holds user-level items only: Phase 7's "Send friend request" and its user ban. It never holds a room ban or a room removal. Phase 7's user-ban label and confirmation title name the user scope and never a room. [FRND-03, FRND-06, UI-07] [S-37] — **Reversibility:** costly — Phase 7 builds its menu and labels on this split.
- **D-09:** The Manage room dialog keeps the wireframe's bare [Ban] and [Remove from room]. Every room-ban and removal confirmation title names the room, for example "Ban bob from #engineering-room?". So the room ban never shares a surface or a title with the user ban. [MOD-05, MOD-06] [S-37]
- **D-10:** The dialog is a Radix Dialog titled "Manage Room: #engineering-room" with [X]. It opens from [Manage room] in the right panel, on the Members tab. The tabs read [Members] [Admins] [Banned users] [Invitations] [Settings]. [UI-07]
- **D-11:** The Members tab has "Search member [____]" and the columns Username, Status, Role, Actions. It reads the same member list the right panel loads (Phase 2 D-30), with no new endpoint. Search is a case-insensitive substring match on the username, on the client, as the user types. The table renders virtualised in a fixed-height scroll area inside the dialog, for rooms of up to 1000 members. Status reads "online", "AFK" or "offline" from the presence store. Role reads "Owner", "Admin" or "Member". Rows follow `04-CONTEXT.md` D-14: role (Owner, Admin, Member), then status, then username. The table sorts when it opens and when the search changes, and live events never re-sort it. `member.left` removes the row. `member.updated` and presence changes update the Role and Status cells in place. `member.joined` appends a matching new member at the end. Row buttons act on the row's user id. [UI-07, MOD-02, MOD-05, MOD-06]
- **D-12:** The Admins tab reads "Current admins: alice, dave", then "alice = owner (cannot lose admin rights)", then one line per other admin, such as "dave [Remove admin]". [Remove admin] shows by the D-01 matrix. [MOD-01, MOD-03]
- **D-13:** Admin message deletion is author deletion with one more policy branch. Admins see "Delete" on every message of their room in the Phase 3 message menu, including messages by other admins and the owner. It uses the same route, the same event and the same rendering as author deletion. Nothing in the room names the admin. The confirmation title reads "Delete bob's message?" when the message is someone else's. The branch is room-only; personal dialogs have no admins. [MOD-04, UI-07]

### Ban, removal and unban
- **D-14:** [Ban] and [Remove from room] have one effect and one service function. Each deletes the membership row and writes a `room_bans` row with `banned_by` and `created_at` in one transaction. After commit it runs the Phase 2 lost-access path: `membership.revoked` to `user:{id}`, unsubscribe from `chat:{id}`, `member.left`. Phase 9 adds the MUC outcast to the same after-commit work (`09-CONTEXT.md` D-27). The button's cause (removed or banned) travels only in the revocation event; nothing stores it. Remove confirms with "Remove bob from #engineering-room?", "bob cannot rejoin until unbanned.", [Remove from room] and [Cancel]. Ban confirms with "Ban bob from #engineering-room?", "bob cannot rejoin until unbanned.", [Ban] and [Cancel]. [MOD-05, MOD-06, MOD-09]
- **D-15:** Bans apply to current members only. The Banned users tab has no add field. A ban whose target is not a member answers 404 "bob is not a member of this room". [MOD-06]
- **D-16:** [Unban] deletes only the `room_bans` row in its transaction. It commits once, then runs its after-commit work, where Phase 9 clears the MUC outcast (`09-CONTEXT.md` D-27). No hub event is sent. It acts at once, with no confirmation. In a public room the user may join again from the catalog. In a private room the user needs a new invitation. Any admin unbans any user, whoever banned them. [MOD-08, ROOM-05]
- **D-17:** The Banned users tab has the columns Username, Banned by, Date/time, Actions. Rows run oldest ban first, by `created_at` with the user id as tie-break, as in the wireframe sample. Date/time is 24-hour "YYYY-MM-DD HH:mm" in the browser's time zone ("2026-04-18 13:25"). "Banned by" is resolved to a username in the same query (K032). A null `banned_by` shows "deleted user". The list follows the offset-list rule with pages of 50 and [Load more]. An empty list reads "No banned users". The tab refetches each time it opens and after the viewer's own ban or unban. No event updates it live, because `chat:{id}` reaches every member and the ban list is for admins only. [MOD-07]

### Private Rooms entry and invitations
- **D-18:** The "Private Rooms" top-menu entry opens `/private-rooms`, replacing the Phase 2 placeholder. The page has two sections. "Pending invitations" lists rows like "#core-team, invited by alice, 2026-11-27 14:05 [Accept] [Decline]", or "No pending invitations". "Your private rooms" lists the user's private rooms with [Open], or "No private rooms". [ROOM-05, ROOM-06] [S-39] — **Reversibility:** costly — Phase 7 copies this section and count pattern onto `/contacts` for friend requests, and Phase 8's demo data relies on it.
- **D-19:** While invitations are pending, the menu entry reads "Private Rooms (1)" with the current count. The sidebar Private Rooms group shows no invitation count, because its "(n)" slot belongs to unread counts. [ROOM-06, UI-02] [S-39]
- **D-20:** [Accept] runs the Phase 2 join write step and deletes the invitation in one transaction, then runs the join's after-commit work (`02-CONTEXT.md` D-51). It opens the room at `/chats/:chatId`. The room joins the sidebar Private Rooms group in every tab through `member.joined`. The new member sees history by the rule for joining (Phase 2 D-17). [Decline] deletes the invitation without confirmation, and the inviter is not told. [ROOM-06] [S-39]
- **D-21:** Invitations arrive live. `invitation.created` on `user:{id}` carries the full invitation under the key `invitation`: `chat_id`, `room` (the Phase 2 room object, `02-CONTEXT.md` D-42), `inviter_id`, `inviter {id, username}` and `created_at`. The pending-invitations list returns the same object. `{"type": "invitation.deleted", "invitation": {"chat_id": <id>}}` goes out on accept, decline, a switch to public and room delete (`02-CONTEXT.md` D-48). Phase 7's user ban and Phase 8's account deletion send it too (`07-CONTEXT.md` D-28, `08-CONTEXT.md` D-36). Both patch the one invitations cache behind the page and the menu count in every tab. There is no toast. The invitation key is `(chat_id, invitee_id)`, as in the settled table; no surrogate `id` column is added. [ROOM-06] [S-39]
- **D-22:** Invitations never expire. A row exists only while the invitation is pending; accept or decline deletes it, and there is no status column. The Invitations tab holds only "Invite by username [____] [Send invite]", with no pending list and no cancel. Invitation rows cascade from the chat. [ROOM-06] [S-39]
- **D-23:** An invite is refused with a specific message: 404 'No user named "bob"'; 409 "bob is already a member" (for oneself: "You are already a member"); 409 "bob already has a pending invitation", from the unique key on `(chat_id, invitee_id)` and a caught `IntegrityError`; 403 "bob is banned from this room"; 403 "Public rooms are joined from the catalog" on a public room. Phase 7 adds 403 "You cannot invite this user" (D-27). On success the field clears and reads "Invitation sent to bob.". Accept asks policy too: a banned user gets 403 "You are banned from this room", and a vanished invitation gets 404. [ROOM-06, MOD-05] [S-39]
- **D-24:** [Invite user] is rendered only on private rooms, for every member. This departs from Appendix B, which shows [Invite user] and the Invitations field on the public #engineering-room. The settled S-38 rule and §2.4.9 limit invitations to private rooms, so a button that always fails on a public room is not shown. It opens a small Radix Dialog with the same invite form as the Invitations tab. On a public room the Invitations tab shows "Public rooms are joined from the catalog." in place of the field. [ROOM-06, UI-07] [S-39]

### Finding a user by username
- **D-25:** The username field matches exactly and ignores case. It lowercases input as the user types, the server lowercases it again (Phase 1 D-07), and the username rules validate it. The name resolves on submit. There is no user search, autocomplete or standalone lookup endpoint. Each action route takes the username and resolves it on the server through `UserRepository.get_by_username`. One service helper raises the 404 of D-26 for every such route. Phase 7's friend request and "Ban by username" reuse the same field, validation, lookup and helper. [ROOM-06, FRND-02] [S-61] — **Reversibility:** costly — Phase 7 reuses the field and the lookup.
- **D-26:** An unknown username answers 404 'No user named "bob"', shown under the field. Usernames are public (member lists, the registration refusal of a taken name), so the Phase 1 rule that hides whether an email exists does not apply to them. [ROOM-06, FRND-02] [S-61]
- **D-27:** When the invitee has banned the inviter, the inviter gets 403 "You cannot invite this user". The text does not reveal the ban. Phase 7 adds this branch to the invitation policy, and its ban deletes pending invitations from the banned user to the banner (`07-CONTEXT.md` D-28, D-29). [FRND-06] [S-61]

### Lost-access notice per cause
- **D-28:** The notice sits inline at the top of the Public Rooms catalog that the tab lands on (Phase 2 D-38). It is announced as a status message and stays until the user navigates away. There is no modal and no toast. [MOD-09] [S-59]
- **D-29:** The notice names the cause, never the admin: "You were removed from #engineering-room.", "You were banned from #engineering-room.", "#engineering-room was deleted by its owner." The owner's own tabs after a delete read "You deleted #engineering-room.". A tab that reached the landing without the event keeps Phase 2's text "You no longer have access to this room" (Phase 2 D-38). The room name comes from the tab's chat list. `membership.revoked` gains a `cause` of `left`, `removed`, `banned` or `deleted` inside its `membership` object: `{"type": "membership.revoked", "membership": {"chat_id", "cause"}}` (`02-CONTEXT.md` D-48). [MOD-05, MOD-06, MOD-09, ROOM-08] [S-59] — **Reversibility:** costly — the event field is a contract Phase 8 reuses for rooms deleted with an account.
- **D-30:** Only a tab with that room open shows the notice. The user's other tabs drop the sidebar entry without a notice, as Phase 2 D-38 sets. Nothing is stored for a user who was offline. [MOD-09] [S-59]

### Room settings and deletion
- **D-31:** The Settings tab holds "Room name", "Description", "Visibility (•) Public ( ) Private", [ Save changes ] and [ Delete room ]. [ Save changes ] saves all three in one request, by the Phase 2 rules for name and description (D-09, D-10), including 409 "This room name is taken". On success the line "Changes saved." shows under the form until the next edit. A visibility change asks no confirmation. A room made private keeps all its members and leaves the catalog on its next fetch. [ROOM-09, ROOM-05]
- **D-32:** Switching a private room to public deletes all its pending invitations in the same transaction. Each invitee gets `invitation.deleted`. Invitees can join from the catalog instead. [ROOM-09, ROOM-06]
- **D-33:** Settings changes reach members live and silently. After commit, `room.updated` on `chat:{id}` carries the full Phase 2 room object under the key `room` (`02-CONTEXT.md` D-42). It updates the centre header "# name" and description, the right panel's "Public room" or "Private room", the sidebar group (derived from visibility, so the room moves between groups) and the dialog title. The catalog stays fetch-time; a stale [Join] on a room made private gets the Phase 2 refusal "This room can be joined only by invitation". No notice is shown to members. Phase 9 adds its MUC sync to the same after-commit work: title and description update, destroy on a switch to private, create on a switch to public (`09-CONTEXT.md` D-23). [ROOM-09]
- **D-34:** [ Delete room ] exists only in the Settings tab, for the owner. It confirms in an AlertDialog: "Delete #engineering-room?", "All messages, files and images in this room will be deleted permanently.", [Delete room] and [Cancel], first focus on Cancel. It calls the shared room delete service (S-35). Members' tabs take the lost-access path with cause `deleted`, and pending invitees get `invitation.deleted`. [ROOM-08, UI-07]

### Owner role invariant
- **D-35:** A named DB constraint keeps the owner's `chat_members` row at role `admin`. This phase's migration extends the Phase 2 composite foreign key from `rooms(chat_id, owner_id)` to `chat_members` with the role, pinned to `admin` on the `rooms` side. An update that demotes the owner then fails in the database. D-03's 403 "The owner cannot lose admin rights" stays the message the user sees; the constraint is the backstop. [MOD-01, MOD-03] [S-07]

### Room deletion service
- **D-36:** The room-deletion service has two parts. A step that never commits deletes the room's rows in the caller's transaction and returns the after-commit work: blob keys to unlink, members to revoke with cause `deleted`, and pending invitees to send `invitation.deleted`. The owner's delete route runs the step, commits once, then runs that work. Phase 8 account deletion runs the step for each owned room inside its one transaction, then runs all the collected work after its commit. Phase 9 adds its MUC destroy to the same after-commit work. A failure in after-commit work logs a warning and never fails the request; the startup reconcile removes orphan blobs. [ROOM-08, AUTH-10] [S-35] — **Reversibility:** costly — Phase 8 calls the step inside its own transaction.

### Carried forward (locked before this discussion)
- Room deletion: one transaction deletes the chat and its dependent rows, attachment rows cascade, blobs are unlinked after commit, a startup reconcile removes orphan blobs, then hub unsubscribe and a revocation event. Phase 8 account deletion reuses the same service (K010). [S-35] (`.planning/research/ARCHITECTURE.md` Pattern 9, Key Data Flow 5)
- `room_invitations(chat_id, invitee_id, inviter_id, created_at)`. Invitations apply to private rooms only. Any room member invites by username. The invitee accepts or declines. A user the invitee has banned cannot invite them (Phase 7 adds the branch). [S-38] (ARCHITECTURE Data Model Sketch; REQUIREMENTS ROOM-06, FRND-06; requirements-v4 §2.4.9)
- `room_bans((chat_id, user_id) PK, banned_by, created_at)`. Join checks it through policy. Removal by an admin is a ban. User-to-user bans are a separate `user_bans` table. [S-10] (requirements-v4 §2.4.8; REQUIREMENTS MOD-05 to MOD-08)
- One table family: `chats`, `rooms` (with visibility), `chat_members` (with role), `messages`; `room_bans` and `room_invitations` sit beside it, never as parallel tables. [S-01] (ARCHITECTURE Pattern 6)
- REST carries mutations; the WebSocket carries server events. Sockets are subscribed from DB membership. Ban, removal and room delete call the hub after commit, in the same service function. [S-03] (ARCHITECTURE Patterns 1 and 4; rule file Auth)
- Every access decision is a function in `app/policy.py`, asked by REST, WebSocket subscription and file download alike. [S-06] (rule file Auth)
- This phase ships its own DB invariants for bans, invitations and admin rights. Phase 8 adds concurrency tests only. [S-07] (`.planning/STATE.md`; rule file ORM)
- [Invite user] and [Manage room] sit in the right panel; the layout follows the wireframe. [S-15] (`.planning/PROJECT.md` Key Decisions)
- Presence states online, AFK and offline, aggregated per user. [S-30] (ARCHITECTURE Pattern 8)
- Files download only through a policy-checked route. Files stay after the uploader loses access, unless the room is deleted. [S-32] (requirements-v4 §2.6.4-2.6.5, §5)
- "Make admin" and settings editing are in scope; a room made private keeps its members. (`.planning/PROJECT.md` Context; REQUIREMENTS MOD-02, ROOM-09)
- Exactly one owner per room, always an admin, never losing admin rights. Only the owner deletes the room, permanently. (REQUIREMENTS MOD-01, ROOM-08; requirements-v4 §2.4.5-2.4.7)
- An admin may delete any message in the room; personal dialogs have no admins. (REQUIREMENTS MOD-04; requirements-v4 §2.5.1, §2.5.5)
- Usernames are 3 to 32 characters of `a-z`, `0-9`, `.`, `_`, `-`, unique regardless of case, lowercased in the field and on the server. (`01-CONTEXT.md` D-07; `backend/app/schemas/user.py`)
- A deleted user's authored content shows as "deleted user". (`.planning/PROJECT.md` Key Decisions)
- Errors: 403 for a policy refusal, 404 for a missing entity, 409 for a duplicate or illegal transition caught from a unique constraint, 422 for validation; the SPA signs out only on 401. (`.claude/rules/fastapi-service-architecture.md` Errors)

### Aligned with phases discussed in parallel
- Phase 2 decided: Every WS frame is one JSON object with `type`. Names are dotted resource plus past tense, with the resource under a named key and full objects, never bare ids. The Phase 2 catalog is `message.created`, `member.joined`, `member.left` and `membership.revoked` on `user:{id}`, which Phase 6 extends with a cause. A removal event carries only ids, nested under the resource key: `{"type": "membership.revoked", "membership": {"chat_id"}}`. All server events form one Pydantic union added to OpenAPI by overriding `app.openapi` and generated by `npm run gen:api`; client-to-server messages are a second union with undotted names. Close code 1013 means resync and 4401 means the session is gone. [S-04] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-01, D-02, D-03, D-04, D-05, D-07, D-48, D-49). This phase builds on it: it adds `member.updated`, `room.updated`, `invitation.created` and `invitation.deleted` to the server union, `cause` inside `membership`, and `invitation.deleted` carries only `invitation {chat_id}` (D-04, D-21, D-29, D-33).
- Phase 2 decided: `rooms.owner_id` NOT NULL is the only ownership record. `chat_members.role` is `admin|member`, and the owner's row is `admin`. A composite FK `rooms(chat_id, owner_id)` to `chat_members` keeps the owner a member. Phase 6 adds the DB enforcement that the owner keeps admin. The owner's leave answers 403 "The owner cannot leave the room". There is no ownership transfer. [S-09] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-08, D-37). This phase builds on it: the role matrix and owner protection read `owner_id`, and D-35 pins the owner's row to `admin` in the database.
- Phase 2 decided: A room name has 3-32 chars of `a-z0-9._-`, is lowercased in the field and on the server, and is protected by a CHECK and a plain unique constraint. A duplicate answers 409 "This room name is taken". Names show as "# name". The description is optional, single line, trimmed, at most 200 chars, NOT NULL with default ''. Rename uses the same rules. [S-11] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-09, D-10). This phase builds on it: the Settings tab saves name and description by these rules (D-31).
- Phase 2 decided: A private room starts with the owner as its only member and never shows in the catalog. `policy.can_join` refuses it with 403 "This room can be joined only by invitation". No direct-add path exists. Rooms are created in a Radix Dialog with Name, Description and Visibility, Public preselected. [S-12] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-11, D-12). This phase builds on it: invitations are the only way into a private room (D-20 to D-23).
- Phase 2 decided: The catalog lists public rooms ordered by name, 50 per page with [Load more], searched by a case-insensitive substring over name and description. Member counts are taken at fetch time and include the owner. A room the user is banned from stays listed with a disabled [Join] and "You are banned from this room", and the join API answers 403 with the same text. [S-13] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-13, D-14, D-15, D-16). This phase builds on it: a room made private leaves the catalog on its next fetch, and a banned user's join is refused by the same check (D-16, D-31, D-33).
- Phase 2 decided: Members read the full room history from the first message, new and rejoining members alike. Join and rejoin set `last_read_seq` to the chat's `last_seq`. [S-14] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-17). This phase builds on it: an accepted invitation and a rejoin after unban follow the same rule (D-16, D-20).
- Phase 2 decided: The top menu reads "ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out". Private Rooms is an enabled link to a placeholder route `/private-rooms` that Phase 6 may replace or retarget. Pages open in the centre column with the sidebar kept. [S-16] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-20, D-21, D-22). This phase builds on it: it replaces the placeholder with the Private Rooms page and adds the pending count to the label (D-18, D-19).
- Phase 2 decided: The sidebar holds Search, then ROOMS with the Radix Accordion groups "Public Rooms" and "Private Rooms", then CONTACTS and [Create room]. Entering a room leaves only its group open. Rooms are alphabetical. Private Rooms shows "No private rooms" when empty. The space after a room name is kept for the Phase 4 unread count. [S-17] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-24, D-25, D-26, D-27, D-28). This phase builds on it: an accepted room joins the Private Rooms group, a visibility change moves the room between groups, and no invitation count uses the "(n)" slot (D-19, D-20, D-33).
- Phase 2 decided: The right panel shows "Room info", "Public room"/"Private room", "Owner: <name>", "Admins" and "Members (N)", and Phase 6 adds [Invite user] and [Manage room]. One unpaged members endpoint returns up to about 1000 rows (`user_id`, `username`, `role` of `owner`, `admin` or `member`, `joined_at`) from one query; `owner` is computed where `user_id = rooms.owner_id`, and the owner is listed under Admins too. The room's own fields travel as one room object (`chat_id`, `name`, `description`, `visibility`, `owner_id`, `owner {id, username}`). The list renders virtualised and is patched by `member.joined`/`member.left`. [S-18] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-29, D-30, D-31, D-42). This phase builds on it: the Members tab reuses that list with no new endpoint and reads Role from it (D-11), `member.updated` and `room.updated` carry the same member row and room object (D-04, D-33), and [Invite user] and [Manage room] fill the panel slots (D-05, D-24).
- Phase 2 decided: Destructive or access-cutting actions confirm in a Radix AlertDialog. The title names the action and object ("Leave #engineering-room?"), the action button is named, [Cancel] gets first focus, and the dialog stays open showing the error when the request fails. Accept, Decline, Unban, Make admin and Remove admin act at once with no confirmation. [S-21] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-36, D-37, D-50). This phase builds on it: ban, removal, admin message delete and room delete confirm this way (D-09, D-13, D-14, D-34), and role changes, unban and decline act at once (D-04, D-16, D-20).
- Phase 2 decided: The look is dense and flat: system sans 14 px (13 px for member lists), white centre, light-grey side panels, 1 px gray-300 borders, one blue accent, square or rounded-sm buttons, no shadows, cards or avatars. Tokens are defined once in `frontend/src/index.css` with Tailwind v4 `@theme`, and Radix uses the same classes. [S-22] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-23). This phase builds on it: the Manage room dialog, its tables and the Private Rooms page use these tokens.
- Phase 2 decided: On lost access the server commits, sends `membership.revoked` to `user:{id}`, unsubscribes the user from `chat:{id}` and publishes `member.left`. Every tab drops the room and its cache. A tab with the room open lands on the Public Rooms catalog with a notice; Phase 6 words the other causes. A tab that missed the event shows "You no longer have access to this room". [S-36] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-38). This phase builds on it: ban, removal and room delete reuse the path, and D-28 to D-30 word the notice per cause.
- Phase 2 decided: Phase 2's migrations create `room_bans((chat_id, user_id) PK, banned_by, created_at)`, with `chat_id` and `user_id` ON DELETE CASCADE and `banned_by` nullable ON DELETE SET NULL, because the join refusal reads it. Phase 6 writes the rows. [S-10] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-47). This phase builds on it: ban, removal and unban write and delete those rows, and this phase adds no `room_bans` migration (D-14, D-16).
- Phase 2 decided: Room create and join each have a write step that flushes in the caller's transaction and returns its after-commit work: subscribe the user's live sockets to `chat:{id}` and publish `member.joined`. The route commits once, then runs that work. [S-03] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-51). This phase builds on it: invitation accept runs the join write step with the invitation delete, so the new member is subscribed and announced the same way (D-20).
- Phase 3 decided: Message delete is a hard delete with the `seq` gap kept. One service, one policy function and one `message.deleted` event on `chat:{id}` serve every deleter. The event is `{"type": "message.deleted", "message": {"chat_id", "seq", "author_id"}}`, with `author_id` read inside the delete transaction and null for a deleted account. Delete is allowed to the author who can post, and Phase 6 adds only an "or room admin, rooms only" branch. [S-24] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-01, D-06, D-07, D-35). This phase builds on it: admin deletion is that one policy branch over the same service and event (D-13).
- Phase 3 decided: Each message row has a "⋯" button ("Message actions") that opens a Radix DropdownMenu with "Reply", "Edit", "Delete" on own messages and only "Reply" on others'. Phase 6 shows the same single "Delete" item to room admins on others' messages in rooms. Delete confirms in the Phase 2 modal. [S-27] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-21, D-22, D-23). This phase builds on it: admins get "Delete" on every message of their room through that menu (D-13).
- Phase 4 decided: Joining, rejoining and Phase 6 invitation acceptance start the read cursor at the room's latest message, so no unread count shows. On leave, removal, room ban or room deletion the chat leaves the list and its count leaves the tab title at once. [S-31] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-22, D-23). This phase builds on it: accept starts with nothing unread, and ban, removal and room delete drop the unread entry with the room (D-14, D-20, D-34).
- Phase 4 decided: In the right panel, Admins and Members are ordered online, then AFK, then offline, then by username ascending, and re-sorted live. The Manage room Members tab orders by role (Owner, Admin, Member), then status, then username, and keeps that order while open until the next search, with no live re-sort. [S-64] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-12, D-13, D-14). This phase builds on it: the Members tab sorts once on open and on search and updates rows in place (D-11).
- Phase 5 decided: Deleting a message keeps its attachment row and blob, which go only with the chat. The download answers 404 for a deleted message's file. The Phase 3 delete service, reused unchanged by Phase 6 admin deletion, only clears the message reference and has no blob step. "Manage" means editing and deleting the message. [S-34] (`.planning/phases/05-attachments/05-CONTEXT.md`, D-25, D-26, D-27). This phase builds on it: admin deletion of a message with a file needs no file handling, and only room delete removes blobs (D-13, D-36).
- Phase 8 decided: `room_bans.banned_by` is nullable with ON DELETE SET NULL, and the Banned users list shows "deleted user" as the banner. Bans of the deleted user go with them. `room_invitations.inviter_id` is NOT NULL ON DELETE CASCADE, invitations to the deleted user go too, and a vanished invitation's accept answers 404. Owned rooms are deleted through the Phase 6 room-deletion service with the room-deleted notice. [S-45] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-05, D-06, D-10, D-13, D-36). This phase builds on it: Phase 2 already builds the `room_bans` clauses (`02-CONTEXT.md` D-47); this phase's first `room_invitations` migration gives `inviter_id` NOT NULL and both `inviter_id` and `invitee_id` ON DELETE CASCADE; D-17 shows "deleted user" for a null banner; D-36 serves the owned-room deletes; and invitees of invitations the deleted user sent get the D-21 `invitation.deleted`.
- Phase 9 decided: every public room has one MUC. Rename and description change update its title and description, a switch to private destroys it, a switch to public creates it, room deletion destroys it, and a room ban sets a MUC outcast that unban clears, each after commit. [S-52] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-23, D-27). This phase builds on it: the ban, unban, settings and room-deletion services each run after-commit work where Phase 9 adds its MUC step (D-14, D-16, D-33, D-36).

### Claude's Discretion
- Route paths for role change, ban, unban, invitation, accept, decline, settings and delete endpoints, and whether [Ban] and [Remove from room] share one route or two routes over the one service function.
- Locking against races between join or accept and ban, and between concurrent role changes (`.planning/research/PITFALLS.md` Pitfall 9 suggests `SELECT ... FOR UPDATE` on the room row).
- Which Phase 6 migration creates `room_invitations`; `room_bans` comes from Phase 2 (`02-CONTEXT.md` D-47).
- The react-virtuoso table props for the Members tab; they are unverified (`.claude/CLAUDE.md`).
- Styling of the demotion line in D-06 and of the catalog notice in D-28, within the Phase 2 look.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.4.4 (private rooms), §2.4.5-2.4.6 (leave and room deletion), §2.4.7 (owner and admin roles), §2.4.8 (room ban rules and lost access), §2.4.9 (invitations), §2.5.1 and §2.5.5 (no admins in dialogs; message deletion), §2.6.4-2.6.5 (file access), §4.5 (admin UI), §5 (notes) and Appendix B (main screen right panel and the "Manage Room" wireframe with every tab)
- `.planning/REQUIREMENTS.md` — ROOM-05, ROOM-06, ROOM-08, ROOM-09, MOD-01 to MOD-09, UI-07; FRND-02, FRND-03 and FRND-06, which build on this phase
- `.planning/ROADMAP.md` — Phase 6 goal and five success criteria; Phases 7 and 8 for what builds on it
- `.planning/PROJECT.md` — Key Decisions (layout, "deleted user", in-process hub) and Context (Make admin and settings editing)
- `.planning/STATE.md` — Blockers (invariants built per phase)

### Prior phases
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — D-07 (username lowercasing); the reset flow's email non-disclosure
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — D-01 to D-04 and D-48, D-49 (event envelope, removal events), D-08 (ownership), D-09 to D-11 (names, private rooms), D-15 to D-17 (catalog, history), D-20 to D-31 (menu, sidebar, right panel), D-36 to D-38 and D-50 (confirmation, lost access), D-42 (room object, member role), D-47 (`room_bans`), D-51 (join write step)

### Decisions of other phases
- `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` — D-01, D-06, D-07, D-35 (hard delete, one delete service and event, the admin branch); D-21 to D-23 (message menu and its "Delete" item)
- `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` — D-12 to D-14 (member order, the frozen Members tab order); D-22, D-23 (unread on accept and on lost access)
- `.planning/phases/05-attachments/05-CONTEXT.md` — D-25 to D-27 (files kept on message delete, removed only with the room)
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — D-28, D-29 (user ban deletes invitations and adds the invitation branch), D-39 (the right-panel member menu)
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — D-05, D-06, D-10, D-13, D-36 (FK clauses on `room_bans` and `room_invitations`, "deleted user", owned rooms deleted through D-36, `invitation.deleted` on account deletion)
- `.planning/phases/09-jabber-client-access/09-CONTEXT.md` — D-23, D-27 (MUC sync after room settings, ban, unban and delete)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers, Errors (403, 404, 409), ORM invariants, query cost, Auth (policy module, hub after commit)
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates for endpoints, entities, migrations, policy checks and tests
- `AGENTS.md` — K010, K029, K032, K035
- `.claude/CLAUDE.md` — pinned radix-ui and react-virtuoso

### Research
- `.planning/research/ARCHITECTURE.md` — Patterns 4, 6 and 9, Data Model Sketch (`room_bans`, `room_invitations`), Key Data Flow 5, Anti-Pattern 4
- `.planning/research/PITFALLS.md` — Pitfall 2 (authorization on every path), Pitfall 9 (role invariants and moderation races), Pitfall 10 (delete cascades)
- `.planning/research/FEATURES.md` — section D (rooms and moderation) and Open Point 6 (invitations need acceptance, with an inbox)

### Existing code to extend
- `backend/app/repositories/user.py` — `UserRepository` has only `get_by_email`; the username lookup adds `get_by_username`
- `backend/app/schemas/user.py` — `USERNAME_PATTERN` and the lowercasing validator for the lookup field
- `backend/app/models/user.py` — named-constraint pattern for new invariants
- `frontend/src/api/errors.ts` — `errorMessage()` shows the refusal texts of this phase
- `frontend/src/pages/LoginPage.tsx` — existing inline notice pattern for the catalog notice

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/repositories/user.py` `UserRepository`: add a lowercased `get_by_username` on the existing unique index for invites, and later for Phase 7 friend requests.
- `backend/app/schemas/user.py` `USERNAME_PATTERN` and the lowercasing validator: validate and normalise the invite field.
- `backend/app/repositories/base.py` `BaseRepository`: base for the ban and invitation repositories.
- `backend/app/schemas/pagination.py` `PaginatedResponse[T]`: the Banned users list.
- `backend/app/api/dependencies.py` `current_user`: every new route.
- `frontend/src/api/errors.ts` `errorMessage()`: refusal texts in forms and modals.
- `frontend/src/test-utils.tsx`: component tests for the dialog and the Private Rooms page.

### Established Patterns
- Services commit once, then publish to the hub. A failure after commit (publish, blob unlink) logs a warning and never fails the request.
- Invariants are named DB constraints; duplicates are caught from a unique constraint as 409, never from a pre-check alone.
- 403, never 401, for refusals that must not sign the user out.
- TanStack Query holds server state; WebSocket events patch the cache; generated types come from `npm run gen:api`.
- Phase 1 hides whether an email exists; usernames are public by D-26.

### Integration Points
- `app/policy.py` (Phase 2): moderation, role change, settings, delete, invite and accept branches.
- Hub in `app/realtime/` (Phase 2): unsubscribe and `membership.revoked` with `cause` after ban, removal and room delete; subscribe on accept.
- Right panel (Phase 2 D-29): [Invite user] and [Manage room].
- `/private-rooms` route and the "Private Rooms" menu entry (Phase 2 D-22).
- Message action menu (Phase 3): admin "Delete" on every room message.
- Attachment download route (Phase 5): lost access works through policy; room delete unlinks blobs after commit.
- Room delete service: reused by Phase 8 account deletion (S-35).
- After-commit work of ban, unban, settings change and room delete: Phase 9 adds its MUC sync there.

</code_context>

<specifics>
## Specific Ideas

- Dialog title "Manage Room: #engineering-room" with [X]; the right-panel button reads [Manage room]. Keep both exact.
- Tabs: [Members] [Admins] [Banned users] [Invitations] [Settings].
- Members tab: "Search member", columns "Username", "Status", "Role", "Actions"; roles "Owner", "Admin", "Member"; status "online", "AFK", "offline"; owner actions "--"; admin row [Remove admin] [Ban]; member row [Make admin] [Ban] [Remove from room].
- Admins tab: "Current admins: alice, dave", "alice = owner (cannot lose admin rights)", "dave [Remove admin]".
- Banned users tab: "Username", "Banned by", "Date/time", "Actions", [Unban]; "2026-04-18 13:25"; "No banned users"; "deleted user".
- Invitations tab: "Invite by username [____] [Send invite]"; "Invitation sent to bob."; on public rooms "Public rooms are joined from the catalog."
- Settings tab: "Room name", "Description", "Visibility (•) Public ( ) Private", [ Save changes ], [ Delete room ], "Changes saved."
- Private Rooms page: "Pending invitations", "#core-team, invited by alice, 2026-11-27 14:05 [Accept] [Decline]", "No pending invitations", "Your private rooms", [Open], "No private rooms"; menu "Private Rooms (1)".
- Confirmations: "Ban bob from #engineering-room?", "Remove bob from #engineering-room?", "bob cannot rejoin until unbanned.", "Delete bob's message?", "Delete #engineering-room?", "All messages, files and images in this room will be deleted permanently.", [Ban], [Remove from room], [Delete room], [Cancel].
- Notices: "You were removed from #engineering-room.", "You were banned from #engineering-room.", "#engineering-room was deleted by its owner.", "You deleted #engineering-room.", "You no longer have access to this room" (Phase 2), "You are no longer an admin of #engineering-room."
- Refusals: "Only room admins can do this", "Only the owner can ban an admin", "The owner cannot lose admin rights", "You cannot remove your own admin rights", "bob is not a member of this room", "bob is already an admin", "Only the owner can change room settings", "Only the owner can delete the room", 'No user named "bob"', "bob is already a member", "You are already a member", "bob already has a pending invitation", "bob is banned from this room", "Public rooms are joined from the catalog", "You cannot invite this user", "You are banned from this room".
- Events added: `member.updated` (key `member`), `room.updated` (key `room`), `invitation.created` (key `invitation`), `invitation.deleted` (`invitation {chat_id}`); `membership.revoked` gains `cause` (`left`, `removed`, `banned`, `deleted`) inside `membership`.
- Numbers: up to 1000 members in the Members tab; Banned users pages of 50; date format "YYYY-MM-DD HH:mm", 24-hour.

</specifics>

<deferred>
## Deferred Ideas

- A pending-invitations list with [Cancel] in the Invitations tab: not in the wireframe; addable later without a migration.
- Username autocomplete or user search: not required; adds an enumeration surface and a query to plan-check.
- Banning a user who is not a current member ("Ban by username"): not in the wireframe or MOD-06.
- A toast or stored notification for invitations and lost access: no requirement asks for it.
- System lines in the room timeline for moderation and settings events ("bob was banned", "room renamed"): would change the message model.
- A second delete-room entry in a room menu: the wireframe places it in Settings only.
- Ownership transfer: no source states it.
- Ban reasons, timed bans, muting and a moderation audit log beyond "Banned by" and "Date/time".
- Invitation links or invite codes for private rooms.

</deferred>

---

*Phase: 6-Private Rooms and Moderation*
*Context gathered: 2026-11-27*
