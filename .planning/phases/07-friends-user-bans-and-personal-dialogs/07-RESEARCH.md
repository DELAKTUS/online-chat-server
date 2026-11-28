# Phase 7: Friends, User Bans and Personal Dialogs - Research

**Researched:** 2026-11-27
**Domain:** Pairwise social graph (friend requests, friendships, directed user bans) on PostgreSQL 18 + FastAPI, two-person dialogs on the shared chat tables, live sync over the Phase 2 WebSocket hub, React Contacts surfaces
**Confidence:** HIGH for the data model, locking and query shapes (probed on postgres:18.7 this session); MEDIUM for integration seams owned by Phases 2 to 6 (contracts read, code not built yet)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Friend requests
- **D-01:** At most one pending friend request exists per pair of users. A request row exists only while it is pending: accept, decline, cancel and a ban each delete it. No request history is kept. This departs from the ARCHITECTURE sketch's status column: pending is implied by the row existing, as for Phase 6 invitations. [FRND-02, FRND-04] — **Reversibility:** one-way — keeping declined requests later needs a status column, a partial unique index migration and new list filters.
- **D-02:** When A sends a request to B while B's request to A is pending, the server refuses with 409. The form shows "bob has already sent you a friend request" with [Accept] and [Decline] buttons that act on B's request. The client finds B's request by username in the incoming-requests cache that also feeds the "Contacts (N)" count (D-11), so the 409 body keeps the plain error shape. The member-list dialog of D-06 shows the same text and buttons. A crossing request never auto-accepts. [FRND-04]
- **D-03:** The optional request text is at most 500 characters, plain text. It is trimmed, and blank text is stored as no text. It shows on the recipient's incoming row and on the sender's outgoing row. [FRND-02]
- **D-04:** The sender can withdraw a pending request with [Cancel request]. After a decline the sender may send a new request at once. Requests never expire. A decline is silent: the request disappears from the sender's outgoing list, live. [FRND-04]
- **D-05:** Refusals when sending a request: yourself answers 422 "You cannot add yourself"; an existing friend answers 409 "You are already friends with bob"; a request already pending from you answers 409 "A friend request to bob is already pending"; a ban in either direction answers 403 "You cannot send a friend request to this user". Invitations keep their own text "You cannot invite this user" (`06-CONTEXT.md` D-27). The route takes the username and resolves it through the shared Phase 6 service helper; an unknown name answers 404 'No user named "bob"' (S-61). No lookup endpoint is built. Success shows "Friend request sent to bob" and the request appears under Outgoing requests. [FRND-02, FRND-06]
- **D-06:** The room member list offers "Send friend request" on every member except yourself. It opens a Radix Dialog "Send friend request to bob" with the same optional message field and [Send request]. It calls the same endpoint as the username path and shows the same refusal texts. The member list carries no friendship data; refusals come from the server. The item sits in the member menu of D-39. [FRND-03]

### Contacts page
- **D-07:** The "Contacts" top-menu entry opens a routed page at `/contacts` in the centre column. It replaces the Phase 2 placeholder route. The sidebar stays; the right panel does not show. [UI-02, FRND-01] [S-63]
- **D-08:** The page is one scrolling page with these blocks in order: the add-friend form, "Friends", "Incoming requests", "Outgoing requests", "Banned users". Each list shows an empty line when it has no rows: "No friends yet", "No incoming requests", "No outgoing requests", "No banned users". The lists are not paged; a user has about 50 contacts (PERF-03). This deliberately departs from the offset-list rule of the rule file, as `02-CONTEXT.md` D-30 does: the lists are small, the page shows them whole, and a page cut at 100 rows would hide rows without a sign. [FRND-01, FRND-02, FRND-04, FRND-06, FRND-08] [S-63]
- **D-09:** The add-friend form reads "Add friend by username [____]", then "Message (optional)" and [Send request]. Errors and the success line show under the form. [FRND-02] [S-63]
- **D-10:** Rows and their actions [S-63]:
  - Friends: the Phase 4 presence marker with the username ("● alice", "◐ bob (AFK)", "○ carol (offline)"), [Message] [Remove friend] [Ban user].
  - Incoming requests: username, the request text, [Accept] [Decline] [Ban user].
  - Outgoing requests: username, the request text, [Cancel request].
  - Banned users: username, the date and time of the ban, [Unban]. Above the rows sits "Ban by username [____] [Ban user]".
- **D-11:** The menu entry reads "Contacts (N)" while N incoming requests are pending, and plain "Contacts" when there are none. The count updates live in every tab. [FRND-04] [S-63]
- **D-12:** Every list on the page updates live in every tab of both users from the Phase 7 events (D-38). No list needs a reload. [FRND-01, FRND-04] [S-63]

### Sidebar CONTACTS and dialogs without a friendship
- **D-13:** The sidebar CONTACTS section lists exactly the user's friends, alphabetically by username. A row reads "<glyph> <username>" plus the unread count in parentheses, for example "○ carol (2)". The row reuses the Phase 4 glyph and its screen-reader status word but shows no visible "(AFK)" or "(offline)" suffix, as Appendix B draws CONTACTS rows ("◐ Bob", "○ Carol (2)"); the only parentheses on the row hold the unread count. Clicking it opens the dialog at `/chats/:chatId`. [FRND-01, NOTF-02] [S-43]
- **D-14:** Each CONTACTS row has a "⋯" menu (Radix DropdownMenu) with "Remove friend" and "Ban user". [FRND-05, FRND-06] [S-42, S-43]
- **D-15:** A dialog the user can read but no longer post in is listed in a sidebar group "PAST DIALOGS" directly below CONTACTS. The group shows only when it has rows. It holds dialogs with an ex-friend, with either side of a ban and, from Phase 8, with a deleted partner. Rows are alphabetical by username, deleted partners last. [FRND-01, FRND-07, AUTH-11] [S-43]
- **D-16:** A PAST DIALOGS row reads "bob (read-only)", or "deleted user (read-only)" for a deleted partner. The text is the same for every cause and both sides. The row has no presence glyph. Its unread count shows until the user opens the dialog. [FRND-07, NOTF-02] [S-43]
- **D-17:** A row moves between CONTACTS and PAST DIALOGS live on unfriend, ban and new friendship, in every tab of both users. The sidebar Search filters both groups by username. [FRND-05, FRND-07] [S-43]
- **D-18:** The chat list the sidebar loads returns, for each dialog, the partner's id and username (null for a deleted partner) and whether the user can post, beside the chat id. The sidebar sends no second request (K032). [FRND-01, NOTF-02] [S-43]

### Dialog screen
- **D-19:** The centre header of a dialog reads "@bob" with bob's Phase 4 presence marker, suffix included ("◐ @bob (AFK)"), while they are friends. In a read-only dialog it reads "@bob (read-only)" with no glyph. With a deleted partner it reads "deleted user (read-only)". There is no description line. [MSG-02, FRND-07] [S-43]
- **D-20:** The right panel of a dialog shows "Members (2)" with the two participants. The partner's row uses the Phase 4 marker, suffix included, only while they are friends; otherwise it shows the plain username. With a deleted partner it still shows "Members (2)": the user's own row and a "deleted user" row with no glyph. The members endpoint then returns only the user's row; the client adds the "deleted user" row from the null partner in the chat list (D-18). The panel has no Room info, Owner, Admins, [Invite user], [Manage room], [Leave room] or other action. [MSG-02] [S-43]
- **D-21:** A dialog has the room's message features: reply, edit and delete own messages, attachments, typing indicator, history scroll and unread. Its message menu shows only the author's own items; there is no admin delete. [MSG-02]
- **D-22:** A user opens a dialog from a sidebar row (CONTACTS or PAST DIALOGS) or with [Message] on a Friends row of the Contacts page. The room member menu has no "Send message" item. No dialog can be started with a non-friend. [FRND-01, MSG-02] [S-43]

### Frozen dialog
- **D-23:** A dialog is read-only whenever the pair are not friends or either has banned the other. In a read-only dialog nobody can send, edit or delete their own messages, upload, or send typing. Both participants still read the full history and download its attachments. [FRND-07, FRND-09] [S-41]
- **D-24:** In a read-only dialog the composer, its attachment button and the reply chip are replaced by one line: "This conversation is read-only. You can no longer send messages here." The text is the same for both participants and for every cause: unfriend, ban, deleted partner. Reply, edit and delete items are hidden. With no item left, the Phase 3 "⋯" message-actions button (`03-CONTEXT.md` D-21) is not rendered on any row of a read-only dialog. [FRND-07] [S-41]
- **D-25:** The server refuses a send, edit, delete or upload in a read-only dialog with 403 "This conversation is read-only". It drops typing frames from a user who cannot post, without a reply, so no "bob is typing" reaches the other side. [FRND-07, FRND-09] [S-41]
- **D-26:** The freeze shows live. When the event reaches a tab with the dialog open, the composer becomes the notice, the unsent draft is discarded, an edit in progress is cancelled with its "Editing message ×" chip, and the message menu items disappear with their "⋯" button (D-24). A send already in flight ends as the Phase 2 "Not sent" row with the text "This conversation is read-only". [FRND-07] [S-41]

### User-ban reach, presence and wording
- **D-27:** A user-to-user ban does not touch rooms. Both users stay members of shared rooms and see each other's room messages and member rows. Room access is governed only by room membership and room bans. This is the advisor's reading of §2.3.5 "cannot contact ... in any way" as personal contact paths only: dialog, friend requests and room invitations. Replies and messages in shared rooms stay possible. Confirm if wrong. [FRND-06] [S-42]
- **D-28:** A ban, in one transaction: writes the ban, deletes the pair's friendship, deletes pending friend requests in both directions and deletes pending room invitations from the banned user to the banner. Events go out after commit; each deleted invitation sends Phase 6's `invitation.deleted` to its invitee (`06-CONTEXT.md` D-21). [FRND-06] [S-42]
- **D-29:** While a ban stands in either direction, neither user can post in their dialog, send the other a friend request or accept one. The banner must unban first. Room invitations follow S-38 in one direction: the banned user cannot invite the banner, and the banner cannot accept an invitation from the banned user. The banner may still invite the banned user. One policy predicate decides the dialog and friend-request rule for every entry point, Jabber included. [FRND-06, FRND-09, XMPP-04] [S-42]
- **D-30:** The banned user is not told. No ban event reaches them. They see the same friendship removal and the same read-only notice as after an unfriend. Their refused attempts show the generic texts of D-05, D-25 and the invitation refusal "You cannot invite this user". [FRND-06] [S-42]
- **D-31:** A dialog counts toward the presence audience only while the pair are friends and neither has banned the other. After an unfriend or a ban, each sees the other's presence only through a room they share. [FRND-01, PRES-01] [S-42] — **Reversibility:** costly — the Phase 4 hub audience must carry this exclusion, and Phase 9 maps the same rule to Jabber subscriptions.
- **D-32:** The action is called "Ban user" everywhere, and the list "Banned users" on the Contacts page with [Unban] on each row. The word "Block" is not used. The room member menu item is "Ban user". That menu holds no room action (D-39); the room ban lives only in Phase 6's Manage room dialog, whose confirmation titles name the room. [FRND-06, FRND-08] [S-42]
- **D-33:** A user can ban from: the "⋯" menu of a CONTACTS row, a Friends row and an Incoming requests row on the Contacts page, the "Ban by username" input, and the "Ban user" item of the room member menu (D-39). The item is never offered on your own row. Non-friends can be banned. Every path calls one endpoint. [FRND-06] [S-42]
- **D-34:** "Ban by username" refusals: yourself answers 422 "You cannot ban yourself"; a user you already banned answers 409 "You have already banned bob"; the route resolves the username through the shared Phase 6 service helper, and an unknown name answers 404 'No user named "bob"' (S-61). [FRND-06] [S-42]
- **D-35:** Ban and Remove friend confirm in the Phase 2 AlertDialog. Ban: title "Ban bob?", text "bob will no longer be able to message you, send you friend requests or invite you to rooms. Your friendship ends and your conversation becomes read-only. Unbanning does not restore the friendship.", buttons [Ban user] and [Cancel]. Remove friend: title "Remove bob from friends?", text "Your conversation with bob becomes read-only. You can send a new friend request later.", buttons [Remove friend] and [Cancel]. Accept, Decline, Cancel request and Unban do not confirm. [FRND-05, FRND-06] [S-42]
- **D-36:** Lifting a ban removes only the ban. The pair are not friends again and the dialog stays read-only. A new friend request and its acceptance make them friends again, and the existing dialog and its history become writable again. [FRND-08] [S-42]
- **D-37:** Removing a friend is not announced. The row leaves CONTACTS in every tab of both users, the dialog moves to PAST DIALOGS, and an open dialog shows the read-only notice of D-24. [FRND-05] [S-42]

### Realtime events
- **D-38:** Phase 7 adds these events in the Phase 2 envelope, each carrying full objects (K032) except the id-only removal events named in the last line, all on `user:{id}` [S-04]:
  - `friend_request.created` to sender and recipient: under the key `friend_request`, the request with its id, both users' ids and usernames and the text.
  - `friend_request.deleted` to sender and recipient: `{"type": "friend_request.deleted", "friend_request": {"id": <id>}}`; sent on accept, decline, cancel and ban.
  - `friendship.created` to both: under the key `friendship`, the dialog `chat_id` and `partner {id, username, status}` with the current presence status, so the new CONTACTS row shows the right glyph at once, also when the pair become friends again. Both users' live sockets are subscribed to the dialog chat in the same step.
  - `friendship.deleted` to both: `{"type": "friendship.deleted", "friendship": {"chat_id": <id>, "partner_id": <id>}}`; sent on unfriend and on ban.
  - `user_ban.created` to the banner only: under the key `user_ban`, the ban with `banned {id, username}` and its time.
  - `user_ban.deleted` to the banner only: `{"type": "user_ban.deleted", "user_ban": {"banned_id": <id>}}`; sent on unban.
  - Phase 6's `invitation.deleted` to the invitee for each invitation the ban deletes (D-28).
  - `friend_request.deleted`, `friendship.deleted` and `user_ban.deleted` carry ids only, nested under the resource key, as the removal-event rule of `02-CONTEXT.md` D-03 and D-48 requires: the row is gone, and the receiving client already holds the request, the partner, the ban and the dialog in its cache, so it sends no second request.
  — **Reversibility:** costly — every Contacts, sidebar and dialog handler on the client reads these names and shapes.

### Room member menu
- **D-39:** This phase builds the right-panel member menu that `06-CONTEXT.md` D-07 and D-08 leave to it. A click on a username opens a Radix DropdownMenu, also by keyboard. It holds only "Send friend request" (D-06) and "Ban user" (D-33). The user's own row renders plain text with no trigger. The menu holds no room ban or room removal. [FRND-03, FRND-06, UI-07] [S-37]

### Added in cross-phase reconcile
- **D-40:** Friend request create, accept, remove friend and ban each have two parts, as `02-CONTEXT.md` D-51 has for room create and join. A write step flushes in the caller's transaction, never commits, and returns its after-commit work. The route runs the write step, commits once, then runs that work: the hub subscribe on accept, the D-38 events, the `invitation.deleted` events of a ban (D-28), and the Phase 9 roster push for both users on accept, remove friend and ban (`09-CONTEXT.md` D-11, D-22). The Phase 8 seed and capacity check call the write steps inside their own transactions and run the work after their commit (`08-CONTEXT.md` D-17, D-22). A failure in after-commit work logs a warning and never fails the request. [FRND-04, FRND-05, FRND-06, XMPP-04] [S-40, S-42]

### Carried forward (locked before this discussion)
- Friendships and friend requests use canonical pair ordering (lower user id first). User bans are directed `user_bans(banner_id, banned_id)`. Friendship exists only after acceptance. Acceptance creates the dialog chat (`chats` kind `dm`, a `dm_pairs` row, two `chat_members` rows), or reuses the pair's existing one. A ban ends the friendship. A dialog's `can_post` is friends and no ban in either direction; `can_read` stays true for both participants; frozen is derived, never stored, so an unfriend freezes the dialog too. All of it is decided in `app/policy.py` for every entry point, Jabber included. [S-40] (`.planning/research/ARCHITECTURE.md` Data Model Sketch, Pattern 6, Pattern 8, Key Data Flow 6; REQUIREMENTS FRND-04, FRND-06, FRND-07, FRND-09)
- Read-only means no new messages and no edit or delete of own messages; viewing history and downloading its attachments stay allowed. [S-41] (requirements-v4 §2.3.5, §5; REQUIREMENTS FRND-07)
- A dialog is a chat with exactly two participants and the same message and attachment features as a room, without admins. [S-01] (requirements-v4 §2.5.1; REQUIREMENTS MSG-02)
- Dialogs use the per-chat `seq`, keyset history (`before_seq`, `after_seq`), `client_msg_id` echo and reconnect resync of rooms. [S-02]
- REST carries commands and the WebSocket carries server events; the server subscribes each socket to `user:{id}` and to `chat:{id}` of every chat the user is a member of, frozen dialogs included; the hub updates after commit in the same service function. [S-03]
- Every access decision is a function in `app/policy.py`; an inline check is a bug. [S-06] (`.claude/rules/fastapi-service-architecture.md` Auth)
- Dialog messages share the 3072-byte UTF-8 limit and its CHECK. [S-08]
- User bans are a separate table from `room_bans`. [S-10]
- Layout follows the wireframe: CONTACTS in the left sidebar, the dialog in the centre, its context panel on the right. [S-15] (`.planning/PROJECT.md` Key Decisions)
- Contacts show presence with ● online, ◐ AFK, ○ offline from the one presence tracker. [S-30]
- Dialog attachments use the room attachment table and the policy-checked download route; only the two participants can download, frozen or not. [S-32]
- Room invitations apply to private rooms; a user the invitee has banned cannot invite them. [S-38]
- A deleted user's dialog messages stay with a null author shown as "deleted user". [S-44] (`.planning/PROJECT.md` Key Decisions; REQUIREMENTS AUTH-11)
- Personal messages from Jabber clients obey the same friends-only and ban rules. (`.planning/PROJECT.md` Key Decisions; REQUIREMENTS XMPP-04)
- Usernames are lowercase and immutable. (`01-CONTEXT.md` carried forward; REQUIREMENTS AUTH-02, AUTH-03)
- Backend errors follow the rule file: 409 for a duplicate or illegal transition through a unique constraint and `IntegrityError`, 403 when policy says no, 422 for a semantic input conflict, 404 when an entity is missing. (`.claude/rules/fastapi-service-architecture.md` Errors)

### Aligned with phases discussed in parallel
- Phase 2 decided: every WebSocket frame is one JSON object with a `type` field; names are dotted resource plus past tense; the resource sits under its own named key with full objects, except that a removal event (`*.deleted`, `*.left`) carries only its identifying ids nested under that key; events form one Pydantic discriminated union exposed through an `app.openapi` override for the generated TS types; client-to-server messages (`activity`, `read`, `typing`) form a second union with undotted names; close code 1013 means reconnect and resync, 4401 means the session ended [S-04] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-01 to D-05, D-07, D-48, D-49). This phase builds on it: the friend, friendship and user-ban events of D-38 use this envelope and join the server-event union, and its three removal events carry ids only.
- Phase 2 decided: the top menu reads "ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out"; pages open in the centre column with the sidebar kept and the right panel only on chat routes; Contacts is an enabled link to a placeholder route `/contacts` that Phase 7 may replace or retarget [S-16] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-20 to D-22). This phase builds on it: `/contacts` is replaced by the Contacts page (D-07), and the entry label carries " (N)" (D-11).
- Phase 2 decided: the sidebar order is Search, ROOMS (Public Rooms and Private Rooms Accordion groups), CONTACTS, [Create room]; entering a room leaves only the active room's group open and CONTACTS does not change; Search is a client-side, case-insensitive filter that forces matching groups open, and Phase 7 adds contacts to it; a collapsed group still lists its rooms with unread messages; rows are alphabetical; CONTACTS shows "No contacts yet" until Phase 7 [S-17] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-24 to D-28, D-43). This phase builds on it: CONTACTS and the PAST DIALOGS group below it do not compact, are alphabetical and are filtered by the same Search (D-13, D-15, D-17).
- Phase 2 decided: the right panel shows "Room info", "Public room"/"Private room", "Owner: <name>", "Admins" and "Members (N)"; one unpaged members endpoint scoped by `chat_id` returns every member (`user_id`, `username`, `role` of owner, admin or member, `joined_at`) from one query; the list renders virtualised and is patched by `member.joined` and `member.left` [S-18] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-29 to D-31, D-42). This phase builds on it: the dialog variant of the panel (D-20) reads the same endpoint for a dialog chat and drops the room blocks.
- Phase 2 decided: Enter sends and Shift+Enter adds a newline; a UTF-8 byte counter shows past 90% of 3,072 bytes and over the limit reads "Message is too long (max 3 KB)" with [Send] disabled; the optimistic grey "sending" row is reconciled by `client_msg_id`, and a failed send shows a red "Not sent" with [Retry] [S-19] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-32 to D-34). This phase builds on it: a read-only dialog replaces the composer with one notice line (D-24), and a send in flight at the freeze ends as the "Not sent" row (D-26).
- Phase 2 decided: a row reads "[HH:MM] Name: text" in 24-hour browser-local time with a full-date hover title; own rows say "You"; no grouping; a day separator "— 27 Nov 2026 —" sits between days; a null author renders as "deleted user"; text is plain with line breaks kept [S-20] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-35). This phase builds on it: dialogs use the room renderer unchanged.
- Phase 2 decided: actions that delete data or cut access confirm in a Radix AlertDialog whose title names the action and object, with a named action button and [Cancel], first focus on Cancel, and the dialog stays open with the error on failure; session logout and sign out do not confirm; friendships count as data and a user ban as cutting access, while Accept, Decline, Cancel request and Unban act at once with no confirmation [S-21] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-36, D-37, D-50). This phase builds on it: Ban and Remove friend confirm, and Accept, Decline, Cancel request and Unban do not (D-35).
- Phase 2 decided: the look is dense and flat: system sans-serif 14 px (13 px for timestamps and lists), white centre, light-grey side panels, 1 px gray-300 borders, one blue accent, square or rounded-sm buttons, no avatars, shadows, cards or bubbles; tokens are defined once in `frontend/src/index.css` via Tailwind v4 `@theme` [S-22] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-23). This phase builds on it: the Contacts page, the friend request dialog and the member menu reuse these tokens and primitives.
- Phase 2 decided: every chat, dialogs included, lives at `/chats/:chatId`; the last open chat is restored from localStorage; opening a chat loads the latest 50 messages anchored at the bottom; reconnect fetches `after_seq` pages and merges them by `seq`; a 403 or 404 lands on the Public Rooms catalog [S-60] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-18, D-19). This phase builds on it: dialogs open at `/chats/:chatId` the same way as rooms (D-13, D-22).
- Phase 3 decided: delete is a hard row delete that leaves a `seq` gap; a reply stores `reply_to_seq` with no FK and its quote shows "> message deleted" when the original is gone; one delete service and policy publish `message.deleted` with `message {chat_id, seq, author_id}`; edit and delete require author and can_post, so a frozen dialog blocks both [S-24] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-01 to D-11, D-35). This phase builds on it: own-message delete in dialogs as in rooms, refused through `can_post` when read-only (D-23, D-25).
- Phase 3 decided: Phase 3 builds the cancellable chip "Replying to: Bob ×" in the composer bottom bar, cleared by ×, Esc, send or chat switch; the quote is the first non-empty line cut at 100 characters with "…", display only; Phase 7 uses it unchanged [S-25] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-12 to D-15). This phase builds on it: the same reply in dialogs, hidden with the composer when read-only (D-24).
- Phase 3 decided: editing happens in the composer with the chip "Editing message ×" and Send relabelled "Save"; there is no time limit while the user can post; a gray "(edited)" shows after the text; a real change publishes `message.updated` with the full message, and an unchanged edit saves nothing [S-26] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-16 to D-20, D-36). This phase builds on it: editing in dialogs as in rooms, refused through `can_post` when read-only, and an edit in progress is cancelled at the freeze (D-26).
- Phase 3 decided: each row has one "⋯" ("Message actions") Radix DropdownMenu shown on hover or focus and always on touch; own messages get Reply, Edit, Delete and others' messages only Reply; unusable items are hidden; Delete confirms in the Phase 2 modal; dialogs never get the admin Delete [S-27] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-21 to D-23). This phase builds on it: dialog messages show only the author's items, and Edit and Delete are hidden when read-only (D-21, D-24).
- Phase 3 decided: a fixed-height gray line above the composer reads "Alice is typing…" up to three names, then "Several people are typing…"; the client sends `typing` at most every 3 s and names expire after 6 s; the server relays only from users who can post in the chat, never echoes it and throttles to 2 s [S-28] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-24 to D-26). This phase builds on it: the same indicator in dialogs; the can-post check drops typing in a read-only dialog (D-25).
- Phase 3 decided: older pages of 50 load at the top with a fixed row "Loading older messages…", or "Couldn't load older messages." with Retry, or "Beginning of conversation" in dialogs; the view autoscrolls only at the bottom; a "New messages (3) ↓" pill shows while scrolled up; scroll position never changes read state [S-29] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-27 to D-29, D-31 to D-34). This phase builds on it: dialogs scroll and page the same way.
- Phase 4 decided: a chat is read only while open in a visible tab, and opening it moves `last_read_seq` to the newest seq so the count clears in all tabs; the count is "name (N)", capped server-side at 100 and shown as "(99+)"; it counts others' and author-less messages; deletes lower it and edits do not; the tab title is "(N) Chat" summing all chats, dialogs included [S-31] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-15 to D-25, D-27). This phase builds on it: CONTACTS and PAST DIALOGS rows show the same count (D-13, D-16), and dialog unread feeds the tab title.
- Phase 5 decided: images are detected by magic bytes, with PNG, JPEG, GIF and WebP inline and other image types counted toward 3 MB but shown as cards; limits are 20,971,520 and 3,145,728 bytes; a message has at most one attachment; the optional `attachments.comment` is capped at 3,072 bytes; a message needs non-blank text or an attachment; a send carries `attachment_id` plus `comment`, and upload asks the same policy as send [S-33] (`.planning/phases/05-attachments/05-CONTEXT.md`, D-01 to D-03, D-05 to D-09). This phase builds on it: the same attachment rules in dialogs, with upload refused through `can_post` when read-only (D-25).
- Phase 6 decided: room moderation lives only in the Manage room dialog and Phase 6 builds no right-panel member menu; Phase 7 builds a username-click Radix DropdownMenu, keyboard-openable, holding only user-level items, Send friend request and the user ban; the user's own row is plain text; room-ban confirmations name the room ("Ban bob from #engineering-room?") [S-37] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-07 to D-09). This phase builds on it: the member menu of D-39 and the label "Ban user" with the title "Ban bob?" (D-32, D-35).
- Phase 6 decided: `/private-rooms` shows "Pending invitations" rows with [Accept] [Decline] and "Your private rooms"; the menu entry reads "Private Rooms (1)" while invitations are pending; `invitation.created` and `invitation.deleted` (with `chat_id`) arrive live on `user:{id}`, with no toast and no expiry; decline is silent; invite refusals include 403 "You cannot invite this user" [S-39] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-18 to D-24). This phase builds on it: friend requests follow the same pattern on `/contacts` with "Contacts (N)" (D-08, D-11), a decline is silent (D-04), and a ban sends `invitation.deleted` for each invitation it deletes (D-28).
- Phase 6 decided: username input matches exactly and ignores case, lowercased in the field and on the server; there is no search, autocomplete or standalone lookup endpoint; each action route resolves the username through one service helper (`UserRepository.get_by_username`); an unknown name answers 404 'No user named "bob"', because usernames are public [S-61] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-25 to D-27). This phase builds on it: the friend-request route and the "Ban by username" route take a username and resolve it with that helper (D-05, D-34). No lookup endpoint is built.
- Phase 8 decided: account deletion cascades friendships, pending friend requests and user bans in both directions; the dialog chat, its messages (author NULL), its files and the other participant's `chat_members` row stay, while `dm_pairs` and the deleted user's membership go; usernames are retired forever and emails are freed; a `user.deleted` event with `{user: {id}}` goes to the user's chats and to related users' `user:{id}` [S-45] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-01 to D-14, D-36). This phase builds on it: the friendship, request and ban tables and `dm_pairs` get ON DELETE CASCADE; dialog listing reads `chat_members`, not `dm_pairs`; `user.deleted` moves the dialog to PAST DIALOGS as "deleted user (read-only)" (D-15, D-16, D-20).
- Phase 9 decided: a user's Jabber roster on `a.chat.test` is exactly their web friend list; the friend and ban services push roster changes for both users after commit on accept, remove friend and ban, a failure is logged and the request still succeeds, and a reconcile task every 5 minutes repairs drift; the roster item does not come back on unban [S-53] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-11, D-18, D-22). This phase builds on it: D-40 gives each of those services an after-commit step where the push runs; unban needs no push.

### Claude's Discretion
- Route paths and verbs for the friend, request and ban endpoints, and whether the Contacts page reads one combined endpoint or one per list.
- Policy function names, as long as one predicate decides "friends and no ban either way" and one decides "ban either way".
- Whether the request text is clamped in the row with the full text on hover.
- Order of rows inside the Contacts page lists.
- How the client keeps the sidebar, the Contacts page and the open dialog in sync from the events (TanStack Query cache patches or refetches).
- Indexes for the ban and friendship lookups, checked with EXPLAIN per the rule file.

### Deferred Ideas (OUT OF SCOPE)
- Messaging or "message requests" from non-friends: excluded by FRND-09.
- Muting or hiding a banned user's messages in shared rooms.
- A cooldown after a declined request, or request history.
- Contact nicknames, groups, favourites, friend suggestions, mutual friends.
- Read receipts or delivery ticks in dialogs.
- Mapping friend requests and bans to XMPP roster subscriptions and blocking (Phase 9, XMPP-04).
- Bridging web dialogs to Jabber chats (Phase 10).
</user_constraints>

## Decisions awaiting user confirmation

The context marks one decision as the advisor's reading that the user should confirm. It is locked and this research plans on it as written.

| Decision | Text in CONTEXT.md | What changes if the user rejects it |
|----------|--------------------|-------------------------------------|
| D-27 | "A user-to-user ban does not touch rooms. ... This is the advisor's reading of §2.3.5 "cannot contact ... in any way" as personal contact paths only: dialog, friend requests and room invitations. Replies and messages in shared rooms stay possible. Confirm if wrong." | A ban would also have to hide or block room messages and member rows between the pair. That touches Phase 2 history, Phase 4 presence and Phase 6 member lists; it is not a Phase 7-only change. Nothing in this research depends on rooms being affected, so confirming D-27 costs nothing. |

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FRND-01 | Personal friend list shown as contacts list with presence | Friends = dialogs whose `can_post` is true in the chat list (D-13, D-18); one dialog-listing query (Pattern 5, probed plan); presence from Phase 4 tracker plus `friendship.created` carrying `partner.status` (D-38); presence audience rule D-31 (Pattern 7) |
| FRND-02 | Friend request by username with optional text | `POST /api/v1/friend-requests {username, text}`; Phase 6 username helper (S-61); text schema (trim, blank to NULL, max 500, NUL refused, Pitfall 6); refusal order (Pattern 3) |
| FRND-03 | Friend request from a room member list | Member menu (D-39) opens the same dialog and calls the same endpoint (D-06); Radix trigger opens on pointerdown or Enter/Space/ArrowDown (verified in source) |
| FRND-04 | Accept or decline; friends only on acceptance | Request row = pending (D-01); accept claims the row with `DELETE ... RETURNING` (verified), creates or reuses the dialog (Pattern 4); crossing request 409 from the pair unique key (verified) |
| FRND-05 | Remove a friend | `DELETE /api/v1/friends/{user_id}` under the pair lock; `friendship.deleted` to both; dialog moves to PAST DIALOGS (D-15, D-37) |
| FRND-06 | Ban ends friendship and blocks DM, requests, invitations | One ban write step: ban row, friendship delete, both requests delete, invitations from banned to banner delete, in separate ordered statements under the pair lock (Pattern 2, Pattern 4; race verified) |
| FRND-07 | Shared history visible and read-only after a ban | Frozen is derived (S-40): `can_post` false, `can_read_chat` unchanged; read-only UI (D-23 to D-26) |
| FRND-08 | Lift a ban | `DELETE /api/v1/user-bans/{banned_id}`; `user_ban.deleted` to the banner only; friendship not restored (D-36) |
| FRND-09 | Personal messages only between friends with no ban | One SQL predicate `messaging_allowed(a, b)` reused by the single-pair policy check and the batched dialog listing (Pattern 6); every write path asks `can_post` (send, edit, delete, upload, typing) |
| MSG-02 | Dialog works like a room with two participants, no admins | Shared tables and routes (S-01); dm members get role `member`; every room-only route must refuse a dm chat id (Pitfall 3) |
| NOTF-02 | Unread indicator next to a contact | Phase 4 per-chat unread count already covers dm chats (S-31); CONTACTS and PAST DIALOGS rows render it (D-13, D-16) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

From `~/.claude/CLAUDE.md`, `AGENTS.md`, `.claude/CLAUDE.md` and `.claude/rules/fastapi-service-architecture.md` (the rule file wins over `.planning/research/`):

- **Comments (K016):** default zero comments; only a non-obvious "why" in at most 1-2 lines; no rule codes, phase names or ticket ids in code. Migration files get a one-line title docstring only.
- **Minimalism (K006, K007, K008):** smallest working diff; no helper used in one place; no speculative params or abstractions. Never cut validation, error handling, security or accessibility.
- **Reuse (K009, K010):** reuse the Phase 2 message, history, attachment and members routes for dialogs; no parallel dm tables or routes; no duplicate policy logic.
- **K012:** no imports inside functions. ruff already selects `PLC0415` [VERIFIED: backend/pyproject.toml:39 `select = ["E", "F", "I", "B", "UP", "PLC0415"]`].
- **K013:** no defensive `getattr`/`hasattr` on typed fields.
- **K017:** do not guess business-critical behaviour; unspecified texts are listed under Open Questions.
- **K020:** a test must fail when the behaviour it names breaks (the pair-lock test must fail without the lock).
- **K021:** trace shared logic to every call site (`can_post` is called by send, edit, delete, upload and typing).
- **K023:** one statement sees one snapshot; the ban's deletes run as separate ordered statements, not one data-modifying CTE.
- **K025:** no `# noqa`.
- **K026:** no Co-Authored-By or AI attribution in commits.
- **K027:** backend work follows the rule file and the `building-fastapi-services` skill templates.
- **K029:** list/count queries over `chat_members` scope from the tenant column, run once per page, and pass `EXPLAIN (ANALYZE, BUFFERS)` on demo data: no `Seq Scan` on a large table, estimates within 10x, no hash spill.
- **K032:** responses and events carry resolved objects beside ids (`sender_id` + `sender {id, username}`).
- **K035:** one source of truth: friendship state lives only in `friendships`; "friend" in the UI is read from the chat list's dialog rows, not from a second friends cache.
- **Rule file layers:** endpoint (no DB, no commit) -> service (business rules, policy, commit, publish after commit) -> repository (all queries, flush, locks) -> model. Every access decision is a function in `app/policy.py`. 409 from a caught `IntegrityError`; 403 from policy; 422 cross-field in the endpoint; 404 when missing. Module-level singletons. `response_model` on every route; 204 for no-content actions; create routes 201.
- **Stack pins:** FastAPI 0.165.0, SQLAlchemy 2.1.9 async + psycopg 3.3.9, Alembic 1.20.1, React 19.3.1, TanStack Query 5.108.4, react-router 8.5.3, Tailwind 4.3.5, radix-ui 1.8.1, TypeScript 5.9.3, Biome 2.6.9, vitest 5.1.2.
- **GSD:** edits only through GSD workflows. Caveman voice for chat replies, never in persisted artifacts.

## Summary

Phase 7 is mostly glue on top of tables and channels that Phases 2 to 6 build. The new state is four small tables: `friend_requests`, `friendships`, `user_bans` and `dm_pairs`. Everything a dialog does (messages, history, unread, typing, attachments, members) already runs on `chats`/`chat_members`/`messages` with `kind = 'dm'`. The phase's real work is (1) one correct state machine for the pair, (2) one policy predicate that every write path asks, (3) seven live events and the client cache patches they drive, and (4) the Contacts page, the sidebar groups, the member menu and the read-only dialog UI.

Two findings from probes this session change how the plan must be written. First, the obvious accept-versus-ban implementation races: under READ COMMITTED, an accept that checked "no ban" and a ban that deleted "the friendship" can both commit, leaving a friendship row beside a ban row. A transaction-scoped advisory lock on the canonical pair, `pg_advisory_xact_lock(low, high)`, serialises them; the probe showed the bad end state without the lock and the correct one with it. Every pair-mutating write step (send request, accept, remove friend, ban) takes that lock first. Second, the natural "find the partner" self-join on `chat_members` makes the planner seq-scan `chat_members` and misestimate rows about 300x, which fails the K029 gate. A `LEFT JOIN LATERAL (... LIMIT 1)` partner lookup passed: index-only scan on the chat_members primary key, estimate 99 against 50 actual.

No new package is installed. The phase reuses the pinned backend stack and the frontend libraries Phase 2 brings (radix-ui DropdownMenu, Dialog, AlertDialog; TanStack Query). Radix's DropdownMenu trigger opens on `pointerdown` or Enter/Space/ArrowDown, never on `click`, which matters for component tests.

**Primary recommendation:** Build four tables with canonical pair keys and DB constraints, one `messaging_allowed(a, b)` SQL expression used by both single and batched policy checks, write steps that take the pair advisory lock and return after-commit work, and derive "friends" on the client from the chat list's dialog rows so the sidebar, the Contacts page and the dialog never disagree.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Friend request create/accept/decline/cancel | API / Backend (service + write steps) | Database (pair unique key, CHECKs) | Business rules and refusal texts live in the service; the DB key makes "one pending per pair" race-safe |
| Pair serialisation (accept vs ban vs remove) | Database (advisory xact lock) | API (repository method) | Only the DB can order concurrent transactions; the repository owns locks per the rule file |
| "Friends and no ban either way" decision | API / Backend (`app/policy.py`) | Database (one SQL expression) | Rule file: policy is the sole authority; batched forms reuse the same expression |
| Dialog read-only (frozen) state | API / Backend (derived in policy) | Browser (notice, hidden composer) | S-40: derived, never stored; the UI only mirrors `can_post` |
| Dialog creation/reuse on accept | API / Backend | Database (`dm_pairs` unique pair, `chat_id` unique) | Same chat reused when re-friending (D-36) |
| Live events (7 types) | API / Backend (after-commit work -> Phase 2 hub) | Browser (TanStack Query cache patches) | Publish only after commit (rule file) |
| Presence audience exclusion for frozen dialogs | Realtime layer (Phase 4 tracker) | API (after-commit updates) | D-31; in-memory hub, one worker |
| Contacts page, sidebar CONTACTS/PAST DIALOGS, member menu, read-only composer | Browser / Client | — | Pure UI over cached server state |
| Attachment access in dialogs | API / Backend (Phase 5 download route asks `can_read_chat`) | — | Membership of exactly two users is the access list (ATT-06) |
| Jabber roster push | API / Backend (after-commit work slot) | ejabberd (Phase 9) | D-40 gives Phase 9 its hook; nothing Jabber is built here |

## Standard Stack

### Core (all already pinned; nothing new installed)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy (asyncio) | 2.1.9 | Models incl. `Computed` generated columns, `lateral()`, `exists()` | Pinned [VERIFIED: backend/pyproject.toml `"sqlalchemy[asyncio]==2.1.9"`]; `Computed(..., persisted=True)` renders `GENERATED ALWAYS AS (...) STORED` [VERIFIED: probe compiled DDL with sqlalchemy 2.1.9] |
| Alembic | 1.20.1 | Migration for the four tables | Pinned; autogenerate renders `sa.Computed('least(sender_id, recipient_id)', persisted=True)` [VERIFIED: probe `render_python_code` with alembic 1.20.1] |
| psycopg | 3.3.9 | Driver; `exc.orig.diag.constraint_name` for 409 mapping | Existing pattern [VERIFIED: backend/app/services/auth.py:76-82 `if exc.orig.diag.constraint_name == "uq_users_username":`] |
| PostgreSQL | 18 (image `postgres:18-alpine`, probed 18.7) | Advisory locks, generated columns, CHECK/UNIQUE | `pg_advisory_xact_lock(integer, integer)` exists [VERIFIED: probe `pg_proc` lists `pg_advisory_xact_lock | integer, integer`] |
| FastAPI / Pydantic | 0.165.0 / 2.14.4 | Routes, schemas, event union members | Pinned |
| @tanstack/react-query | 5.108.4 | Caches `["friend-requests"]`, `["user-bans"]`, the Phase 2 chat list | Pinned [VERIFIED: frontend/package.json] |
| radix-ui | 1.8.1 | DropdownMenu (member menu, CONTACTS "⋯"), Dialog (send request), AlertDialog (ban, remove) | Ships `@radix-ui/react-dropdown-menu 2.2.1`, `react-dialog 1.3.1`, `react-alert-dialog 1.2.1` [VERIFIED: npm registry `npm view radix-ui@1.8.1 dependencies`]; installed by Phase 2, not by this phase [ASSUMED: Phase 2 D-12, D-36] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Advisory pair lock | `SELECT ... FROM users WHERE id IN (a,b) ORDER BY id FOR UPDATE` | `FOR UPDATE` on `users` conflicts with the `FOR KEY SHARE` locks that every FK insert takes, so it would stall message and session inserts of both users for the transaction. `FOR NO KEY UPDATE` avoids that but still locks hot rows. The advisory lock touches no table [ASSUMED: PostgreSQL row-lock conflict table, training knowledge] |
| Advisory pair lock | `SERIALIZABLE` isolation on these transactions | Needs retry loops on serialization failures in every write step; more code |
| Generated `user_low/user_high` on `friend_requests` | Expression unique index `(least(...), greatest(...))` | Same guarantee, but plain `WHERE user_low = ... AND user_high = ...` lookups use the generated-column index and match the `friendships`/`dm_pairs` columns; an expression index makes every query repeat `least()`/`greatest()`. (Alembic 1.20.1 autogenerate does compare expression indexes on PostgreSQL [VERIFIED: `alembic/ddl/postgresql.py` `compare_indexes` compares index `expressions`; only `ddl/sqlite.py` calls `_skip_functional_indexes`], so that is no reason.) |
| Friends derived from chat list | Separate `GET /friends` endpoint and cache | Two caches of the same fact drift on every event (K035) |

**Installation:** none.

## Package Legitimacy Audit

This phase installs no external package. `radix-ui` is installed by Phase 2 and gated there.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| (none new) | — | — | — | — | — | — |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
 Contacts page / member menu / sidebar "⋯" / dialog composer           (browser tab, one WS per tab)
        |  REST command (cookie)                                          ^  WS events on user:{id} and chat:{id}
        v                                                                 |
 endpoint: schema validation (username rules, text<=500, NUL) -> 422      |
        |  self-target? -> 422 (no DB)                                    |
        v                                                                 |
 service: resolve username (Phase 6 helper) -> 404                        |
        |                                                                 |
        v                                                                 |
 write step (flush only) -----------------------------------------------  |
   1. pair lock: pg_advisory_xact_lock(low, high)                     |   |
   2. policy (ban either way? friends?) -> 403 / 409                  |   |
   3. ordered statements: insert/delete request, friendship, ban,     |   |
      invitations; get-or-create dm chat (chats + dm_pairs + 2 members)|  |
   4. return AfterCommit [subscribe, events, roster]                  |   |
 ----------------------------------------------------------------------   |
        |                                                                 |
        v                                                                 |
 service wrapper: COMMIT once  -- IntegrityError -> rollback -> 409       |
        |                                                                 |
        v                                                                 |
 run AfterCommit (each failure logged, request still succeeds) -----------+
   hub.subscribe(user sockets, chat:{id}) | hub.publish(user:{id}, event)
   Phase 9 roster push

 Message send/edit/delete/upload/typing on a dm chat (Phases 2,3,5 routes, unchanged)
        -> policy.can_post(chat) -> dm branch -> messaging_allowed(me, partner) -> 403 "This conversation is read-only"
 Download (Phase 5) -> policy.can_read_chat -> membership (both participants, frozen or not)
```

### Recommended Project Structure

```
backend/app/
├── models/friend_request.py, friendship.py, user_ban.py, dm_pair.py   # 4 tables, imported in models/models.py
├── schemas/friend_request.py, friendship.py, user_ban.py              # wire shapes + event payload members
├── repositories/friend_request.py, friendship.py, user_ban.py, dm_pair.py
│     friendship.py also holds lock_pair() and the messaging_allowed() SQL expression
├── services/contact.py            # one service: request create/accept/delete, remove friend, ban, unban
│                                  #   (write steps + route-facing wrappers); K008: no per-action modules
├── api/v1/endpoints/friend_requests.py, friends.py, user_bans.py      # route-thin
├── policy.py                      # add: messaging_allowed, banned_either_way; extend can_post (dm branch),
│                                  #   invitation create/accept branches (Phase 6), batched writable_dialog_ids
└── migrations/versions/00NN_create_contacts.py                         # one migration, four tables
frontend/src/
├── pages/ContactsPage.tsx (+ .test.tsx)    # replaces Phase 2 /contacts placeholder
├── contacts/                               # hooks + dialogs reused from 2+ call sites only (K008)
│   ├── useFriendRequests.ts, useUserBans.ts  # queries used by AppLayout count + page
│   ├── SendFriendRequestDialog.tsx           # member menu (form on the page is inline)
│   ├── BanUserDialog.tsx, RemoveFriendDialog.tsx  # AlertDialogs reused by sidebar, page, member menu
└── (Phase 2 files) Sidebar, RightPanel, ChatHeader, Composer, WS event router: extended in place
```

One service module (`services/contact.py`) is recommended over three: request, friendship and ban steps share the pair lock, the username resolution and the event building, and a ban calls the friendship and request deletes. Splitting would create cross-imports between three singletons for no reuse gain (K008).

### Pattern 1: Data model with canonical pairs and DB-enforced invariants

**What:** Undirected pairs store `user_low < user_high`; the directed ban stores `(banner_id, banned_id)`. Every invariant is a constraint (rule file ORM section). FKs to `users` are `ON DELETE CASCADE` (Phase 8 D-07, D-08). `dm_pairs.chat_id` cascades from `chats`.

**Verified on postgres 18.7 this session** (probe DDL, all statements ran): crossing request `INSERT (2,1)` after `(1,2)` fails with `duplicate key value violates unique constraint "uq_friend_requests_pair"`; a self request fails `ck_friend_requests_not_self`; a reversed friendship fails `ck_friendships_order`; a self ban fails `ck_user_bans_not_self`.

```python
# Source: probe this session (SQLAlchemy 2.1.9 compiled DDL); FK target and naming per backend/app/models/user.py
class FriendRequest(Base):
    __tablename__ = "friend_requests"
    __table_args__ = (
        CheckConstraint("sender_id <> recipient_id", name="ck_friend_requests_not_self"),
        UniqueConstraint("user_low", "user_high", name="uq_friend_requests_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    user_low: Mapped[int] = mapped_column(Computed("least(sender_id, recipient_id)", persisted=True))
    user_high: Mapped[int] = mapped_column(Computed("greatest(sender_id, recipient_id)", persisted=True))
    text: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (CheckConstraint("user_low < user_high", name="ck_friendships_order"),)

    user_low: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    user_high: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserBan(Base):
    __tablename__ = "user_bans"
    __table_args__ = (CheckConstraint("banner_id <> banned_id", name="ck_user_bans_not_self"),)

    banner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    banned_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DmPair(Base):
    __tablename__ = "dm_pairs"
    __table_args__ = (CheckConstraint("user_low < user_high", name="ck_dm_pairs_order"),)

    user_low: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    user_high: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), unique=True)
```

Notes:
- `friend_requests` keeps a surrogate `id` because D-38's `friend_request.deleted` carries `{"id": <id>}`. The generated columns give the locked canonical ordering without the service computing it; never pass `user_low`/`user_high` in `obj_in` (Postgres refuses writes to generated columns). `BaseRepository.create` refreshes after flush, so the generated values load [VERIFIED: backend/app/repositories/base.py:32-40 `await db.flush()` then `await db.refresh(db_obj)`].
- The composite primary keys index the leading column; the extra `index=True` on the second column serves the reverse lookups (incoming bans, "pairs where I am `user_high`"). That satisfies "index=True on every FK" for the trailing FK column.
- Model names `Chat`/`ChatMember` and the `chats.kind` CHECK including `'dm'` come from Phase 2 [ASSUMED: Phase 2 S-01 "chats(id, kind room|dm, last_seq)"]. If Phase 2's CHECK lists only `'room'`, this migration widens it.
- The rule file wants timestamps DB-side: `server_default=func.now()` as in `backend/app/models/user.py`.

### Pattern 2: Pair lock before every pair-mutating write

**What:** The first statement of the send-request, accept, remove-friend and ban write steps is `SELECT pg_advisory_xact_lock(low, high)`. The lock is released at commit or rollback.

**Why (verified this session):** Without the lock, transaction A (accept: reads no ban, then inserts the friendship) and transaction B (ban: inserts the ban, deletes the friendship it cannot see yet) both commit. Probe result without lock: `friendships | 1` and `user_bans | 1`. With both transactions taking `pg_advisory_xact_lock(1,2)` first: `friendships | 0`, `user_bans | 1`. The persistent bad state would show a banned user in Friends, put them back in the Jabber roster (Phase 9 D-11) and require every reader to double-check. With the lock, `policy.messaging_allowed` still checks both tables, as the locked S-40 rule says, but the tables cannot disagree.

```python
# Source: probe this session (SQL level); repository owns locks per the rule file
async def lock_pair(self, db: AsyncSession, *, user_a: int, user_b: int) -> None:
    await db.execute(select(func.pg_advisory_xact_lock(min(user_a, user_b), max(user_a, user_b))))
```

- Calling it through SQLAlchemy `select(func....)` on the async psycopg session returns a void-typed row that is discarded [ASSUMED: not executed through SQLAlchemy in this session; the SQL itself was verified].
- Advisory locks are re-entrant within one session and the `xact` form lives until the outer transaction ends, so the savepoint-joined test fixture [VERIFIED: backend/tests/conftest.py:67 `join_transaction_mode="create_savepoint"`] keeps working; locks are freed by the fixture's final rollback [CITED: PostgreSQL docs "Advisory Locks", re-entrancy; not re-read this session].
- Decline, cancel and unban need no lock: decline/cancel claim the row with `DELETE ... RETURNING` (only one claimant wins, verified: second `DELETE ... RETURNING id` returned `(0 rows)`), and an unban racing a new request is harmless (the request sees the ban and gets 403).
- A dialog message send racing a ban is not locked: the outcome is indistinguishable from a message sent just before the ban, and nothing inconsistent persists. Accept this (K006).

### Pattern 3: Write step + route-facing wrapper (D-40), refusal order

**What:** Each of create-request, accept, remove-friend and ban is a write step that flushes, never commits, and returns its after-commit work; a thin service method calls it, commits once, maps `IntegrityError`, then runs the work. The Phase 8 seed and capacity setup call the step inside their own transaction (Phase 8 D-17, D-22).

Refusal order for `POST /friend-requests` (all texts from D-02, D-05):
1. Schema: username rules (lowercase, Phase 1 pattern) and text rules -> 422.
2. Endpoint: `username == user.username` -> 422 "You cannot add yourself" (cross-field, before the service; no DB).
3. Service: resolve username -> 404 'No user named "bob"' (Phase 6 helper, S-61).
4. Write step under the pair lock: ban either way -> 403 "You cannot send a friend request to this user"; friendship exists -> 409 "You are already friends with bob"; pending request from me -> 409 "A friend request to bob is already pending"; pending from them -> 409 "bob has already sent you a friend request".
5. Insert; an `IntegrityError` on `uq_friend_requests_pair` (cannot happen under the lock, kept as the rule file's race-safe backstop) -> 409 with the pending text.

Ban order: schema -> endpoint self 422 "You cannot ban yourself" -> 404 unknown -> lock -> insert ban (PK `IntegrityError` -> 409 "You have already banned bob") -> then, as separate ordered statements (K023): delete friendship `RETURNING`, delete requests both directions `RETURNING id`, delete `room_invitations WHERE inviter_id = banned AND invitee_id = banner RETURNING chat_id`.

```python
# Shape only; AfterCommit type and hub calls come from Phase 2 D-51 [ASSUMED names]
async def ban_step(self, db: AsyncSession, *, banner: User, banned: User) -> tuple[UserBan, AfterCommit]:
    await friendship_repository.lock_pair(db, user_a=banner.id, user_b=banned.id)
    ban = await user_ban_repository.create(db, obj_in={"banner_id": banner.id, "banned_id": banned.id})
    chat_id = await friendship_repository.delete_pair_returning_chat(db, user_a=banner.id, user_b=banned.id)
    request_ids = await friend_request_repository.delete_pair(db, user_a=banner.id, user_b=banned.id)
    invitation_chat_ids = await room_invitation_repository.delete_from_inviter(
        db, inviter_id=banned.id, invitee_id=banner.id
    )
    work = [lambda: publish_user(banner.id, user_ban_created(ban, banned))]
    ...  # friendship.deleted to both if chat_id, friend_request.deleted per id to both,
         # invitation.deleted per chat to banner, roster push (Phase 9)
    return ban, work

async def ban(self, db: AsyncSession, *, banner: User, username: str) -> UserBan:
    banned = await resolve_username(db, username=username)          # Phase 6 helper, 404
    try:
        ban, work = await self.ban_step(db, banner=banner, banned=banned)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail=f"You have already banned {banned.username}") from exc
    await run_after_commit(work)                                     # logs and continues on failure
    return ban
```

Read `banned.username` into a local before the `try`: after `rollback()` the object is expired and reading it raises `MissingGreenlet` (rule file ORM section). The sketch above must do that in the real code.

### Pattern 4: Accept creates or reuses the dialog

1. Lock pair (read the request first by id to learn the pair; re-read after the lock).
2. Claim: `DELETE FROM friend_requests WHERE id = :id AND recipient_id = :me RETURNING ...`; nothing returned -> 404 (covers "not yours", "already declined", "cancelled").
3. `policy.banned_either_way` -> 403 (defence; the ban already deleted the request under the same lock).
4. Insert `friendships(user_low, user_high)`.
5. `dm_pairs` lookup by pair. Missing: insert `chats(kind='dm')`, `dm_pairs`, and two `chat_members` rows with role `member` and `last_read_seq = 0` through the Phase 2 member repository. Present (re-friending, D-36): reuse; both member rows still exist because unfriend and ban never delete them.
6. After-commit: subscribe both users' live sockets to `chat:{id}` (idempotent for the re-friend case, the sockets are already subscribed per S-03), publish `friend_request.deleted` to both and `friendship.created` to each user with their own `partner {id, username, status}`, Phase 9 roster push.

Do not reuse the Phase 2 room join step: it publishes `member.joined` and applies room rules. D-38 lists no `member.joined` for dialogs.

### Pattern 5: Dialog listing query (chat list fields of D-18)

**What:** For every dm chat of the user: `chat_id`, `partner_id` (null when the partner was deleted), `partner.username`, `can_post`. Scoped from `chat_members.user_id`, one query per page, partner via `LATERAL ... LIMIT 1`.

**Verified plan (probe: 300 users, 7,500 dialogs, 50 rooms x 300 members, 30,000 chat_members rows, 1,351 bans, user 42):**
- Naive `LEFT JOIN chat_members p ON p.chat_id = cm.chat_id AND p.user_id <> cm.user_id`: `Seq Scan on chat_members p (... rows=30000)` and `Hash Right Join (cost=... rows=15050) (actual ... rows=15000.00)` feeding a join estimated at `rows=14899` against `rows=50.00` actual. Fails K029 twice (seq scan on a large table, estimate off by ~300x).
- `LEFT JOIN LATERAL (SELECT p.user_id FROM chat_members p WHERE p.chat_id = cm.chat_id AND p.user_id <> cm.user_id LIMIT 1) p ON true`: `Index Only Scan using chat_members_pkey on chat_members p ... loops=50`, top estimate `rows=99` against `rows=50.00`, `Execution Time: 3.511 ms`. Bans checked by `BitmapOr` on `user_bans_pkey`. Passes.
- Feeding the dm chat ids through `IN (subquery)` also misestimated (`rows=14899` vs 50) with a seq scan; do not use that form.

```sql
-- Source: probe this session, plan passed K029 on synthetic data; re-run on demo data before merge
SELECT cm.chat_id, p.user_id AS partner_id, u.username,
  EXISTS (SELECT 1 FROM friendships f
          WHERE f.user_low = least(cm.user_id, p.user_id) AND f.user_high = greatest(cm.user_id, p.user_id))
  AND NOT EXISTS (SELECT 1 FROM user_bans b
          WHERE (b.banner_id = cm.user_id AND b.banned_id = p.user_id)
             OR (b.banner_id = p.user_id AND b.banned_id = cm.user_id)) AS can_post
FROM chat_members cm
JOIN chats c ON c.id = cm.chat_id
LEFT JOIN LATERAL (SELECT p.user_id FROM chat_members p
                   WHERE p.chat_id = cm.chat_id AND p.user_id <> cm.user_id LIMIT 1) p ON true
LEFT JOIN users u ON u.id = p.user_id
WHERE cm.user_id = :me AND c.kind = 'dm';
```

`least(42, NULL)` is 42 in Postgres (LEAST ignores NULLs), so for a deleted partner the friendship probe looks for `(42, 42)`, which `ck_friendships_order` makes impossible: `can_post` is false, as D-16 wants. The OR inside `NOT EXISTS` is over the small `user_bans` table, not a scope subquery of a large table, so it does not break K029 rule 1. This query either merges into the Phase 2/4 chat-list query or runs once beside it for the same page; Phase 2 owns that endpoint [ASSUMED: Phase 2 D-18/D-42 chat list carries room objects; Phase 7 adds the dm fields].

### Pattern 6: One predicate, single and batched

Define the "friends and no ban either way" expression once in the friendship repository and use it from: `policy.messaging_allowed(a, b)` (single pair: dialog `can_post`, friend-request accept, Jabber reconcile), the dialog listing (Pattern 5), the presence audience and snapshot (Pattern 7, batched per user), and Phase 9's allowed-pairs reconcile (Phase 9 D-22). `policy.banned_either_way(a, b)` is the second locked predicate (send request, accept). Invitation create/accept read only the directed ban `(banner=invitee, banned=inviter)` (D-29, S-38), so that branch reads one PK row.

`can_post(chat)` dispatch (Phase 2 owns the function): room -> membership (Phase 6 adds its rules); dm -> member AND partner exists AND `messaging_allowed(me, partner)`. Send, edit, delete, upload and typing already call `can_post` (Phase 3 D-26, S-24; Phase 5 D-24), so the dm branch covers them all with no new call sites (K021: grep every `can_post` caller once Phase 2 to 5 code exists).

### Pattern 7: Presence audience excludes frozen dialogs (D-31)

Phase 4 computes the audience "in one place from chat subscriptions". Frozen dialogs stay subscribed (S-03), so subscription alone over-shares. Recommended, with no derived copy (K035): when user X's audience is computed, its dm part asks the Pattern 6 predicate in batched form, a `policy` function returning X's friends with no ban either way (one indexed read of `friendships` and `user_bans`); a dm topic counts only when its partner is in that result. Events fire only on a change of the combined status, debounced about 1 second (S-30), so this is one small read per transition at 300 users. Friendship and ban writes then need no presence hook: an unfriend or ban takes effect at the next transition, with nothing to drift or reconcile. The Phase 4 REST presence snapshot must ask the same predicate, or a reconnecting tab would learn an ex-friend's status. Rejected unless a measured fan-out cost demands it: an in-memory set of presence-live dm chat ids. It is a derived copy of `friendships`/`user_bans` that needs add/remove hooks in accept, remove friend, ban and Phase 8 deletion, and a missed remove leaks an ex-friend's presence until restart. If measurement forces it, treat it as a cache of the predicate, test the removal leak, and rebuild it on a fixed resync point. [ASSUMED: Phase 4 internals not built; the hook point is Phase 4's audience function, and its transition path can open a DB session]

### Pattern 8: Client state: one source per fact

| Fact | Cache | Patched by |
|------|-------|-----------|
| Friends, PAST DIALOGS, dialog header/panel state, unread | Phase 2 chat list (dm rows: `partner_id`, `partner`, `can_post`, unread) | `friendship.created` (upsert row, `can_post: true`, set presence map entry from `partner.status`), `friendship.deleted` (`can_post: false`), Phase 8 `user.deleted` |
| Incoming + outgoing requests, "Contacts (N)" | `["friend-requests"]`, loaded app-wide by the layout | `friend_request.created` (add if id absent), `friend_request.deleted` (remove by id) |
| Banned users | `["user-bans"]` | `user_ban.created`, `user_ban.deleted` (remove by `banned_id`) |
| Pending invitations | Phase 6 cache | Phase 6 `invitation.deleted` handler, unchanged |

- Friends rows on the Contacts page and CONTACTS rows read the same chat-list rows filtered by `can_post`; PAST DIALOGS are the dm rows with `can_post` false. A friendship always has a dialog (accept creates it), so this is exact.
- Handlers are idempotent (several tabs, duplicate delivery after reconnect).
- On WS reconnect, refetch `["friend-requests"]` and `["user-bans"]` along with the chat-list refresh Phase 2 already does (D-19): events missed while disconnected are not replayed.
- Mutation success does not need to patch caches: the acting tab receives the same events. Show the success line ("Friend request sent to bob") from the 201.

### Pattern 9: Read-only dialog UI

Render from `chatListRow.can_post`: false -> the notice line "This conversation is read-only. You can no longer send messages here." replaces composer bar, attach and reply chip (Phase 2 D-52 composer block), the "⋯" message-actions button is not rendered (D-24), the Phase 5 drop overlay is off (Phase 5 D-12). On the transition true -> false while open (D-26): discard draft, cancel edit chip, hide menus; a send in flight resolves as the Phase 2 "Not sent" row whose text is the 403 detail "This conversation is read-only" (`errorMessage` already returns a string `detail` [VERIFIED: frontend/src/api/errors.ts:3-4 `if (typeof detail === "string") return detail;`]).

### Pattern 10: Member menu (D-39) with Radix DropdownMenu

```tsx
// Source: radix-ui 1.8.1 namespace import; trigger behaviour verified in @radix-ui/react-dropdown-menu 2.2.1 dist/index.mjs:77-87
import { DropdownMenu } from "radix-ui";

<DropdownMenu.Root>
  <DropdownMenu.Trigger className="text-left">{member.username}</DropdownMenu.Trigger>
  <DropdownMenu.Portal>
    <DropdownMenu.Content align="start">
      <DropdownMenu.Item onSelect={() => setOpenDialog("request")}>Send friend request</DropdownMenu.Item>
      <DropdownMenu.Item onSelect={() => setOpenDialog("ban")}>Ban user</DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Portal>
</DropdownMenu.Root>
```

- The trigger opens on `onPointerDown` when `event.button === 0 && event.ctrlKey === false`, and on `onKeyDown` for `"Enter"`, `" "` and `"ArrowDown"` [VERIFIED: @radix-ui/react-dropdown-menu 2.2.1 dist/index.mjs:77-87]. It has no `onClick` open path, so a test with `fireEvent.click` never opens it; use `fireEvent.keyDown(trigger, { key: "Enter" })`.
- Render the Dialog/AlertDialog outside `DropdownMenu.Content` and open it from state set in `onSelect`. Opening a modal from inside the menu content is a known source of stuck focus or `pointer-events: none` on `body` [ASSUMED: Radix issue history, training knowledge].
- The own row renders plain text (D-39). The member list carries no friendship data (D-06); refusals come from the server.

### Anti-Patterns to Avoid
- **Stored "frozen" flag on the dialog:** S-40 forbids; it drifts from `friendships`/`user_bans`.
- **Separate `dm_messages` table or dm-specific send route:** violates S-01 and K010.
- **One data-modifying CTE for the ban's deletes:** K023; separate ordered statements.
- **Inline ban checks in the invitation service or message service:** rule file says an inline check is a bug; extend `app/policy.py`.
- **A friends endpoint plus a chat-list partner field:** two sources for one fact (K035).
- **Sending any ban event to the banned user:** D-30.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| "One pending request per pair" | App-level check | `uq_friend_requests_pair` on generated `user_low/user_high` + `IntegrityError` -> 409 | Race-safe; verified |
| Serialising accept vs ban vs remove | Python `asyncio.Lock` per pair | `pg_advisory_xact_lock(low, high)` | Seed, capacity setup and any future second process share the DB, not the event loop; released on rollback automatically |
| Claiming a request exactly once | Read-then-delete | `DELETE ... WHERE id AND recipient_id RETURNING` | Verified: second claimant gets 0 rows |
| Dialog membership/attachments/history | New dm code paths | Phase 2/3/5 chat routes with `kind='dm'` | S-01, MSG-02 |
| Dropdown, modal, confirm UI | Custom popovers | radix-ui DropdownMenu, Dialog, AlertDialog | Focus, keyboard, ARIA |
| Live sync | Polling | Phase 2 hub events + TanStack `setQueryData` | D-12, D-38 |

**Key insight:** the pair is a tiny state machine with four writers (two users, the seed, the capacity setup) and two side effects (hub, Jabber roster). Constraints plus one lock make the state correct; after-commit work makes the side effects never lie about uncommitted state.

## Common Pitfalls

### Pitfall 1: Accept and ban both commit (friendship beside a ban)
**What goes wrong:** A banned user stays in Friends and in the Jabber roster; `can_post` answers differ by code path.
**Why it happens:** READ COMMITTED; each transaction checks state the other has not committed. Reproduced this session.
**How to avoid:** Pattern 2 pair lock as the first statement of every pair-mutating write step; policy still checks both tables.
**Warning signs:** A row in `friendships` whose pair also has a `user_bans` row: `SELECT ... FROM friendships f JOIN user_bans b ON (least(b.banner_id,b.banned_id), greatest(...)) = (f.user_low, f.user_high)` returns rows.

### Pitfall 2: Partner lookup self-join fails the K029 gate
**What goes wrong:** `Seq Scan on chat_members` and a ~300x row misestimate on every sidebar load; grows with room sizes (1000-member rooms skew `chat_id` statistics).
**How to avoid:** `LATERAL ... LIMIT 1` (Pattern 5). Re-run `EXPLAIN (ANALYZE, BUFFERS)` on the Phase 8 demo data per the skill before merge.

### Pitfall 3: Room-only routes accept a dm chat id
**What goes wrong:** A third user joins a dialog through the Phase 2 join route, a participant "leaves" a dialog and loses its history, or an invitation, room ban, rename or room delete targets a dm chat. ATT-06 ("only the two participants") silently breaks, because download access is plain membership.
**Why it happens:** Phases 2 and 6 write their policies for rooms, before dialogs exist; a dm chat has no `rooms` row.
**How to avoid:** Every room-only policy function returns False when the chat has no `rooms` row (join, leave, invite, manage, moderation, settings, delete). Add one API test that calls each room-only route with a dm chat id and expects 403 or 404. Dialog members get role `member` so the Phase 6 admin-delete branch never matches.
**Warning signs:** `SELECT chat_id FROM chat_members JOIN chats ON ... WHERE kind='dm' GROUP BY chat_id HAVING count(*) > 2` returns rows.

### Pitfall 4: Frozen dialog still writable through a side path
**What goes wrong:** Edit, delete, upload or typing still work in a frozen dialog because only send checks friendship.
**How to avoid:** All five paths ask `can_post` (Pattern 6). Test each path on a frozen dialog: send/edit/delete/upload answer 403 "This conversation is read-only"; typing produces no frame on the partner socket.

### Pitfall 5: Presence leaks through a frozen dialog
**What goes wrong:** After an unfriend or ban, each still sees the other's status through the still-subscribed dialog topic or the reconnect snapshot.
**How to avoid:** Pattern 7 predicate, asked by both the live audience and the snapshot. Test: after a ban, a presence change of the banner reaches no socket of the banned user unless they share a room.

### Pitfall 6: NUL byte in request text becomes a 500
**What goes wrong:** Postgres text cannot hold U+0000; the insert raises a driver error and the route answers 500.
**Evidence:** `SELECT E'a\000b';` on postgres 18.7: `ERROR:  invalid byte sequence for encoding "UTF8": 0x00` [VERIFIED: probe this session].
**How to avoid:** The request-text validator rejects `"\x00"` with 422, as Phase 2 D-33 does for messages. Order: strip, then blank -> None, then length <= 500.

### Pitfall 7: `MissingGreenlet` after rollback in the 409 path
**What goes wrong:** Building "You have already banned bob" from `banned.username` after `db.rollback()` reads an expired attribute.
**How to avoid:** Read the username into a local before the write (rule file ORM section).

### Pitfall 8: Event shapes drift from D-38 and D-48
**What goes wrong:** Removal events carry extra fields or flat ids; handlers in other tabs break.
**How to avoid:** Pydantic event models in the Phase 2 server-event union, exact shapes: `{"type": "friend_request.deleted", "friend_request": {"id": ...}}`, `{"type": "friendship.deleted", "friendship": {"chat_id": ..., "partner_id": ...}}`, `{"type": "user_ban.deleted", "user_ban": {"banned_id": ...}}`. `friendship.created` and `friendship.deleted` are built per recipient, because `partner` differs. The generated TS types (Phase 2 D-04 `app.openapi` override) then type the handlers.

### Pitfall 9: Banned user learns about the ban
**What goes wrong:** A `user_ban.*` event, a distinct refusal text, or a "(banned)" row reaches the banned user.
**How to avoid:** `user_ban.*` only to `user:{banner_id}`. Refusals in both ban directions use identical texts (D-05, D-25, D-30). Test the banned user's socket receives exactly `friendship.deleted` / `friend_request.deleted` and nothing naming a ban.

### Pitfall 10: Radix menu tests never open the menu
**What goes wrong:** `fireEvent.click(trigger)` does nothing; tests pass vacuously or fail confusingly.
**How to avoid:** `fireEvent.keyDown(trigger, { key: "Enter" })` (verified trigger handler). If Radix Popper needs `ResizeObserver` or `DOMRect` in jsdom, stub them once in `frontend/src/test-setup.ts` [ASSUMED: Phase 2 meets this first with its own menus].

### Pitfall 11: "Contacts (N)" stale in tabs that never opened the page
**How to avoid:** The `["friend-requests"]` query runs in the authenticated layout, not only on `/contacts`, and is refetched on reconnect.

## Code Examples

### Event payload models (Phase 2 server-event union members)
```python
# Source: shapes from 07-CONTEXT.md D-38; envelope from 02-CONTEXT.md D-01, D-48
class UserRef(BaseModel):
    id: int
    username: str


class FriendRequest(BaseModel):
    id: int
    sender_id: int
    sender: UserRef
    recipient_id: int
    recipient: UserRef
    text: str | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class FriendRequestCreatedEvent(BaseModel):
    type: Literal["friend_request.created"]
    friend_request: FriendRequest


class FriendRequestId(BaseModel):
    id: int


class FriendRequestDeletedEvent(BaseModel):
    type: Literal["friend_request.deleted"]
    friend_request: FriendRequestId


class FriendshipPartner(UserRef):
    status: PresenceStatus            # Phase 4 wire enum [ASSUMED name]


class FriendshipCreated(BaseModel):
    chat_id: int
    partner: FriendshipPartner


class FriendshipCreatedEvent(BaseModel):
    type: Literal["friendship.created"]
    friendship: FriendshipCreated


class FriendshipRemoved(BaseModel):
    chat_id: int
    partner_id: int


class FriendshipDeletedEvent(BaseModel):
    type: Literal["friendship.deleted"]
    friendship: FriendshipRemoved


class UserBan(BaseModel):
    banned_id: int
    banned: UserRef
    created_at: datetime


class UserBanCreatedEvent(BaseModel):
    type: Literal["user_ban.created"]
    user_ban: UserBan


class UserBanRemoved(BaseModel):
    banned_id: int


class UserBanDeletedEvent(BaseModel):
    type: Literal["user_ban.deleted"]
    user_ban: UserBanRemoved
```
The list endpoints return the same `FriendRequest` and `UserBan` objects (K032: ids plus resolved users), loaded with the sender/recipient/banned user in the same query (eager load or join; no lazy load on the async session).

### Request text and username input schema
```python
# Source: rules from 07-CONTEXT.md D-03; username rules reuse Phase 1 UserCreate validator style
class FriendRequestCreate(BaseModel):
    username: str = Field(max_length=32)
    text: str | None = Field(default=None, max_length=2000)

    @field_validator("username")
    @classmethod
    def _normalize_username(cls, value: str) -> str:
        value = value.lower()
        if not USERNAME_PATTERN.fullmatch(value):
            raise PydanticCustomError(
                "username_format",
                "Username must be 3-32 characters: a-z, 0-9, dot, underscore or hyphen",
            )
        return value

    @field_validator("text")
    @classmethod
    def _normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise PydanticCustomError("text_nul", "Text cannot contain NUL characters")
        value = value.strip()
        if len(value) > 500:
            raise PydanticCustomError("text_too_long", "Message must be at most 500 characters")
        return value or None
```
The outer `max_length=2000` only bounds the raw body before stripping; the 500 rule applies after the trim. The username field lowercases and validates with the Phase 1 pattern [VERIFIED: backend/app/schemas/user.py `USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")`, lowercased first in `UserCreate._validate_username`]; reuse that constant, not a copy. The validator runs before the endpoint's self check, so "Bob" from bob answers the D-05 422, not a 409 or 500 from `ck_friend_requests_not_self`. The ban-by-username body shares the same validator (one definition, not a copy) for the D-34 self check. The exact 422 wording for over-long text is not in CONTEXT.md (Open Question 3).

### Endpoints (route-thin)
```python
# Source: pattern of backend/app/api/v1/endpoints/users.py (204 + response_model=None)
@router.post("/", response_model=FriendRequestSchema, status_code=201)
async def send_friend_request(obj_in: FriendRequestCreate, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    if obj_in.username == user.username:
        raise HTTPException(status_code=422, detail="You cannot add yourself")
    return await contact_service.send_request(db, sender=user, obj_in=obj_in)


@router.post("/{request_id}/accept", status_code=204, response_model=None)
async def accept_friend_request(request_id: int, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await contact_service.accept_request(db, user=user, request_id=request_id)
```
Recommended surface (Claude's discretion): `GET/POST /api/v1/friend-requests/`, `POST /api/v1/friend-requests/{id}/accept`, `DELETE /api/v1/friend-requests/{id}` (decline by recipient, cancel by sender; same delete), `DELETE /api/v1/friends/{user_id}`, `GET/POST /api/v1/user-bans/`, `DELETE /api/v1/user-bans/{banned_id}`. Register three `include_router` lines with prefixes once [VERIFIED: backend/app/api/v1/api.py:6-8 pattern `api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])`]. No friends list endpoint (Pattern 8). The lists are unpaged plain `list[...]` per D-08.

### Client event patches
```ts
// Source: TanStack Query setQueryData pattern; key names are this research's recommendation
function onFriendRequestDeleted(queryClient: QueryClient, id: number) {
  queryClient.setQueryData<FriendRequest[]>(["friend-requests"], (rows) => rows?.filter((r) => r.id !== id));
}

function onFriendshipDeleted(queryClient: QueryClient, chatId: number) {
  queryClient.setQueryData<ChatListRow[]>(CHAT_LIST_KEY, (rows) =>
    rows?.map((row) => (row.chat_id === chatId ? { ...row, can_post: false } : row)),
  );
}
```
`CHAT_LIST_KEY` and `ChatListRow` are Phase 2's [ASSUMED names].

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `status` column on friend requests (ARCHITECTURE sketch) | Row exists only while pending (D-01) | This phase's discussion | No partial index, no status filters |
| Startup `on_startup` hooks | `lifespan` (Starlette 1.x) | Starlette 1.0 | Presence-live set loads in `core/lifespan.py` |
| `orm_mode` | `ConfigDict(from_attributes=True)` | Pydantic v2 | Rule file |

## Locked Decisions Contradicted by Evidence

Not a behaviour conflict, but a wording conflict the planner must resolve the same way Phase 2 does:

- **D-40** says "The route runs the write step, commits once, then runs that work." The rule file's layer table says the endpoint layer must not commit: "| `app/api/v1/endpoints/<plural>.py` | Route, query/path validation, `current_user` dependency, response assembly | Business logic, any DB query, `commit` |" and the service owns "the transaction (`commit`), publish after commit". Phase 2 D-51 uses the same "route" wording. Reading that satisfies both: "the route" means the route-facing service method (Pattern 3 `ban` wrapper) that the endpoint calls; the endpoint itself never commits. The write steps stay callable from the Phase 8 seed and capacity setup. Behaviour is exactly as D-40 states.

No other locked decision is contradicted by what was probed. D-01 (no status column), D-02 (crossing request 409 from the pair key), S-40 (derived frozen state, canonical pairs, directed bans) and Phase 8 D-07/D-08 (cascades) were all exercised on postgres 18.7 and hold.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 2 names the chat models `Chat`/`ChatMember` and `chats.kind` allows `'dm'` (rests on Phase 2 S-01) | Pattern 1, 5 | Migration must widen the CHECK; names differ |
| A2 | Phase 2 hub exposes publish to `user:{id}` and an idempotent "subscribe all live sockets of user to chat" (rests on Phase 2 D-44, D-51) | Pattern 3, 4 | Re-friend double-subscribes or needs a new hub method |
| A3 | Phase 2 defines an after-commit work type and runner that logs failures (rests on Phase 2 D-51) | Pattern 3 | Phase 7 defines its own; risk of two shapes (K010) |
| A4 | Phase 4's audience function and snapshot can ask the Pattern 7 friend-and-no-ban predicate on the transition path; status wire enum name (rests on Phase 4 S-30, D-08 and this phase's D-31) | Pattern 7, events | Presence leaks to ex-friends |
| A5 | Phase 6 username helper is `UserRepository.get_by_username` plus one service helper raising 404 (rests on Phase 6 D-25, D-26); Phase 1 code has only `get_by_email` [VERIFIED: backend/app/repositories/user.py:13] | Pattern 3 | Helper must be added here if Phase 6 slips |
| A6 | Phase 6 `room_invitations(chat_id, invitee_id, inviter_id, created_at)` with key `(chat_id, invitee_id)` (rests on Phase 6 S-38, D-21) | Ban step | Ban's invitation delete query changes |
| A7 | Phase 2 chat list carries per-chat `kind` and unread and can be extended with `partner_id`, `partner`, `can_post` (rests on Phase 2 D-18, D-42; Phase 4 S-31) | Pattern 5, 8 | Sidebar needs a second request (K032 breach) |
| A8 | `radix-ui@1.8.1` is installed by Phase 2 (rests on Phase 2 D-12, D-36) | Stack | Phase 7 adds it, with the legitimacy gate |
| A9 | Opening a Radix Dialog from inside DropdownMenu content can leave focus/pointer-events stuck | Pattern 10 | Minor UI bug; avoided by rendering dialogs outside the menu |
| A10 | `select(func.pg_advisory_xact_lock(a, b))` runs on the async psycopg session without type errors | Pattern 2 | Use `text("SELECT pg_advisory_xact_lock(:a, :b)")` with bound params |
| A11 | Advisory xact locks are re-entrant per session and freed by the test fixture's outer rollback | Pattern 2 | Tests deadlock; fix by committing fixtures or separate connections |
| A12 | Phases 3 and 5 route edit, delete, upload and typing through the one `can_post` (rests on Phase 3 D-26, S-24; Phase 5 D-24) | Pattern 6 | Extra dm checks needed at those call sites |
| A13 | `FOR UPDATE` on `users` would block FK inserts (alternative rejected) | Alternatives | None for the recommendation |
| A14 | Disproved, kept for numbering: Alembic 1.20.1 autogenerate compares expression indexes on PostgreSQL (see Alternatives) | Alternatives | None |
| A15 | Phase 2/4 tests live in a `tests/test_policy.py` module mirroring `app/policy.py` | Validation | File name only |
| A16 | The "Ban by username" path also confirms in the D-35 AlertDialog, since D-35 says "Ban ... confirm" without limiting the entry point | UI | One extra or missing modal on one path |

## Open Questions (RESOLVED)

1. **D-27 confirmation (rooms unaffected by a user ban).** Locked; listed under Decisions awaiting user confirmation. Recommendation: proceed as written.
   RESOLVED: D-27 stays as written (a user ban does not touch rooms; plan 07 tests it). The orchestrator flags it to the user in the planning report.
2. **Refusal text when the banner accepts an invitation from the user they banned (D-29).** The ban deletes those invitations under the same transaction, so this only happens if an invite raced the ban. CONTEXT.md gives no text. Recommendation: 403 "You cannot accept this invitation"; confirm or reuse a Phase 6 text.
   RESOLVED: 403 "You cannot accept this invitation", checked before any write (plan 06 Task 2).
3. **Texts for paths the UI never offers:** request text over 500 characters (client stops it; recommend "Message must be at most 500 characters"), remove-friend on a non-friend (recommend 404 "Friend not found"), accept/decline/cancel of a request that is gone or not the user's (recommend 404 "Friend request not found"), unban of a user not banned (recommend 404 "Ban not found"). K017: confirm wording before it ships; behaviour (status codes) follows the rule file.
   RESOLVED: request text over 500 characters 422 "Message is too long (max 500 characters)" and a NUL character 422 "Message cannot contain NUL characters" (plan 01, the Phase 2 message wording); accept, decline or cancel of a gone or foreign request 404 "This friend request no longer exists" (plans 01 and 03, mirroring Phase 6 "This invitation no longer exists"); remove friend on a non-friend 404 "This user is not your friend" (plan 06); unban of a user not banned 404 "This user is not banned" (plan 08). The user delegated these choices to the advisor (07-CONTEXT.md, mode autonomous).
4. **Accept response:** 204 recommended (events carry the data; the endpoint creates no resource the client fetches). If the planner prefers 201 with the friendship object for the acting tab, the D-38 `friendship.created` payload is the body.
   RESOLVED: 204 with no body (plan 03); both tabs learn the friendship from `friendship.created`.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | testcontainers Postgres for backend tests, probes | ✓ | 29.8.2 | — |
| `postgres:18-alpine` image | tests (`PostgresContainer("postgres:18-alpine", driver="psycopg")` [VERIFIED: backend/tests/conftest.py:46]) | ✓ (cached, 18.7) | 18.7 | — |
| uv | backend deps/tests | ✓ | 0.11.21 (Dockerfile pins 0.13.10 inside the image) | — |
| Node / npm | frontend tests/build | ✓ | v26.12.0 / 11.20.0 (image uses Node 24) | — |
| Phase 2 to 6 code (chats, hub, policy, presence, attachments, invitations) | everything in this phase | ✗ (not built) | — | None: phase order is fixed; plan against the contracts and the Assumptions Log |

**Missing dependencies with no fallback:** Phases 2 to 6 must be built first (roadmap order).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (throwaway `postgres:18-alpine`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1 |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]` (`asyncio_mode = "auto"`); `frontend/vite.config.ts` `test` block |
| Quick run command | `uv --directory backend run pytest -x -q tests/test_services/test_contact.py tests/test_api/test_friend_requests.py tests/test_api/test_user_bans.py tests/test_api/test_dialogs.py` ; `npm --prefix frontend test -- src/pages/ContactsPage.test.tsx` |
| Full suite command | `uv --directory backend run pytest -q && uv --directory backend run ruff check . && uv --directory backend run mypy app && npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FRND-02 | Send by username: 201; text trimmed, blank -> null, >500 and NUL -> 422; self 422; unknown 404; ban either way 403; friends 409; pending-from-me 409; crossing 409 with D-02 text | API | `uv --directory backend run pytest -x -q tests/test_api/test_friend_requests.py` | ❌ Wave 0 |
| FRND-03 | Member menu opens by Enter, "Send friend request" dialog posts to the same endpoint, own row has no trigger | component | `npm --prefix frontend test -- src/components/MemberMenu.test.tsx` | ❌ Wave 0 |
| FRND-04 | Accept creates friendship + dialog (2 members, role member), reuses the dialog on re-friend; decline/cancel delete; second claim 404; events to both | service + API | `uv --directory backend run pytest -x -q tests/test_services/test_contact.py -k accept` | ❌ Wave 0 |
| FRND-01 | Chat list returns dm rows with partner and `can_post`; Friends block and CONTACTS read them; presence glyph from `partner.status` | repo + component | `uv --directory backend run pytest -x -q tests/test_repositories/test_friendship.py` ; `npm --prefix frontend test -- src/pages/ContactsPage.test.tsx` | ❌ Wave 0 |
| FRND-05 | Remove friend: friendship gone, dialog kept, `friendship.deleted` to both, dialog read-only | API | `uv --directory backend run pytest -x -q tests/test_api/test_friends.py` | ❌ Wave 0 |
| FRND-06 | Ban transaction: ban row, friendship, both requests, banned->banner invitations deleted; events per D-38 (none ban-named to the banned user); 409 duplicate; 422 self | service | `uv --directory backend run pytest -x -q tests/test_services/test_contact.py -k ban` | ❌ Wave 0 |
| FRND-06 | Pair lock: ban blocks while an uncommitted accept holds the lock and ends with no friendship (fails if the lock is removed, K020) | concurrency (two real connections) | `uv --directory backend run pytest -x -q tests/test_services/test_contact_concurrency.py` | ❌ Wave 0 |
| FRND-06 | Invitation policy: banned user cannot invite the banner (403 "You cannot invite this user"); banner can invite the banned user | policy | `uv --directory backend run pytest -x -q tests/test_policy.py -k invit` | ❌ Wave 0 (A15) |
| FRND-07 / FRND-09 | Frozen dialog: send, edit, delete, upload -> 403 "This conversation is read-only"; typing not relayed; history and download still 200 for both | API + WS | `uv --directory backend run pytest -x -q tests/test_api/test_dialogs.py` | ❌ Wave 0 |
| FRND-08 | Unban removes only the ban; dialog stays read-only; `user_ban.deleted` to banner only | API | `uv --directory backend run pytest -x -q tests/test_api/test_user_bans.py` | ❌ Wave 0 |
| MSG-02 | Every room-only route refuses a dm chat id (join, leave, invite, manage, moderation, settings, delete); third user cannot read or download | API | `uv --directory backend run pytest -x -q tests/test_api/test_dialogs.py -k room_only` | ❌ Wave 0 |
| NOTF-02 | CONTACTS/PAST DIALOGS rows show "(N)" from the chat-list unread; PAST DIALOGS only when non-empty; alphabetical; Search filters both | component | `npm --prefix frontend test -- src/components/Sidebar.test.tsx` | ❌ Wave 0 (Phase 2 file extended) |
| D-26 | Live freeze: notice replaces composer, draft discarded, edit chip cancelled, "⋯" hidden | component | `npm --prefix frontend test -- src/components/Composer.test.tsx` | ❌ Wave 0 (Phase 2 file extended) |
| K029 | Dialog listing plan: no Seq Scan on `chat_members`, estimates within 10x | manual EXPLAIN on demo data | skill "Query plan check" in the backend container after the Phase 8 seed | manual |

### Sampling Rate
- **Per task commit:** the task's own quick command above (backend tasks also `ruff check` and `mypy app`).
- **Per wave merge:** `uv --directory backend run pytest -q` and `npm --prefix frontend test`.
- **Phase gate:** full suite green before `/gsd-verify-work`; then a two-browser click-through (accept, chat, ban, read-only on both sides, unban, re-friend) as human UAT.

### Wave 0 Gaps
- [ ] `backend/tests/test_services/test_contact.py` — request, accept, remove, ban, unban rules and after-commit work lists (hub patched)
- [ ] `backend/tests/test_services/test_contact_concurrency.py` + a fixture that opens two independent connections from `db_engine` and cleans committed rows afterwards (the savepoint `db` fixture cannot show concurrency)
- [ ] `backend/tests/test_api/test_friend_requests.py`, `test_friends.py`, `test_user_bans.py`, `test_dialogs.py`
- [ ] `backend/tests/test_repositories/test_friendship.py` — dialog listing incl. deleted partner (null) and frozen rows
- [ ] Policy cases added to Phase 2's policy test module (A15)
- [ ] A second signed-in user fixture: conftest has `user`, `client`, `signed_in_client`, `other_client` for one user only [VERIFIED: backend/tests/conftest.py fixtures]; add `bob` + `bob_client` (Phase 2 may already add one)
- [ ] `frontend/src/pages/ContactsPage.test.tsx`, `frontend/src/components/MemberMenu.test.tsx`
- [ ] Framework install: none

## Security Domain

### Applicable ASVS Categories (Level 1, `security_asvs_level: 1`)

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no (reuses Phase 1 session cookie) | `current_user` on every route |
| V3 Session Management | no new surface | Phase 1/2 |
| V4 Access Control | yes | `app/policy.py` for every decision; request/ban/friend ids scoped to the current user in the query (no IDOR); dialog access = membership of the two; room-only routes refuse dm chats |
| V5 Input Validation | yes | Pydantic: username pattern, text trim/500/NUL; ints for path ids |
| V6 Cryptography | no | — |
| V7 Error handling / logging | yes | Generic refusal texts that do not reveal a ban (D-30); after-commit failures logged, not surfaced |
| V8 Data protection | yes | Presence audience rule (D-31); no ban event to the banned user |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| IDOR: accept/decline someone else's request by id | Elevation | `DELETE ... WHERE id = :id AND (recipient_id = :me)` for accept, `AND :me IN (sender_id, recipient_id)` for delete; 404 otherwise |
| Joining or reading a dialog as a third user | Information disclosure | Room-only policies refuse dm chats; download asks `can_read_chat` |
| Writing into a frozen dialog via edit/delete/upload/WS typing | Tampering | One `can_post` dm branch on every path |
| Inferring a ban from refusal texts or events | Information disclosure | Identical texts both directions; `user_ban.*` to banner only |
| Presence tracking by an ex-friend | Information disclosure | Presence-live set filters audience and snapshot |
| Race leaves friendship + ban | Tampering (integrity) | Pair advisory lock |
| Stored XSS via request text | Tampering | Plain-text rendering, React escaping, no `dangerouslySetInnerHTML` (stack rule) |
| Request spam | DoS (low) | One pending per pair (DB key); silent decline. No rate limit decided; not added (K006) |

## Sources

### Primary (HIGH confidence)
- PostgreSQL 18.7 probe container (`research-p07-pg`, removed): constraints, generated columns, `DELETE ... RETURNING` claim, `pg_advisory_xact_lock(integer, integer)`, accept-vs-ban race with and without the lock, EXPLAIN of three dialog-listing shapes, NUL rejection
- SQLAlchemy 2.1.9 + Alembic 1.20.1 in a scratch uv environment: `Computed` DDL and autogenerate rendering
- npm registry: `radix-ui@1.8.1` dependency list; `@radix-ui/react-dropdown-menu@2.2.1` tarball `dist/index.mjs:77-87`
- Repository files read this session: `backend/app/models/user.py`, `repositories/base.py`, `repositories/user.py`, `services/auth.py`, `services/user.py`, `api/v1/api.py`, `api/dependencies.py`, `tests/conftest.py`, `pyproject.toml`, `frontend/package.json`, `src/App.tsx`, `src/components/AppLayout.tsx`, `src/pages/SessionsPage.tsx`, `src/api/client.ts`, `src/api/errors.ts`
- Contracts: `07-CONTEXT.md`, `02-` to `06-CONTEXT.md`, `08-CONTEXT.md`, `09-CONTEXT.md`, rule file, skill and templates, `requirements-v4.txt` §2.3, §2.5.1

### Secondary (MEDIUM confidence)
- `.planning/research/ARCHITECTURE.md` Patterns 6 and 8, Data Model Sketch, Key Data Flow 6; `PITFALLS.md` Pitfall 12
- PostgreSQL docs on advisory lock re-entrancy (training knowledge, not re-fetched)

### Tertiary (LOW confidence)
- Radix Dialog-inside-DropdownMenu focus issue (training knowledge)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new packages; pinned versions read from the repo; radix-ui contents checked on the registry
- Data model and locking: HIGH — every constraint and the race were executed on postgres 18.7
- Query shapes: HIGH on synthetic data; must be re-checked on demo data (K029)
- Integration with Phases 2 to 6: MEDIUM — contracts read, code not built (Assumptions A1 to A8, A12)
- Pitfalls: HIGH for 1, 2, 6, 10 (reproduced or read in source); MEDIUM for the rest

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (stable stack; re-check Assumptions when Phases 2 to 6 land)
