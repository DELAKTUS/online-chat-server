# Roadmap: Online Chat Server

## Overview

The build starts from a stack that a reviewer brings up with `docker compose up` and the accounts every later feature needs. Next come realtime chat in public rooms and the message features on top of it: presence, unread markers, attachments, private rooms with moderation, and friends with personal dialogs. Release readiness closes the core: account deletion, demo data, the README, capacity and consistency checks. Jabber comes last, in the order the project set: client access on one ejabberd server, then federation, the load test, the site-admin screens and a time-boxed web-to-Jabber bridge.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Runnable Stack and Accounts** - Fresh clone starts with `docker compose up`; users register, sign in, reset passwords and see their sessions (completed 2026-11-29)
- [x] **Phase 2: Realtime Room Chat** - Classic chat layout; create, find, join and leave public rooms; messages arrive live and persist (completed 2026-11-29)
- [x] **Phase 3: Message Actions and History** - Reply, edit, delete, typing indicator, infinite history and scroll that never jumps (completed 2026-11-29)
- [x] **Phase 4: Presence and Unread Indicators** - Online, AFK and offline across tabs; unread markers and tab-title count (completed 2026-11-29)
- [x] **Phase 5: Attachments** - Images and files by button, paste and drag-and-drop, with limits and member-only access (completed 2026-11-29)
- [x] **Phase 6: Private Rooms and Moderation** - Invitations, room settings, admin roles, bans, room deletion and the Manage room dialog (completed 2026-11-29)
- [x] **Phase 7: Friends, User Bans and Personal Dialogs** - Friend requests, contacts with presence, one-to-one dialogs, user-to-user bans (completed 2026-11-29)
- [x] **Phase 8: Account Deletion and Release Readiness** - Account deletion, public repo and README, demo data, capacity and consistency checks (completed 2026-11-29)
- [x] **Phase 9: Jabber Client Access** - ejabberd container; Jabber login with web credentials, one-to-one chat, public rooms as MUC (completed 2026-11-29)
- [x] **Phase 10: Federation, Load Test, Admin Screens and Bridge** - Two federated servers, 50+ client load test, site-admin dashboards, time-boxed web-to-Jabber bridge (completed 2026-11-30)

## Phase Details

### Phase 1: Runnable Stack and Accounts
**Goal**: A reviewer runs `docker compose up` on a fresh clone and can register, sign in and out, reset a password through the mail catcher, change a password and see their active sessions
**Depends on**: Nothing (first phase)
**Requirements**: DEPL-01, DEPL-03, AUTH-01, AUTH-02, AUTH-03, AUTH-04, AUTH-05, AUTH-06, AUTH-07, AUTH-08, AUTH-09, AUTH-12, SESS-01, SESS-03, SESS-04, UI-01
**Success Criteria** (what must be TRUE):
  1. On a fresh clone with no `.env` file, `docker compose up` in the repository root builds and starts the application, and the sign-in page opens in the browser
  2. Sign in, register and forgot-password screens follow the wireframes, including the confirm-password field on registration; user registers with an email, a password and a 3–32 character username from `a-z`, `0-9`, `.`, `_`, `-`; a taken email or username is refused in any letter case, the username cannot be changed later, and the database holds only a password hash
  3. User signs in with email and password; with "Keep me signed in" checked the login survives closing and reopening the browser, unchecked it ends when the browser closes; sign out ends only the current browser's session; a session is never logged out for inactivity; repeated wrong passwords are rate limited
  4. Forgot-password sends a link that the reviewer opens in the mail catcher inbox in the browser (real SMTP when its environment variables are set); the link sets a new password once, then expires, and signs out every session; repeated reset requests are rate limited; a signed-in user changes the password after entering the current one, and their other sessions stay signed in
  5. The Sessions screen lists the user's active sessions with browser and IP details, with the current session marked
**Plans:** 15/15 plans complete

Plans:
**Wave 1**
- [x] 01-01-PLAN.md — Wave 1: Pin dependencies, resolve lockfiles without installing, human package-legitimacy gate

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 01-02-PLAN.md — Wave 2: Tracer: docker compose up builds the backend, migrates Postgres to the users table and serves the API

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 01-11-PLAN.md — Wave 3: User model and repository, backend test scaffold, migration-drift and CHECK-constraint tests

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 01-12-PLAN.md — Wave 4: POST /auth/register stores an Argon2id-hashed user

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 01-13-PLAN.md — Wave 5: nginx and the SPA Register screen: register through the running stack

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 01-03-PLAN.md — Wave 6: Registration rules: case-insensitive uniqueness, username charset and reserved names, special-use emails, Register screen checks

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 01-04-PLAN.md — Wave 7: Server sign-in: session table, HttpOnly cookie with 30-day / 24-hour lifetimes

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 01-14-PLAN.md — Wave 8: current_user, /users/me, sign out of the current session, no writes on read

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 01-05-PLAN.md — Wave 9: SPA sign in, home, sign out, route guards, expired-login notice, sign-in after register
- [x] 01-06-PLAN.md — Wave 9: Sessions list API (current marked) and change-password API keeping other sessions
- [x] 01-07-PLAN.md — Wave 9: Rate limit failed sign-ins per (client IP, email)

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 01-08-PLAN.md — Wave 10: Sessions and Change password screens
- [x] 01-09-PLAN.md — Wave 10: Mailpit behind nginx and the SMTP mail client (real SMTP through SMTP_* variables)

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 01-15-PLAN.md — Wave 11: Password reset by mail: single-use 1-hour token, sessions ended, request limit, inbox link only while mail goes to Mailpit

**Wave 12** *(blocked on Wave 11 completion)*
- [x] 01-10-PLAN.md — Wave 12: Forgot and Reset password screens, stdlib smoke script, clean-clone run of a committed tree
**UI hint**: yes

### Phase 2: Realtime Room Chat
**Goal**: Signed-in users create and join public rooms and talk in real time in the classic chat layout; messages persist and reach every member after offline periods, reconnects and restarts
**Depends on**: Phase 1
**Requirements**: ROOM-01, ROOM-02, ROOM-03, ROOM-04, ROOM-07, MSG-01, MSG-06, MSG-08, MSG-09, MSG-10, PERF-04, UI-02, UI-03, UI-08, SESS-02
**Success Criteria** (what must be TRUE):
  1. The main screen looks like a classic web chat: a top menu (Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out), the rooms and contacts list on the left that compacts accordion-style after entering a room, messages in the centre, the message input at the bottom and the members panel on the right
  2. User creates a room with a unique name, a description and a visibility and becomes its owner; other users find public rooms in the catalog with name, description and member count, search it by text, join and leave; the owner cannot leave their own room
  3. A multiline UTF-8 message with emoji, up to 3 KB, appears for the other online members within 3 seconds and in chronological order; a longer message is refused
  4. A member who was offline sees the messages sent meanwhile when they next open the application; after a dropped connection comes back the user sees every missed message exactly once; messages are still there after the stack is stopped and started again
  5. Logging out a session from the Sessions screen cuts that browser's access at once and closes its open chat connection
**Plans:** 18/18 plans complete

Plans:
**Wave 1**
- [x] 02-01-PLAN.md — Wave 1: Pin radix-ui, react-virtuoso and zustand without installing; human package-legitimacy gate; D-08 ownership-storage decision
- [x] 02-02-PLAN.md — Wave 1: Tracer part 1: a signed-in user's socket opens through the /ws handshake and receives a queued frame (hub core, handshake); the server subscribes it to their chats (migration 0004, membership read, policy)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 02-17-PLAN.md — Wave 2: Event union and hub publish; tracer part 2: a member's POST is committed and reaches another member's open WebSocket (send path); send refusals

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 02-03-PLAN.md — Wave 3: Hub membership and session operations, lost-access events, slow-consumer and handshake tests, nginx /ws and uvicorn pings

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 02-04-PLAN.md — Wave 4: Top menu with Profile dropdown, Profile page, Private Rooms and Contacts placeholders, classic-look tokens
- [x] 02-05-PLAN.md — Wave 4: Rooms storage: migration 0005 with the owner composite FK; create rooms: two-part write step, member.joined
- [x] 02-06-PLAN.md — Wave 4: Log out a session by id; logout, sign-out and password reset close that session's sockets with 4401

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 02-18-PLAN.md — Wave 5: Public room catalog with search, member counts and member/banned flags

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 02-07-PLAN.md — Wave 6: Join public rooms unless banned; leave through the lost-access path; the owner cannot leave
- [x] 02-08-PLAN.md — Wave 6: Chat list with room objects, members with computed roles, keyset history and resync, gapless concurrent sends

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 02-09-PLAN.md — Wave 7: Event union in OpenAPI and generated SPA types; socket smoke through nginx, restart persistence, K029 EXPLAIN check

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 02-10-PLAN.md — Wave 8: Sidebar with the compacting ROOMS accordion, search and contacts section; Create room dialog
- [x] 02-11-PLAN.md — Wave 8: Public Rooms page: catalog with member counts, debounced search, Join/Open, banned rows, lost-access notice
- [x] 02-12-PLAN.md — Wave 8: Sessions screen [Log out] on every non-current session

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 02-13-PLAN.md — Wave 9: Chat page: classic message rows, Load older, after_seq catch-up, lost-access landing; landing on sign-in and /
- [x] 02-14-PLAN.md — Wave 9: Right panel: Room info, Owner, Admins, Members (N) virtualised; Leave room confirmation

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 02-15-PLAN.md — Wave 10: Composer with Enter rules and 3 KB byte counter; optimistic pending rows reconciled by client_msg_id

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 02-16-PLAN.md — Wave 11: Live SPA: socket per tab, event router, backoff reconnect with exact resync, Reconnecting bar, 4401 stop
**UI hint**: yes

### Phase 3: Message Actions and History
**Goal**: Users reply to, edit and delete messages, see who is typing, and read back through long history without the chat jumping
**Depends on**: Phase 2
**Requirements**: MSG-03, MSG-04, MSG-05, MSG-07, MSG-11, UI-05
**Success Criteria** (what must be TRUE):
  1. User replies to a message and the reply shows the original quoted; when the original is deleted, the reply shows a "message deleted" note
  2. User edits their own message and everyone sees the new text with a gray "edited" mark; user deletes their own message and it disappears for everyone
  3. Scrolling up loads older history as the user scrolls, and a room with 10,000 or more messages stays usable
  4. A new message scrolls the chat only when the user is already at the bottom; while the user reads older messages the chat never moves
  5. User sees when another participant of the open chat is typing
**Plans:** 12/12 plans complete

Plans:
**Wave 1**
- [x] 03-01-PLAN.md — Wave 1: Tracer part 1: reply_to_seq (migration 0006), live quote in every message answer from one loader, reply refusals, one SELECT per page
- [x] 03-02-PLAN.md — Wave 1: Typing relay: client typing frame, throttle, can_post check, typing.started to other members only; ClientMessage in OpenAPI
- [x] 03-03-PLAN.md — Wave 1: Scroll-up paging with a fixed-height history row; follow only at the bottom; own send scrolls; New messages pill

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 03-04-PLAN.md — Wave 2: Edit and delete own messages over REST: policy, row lock, message.updated / message.deleted after commit, race tests
- [x] 03-05-PLAN.md — Wave 2: Tracer part 2: regenerated types; reply rows with quote or "message deleted"; gray "(edited)"

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 03-06-PLAN.md — Wave 3: Message actions menu with Reply; "Replying to" chip; replies sent with reply_to_seq
- [x] 03-07-PLAN.md — Wave 3: Smoke through nginx for reply, edit, typing and delete; EXPLAIN with the reply join on 10,500 messages; long-room check

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 03-08-PLAN.md — Wave 4: Edit in the composer (Save, cancel, draft set-aside); message.updated patches rows and quotes

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 03-09-PLAN.md — Wave 5: Delete with the shared confirmation dialog; message.deleted removal that never comes back; anchor restore while scrolled up

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 03-10-PLAN.md — Wave 6: Typing line under the list and throttled typing frames from the composer

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 03-11-PLAN.md — Wave 7: Reconnect re-read of the held range after the resync, with live edits and deletes kept
- [x] 03-12-PLAN.md — Wave 7: Gap G-03-2: older pages land with no row shift (virtuoso row sizes applied before paint), measured per frame on 10,500 messages
**UI hint**: yes

### Phase 4: Presence and Unread Indicators
**Goal**: Users see who is online, AFK or offline, correctly across several tabs, and which rooms hold unread messages
**Depends on**: Phase 3
**Requirements**: PRES-01, PRES-02, PRES-03, PRES-04, PRES-05, UI-04, NOTF-01, NOTF-03, NOTF-04
**Success Criteria** (what must be TRUE):
  1. The right panel shows the room's visibility, owner, admins and members, each marked online, AFK or offline
  2. With two tabs open, a user shows online while either tab is in use, AFK only after more than 1 minute without interaction in every tab, and offline only after all tabs are closed
  3. Another user sees each presence change within 2 seconds
  4. A room with unread messages shows an unread indicator next to its name that clears when the user opens the room, and the browser tab title shows the number of unread messages
**Scope note**: PRES-01 is split between Phase 4 and Phase 7. This phase marks every room member; the contacts half arrives with the contacts list in Phase 7.
**Plans:** 9/9 plans complete

Plans:
**Wave 1**
- [x] 04-01-PLAN.md — Wave 1: Tracer part 1: presence tracker, activity frames, presence.changed once per socket, 1 s offline grace, sweep and lifespan task

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 04-02-PLAN.md — Wave 2: Read frames move the cursor forward; read_state.updated to every tab; chat list unread counts from one LATERAL query
- [x] 04-03-PLAN.md — Wave 2: GET /api/v1/presence/ snapshot through policy.can_see_presence; joiner status pushed to the room

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 04-04-PLAN.md — Wave 3: Smoke through nginx: presence online and offline under 2 s, snapshot, unread and read; EXPLAIN for the unread queries
- [x] 04-05-PLAN.md — Wave 3: Tracer part 2: regenerated types, activity on open, presence store with snapshot replay, markers on member rows

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 04-06-PLAN.md — Wave 4: Interaction listeners with the 5 s throttle; right panel with Owner, Admins and Members marked and sorted by status
- [x] 04-07-PLAN.md — Wave 4: Unread cache rules for new, deleted and read messages; formatCount; open-chat marker

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 04-08-PLAN.md — Wave 5: Read on open, on arrival while visible, on becoming visible and after reconnect
- [x] 04-09-PLAN.md — Wave 5: Sidebar "(N)" also in collapsed groups; tab title "(N) Chat"
**UI hint**: yes

### Phase 5: Attachments
**Goal**: Users share images and files in rooms by button, paste or drag-and-drop from a complete message input, within the size limits, visible only to current members
**Depends on**: Phase 3
**Requirements**: ATT-01, ATT-02, ATT-03, ATT-04, ATT-05, ATT-06, ATT-07, ATT-08, ATT-09, UI-06
**Success Criteria** (what must be TRUE):
  1. User attaches an image or a file of any type with the upload button, by pasting it into the message input or by dragging it onto the chat; the original file name is kept and an optional comment can be added
  2. Images show inside the message; other files show as a card with name and comment and download instead of opening in the browser
  3. A file over 20 MB or an image over 3 MB is refused with a clear message
  4. Only current room members can view or download an attachment; after the uploader leaves the room, the file stays for the others but the uploader can no longer see, download or manage it; files survive a restart
  5. The message input offers multiline text, an emoji picker, file attaching and a "replying to" chip that can be cancelled
**Plans:** 14/14 plans complete

Plans:
**Wave 1**
- [x] 05-01-PLAN.md — Wave 1: Pin python-multipart 0.0.34 and emoji-picker-react 5.1.4 lockfile-only; blocking human package check

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 05-02-PLAN.md — Wave 2: Tracer part 1: attachments table and migration, upload to the upload directory; non-member and unknown-chat uploads refused

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 05-11-PLAN.md — Wave 3: Bind the upload at send, attachment in every message payload; binding rules and DB invariants

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 05-12-PLAN.md — Wave 4: Policy-checked download with disposition, nosniff and no-cache; download access matrix and id bounds; delete keeps the file; lost access

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 05-03-PLAN.md — Wave 5: Magic-byte classification, 3 MB / 20 MB limits while copying, name cleaning, 413 texts, inline versus attachment
- [x] 05-04-PLAN.md — Wave 5: Comment rules, blank text with an attachment, comment edit, file-name quote

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 05-05-PLAN.md — Wave 6: Discard of an unsent upload; startup sweep of stale uploads and orphan blobs

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 05-06-PLAN.md — Wave 7: uploads volume, nginx 21m, 413 rule row; compose smoke incl. survival across down and up; EXPLAIN with attachments
- [x] 05-13-PLAN.md — Wave 7: Regenerated API types; image box and file box in every message row

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 05-07-PLAN.md — Wave 8: Tracer part 2: Attach, upload chip with comment, send; the sent row shows the image or file box
- [x] 05-14-PLAN.md — Wave 8: Close the K029 gap at PostgreSQL defaults for history, orphan lookup, and unread queries

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 05-08-PLAN.md — Wave 9: Chip x (abort or discard), chat-switch abort, size pre-check, 413 mapping, comment size check

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 05-09-PLAN.md — Wave 10: Paste a file (pasted names), drop zone with overlay, window drop guard

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 05-10-PLAN.md — Wave 11: Emoji picker at the caret; comment in edit mode; pending upload during an edit
**UI hint**: yes

### Phase 6: Private Rooms and Moderation
**Goal**: Room owners and admins run their rooms from menus and the Manage room dialog: private rooms by invitation, settings, admin rights, bans and room deletion, with lost access taking effect everywhere at once
**Depends on**: Phase 5
**Requirements**: ROOM-05, ROOM-06, ROOM-08, ROOM-09, MOD-01, MOD-02, MOD-03, MOD-04, MOD-05, MOD-06, MOD-07, MOD-08, MOD-09, UI-07
**Success Criteria** (what must be TRUE):
  1. A private room does not appear in the catalog; a member invites a user by username, and the invited user sees the invitation and accepts or declines it
  2. Admin actions open from menus into modal dialogs, with a "Manage room" dialog holding the tabs Members, Admins, Banned users, Invitations and Settings; there the owner changes name, description and visibility (a room made private keeps its members) and deletes the room, which removes its messages, files and images for good
  3. An admin gives admin rights to a member and removes them from another admin, but never from the owner, who stays an admin
  4. An admin deletes any message in the room, removes or bans a member who then cannot rejoin, views the banned users with who banned each one and when, and takes a user off the ban list
  5. A user who is removed or banned loses the room's messages, files and images at once in the interface, through direct requests and on already open connections
**Plans:** 13/13 plans complete

Plans:
**Wave 1**
- [x] 06-01-PLAN.md — Wave 1: Tracer part 1: ban or remove a member over REST; membership.revoked with cause; removal matrix and refusal texts; leave locks the room

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 06-02-PLAN.md — Wave 2: room_invitations table (0008) and username lookup; owner row pinned to admin by fk_rooms_owner_admin (0009)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 06-03-PLAN.md — Wave 3: Make and remove admin with member.updated; admin branch of message delete (rooms only)

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 06-04-PLAN.md — Wave 4: Ban list oldest first with banner and time, pages of 50; unban

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 06-05-PLAN.md — Wave 5: Shared username field and 404 helper; invite by username with the D-23 refusals; invitation.created; pending list

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 06-06-PLAN.md — Wave 6: Join write step split from its policy; accept and decline; invitation.deleted

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 06-07-PLAN.md — Wave 7: Owner settings with room.updated and invitations dropped on a switch to public; room delete step and route with cause deleted

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 06-08-PLAN.md — Wave 8: Tracer part 2: Manage room dialog, Members tab with search, frozen order, row actions and confirmations; per-cause notice; demotion line

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 06-09-PLAN.md — Wave 9: Admins, Banned users and Settings tabs; room delete in the UI; room.updated in every tab

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 06-10-PLAN.md — Wave 10: Invitations cache, menu count "Private Rooms (1)", Private Rooms page with Accept and Decline

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 06-11-PLAN.md — Wave 11: Invite form, [Invite user] and the Invitations tab; admin "Delete" in the message menu

**Wave 12** *(blocked on Wave 11 completion)*
- [x] 06-12-PLAN.md — Wave 12: EXPLAIN for the new reads; lost-access smoke through nginx (ban, unban, delete with an open socket)

**Wave 13** *(blocked on Wave 12 completion)*
- [x] 06-13-PLAN.md — Wave 13: Room delete unlinks the room's blobs; file downloads refused after a ban (needs Phase 5)

**UI hint**: yes

### Phase 7: Friends, User Bans and Personal Dialogs
**Goal**: Users build a friend list and chat one to one with friends, and a user-to-user ban blocks all contact and freezes the shared history
**Depends on**: Phase 4, Phase 6
**Requirements**: FRND-01, FRND-02, FRND-03, FRND-04, FRND-05, FRND-06, FRND-07, FRND-08, FRND-09, MSG-02, NOTF-02, PRES-01
**Success Criteria** (what must be TRUE):
  1. User sends a friend request, with optional text, to a username or from a room's member list; the recipient accepts or declines, and only acceptance makes them friends
  2. The contacts list in the sidebar shows each friend with online, AFK or offline status and an unread indicator for unread personal messages; user removes a friend from it
  3. Friends exchange personal messages in a two-person dialog with the same message and attachment features as a room and no admins; a dialog attachment is reachable only by its two participants
  4. After a user bans another, their friendship ends, the banned user can no longer send them personal messages, friend requests or room invitations, and their existing dialog stays visible to both but read-only
  5. User lifts a ban they placed
**Scope note**: PRES-01 is split between Phase 4 and Phase 7. This phase marks every contact through the Phase 4 presence tracker and snapshot; room members shipped in Phase 4.
**Plans:** 15/15 plans complete

Plans:
**Wave 1**
- [x] 07-01-PLAN.md — Wave 1: Tracer part 1: friend_requests table (0010); send by username with text rules, list, decline and cancel; friend_request.created and .deleted

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 07-02-PLAN.md — Wave 2: friendships, user_bans, dm_pairs (0011); messaging_allowed and ban predicates; pair advisory lock; the send refusals

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 07-03-PLAN.md — Wave 3: Accept creates or reuses the dialog; friendship.created with partner status; befriend test helper

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 07-04-PLAN.md — Wave 4: Chat list carries dialog rows with partner and can_post; SPA null-safe room and dialog route

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 07-05-PLAN.md — Wave 5: policy.post_refusal: read-only dialogs refuse send, edit, delete, upload and typing; room-only routes refuse dialogs

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 07-06-PLAN.md — Wave 6: Remove friend with friendship.deleted; user ban rules for room invitations

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 07-07-PLAN.md — Wave 7: Ban by username in one transaction; requests and invitations removed; events to the banner only

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 07-08-PLAN.md — Wave 8: Ban list and unban; two-connection pair-lock race test

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 07-09-PLAN.md — Wave 9: Presence audience excludes frozen dialogs, live and in the snapshot

**Wave 10** *(blocked on Wave 9 completion)*
- [x] 07-10-PLAN.md — Wave 10: Tracer part 2: Contacts page with the request form, incoming and outgoing requests, "Contacts (N)"

**Wave 11** *(blocked on Wave 10 completion)*
- [x] 07-11-PLAN.md — Wave 11: Friends and Banned users blocks; ban and remove confirmations; friendship and user-ban events

**Wave 12** *(blocked on Wave 11 completion)*
- [x] 07-12-PLAN.md — Wave 12: Sidebar CONTACTS and PAST DIALOGS with presence, unread, search and the contact menu
- [x] 07-13-PLAN.md — Wave 12: Dialog header and panel; read-only notice and live freeze

**Wave 13** *(blocked on Wave 12 completion)*
- [x] 07-14-PLAN.md — Wave 13: Room member menu with Send friend request and Ban user

**Wave 14** *(blocked on Wave 13 completion)*
- [x] 07-15-PLAN.md — Wave 14: EXPLAIN for the new reads; friends smoke through nginx; two-browser click-through

**UI hint**: yes

### Phase 8: Account Deletion and Release Readiness
**Goal**: The core is ready for reviewers: they clone the public repository, follow the README, load demo data and click through a system that holds at the stated scale; users can delete their accounts
**Depends on**: Phase 7
**Requirements**: AUTH-10, AUTH-11, DEPL-02, DEPL-04, DEPL-05, PERF-01, PERF-02, PERF-03, PERF-05
**Success Criteria** (what must be TRUE):
  1. User deletes their account from the Profile page: the account is gone, every room they owned is deleted with its messages, files and images, they leave all other rooms, and their messages in other rooms and dialogs remain under "deleted user"
  2. The project is in a public GitHub repository whose README gives the run steps, the ports and the credentials a reviewer needs
  3. A documented command or environment flag creates demo users, a public room with 10,000 or more messages and a pending friend request; a plain `docker compose up` creates none of it
  4. A capacity check with 300 connected users, a room of 1000 participants and users in about 20 rooms with 50 contacts each keeps message delivery within 3 seconds
  5. Concurrent membership, ban, admin and file actions leave every room consistent: no banned user stays a member, every room keeps its one owner, and no file is reachable by a non-member
**Plans:** 12/12 plans complete

Plans:
**Wave 1**
- [x] 08-01-PLAN.md — Wave 1: Tracer part 1: DELETE /api/v1/users/me with password re-check, lock order, owned rooms through the room-delete write step, 4401 closes; owned-rooms summary
- [x] 08-02-PLAN.md — Wave 1: Race harness (pg_stat_activity lock wait, committing fixture); join, accept, demotion, send, upload and join vs ban or room delete; 404 instead of 500

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 08-03-PLAN.md — Wave 2: D-11 checkpoint; usernames registry (0012) with backfill; shared AuthService.create_user
- [x] 08-04-PLAN.md — Wave 2: member.left, user.deleted and invitation.deleted after commit; leftover-record and FK clause proof

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 08-05-PLAN.md — Wave 3: Account races: deletion vs join, invitation and the owner's send; registration vs deletion
- [x] 08-06-PLAN.md — Wave 3: python -m app.seed demo data; rerun and conflicts; K029 plan check on seeded data
- [x] 08-07-PLAN.md — Wave 3: issue_session; capacity check (300 sockets, 1000-member room, 20 rooms and 50 friends) with a recorded pass
- [x] 08-08-PLAN.md — Wave 3: Tracer part 2: Profile "Delete account" dialog, account-deleted login notice, deletion flag

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 08-09-PLAN.md — Wave 4: user.deleted handler relabels and drops the user in every cache
- [x] 08-10-PLAN.md — Wave 4: README, CI workflow, pre-push scrub

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 08-11-PLAN.md — Wave 5: Publication answers; merge to main, private repository, push, green CI (user-approved)

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 08-12-PLAN.md — Wave 6: Clean-clone click-through; public switch after the second yes

**UI hint**: yes

### Phase 9: Jabber Client Access
**Goal**: Users log in from a standard Jabber client with their web credentials, chat one to one and join public rooms, under the same friend and ban rules as the web app
**Depends on**: Phase 8
**Requirements**: XMPP-01, XMPP-02, XMPP-03, XMPP-04, XMPP-10
**Success Criteria** (what must be TRUE):
  1. User logs in from a Jabber client with their web username and password; a wrong password is refused
  2. Two Jabber users on the same server exchange one-to-one messages and see each other's presence
  3. A Jabber client joins a public room as a multi-user chat
  4. A personal message sent from a Jabber client to a user who is not a friend, or who has banned the sender, is not delivered
  5. The Jabber server is an ejabberd container in the compose stack, and the Python XMPP code uses slixmpp
**Plans:** 10/10 plans complete

Plans:
**Wave 1**
- [x] 09-01-PLAN.md — Wave 1: Tracer part 1: the backend answers ejabberd's extauth questions from the web password store, with a per-username Jabber failure limit

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 09-02-PLAN.md — Wave 2: Tracer part 2: ejabberd 26.09.1 in compose checks a web user's password through extauth; admin API, s2s and certificate stay inside the network

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 09-03-PLAN.md — Wave 3: slixmpp package and image (human package gate); smoke proves criterion 1 from a real XMPP client

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 09-04-PLAN.md — Wave 4: mod_local_friends_only compiled into the image; no stranger stanza reaches a local user; XMPP_LOCAL_FRIENDS_ONLY switch

**Wave 5** *(blocked on Wave 4 completion)*
- [x] 09-05-PLAN.md — Wave 5: ejabberd admin API client (human package gate for httpx); friend accept writes the roster pair; friends chat and see presence

**Wave 6** *(blocked on Wave 5 completion)*
- [x] 09-06-PLAN.md — Wave 6: Remove friend and ban delete the roster pair; nothing passes between a banned pair in either direction
- [x] 09-08-PLAN.md — Wave 6: Password reset ends Jabber sessions; account deletion unregisters and cleans other users' rosters

**Wave 7** *(blocked on Wave 6 completion)*
- [x] 09-07-PLAN.md — Wave 7: Public rooms mirrored as MUCs (create, rename, visibility, delete); room bans become outcasts; no mediated invitations

**Wave 8** *(blocked on Wave 7 completion)*
- [x] 09-09-PLAN.md — Wave 8: Lifespan reconcile task repairs rosters, MUCs and outcasts from the web database

**Wave 9** *(blocked on Wave 8 completion)*
- [x] 09-10-PLAN.md — Wave 9: README Jabber section; phase gate and real desktop client check

### Phase 10: Federation, Load Test, Admin Screens and Bridge
**Goal**: Two Jabber servers federate under load, a site admin watches connections and federation traffic, and web-to-Jabber messaging is attempted within a time box
**Depends on**: Phase 9
**Requirements**: XMPP-05, XMPP-06, XMPP-07, XMPP-08, XMPP-09, XMPP-11
**Success Criteria** (what must be TRUE):
  1. Two servers started by docker compose federate: a user on server A and a user on server B exchange messages in both directions
  2. One documented command connects 50 or more clients to each server, sends messages from A to B and back, and reports how many arrived and how fast
  3. A site admin account exists from first start, created from environment variables with documented default credentials; the site admin opens a connection dashboard listing connected Jabber clients and server-to-server links, and other users are refused
  4. The site admin sees federation traffic statistics taken from real measurements, not fixed numbers
  5. Either a message sent in the web interface reaches the recipient's Jabber client and a Jabber message appears in the web interface, or the bridge is dropped at the end of its time box and the README states the supported level
**Plans**: 11/11 plans complete
- [x] 10-01-PLAN.md
- [x] 10-02-PLAN.md
- [x] 10-03-PLAN.md
- [x] 10-04-PLAN.md
- [x] 10-05-PLAN.md
- [x] 10-06-PLAN.md
- [x] 10-07-PLAN.md
- [x] 10-08-PLAN.md
- [x] 10-09-PLAN.md
- [x] 10-10-PLAN.md
- [x] 10-11-PLAN.md
**UI hint**: yes

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Runnable Stack and Accounts | 15/15 | Complete    | 2026-11-29 |
| 2. Realtime Room Chat | 18/18 | Complete    | 2026-11-29 |
| 3. Message Actions and History | 12/12 | Complete    | 2026-11-29 |
| 4. Presence and Unread Indicators | 9/9 | Complete    | 2026-11-29 |
| 5. Attachments | 14/14 | Complete    | 2026-11-29 |
| 6. Private Rooms and Moderation | 13/13 | Complete    | 2026-11-29 |
| 7. Friends, User Bans and Personal Dialogs | 15/15 | Complete    | 2026-11-29 |
| 8. Account Deletion and Release Readiness | 12/12 | Complete    | 2026-11-29 |
| 9. Jabber Client Access | 10/10 | Complete    | 2026-11-29 |
| 10. Federation, Load Test, Admin Screens and Bridge | 11/11 | Complete    | 2026-11-30 |

## Backlog

### Phase 999.1: Follow-up — Phase 03 deferred UAT follow-up: Test 2 (BACKLOG)

**Goal:** Resolve the UAT checkpoint deferred during Phase 03 verification
**Source phase:** 03
**Deferred at:** 2026-11-29 during /gsd-execute-phase 3 --gaps-only
**Follow-ups:**
- [ ] Test 2: older history pages land with no row shift in every case. After plan 03-12, under host load 9 to 12 a row still stays shifted 42 px on about 1 in 80 wheel-scrolled pages (5 of 429; 0 of 60 script-scrolled), because react-virtuoso drops its correction when it arrives more than 50 ms after the last scroll. Remove the dependence on that window, for example with an anchor restore after the page lands, and prove it with scripts/history_prepend_frames.mjs under load (deferred 2026-11-29)
