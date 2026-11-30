# Phase 6: Private Rooms and Moderation - Research

**Researched:** 2026-11-27
**Domain:** Room authorization and moderation on FastAPI + async SQLAlchemy + PostgreSQL 18 (row locks, composite FK invariants, two-part services with after-commit hub work); React 19 SPA (Radix Dialog/Tabs/AlertDialog, react-virtuoso table, TanStack Query cache patched by WebSocket events)
**Confidence:** HIGH for the DB invariants and locking (probed on postgres:18-alpine this session), HIGH for the frontend library APIs (read from the pinned packages' type declarations and run in jsdom), MEDIUM for the parts that rest on Phase 2 to 5 code that does not exist yet (hub API, join write step, delete policy, download route)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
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

### Deferred Ideas (OUT OF SCOPE)

- A pending-invitations list with [Cancel] in the Invitations tab: not in the wireframe; addable later without a migration.
- Username autocomplete or user search: not required; adds an enumeration surface and a query to plan-check.
- Banning a user who is not a current member ("Ban by username"): not in the wireframe or MOD-06.
- A toast or stored notification for invitations and lost access: no requirement asks for it.
- System lines in the room timeline for moderation and settings events ("bob was banned", "room renamed"): would change the message model.
- A second delete-room entry in a room menu: the wireframe places it in Settings only.
- Ownership transfer: no source states it.
- Ban reasons, timed bans, muting and a moderation audit log beyond "Banned by" and "Date/time".
- Invitation links or invite codes for private rooms.

</user_constraints>

## Decisions awaiting user confirmation

None. `06-CONTEXT.md` marks no decision "(advisor's reading; confirm if wrong: ...)" (searched this session: no match for "confirm if wrong" or "advisor's reading"). Two locked decisions are interpretations the context already records as such and the planner should keep visible in plan text: D-02 (only the owner bans or removes an admin; §2.4.7 is silent) and D-24 ([Invite user] only on private rooms, a recorded departure from Appendix B). One decision of another phase that this phase builds on IS marked for confirmation: `07-CONTEXT.md` D-27 ("A user-to-user ban does not touch rooms ... Confirm if wrong."). Phase 6 D-27 (the invitation branch "You cannot invite this user") depends on it only in Phase 7; Phase 6 ships no user-ban branch.

## Locked Decisions Contradicted by Evidence

None found. Each decision with a technical precondition was checked:

| Decision | Precondition | Evidence |
|----------|--------------|----------|
| D-35 owner row pinned to `admin` by a composite FK | PostgreSQL accepts a 3-column FK whose referencing side has a constant column, and the FK blocks both a demotion and a delete of the owner row | Probed on `postgres:18-alpine`: `UPDATE chat_members SET role='member' ...` on the owner row fails with `violates foreign key constraint "fk_rooms_owner_admin" on table "rooms"` / `Key (chat_id, user_id, role)=(1, 1, admin) is still referenced from table "rooms".`; the same error stops `DELETE` of the owner row; demoting and re-promoting a non-owner admin succeeds. A `VIRTUAL` generated column cannot carry it (`foreign key constraints on virtual generated columns are not supported`), a plain column with a CHECK can. |
| D-36 room delete removes messages, files and images in one transaction | `DELETE FROM chats` cascades through `rooms`, `chat_members`, `room_bans`, `room_invitations`, `messages` although `rooms` references `chat_members` with NO ACTION | Probed: one `DELETE FROM chats WHERE id=1` left 0 rows in all five tables; the NO ACTION FK is checked at statement end, when both sides are gone. |
| D-20 accept runs "the Phase 2 join write step" | The write step must not itself call `policy.can_join`, which refuses private rooms with 403 "This room can be joined only by invitation" (`02-CONTEXT.md` D-11) | Not a contradiction, a constraint on the Phase 2 shape: the policy check belongs to the caller (public join route asks `can_join`, accept asks `can_accept_invitation`). Logged as A2. |
| D-17 ban list "pages of 50" | Rule file: `limit: int = Query(100, ge=1, le=100)` | Compatible: the client sends `limit=50`. |

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ROOM-05 | A private room does not appear in the catalog and can be joined only through an invitation | Catalog and `can_join` already exclude private rooms (Phase 2 D-11, D-15); this phase adds the only entry path, invitation accept (Pattern 2, routes table), and the visibility switch that moves a room out of the catalog on its next fetch (D-31) |
| ROOM-06 | A member invites a user by username; the invitee sees the invitation and accepts or declines | `room_invitations` table and its FK clauses (Pattern 5), `UserRepository.get_by_username` with a pattern-only validator (Pitfall 5), refusal order (Pattern 3, Code Examples), `invitation.created`/`invitation.deleted` events, `/private-rooms` page and menu count |
| ROOM-08 | The owner deletes the room; messages, files and images go permanently | Two-part room-deletion service (Pattern 4), Core `DELETE FROM chats` cascade (probed), blob unlink after commit, `attachments` message-reference index (Pitfall 7) |
| ROOM-09 | The owner changes name, description and visibility; private keeps members | `PATCH /rooms/{chat_id}` under the room lock, name unique constraint mapped to 409, invitations deleted on switch to public, `room.updated` |
| MOD-01 | Exactly one owner, always an admin, never loses admin rights | `rooms.owner_id` NOT NULL (Phase 2) plus the 3-column FK of D-35 (probed) and the matrix of D-01/D-03 in `app/policy.py` |
| MOD-02 | An admin gives admin rights to a member | Role-change service under the room lock, 409 "bob is already an admin", `member.updated` |
| MOD-03 | An admin removes admin rights from another admin, not from the owner | Matrix rows "The owner cannot lose admin rights", "You cannot remove your own admin rights"; FK backstop |
| MOD-04 | An admin deletes any message in the room | One extra branch in the Phase 3 delete policy function, rooms only; menu condition in the Phase 3 message menu |
| MOD-05 | Removing a member is a ban | One service function writes the ban and deletes the membership in one transaction; cause `removed` travels only in `membership.revoked` |
| MOD-06 | An admin bans a member | Same function, cause `banned`; owner-only for admin targets (D-02) |
| MOD-07 | View banned users with who banned and when | `GET /rooms/{chat_id}/bans`, `PaginatedResponse`, banner resolved in the same query (K032), "deleted user" for NULL `banned_by` |
| MOD-08 | Remove a user from the ban list | `DELETE /rooms/{chat_id}/bans/{user_id}`, no hub event, after-commit hook for Phase 9 |
| MOD-09 | Lost access takes effect at once in the UI, in direct requests and on open connections | Room row lock against join/accept races (probed), synchronous hub unsubscribe before any await (Pattern 6), handshake race (Pitfall 1), per-request policy on REST and downloads, `Cache-Control` on downloads (Pitfall 8), per-cause notice |
| UI-07 | Admin actions from menus in modal dialogs; Manage room dialog with five tabs | Radix `Dialog` + `Tabs` + `AlertDialog` from the pinned `radix-ui` 1.8.1 (exports verified), `TableVirtuoso` for the Members tab (props verified, jsdom caveat in Pitfall 9) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

From `AGENTS.md`, `.claude/CLAUDE.md`, `~/.claude/CLAUDE.md` and `.claude/rules/fastapi-service-architecture.md` (the rule file wins over `.planning/research/`):

- Layers `endpoint -> service -> repository -> model -> DB`. Endpoints hold no query and no `commit`; services hold no `select()`; repositories hold every query, row lock and `flush`, never `commit` or `HTTPException`.
- Every access decision is a function in `app/policy.py`; an inline permission check is a bug. Policy only reads membership, ban and friendship rows through repositories.
- A change that removes access (ban, removal, room delete) updates the hub after commit, in the same service function.
- Services commit once, then publish. A failure after commit (publish, blob unlink) logs a warning and never fails the request.
- Duplicates are caught from a unique constraint (`IntegrityError`, rollback, 409), never from a pre-check alone. 403 for policy, 404 for missing entity, 409 for duplicate/illegal transition, 422 for validation; the SPA signs out only on 401.
- An invariant is a DB constraint, not only a code check. `index=True` on every FK and filtered column. Timestamps are DB-side.
- `PaginatedResponse[T]` for offset lists, `skip`/`limit` with `Query(100, ge=1, le=100)`; every route declares `response_model` and returns ORM objects; related data the client renders comes back in the same response (K032).
- Never rely on a lazy load; a `rollback()` expires loaded objects; read ids into locals first.
- One statement sees one snapshot (K023): a write that must be observed downstream goes in a separate ordered statement.
- Large-table queries (`messages`, `attachments`, `chat_members`) scope from the table carrying `chat_id`, run once per page, and pass `EXPLAIN (ANALYZE, BUFFERS)` on demo data (K029).
- Migrations: read every autogenerated file, add constraints by hand, one-line title docstring only; `tests/test_migrations.py` runs `alembic check` and compares CHECK names between models and migrations.
- Tests mirror `app/`, use the savepoint-joined `db` fixture on a throwaway `postgres:18-alpine` container, never the compose DB; a test must fail when its behaviour breaks (K020).
- Code: no needless comments or docstrings (K016), no lazy imports (K012), no `# noqa` (K025), no single-use helpers (K008), smallest diff (K006), reuse before adding (K009/K010), state the old-vs-new decision when replacing (K011), trace shared logic across all call sites (K021), group threaded params only at orchestration level (K022), no defensive `getattr` on typed fields (K013).
- Responses carry related data (K032): ban rows carry `user` and `banned_by_user` beside the ids; invitations carry `room` and `inviter`.
- Storage decisions name the source of truth and its move/delete behaviour (K035): roles live only in `chat_members.role` plus `rooms.owner_id`; the cause of a removal is never stored (D-14).
- Use the `building-fastapi-services` skill for endpoints, entities, migrations, policy checks and tests (K027).
- Git: no `Co-Authored-By` or AI attribution in commits (K026, user memory).
- GSD workflow: edits only through a GSD command.

## Summary

Phase 6 adds no library. Everything it needs is either in the Phase 1 code (`BaseRepository`, `PaginatedResponse`, `UserRepository`, the constraint-name 409 mapping in `AuthService.register`, `errorMessage()`) or is promised by the Phase 2 to 5 contexts (hub with `user:{id}`/`chat:{id}` topics, the lost-access path, the join write step, the members endpoint, the Phase 3 delete service, the Phase 5 download route, the pinned `radix-ui` 1.8.1 and `react-virtuoso` 4.18.24). The work is: `room_invitations` (new table), `room_bans` (written for the first time), one constraint migration (D-35), about ten routes, one policy matrix, four new server events plus a `cause` field, and the Manage room dialog, the invite dialog and the Private Rooms page.

The hard part is correctness under concurrency and the "at once, everywhere" rule of MOD-09, not UI. A probe this session reproduced the classic join-versus-ban race on PostgreSQL 18: without a lock, a join whose ban check ran before the ban committed waited on the primary key, then inserted after the ban, leaving the user both `member=1` and `banned=1`. Taking `SELECT ... FROM rooms WHERE chat_id = :id FOR UPDATE` as the first statement of every membership-changing write made the second transaction see the ban (`bans_seen=1`) and refuse; a lock requested on a room that a concurrent transaction deleted returned 0 rows, which maps cleanly to 404. The lock wait shows in `pg_stat_activity` as `wait_event_type = 'Lock'`, which is exactly what the Phase 8 race tests (`08-CONTEXT.md` D-25) poll for.

**Primary recommendation:** Make "lock the room row first, then ask policy, then write, commit once, then run after-commit work starting with a synchronous hub unsubscribe" the single shape of every Phase 6 write (role change, ban/remove, unban, invite, accept, decline, settings, delete), and make room delete a Core `DELETE FROM chats` that relies on the database cascades.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Who may moderate, invite, accept, change settings, delete | API / Backend (`app/policy.py`) | Browser (hides buttons only) | Rule file Auth: every decision in policy; the UI matrix of D-01 is display only |
| Owner keeps admin; one owner per room | Database (composite FK, D-35) | API (403 texts of D-03) | The DB is the backstop; the 403 is what users see |
| Ban/remove/accept/join serialization | Database (row lock on `rooms`) | API (lock-first service shape) | Probed race; only a lock or constraint closes it |
| Invitation uniqueness | Database (PK `(chat_id, invitee_id)`) | API (IntegrityError -> 409) | Race-safe duplicate check |
| Room delete of rows | Database (ON DELETE CASCADE) | API (Core delete statement) | One statement, no ORM loading of 10k messages |
| Room delete of blobs | API (after commit, `asyncio.to_thread` unlink) | Startup reconcile (Phase 5) | Files and DB share no transaction |
| Cutting open sockets | API realtime hub (`app/realtime/`) | Browser (drops cache, lands on catalog) | Server-driven subscriptions (ARCHITECTURE Pattern 4) |
| Cutting direct requests | API (policy on every REST route and download) | HTTP caching headers | Browser heuristic caching could otherwise serve a cached file (Pitfall 8) |
| Manage room dialog, tabs, member search, sorting | Browser | — | D-11: client-side search and sort over the one members list |
| Pending invitations inbox and count | Browser (TanStack Query cache patched by events) | API (list endpoint) | D-21: one cache behind the page and the menu count |
| Per-cause lost-access notice | Browser | API (cause in `membership.revoked`) | D-29: the cause is never stored |

## Standard Stack

No new dependency. Phase 6 uses only what Phase 1 installed and Phase 2 pins.

### Core (already pinned)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy `[asyncio]` | 2.1.9 | `select(...).with_for_update()`, Core `delete()`, `IntegrityError` | Project stack [VERIFIED: backend/pyproject.toml] |
| psycopg `[binary,pool]` | 3.3.9 | `exc.orig.diag.constraint_name` for 409/404 mapping | Already used by `AuthService.register` [VERIFIED: backend/app/services/auth.py:76-81] |
| PostgreSQL | 18 (`postgres:18-alpine`) | Row locks, composite FK, cascades | Probed this session [VERIFIED: probe] |
| radix-ui | 1.8.1 | `Dialog`, `Tabs`, `AlertDialog` (and Phase 7's `DropdownMenu`) | Pinned in `.claude/CLAUDE.md`; exports confirmed by running them in jsdom [VERIFIED: npm registry + probe] |
| react-virtuoso | 4.18.24 | `TableVirtuoso` for the Members tab | Pinned; props read from `dist/index.d.ts` [VERIFIED: package type declarations] |
| @tanstack/react-query | 5.108.4 | Invitations, bans and members caches; `useInfiniteQuery` for [Load more] | Installed [VERIFIED: frontend/package.json] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `Intl.DateTimeFormat` (platform) | — | "YYYY-MM-DD HH:mm" in the browser zone | `new Intl.DateTimeFormat('sv-SE', {year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', hourCycle:'h23'})` printed `2026-04-18 13:25` for that instant in UTC [VERIFIED: node 26 probe]. Reuse a Phase 2/4 date helper if one exists (K010). |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `SELECT ... FOR UPDATE` on `rooms` | `pg_advisory_xact_lock(chat_id)` | Same effect, but invisible to a reader of the schema; the row lock also turns "room deleted meanwhile" into 0 rows -> 404 for free. Use the row lock. |
| `SELECT ... FOR UPDATE` | Trigger enforcing "member XOR banned" | More SQL, still needs ordering for the 403 texts; not needed once every writer locks. |
| Plain `owner_role` column + CHECK | `GENERATED ALWAYS AS ('admin') STORED` | Both work in PG 18 (probed). The plain column keeps `alembic check` and `create_all` simple; use it. |
| `TableVirtuoso` | `Virtuoso` with CSS-grid rows | The table keeps semantic `<th>` headers for screen readers; use the table. |

**Installation:** none in this phase.

## Package Legitimacy Audit

This phase installs no package. The two frontend packages it relies on are installed by Phase 2; the gate was run on them anyway.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| radix-ui 1.8.1 | npm | version published 2026-10-12 | 27.3M/wk | github.com/radix-ui/primitives | OK | Approved (installed by Phase 2) |
| react-virtuoso 4.18.24 | npm | version published 2026-11-20 (7 days) | 5.1M/wk | github.com/petyosi/react-virtuoso | SUS (reason: `too-new`, the version, not the package) | Flagged — installed by Phase 2, not here; Phase 2's plan owns the `checkpoint:human-verify`. No `postinstall` (seam signal `postinstall: null`). |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** react-virtuoso 4.18.24 (version age only; Phase 2 installs it)

## Architecture Patterns

### System Architecture Diagram

```
Browser tab (admin)                       FastAPI process (1 worker)                          PostgreSQL 18
--------------------                      ---------------------------                         -------------
Manage room dialog ──REST──> endpoint ──> service
  [Ban]/[Remove]                           1. lock: SELECT rooms ... FOR UPDATE  ─────────────> row lock (0 rows -> 404)
  [Make/Remove admin]                      2. load actor + target member rows    ─────────────> chat_members
  [Unban] [Send invite]                    3. policy.py matrix  ──(False)──> 403 text (D-03)
  Settings [Save]/[Delete]                 4. writes (flush only)                ─────────────> room_bans / chat_members /
                                                                                                room_invitations / rooms / chats cascade
                                           5. commit ONCE  ──(IntegrityError)──> rollback -> 409/404 by constraint name
                                           6. after-commit work, in order:
                                              a. hub.unsubscribe(user, chat) [sync, no await before it]
                                              b. publish membership.revoked{chat_id,cause} -> user:{id}
                                              c. publish member.left / member.updated / room.updated -> chat:{id}
                                              d. publish invitation.created/deleted -> user:{invitee}
                                              e. to_thread(unlink blobs)            (room delete only)
                                              f. Phase 9 MUC hook                    (later phase)
                                              (any failure: log warning, request still succeeds)
        <──WS── per-socket queue (256) <── hub
Every tab of the affected user:
  membership.revoked -> drop room from sidebar + caches; tab with room open -> /public-rooms + per-cause notice
  member.updated (self, role member) -> dialog shows "You are no longer an admin of #room."
Direct requests after commit: history/send/edit/download -> policy.can_read_chat -> 403
```

### Recommended Project Structure

```
backend/app/
  models/room_invitation.py        # new: RoomInvitation (room_bans model comes from Phase 2)
  schemas/room_ban.py              # RoomBan read schema (user, banned_by_user), BanCreate(user_id, cause)
  schemas/room_invitation.py       # Invitation read schema (room, inviter), InvitationCreate(username)
  schemas/room.py                  # Phase 2 file: add RoomUpdate (name/description/visibility), RoleUpdate
  repositories/room_ban.py         # list page + count, delete by key
  repositories/room_invitation.py  # pending for invitee, delete by key, delete-by-chat RETURNING invitee_id
  repositories/room.py             # Phase 2 file: add get_for_update(chat_id)
  repositories/user.py             # add get_by_username
  services/room_moderation.py      # role change, ban/remove, unban (or Phase 2's room service; see note)
  services/room_invitation.py      # invite, accept, decline, list
  services/room.py                 # Phase 2 file: settings update, delete_room_step + delete method
  policy.py                        # Phase 2 file: moderation matrix, invite/accept, settings/delete, admin delete branch
  api/v1/endpoints/rooms.py        # Phase 2 file: new routes under /rooms/{chat_id}/...
  api/v1/endpoints/invitations.py  # new: /invitations
migrations/versions/                # 1) room_invitations table  2) owner-admin FK (D-35)
frontend/src/
  rooms/ManageRoomDialog.tsx       # Dialog + Tabs; tab bodies beside it
  rooms/InviteForm.tsx             # shared by the Invitations tab and the [Invite user] dialog (2 call sites)
  pages/PrivateRoomsPage.tsx       # replaces the Phase 2 placeholder
  realtime/...                     # Phase 2 dispatcher: add member.updated, room.updated, invitation.*, cause
```

Whether moderation lives in a new `services/room_moderation.py` or in Phase 2's room service is a file-size call (rule file: split by resource before a file passes a few hundred lines). Keep one service function per action; no per-cause variants (D-14).

### Pattern 1: Lock the room row first, then ask policy

**What:** Every write that changes membership, roles, bans, invitations, settings, or deletes the room starts with one repository call that locks the `rooms` row. Policy runs after the lock, on fresh reads (READ COMMITTED gives each statement a new snapshot).
**When to use:** ban/remove, unban, make/remove admin, invite, accept, decline, settings, delete, and the Phase 2 join and leave (A1). Never in the message send path (it locks `chats` for `seq`, Phase 2), so sends are not serialized behind moderation.
**Evidence:** probed this session (see Summary). Lock order is always `rooms` first; room delete then deletes `chats` and waits for that row lock if a send holds it, and a send never waits on `rooms`, so no cycle forms.

```python
# repositories/room.py (Phase 2 file); shape from templates.md "Concrete repository"
async def get_for_update(self, db: AsyncSession, *, chat_id: int) -> Room | None:
    return await db.scalar(select(Room).where(Room.chat_id == chat_id).with_for_update())
```

Call it before anything else in the transaction loads that `Room`: an already-loaded identity-map object is not overwritten unless `populate_existing` is set [CITED: docs.sqlalchemy.org/en/21/orm/queryguide/api.html, "populate_existing" refreshes objects by "erasing any existing data within the objects"]. Locking first avoids the question.

### Pattern 2: Two-part services (write step + after-commit work)

**What:** As Phase 2 D-51 and this phase's D-36 fix: a step flushes in the caller's transaction, never commits, and returns the after-commit work; the route-facing method commits once and runs it. Phase 8 account deletion calls the room-delete step for each owned room in its own transaction; Phase 7's ban reuses the invitation-delete events; Phase 9 appends MUC work.
**Shape of the work:** plain data where possible (ids, cause, blob keys) so Phase 8 can merge the work of many rooms (K022: one parameter object at orchestration level; pass primitives to the hub).

```python
@dataclass(frozen=True)
class RoomDeleted:
    chat_id: int
    member_ids: list[int]
    invitee_ids: list[int]
    storage_keys: list[UUID]
```

Accept (D-20) = lock room (404 if gone) -> load invitation (404) -> `policy` accept check (403 "You are banned from this room") -> join write step (A2) -> delete invitation -> commit -> the join's after-commit work (subscribe, `member.joined`) + `invitation.deleted` to the invitee's own `user:{id}` so every tab drops the row.

### Pattern 3: One moderation matrix in policy, one text per refusal

**What:** D-01/D-02/D-03 as one ordered set of checks. The template says a policy function returns `bool` and the caller writes the 403; D-03 has four distinct 403 texts, so the service runs an ordered list of checks, each a policy predicate, each with its text. Read `actor` and `target` member rows (role, and whether `user_id == rooms.owner_id`) under the lock and pass primitives.

| Step | Check (in this order) | Refusal |
|------|----------------------|---------|
| 1 | Actor's row has role `admin` (owner included) | 403 "Only room admins can do this" |
| 2 | Target has a member row | 404 "bob is not a member of this room" |
| 3a make admin | Target role is `member` | 409 "bob is already an admin" |
| 3b remove admin | Target is not the owner | 403 "The owner cannot lose admin rights" |
| 3b remove admin | Target is not the actor | 403 "You cannot remove your own admin rights" |
| 3b remove admin | Target role is `admin` | 409, text not in D-03 (A6) |
| 3c ban/remove | Target is not the owner | 403, text not in D-03 (A7) |
| 3c ban/remove | Target role is `member`, or actor is the owner | 403 "Only the owner can ban an admin" |

Check 1 runs before check 2 so a non-admin learns nothing about membership. A non-owner admin acting on their own row hits "You cannot remove your own admin rights" (demote) or "Only the owner can ban an admin" (ban), matching D-01's "--" on their own row. Rooms only: a dialog chat has no `rooms` row, so the lock returns None and the route answers 404.

**Invite (D-23) order:** lock room (404) -> inviter is a member (403, A11) -> room is private (403 "Public rooms are joined from the catalog") -> resolve username (404 'No user named "bob"') -> invitee is the inviter (409 "You are already a member") -> invitee is a member (409 "bob is already a member") -> invitee banned from the room (403 "bob is banned from this room") -> Phase 7 user-ban branch later (403 "You cannot invite this user") -> insert, `room_invitations_pkey` violation -> 409 "bob already has a pending invitation".

**Admin message delete (MOD-04, D-13):** add to Phase 3's one delete predicate: (author AND can post) OR (chat is a room AND the viewer's member role is `admin`). The owner's row is `admin` in the DB, so the owner needs no separate branch. The Phase 3 menu condition mirrors it on the client from the members list role.

### Pattern 4: Room deletion as a Core statement

```python
# repositories/chat.py (Phase 2) — no ORM cascade, no loading of children
async def delete(self, db: AsyncSession, *, chat_id: int) -> None:
    await db.execute(delete(Chat).where(Chat.id == chat_id))
```

Collect `member_ids` (`chat_members` by `chat_id`), `invitee_ids` (`room_invitations` by `chat_id`) and `storage_keys` (`attachments` by `chat_id`) in separate statements BEFORE the delete (K023), all under the room lock so no join or invite slips in between. Do not use `BaseRepository.remove` here: it calls `db.delete(obj)`, and without `passive_deletes=True` the ORM first SELECTs unloaded children [CITED: docs.sqlalchemy.org/en/21/orm/cascades.html], which on an async session is an implicit load and on a 10,000-message room is a full load.

### Pattern 5: Schema additions

```python
# models/room_invitation.py
class RoomInvitation(Base):
    __tablename__ = "room_invitations"
    chat_id: Mapped[int] = mapped_column(ForeignKey("rooms.chat_id", ondelete="CASCADE"), primary_key=True)
    invitee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    inviter_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- `inviter_id` NOT NULL ON DELETE CASCADE and `invitee_id` ON DELETE CASCADE are fixed by `08-CONTEXT.md` D-06 (copied into this phase's context). `chat_id` references `rooms(chat_id)` like Phase 2's `room_bans` (D-47). `invitee_id` gets its own index because the inbox query filters on it and the PK leads with `chat_id`. Table and column names come from the settled data model (`06-CONTEXT.md` S-38: `room_invitations(chat_id, invitee_id, inviter_id, created_at)`); the column types follow `users.id` (`Integer` in `0001_create_users.py`).
- D-35 migration: add `rooms.owner_role` (string, NOT NULL, `server_default 'admin'`, `CheckConstraint("owner_role = 'admin'", name="ck_rooms_owner_role_admin")`), add `UniqueConstraint("chat_id", "user_id", "role", name="uq_chat_members_chat_user_role")` on `chat_members`, drop Phase 2's 2-column owner FK and create `ForeignKeyConstraint(["chat_id", "owner_id", "owner_role"], ["chat_members.chat_id", "chat_members.user_id", "chat_members.role"], name="fk_rooms_owner_admin")` with the deferrability Phase 2 chose (A3). `owner_role` must have the same SQL type as `chat_members.role`: the same native enum type if Phase 2 uses one, otherwise varchar or text. A varchar `owner_role` against a native enum `role` fails with "foreign key constraint ... cannot be implemented ... incompatible types: character varying and member_role" [VERIFIED: probe on postgres:18-alpine this session] (A14). The model declares the same objects or `alembic check` in `tests/test_migrations.py` fails. These names are this research's proposal [ASSUMED]; the probe used exactly them.
- The CHECK name must appear in both model and migration: `test_migrations_match_models` compares CHECK constraint names per table (`assert migrated == modelled, table.name`) [VERIFIED: backend/tests/test_migrations.py].

### Pattern 6: After-commit order and the hub

1. `hub.unsubscribe(user_id, chat_id)` as a plain (non-async) call, before the first `await` after `commit()`. On one event loop no `message.created` publish can interleave between commit and unsubscribe when there is no await between them (A4).
2. `membership.revoked` `{"chat_id", "cause"}` to `user:{id}`.
3. `member.left` to `chat:{id}` (ban/remove); for room delete, drop the whole `chat:{id}` topic.
4. Invitation events.
5. Blob unlink with `asyncio.to_thread`, each failure logged.
6. Phase 9 hook.

### Pattern 7: Frontend dialog structure

- `Dialog.Root` titled "Manage Room: #engineering-room" (D-10) containing `Tabs.Root defaultValue="members"`. Radix `Tabs.Content` unmounts inactive panels: in a jsdom probe the Banned users panel was absent until its tab was activated, and the Members panel unmounted afterwards [VERIFIED: probe]. So D-17 "refetches each time it opens" holds with a plain `useInfiniteQuery` (TanStack's default `staleTime: 0` refetches on mount), and the Members tab re-sorts on every opening (D-11); its search text resets when the tab is left.
- Members tab: `TableVirtuoso` with `data`, `computeItemKey={(_, row) => row.user_id}`, `fixedHeaderContent` (Username, Status, Role, Actions) and `itemContent` returning a fragment of `<td>` cells, inside a fixed-height box. Type facts [VERIFIED: react-virtuoso 4.18.24 dist/index.d.ts]: `computeItemKey?: ComputeItemKey<Data, Context>;`, `data?: readonly Data[];`, `fixedHeaderContent?: FixedHeaderContent;`, `export declare type ItemContent<Data, Context> = (index: number, data: Data, context: Context) => default_2.ReactNode;`. Freeze the order: keep a sorted array of user ids computed on open/search (D-11, `04-CONTEXT.md` D-14), and look rows up by id in the live member map so Role/Status cells update in place and `member.joined` appends.
- Confirmations reuse Phase 2's AlertDialog convention (Phase 2 D-36): title names action and room, [Cancel] first focus, error shown in the open dialog via `errorMessage()`, which returns a string `detail` as is [VERIFIED: frontend/src/api/errors.ts:3-4].
- One invitations query key feeds the page and the "Private Rooms (N)" label; WS `invitation.created` appends, `invitation.deleted` removes by `chat_id`.

### Recommended routes (Claude's discretion)

| Action | Route | Body | Success | Refusals |
|--------|-------|------|---------|----------|
| Make/remove admin | `PATCH /api/v1/rooms/{chat_id}/members/{user_id}` | `{"role": "admin" or "member"}` | 200 member row | matrix |
| Ban / remove | `POST /api/v1/rooms/{chat_id}/bans` | `{"user_id", "cause": "banned" or "removed"}` | 201 ban row | matrix |
| List bans | `GET /api/v1/rooms/{chat_id}/bans?skip&limit` | — | `PaginatedResponse[RoomBan]` | 403 non-admin |
| Unban | `DELETE /api/v1/rooms/{chat_id}/bans/{user_id}` | — | 204 | 403, 404 |
| Invite | `POST /api/v1/rooms/{chat_id}/invitations` | `{"username"}` | 201 invitation | D-23 order above |
| My invitations | `GET /api/v1/invitations` | — | list of invitations | — |
| Accept | `POST /api/v1/invitations/{chat_id}/accept` | — | 200 room object (A8) | 403, 404 |
| Decline | `DELETE /api/v1/invitations/{chat_id}` | — | 204 | 404 |
| Settings | `PATCH /api/v1/rooms/{chat_id}` | `{"name", "description", "visibility"}` | 200 room object | 403 owner-only, 409 name |
| Delete room | `DELETE /api/v1/rooms/{chat_id}` | — | 204 | 403 owner-only, 404 |

One ban route with a `cause` enum keeps "one service function" (D-14) without two routes differing only in a constant, and avoids colliding with whatever path Phase 2 uses for leave. `cause` and `role` are `str, Enum` classes in the schema module (rule file Schemas). Ids come from the path; never trust a role or membership the client sends.

### Event shapes added (from D-04, D-21, D-29, D-33)

| Event | Topic | Payload |
|-------|-------|---------|
| `member.updated` | `chat:{id}` | `{"member": {"chat_id", "user_id", "username", "role", "joined_at"}}` |
| `room.updated` | `chat:{id}` | `{"room": {"chat_id", "name", "description", "visibility", "owner_id", "owner": {"id", "username"}}}` |
| `invitation.created` | `user:{invitee}` | `{"invitation": {"chat_id", "room", "inviter_id", "inviter": {"id", "username"}, "created_at"}}` |
| `invitation.deleted` | `user:{invitee}` | `{"invitation": {"chat_id"}}` |
| `membership.revoked` | `user:{id}` | `{"membership": {"chat_id", "cause"}}`, cause one of `left`, `removed`, `banned`, `deleted` |

All join the Phase 2 server-event union and reach TS through `npm run gen:api` (Phase 2 D-04); no hand-written TS event types.

### Anti-Patterns to Avoid
- **Check-then-insert without the room lock:** reproduced this session; ends with a banned member.
- **Mapping every `IntegrityError` to one 409:** an invite into a room deleted mid-request raises a FK violation (probe: `violates foreign key constraint "room_invitations_chat_id_fkey"`), not a duplicate (probe: `violates unique constraint "room_invitations_pkey"`). Map by constraint name as `AuthService.register` does and re-raise the rest. The room lock makes the FK case rare, not impossible.
- **Storing the removal cause:** D-14 forbids it; the cause lives only in the event.
- **A right-panel moderation menu:** D-07/D-08 put room moderation only in the dialog; Phase 7 owns the member menu.
- **Using `UserCreate`'s username validator for lookups:** it refuses reserved names, and Phase 10 creates a real user named `admin` (Pitfall 5).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Owner-stays-admin invariant | Triggers or app-only checks | Composite FK of D-35 | Probed; no code path can bypass it |
| Concurrency between join/accept/ban/role/delete | Retry loops, in-memory locks | `SELECT ... FOR UPDATE` on `rooms` | DB locks also cover Phase 8 seeds and scripts |
| Deleting a room's rows | ORM cascades or per-table deletes | DB `ON DELETE CASCADE` via one Core delete | Probed: one statement empties all child tables |
| Duplicate invitations | Pre-check query | PK `(chat_id, invitee_id)` + `IntegrityError` | Rule file Errors |
| Modal focus trap, Esc, aria | Custom modal | Radix `Dialog`/`AlertDialog` | Pinned; accessibility handled |
| Tabs keyboard nav | Custom tab bar | Radix `Tabs` | Roving focus and ARIA roles |
| 1000-row table | Rendering all rows | `TableVirtuoso` | Renders about a viewport's worth |
| Date formatting | Manual padStart | `Intl.DateTimeFormat('sv-SE', ... hourCycle: 'h23')` or an existing helper | Probed output matches the wireframe format |

**Key insight:** in this phase the database enforces (FK, PK, cascade, row lock) and the application only chooses the message; every rule that exists only in Python is one concurrent request away from being broken.

## Common Pitfalls

### Pitfall 1: WebSocket handshake races a ban (open connection keeps the room)
**What goes wrong:** Phase 2 D-44 registers a socket on `user:{id}`, then reads memberships (an await), then subscribes each `chat:{id}`. If a ban commits and its after-commit unsubscribe runs during that await, the new socket is not yet on `chat:{id}` (nothing to remove) but receives `membership.revoked` on `user:{id}`; then the handshake subscribes it to `chat:{id}` from its stale membership read. The UI drops the room, but the socket keeps receiving that room's `message.created` frames, which breaks MOD-09 "on already open connections" at the protocol level.
**Why it happens:** D-44 was designed so a JOIN during the handshake is not lost (live subscribe walks registered sockets); the symmetric REVOKE case is not stated.
**How to avoid:** in the hub, record on each registered socket the chat ids touched by live subscribe/unsubscribe since registration; the handshake's snapshot subscribe skips those ids. Or re-read memberships once after subscribing and drop extras. Whichever Phase 2 builds, Phase 6 needs a test: ban committed between registration and snapshot subscribe leaves the socket unsubscribed (A4).
**Warning signs:** a banned user's devtools show `message.created` frames for the room after the notice.

### Pitfall 2: Join write step that contains `can_join`
**What goes wrong:** D-20 reuses the Phase 2 join write step for accept. If the step asks `can_join` inside, every accept answers 403 "This room can be joined only by invitation".
**How to avoid:** policy stays in the route-facing methods; the write step only writes and returns work (A2).

### Pitfall 3: Implicit load or ORM cascade on room delete
**What goes wrong:** `BaseRepository.remove` (`db.delete(obj)`) on a `Chat` with relationships loads children; on `AsyncSession` an implicit load raises `MissingGreenlet`; with eager config it loads 10,000+ messages.
**How to avoid:** Core `delete(Chat).where(...)` (Pattern 4), or `passive_deletes=True` on every relationship if relationships exist.

### Pitfall 4: Stale identity-map object after the lock
**What goes wrong:** the service loads `Room` for a policy read, then locks it; the locked select returns the same Python object with pre-lock attribute values.
**How to avoid:** lock first (Pattern 1). If not possible, `.execution_options(populate_existing=True)`.

### Pitfall 5: Username lookup refuses real users
**What goes wrong:** reusing `UserCreate`'s validator makes the invite field answer 422 "This username is reserved" for `admin`, but `10-CONTEXT.md` D-21/D-22 create a real user named `admin` at first start, and "The reserved-name check stays in `UserCreate`, used only by the public route".
**How to avoid:** the lookup field lowercases and checks only the pattern; the repository matches `User.username == value`. Source lines: `USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")` [VERIFIED: backend/app/schemas/user.py:27]; the registration validator runs `value = value.lower()`, then `if not USERNAME_PATTERN.fullmatch(value):`, then `if value in RESERVED_USERNAMES:` [VERIFIED: backend/app/schemas/user.py:66-72]; `RESERVED_USERNAMES = frozenset(` starts with `"admin",` [VERIFIED: backend/app/schemas/user.py:10-12]. Stored form is lowercase by `CheckConstraint("username ~ '^[a-z0-9._-]{3,32}$'", name="ck_users_username_format")` [VERIFIED: backend/app/models/user.py:15], and the unique constraint `UniqueConstraint("username", name="uq_users_username")` [VERIFIED: backend/app/models/user.py:13] gives the index for the equality lookup. `UserRepository` today has only `async def get_by_email(self, db: AsyncSession, *, email: str) -> User | None:` [VERIFIED: backend/app/repositories/user.py:13]; add `get_by_username` beside it in the same shape.

### Pitfall 6: Deadlock from inconsistent lock order
**What goes wrong:** a path that locks `chats` (send, `seq`) and then `rooms`, against delete that locks `rooms` and then `chats`, deadlocks; PostgreSQL aborts one with SQLSTATE `40P01`, which surfaces as a 500.
**How to avoid:** `rooms` first, always; the send path never takes the room lock. Phase 8 account deletion that deletes several owned rooms locks them in `chat_id` order.

### Pitfall 7: Room delete slow when the attachment-to-message reference has no index
**What goes wrong:** Phase 5 keeps the attachment when its message is deleted by clearing the reference (D-25), i.e. a SET NULL style FK from `attachments` to `messages`. During a room cascade each deleted message looks up referencing attachments.
**Evidence:** probe with 20,000 messages and 2,000 attachments in the room (and the same again in a second room): `DELETE FROM chats` took 1557 ms without an index on `attachments.message_id` and 186 ms with one [VERIFIED: probe].
**How to avoid:** the rule file already requires `index=True` on every FK; check Phase 5's model has it on the message reference (A5).

### Pitfall 8: Browser cache serves a file after access is lost
**What goes wrong:** Starlette's `FileResponse` sets `last-modified` and `etag` with `setdefault` and no `Cache-Control` [VERIFIED: starlette 1.10.0 responses.py:339-344 in backend/.venv]; with a validator and no explicit freshness a browser may reuse the cached body heuristically [ASSUMED: RFC 9111 §4.2.2, not fetched], so a direct request for an image URL after a ban can show the image without reaching the server.
**How to avoid:** the download route sets `Cache-Control: private, no-cache` so every use revalidates and meets the policy. Phase 5 owns this: `05-CONTEXT.md` requires `private` and `05-RESEARCH.md` chooses `private, no-cache` with a header test. Phase 6 adds nothing to the route; its verification only checks the header after a ban (A9). `FileResponse` has no 304 path (only `StaticFiles` reads `if-none-match`) [VERIFIED: grep of starlette in backend/.venv], so `no-cache` costs a full re-download per use; acceptable at 3 MB images and 300 users.

### Pitfall 9: Virtualised table renders no rows in jsdom
**What goes wrong:** component tests for the Members tab find no "bob" row.
**Evidence:** in jsdom, `TableVirtuoso` with 1000 rows rendered 0 body rows (header present); inside `VirtuosoMockContext.Provider value={{ viewportHeight: 300, itemHeight: 30 }}` it rendered 11 [VERIFIED: probe; `VirtuosoMockContextValue` declares `itemHeight: number;` and `viewportHeight: number;` in dist/index.d.ts].
**How to avoid:** add a `VirtuosoMockContext` wrapper in `frontend/src/test-utils.tsx` (beside `renderAt`) or per test; size `viewportHeight` to the rows a test needs.

### Pitfall 10: Invitation list paging
**What goes wrong:** the rule file requires `PaginatedResponse` for offset lists; D-18 shows the pending invitations whole, and Phase 7 copies this page's pattern with unpaged lists (`07-CONTEXT.md` D-08 records the departure).
**How to avoid:** decide explicitly. Recommendation: unpaged, ordered by `created_at, chat_id`, recorded as a departure like Phase 2 D-30 and Phase 7 D-08 (pending invitations are one row per private room that invited the user). Open Question 2.

### Pitfall 11: Savepoint test fixture hides lock behaviour
**What goes wrong:** the `db` fixture runs the whole test on one connection (`join_transaction_mode="create_savepoint"` [VERIFIED: backend/tests/conftest.py:67]); `FOR UPDATE` never waits there, so unit tests cannot prove the race fix.
**How to avoid:** unit tests prove refusal texts and end states; the lock is proven by a two-connection test in the style of `08-CONTEXT.md` D-25 (committing fixture, poll `pg_stat_activity` for `wait_event_type = 'Lock'`, which the probe showed as `Lock | transactionid`). Concurrency tests are out of this phase (`06-CONTEXT.md` "Not in this phase", S-07): Phase 6 delivers the `FOR UPDATE` lock, and `08-CONTEXT.md` D-26 race pairs (1) to (3) prove it.

## Code Examples

### Ban/remove service (shape, names follow this research's proposal)
```python
async def ban_member(self, db: AsyncSession, *, chat_id: int, target_id: int,
                     cause: RemovalCause, actor: User) -> RoomBan:
    room = await room_repository.get_for_update(db, chat_id=chat_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    # actor and target rows read under the lock; ordered checks of Pattern 3 raise 403/404
    await chat_member_repository.remove(db, id=(chat_id, target_id))
    await room_ban_repository.create(
        db, obj_in={"chat_id": chat_id, "user_id": target_id, "banned_by": actor.id}
    )
    # create() refreshes columns only; the response reads user and banned_by_user
    ban = await room_ban_repository.get_with_users(db, chat_id=chat_id, user_id=target_id)
    await db.commit()
    hub.unsubscribe(target_id, chat_id)
    await lost_access(target_id, chat_id, cause)
    return ban
```
`lost_access` stands for Phase 2's D-38 path extended with `cause` (A4). `get_with_users` eager-loads `user` and `banned_by_user` with `selectinload`; `SessionLocal` has `expire_on_commit=False` [VERIFIED: backend/app/db/base.py:9], so the loaded ban survives the commit without a lazy load (`MissingGreenlet`). The 404 "bob is not a member of this room" needs the target's username although there is no member row, so the service loads the user by id first (A10).

### Constraint-name mapping (existing pattern to copy)
```python
# backend/app/services/auth.py:76-81 (verbatim)
        except IntegrityError as exc:
            await db.rollback()
            if isinstance(exc.orig, psycopg.Error):
                if exc.orig.diag.constraint_name == "uq_users_email":
                    raise HTTPException(status_code=409, detail="Email already registered") from exc
                if exc.orig.diag.constraint_name == "uq_users_username":
```
For invitations: `room_invitations_pkey` -> 409 "bob already has a pending invitation"; an FK name -> 404 (room or user vanished); else re-raise. Read the username into a local before the commit, because `rollback()` expires loaded objects (rule file ORM). The PK name `room_invitations_pkey` is PostgreSQL's default for a table named `room_invitations` (probe output quoted above); if the model names the PK, use that name.

### Lost-access notice text by cause (client)
```ts
function lostAccessNotice(cause: Cause, room: string, mine: boolean): string {
  if (cause === "removed") return "You were removed from #" + room + ".";
  if (cause === "banned") return "You were banned from #" + room + ".";
  if (cause === "deleted") return mine ? "You deleted #" + room + "." : "#" + room + " was deleted by its owner.";
  return "You left #" + room;
}
```
(`mine` = the room object's `owner_id` equals `me.id`, read from the chat list before the room is dropped. "You left #engineering-room" carries no period in Phase 2's text; keep the exact strings of D-29 and Phase 2 D-38.)

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Per-primitive Radix packages (`@radix-ui/react-dialog` ...) | One `radix-ui` package exporting namespaces (`import { Dialog, Tabs, AlertDialog } from "radix-ui"`) | Before 1.8.1 | The pinned package depends on `@radix-ui/react-dialog` 1.3.1, `@radix-ui/react-tabs` 1.2.1, `@radix-ui/react-alert-dialog` 1.2.1, `@radix-ui/react-dropdown-menu` 2.2.1 [VERIFIED: npm view radix-ui@1.8.1 dependencies]; the namespace import ran in jsdom |
| Generated columns only STORED | PostgreSQL 18 also has VIRTUAL generated columns, which cannot carry an FK | PostgreSQL 18 | Do not use a VIRTUAL column for `owner_role` (probe error quoted above) |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 2's join and leave write steps take the same `rooms` row lock first (rests on `02-CONTEXT.md` D-51 and S-07; Phase 2 states no lock) | Pattern 1 | The join-vs-ban race of the Summary probe stays live; Phase 6 must add the lock to the Phase 2 join step **Corrected 2026-11-28 (built code):** half right. Join locks the rooms row (services/room.py:73); `leave_room` does not (room.py:127). Plan 06-01 adds the lock to leave. |
| A2 | The Phase 2 join write step is separable from `policy.can_join` (D-51 describes it as flush plus after-commit work) | Pattern 2, Pitfall 2 | Accept would always answer 403; small refactor of Phase 2 code **Corrected 2026-11-28 (built code):** wrong. There is no `can_join`; `join_write_step` calls `policy.join_refusal` itself (room.py:76), which refuses every private room. Plan 06-06 moves the policy call to `join_room` and makes the step write only. |
| A3 | Phase 2's 2-column owner FK exists under a name and deferrability readable from its migration (D-08) | Pattern 5 | The D-35 migration must drop it by its real name **Confirmed 2026-11-28:** `fk_rooms_owner_member` in migration 0005 and models/room.py, not deferrable, no ondelete. Plan 06-02 drops it by that name. |
| A4 | The Phase 2 hub exposes a synchronous unsubscribe and a lost-access function that takes a cause, and its handshake can skip live-touched chats (D-38, D-44) | Pattern 6, Pitfall 1 | Handshake race keeps a banned socket subscribed; needs a hub change **Corrected 2026-11-28 (built code):** half right. `unsubscribe_user` is synchronous, but `revoke_membership(user_id, chat_id)` is async and takes no cause (realtime/hub.py:141). It runs under `hub.user_locks[user_id]`, which the handshake holds while it subscribes (realtime/ws.py:47), and tests/test_realtime/test_ws.py already proves a revocation during the handshake unsubscribes the new socket. Plan 06-01 adds the cause; Pitfall 1 needs no hub change. |
| A5 | Phase 5's attachment-to-message reference is indexed (rule file; `05-CONTEXT.md` D-25) | Pitfall 7 | Room delete about 8x slower in the probe shape **Confirmed 2026-11-28 (05-02-PLAN):** `uq_attachments_message (chat_id, message_seq)` indexes the reference that `fk_attachments_message` (ON DELETE SET NULL (message_seq)) looks up. Plan 06-13 confirms it in the built model. |
| A6 | Remove admin on a plain member answers 409 with a text such as "bob is not an admin" (D-03 lists none) | Pattern 3 | Wrong status or text only; the UI never offers it |
| A7 | Ban/remove of the owner answers 403 "Only the owner can ban an admin" for a non-owner admin and 403 "The owner cannot leave the room" (Phase 2 D-37) for the owner on themself (D-03 lists none) | Pattern 3 | Text only; the FK blocks the write anyway |
| A8 | Accept returns the Phase 2 room/chat-list object so the client adds it and navigates to `/chats/:chatId` | Routes | Client may refetch the chat list instead |
| A9 | Phase 5's download route ships `Cache-Control: private, no-cache` as `05-RESEARCH.md` chooses; Phase 6 verification only checks the header after a ban | Pitfall 8 | A cached image survives a ban for direct requests **Confirmed 2026-11-28 (05-02-PLAN decision):** the download route sets `Cache-Control: private, no-cache`. Plan 06-13 asserts the header next to the 403 after a ban. |
| A10 | The 404 "bob is not a member of this room" needs the target's username, so the service loads the user by id | Code Examples | Message would show an id |
| A11 | A non-member inviting gets Phase 2's generic non-member 403; D-23 names no text | Pattern 3 | Text only |
| A12 | Proposed constraint names `ck_rooms_owner_role_admin`, `uq_chat_members_chat_user_role`, `fk_rooms_owner_admin` and the route paths | Patterns 5, routes | Names only; pick once and use in model, migration and error mapping |
| A13 | Browser heuristic freshness per RFC 9111 §4.2.2 can serve a cached download without revalidation | Pitfall 8 | If browsers always revalidated, the header is merely belt and braces |
| A14 | `chat_members.role` is a varchar or text column (`02-RESEARCH.md` names a `ck_chat_members_role` CHECK, which suggests a string, not a native enum); the D-35 migration task checks the type in the Phase 2 migration and gives `owner_role` the same type | Pattern 5 | The composite FK cannot be created (type mismatch); the migration fails **Confirmed 2026-11-28:** `chat_members.role` is `String(8)` with CHECK `ck_chat_members_role` (migration 0004:34, 43); plan 06-02 gives `owner_role` the same type. |

## Open Questions (RESOLVED)

1. **Texts for the refusals D-03 does not list (A6, A7, A11).** RESOLVED
   - What we know: D-03 lists six texts; the matrix has three more refusal cells.
   - Recommendation: use the texts in A6/A7/A11; none is reachable from the UI.
   - Resolution: plan 06-01 refuses the owner on their own row with 403 "The owner cannot leave the room" and a non-owner admin on any admin row (their own and the owner's included) with 403 "Only the owner can ban an admin", and answers 404 "User not found" for an unknown user id; plan 06-03 answers 409 "{username} is not an admin" for removing admin rights from a plain member (A6); plan 06-05 answers 403 "You are not a member of this room" to a non-member inviter (A11); plan 06-04 answers 404 "This user is not banned from this room" to an unban without a ban row; plan 06-06 answers 404 "This invitation no longer exists" to accept or decline of a missing invitation.
2. **Paging of `GET /invitations`.** RESOLVED
   - What we know: the rule file wants `PaginatedResponse`; Phase 7 D-08 records unpaged lists for the page that copies this one.
   - Recommendation: unpaged, recorded as a departure (Pitfall 10).
   - Resolution: plan 06-05 ships `GET /api/v1/invitations/` as an unpaged `list[Invitation]` and records the departure from the PaginatedResponse rule; no order is pinned (no decision names one, and the research's `created_at, chat_id` order is not adopted).
3. **Where the room lock lives for Phase 2's join.** RESOLVED
   - What we know: Phase 2 is unbuilt; Phase 8 race pairs (1) and (2) assume a lock.
   - Recommendation: a Phase 6 task adds `get_for_update` to the join and leave write steps if Phase 2 did not.
   - Resolution: the built join already locks (`join_write_step` calls `room_repository.get_for_update`, backend/app/services/room.py:73); leave does not (room.py:127). Plan 06-01 makes `leave_room` lock first, and plan 06-06 moves the lock and the policy call out of `join_write_step` into `join_room`, so every membership writer (join, accept, leave, remove_member, change_role, unban, settings, delete) takes the rooms row lock before reading.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker (testcontainers) | backend tests on `postgres:18-alpine` | ✓ | 29.8.2 | — |
| uv | backend test/lint commands | ✓ | 0.11.21 locally (Dockerfile pins 0.13.10) | — |
| Node / npm | frontend tests and build | ✓ | v26.12.0 / 11.20.0 | — |
| Compose stack on :8080 | manual click-through | ✓ (running, not touched) | — | — |

No new external dependency.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (`postgres:18-alpine`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1 |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]`; `frontend/vite.config.ts` + `frontend/src/test-setup.ts` |
| Quick run command | `uv --directory backend run pytest -x -q` ; `npm --prefix frontend test` |
| Full suite command | `uv --directory backend run pytest -q && uv --directory backend run ruff check . && uv --directory backend run mypy app && npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| MOD-01 | Owner row cannot be demoted or deleted (FK); migration matches model | repository + migration | `uv --directory backend run pytest -x -q tests/test_repositories/test_room.py tests/test_migrations.py` | test_migrations ✅, room ❌ W0 |
| MOD-01..03, 05, 06 | Full matrix: actor (owner, admin, member, non-member) x target (owner, other admin, self, member, non-member) x action, each with status and text | policy + api | `uv --directory backend run pytest -x -q tests/test_policy.py tests/test_api/test_room_moderation.py` | ❌ W0 |
| MOD-05, 06, 09 | Ban deletes membership and writes ban in one commit; removed user's history, send and download answer 403; `membership.revoked` carries the cause; socket unsubscribed | service + api | `uv --directory backend run pytest -x -q tests/test_services/test_room_moderation.py` | ❌ W0 |
| MOD-09 | Ban during WS handshake: socket registered before the ban commit is not subscribed afterwards | realtime | `uv --directory backend run pytest -x -q tests/test_realtime/test_hub.py` | ❌ W0 (Phase 2 creates the dir) |
| MOD-07 | Ban list order (oldest first, user id tie-break), banner resolved, NULL banner, envelope | api | `uv --directory backend run pytest -x -q tests/test_api/test_room_bans.py` | ❌ W0 |
| MOD-08 | Unban deletes only the ban; user rejoins a public room; private needs a new invite | api | same file | ❌ W0 |
| MOD-04 | Admin deletes another's message in a room, not in a dialog; same `message.deleted` | policy + api | `uv --directory backend run pytest -x -q tests/test_api/test_messages.py -k admin` | Phase 3 file, add cases |
| ROOM-05, 06 | Invite refusals in order, accept (403 banned, 404 vanished), decline, events | api | `uv --directory backend run pytest -x -q tests/test_api/test_room_invitations.py` | ❌ W0 |
| ROOM-06 | Lookup accepts `admin` and mixed case, refuses bad pattern with 422 | schema | `uv --directory backend run pytest -x -q tests/test_schemas/test_room_invitation.py` | ❌ W0 |
| ROOM-08 | Delete: child rows gone, blobs unlinked after commit, members get cause `deleted`, invitees get `invitation.deleted`, owner-only | service | `uv --directory backend run pytest -x -q tests/test_services/test_room_delete.py` | ❌ W0 |
| ROOM-09 | Settings: owner-only, name 409, private keeps members, public deletes invitations with events, `room.updated` | api | `uv --directory backend run pytest -x -q tests/test_api/test_room_settings.py` | ❌ W0 |
| UI-07 | Tabs per role (owner 5, admin 4), row actions per D-01, confirmation titles, demotion line | component | `npm --prefix frontend test -- src/rooms/ManageRoomDialog.test.tsx` | ❌ W0 |
| ROOM-06 | Private Rooms page sections, empty lines, menu count, accept/decline, live events | component | `npm --prefix frontend test -- src/pages/PrivateRoomsPage.test.tsx` | ❌ W0 |
| MOD-09 | Per-cause notice on the landing; other tabs silent | component | `npm --prefix frontend test -- src/pages/PublicRoomsPage.test.tsx` | Phase 2 file, add cases |
| K029 | Ban list and invitation inbox plans | EXPLAIN (manual) | skill "Query plan check" on the compose DB with demo data | manual |

### Sampling Rate
- **Per task commit:** the quick run command scoped to the touched test file
- **Per wave merge:** `uv --directory backend run pytest -q` and `npm --prefix frontend test`
- **Phase gate:** full suite green before `/gsd-verify-work`; browser click-through of the five success criteria with two users in two browsers

### Wave 0 Gaps
- [ ] Shared fixtures in `backend/tests/conftest.py`: room (owner member row with role admin, then the rooms row), member, admin member, other user (Phase 2 may add the room fixture)
- [ ] `VirtuosoMockContext` wrapper in `frontend/src/test-utils.tsx`
- [ ] A hub test double or a real hub instance to assert unsubscribe and published frames (Phase 2's choice)

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no (unchanged) | Phase 1 session cookie |
| V3 Session Management | no (unchanged) | Phases 1 and 2 |
| V4 Access Control | yes, the core of the phase | `app/policy.py` matrix on every route; ids from the path, roles from the DB; owner invariant as FK; per-request policy on downloads; hub unsubscribe |
| V5 Input Validation | yes | Pydantic: username pattern + lowercase, role and cause as `str, Enum`, room name and description by Phase 2 rules, `skip/limit` bounds |
| V6 Cryptography | no | — |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| IDOR: admin of room A acts on room B by editing the path | Elevation of privilege | Every query scoped by the path's `chat_id`; actor role read for that `chat_id` |
| Banned user keeps reading over an open socket | Information disclosure | Sync unsubscribe after commit; handshake race fix (Pitfall 1) |
| Banned user reads cached files | Information disclosure | Policy per download request + `Cache-Control` (Pitfall 8) |
| TOCTOU join/accept vs ban | Tampering | Room row lock (probed) |
| Admin demotes or bans the owner through the API | Elevation of privilege | Matrix 403 + composite FK backstop (probed) |
| Username enumeration through invite | Information disclosure | Accepted by D-26 (usernames are public); no search endpoint (Deferred) |
| Stored XSS through room name or description in titles and notices | Tampering | React text rendering only; no `dangerouslySetInnerHTML` |
| CSRF on state-changing routes | Tampering | Same-origin SPA, `SameSite=Lax` cookie (Phase 1); JSON bodies |

## Sources

### Primary (HIGH confidence)
- Probe on `postgres:18-alpine` (container `research-p06-pg`, removed): composite FK behaviour, VIRTUAL vs STORED generated FK, cascade delete, PK and FK violation names, join-vs-ban race with and without `FOR UPDATE`, lock on a deleted row, `pg_stat_activity` wait event, cascade timing with and without the index
- `react-virtuoso` 4.18.24 `dist/index.d.ts` (TableVirtuoso, TableVirtuosoProps, ItemContent, VirtuosoMockContext) and a jsdom run
- `radix-ui` 1.8.1 namespace exports and Tabs unmount behaviour (jsdom run); `npm view radix-ui@1.8.1 dependencies`; `gsd-tools query package-legitimacy check`
- Repository files read this session: `backend/app/schemas/user.py`, `backend/app/models/user.py`, `backend/app/repositories/user.py`, `backend/app/repositories/base.py`, `backend/app/services/auth.py`, `backend/tests/conftest.py`, `backend/tests/test_migrations.py`, `backend/migrations/versions/0001_create_users.py`, `frontend/src/api/errors.ts`, `frontend/src/test-utils.tsx`, `frontend/package.json`, `backend/pyproject.toml`; Starlette 1.10.0 `responses.py` in `backend/.venv`
- Planning: 06-CONTEXT; 02, 03, 04, 05, 07, 08, 09, 10-CONTEXT; REQUIREMENTS, ROADMAP, STATE; requirements-v4 §2.4, §2.5.5, §4.5, §5, Appendix B; rule file and skill templates

### Secondary (MEDIUM confidence)
- docs.sqlalchemy.org/en/21/orm/cascades.html (passive_deletes), docs.sqlalchemy.org/en/21/orm/queryguide/api.html (populate_existing)
- virtuoso.dev "Mocking in tests" page (VirtuosoMockContext usage)

### Tertiary (LOW confidence)
- RFC 9111 §4.2.2 heuristic freshness (training knowledge, not fetched this session)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new package; pinned versions read from files and registry
- Architecture: HIGH for DB-level patterns (probed); MEDIUM where it rests on unbuilt Phase 2-5 code (A1-A5)
- Pitfalls: HIGH for 3, 5, 7, 9, 11 (probed or read); MEDIUM for 1, 4, 8 (reasoned from documented behaviour)

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (stable stack; re-check A1-A5 once Phases 2-5 are built)
