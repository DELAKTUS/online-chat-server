# Phase 7: Friends, User Bans and Personal Dialogs - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Users build a friend list and chat one to one with friends. A user sends a friend request by username or from a room's member list, with optional text. The recipient accepts or declines, and only acceptance makes them friends. Friends appear in the sidebar CONTACTS section with presence and an unread count. A user removes a friend, bans another user and lifts a ban they placed. Friends exchange personal messages in a two-person dialog that reuses the room message, history and attachment features, with no admins. A ban ends the friendship, blocks every contact path from the banned user and leaves the dialog visible to both but read-only. The phase also defines what the "Contacts" top-menu entry opens and builds the right-panel member menu that Phase 6 leaves to it. It covers FRND-01 to FRND-09, MSG-02 and NOTF-02.

Not in this phase: account deletion and what it does to friendships, requests, bans and dialogs (Phase 8, S-45); the demo pending friend request (Phase 8); Jabber enforcement of the friend and ban rules (Phase 9, XMPP-04); room moderation actions and the Manage room dialog (Phase 6, S-37); the pending-invitation inbox pattern (Phase 6, S-39); the username lookup and its enumeration policy (Phase 6, S-61); presence tracking and AFK detection (Phase 4, S-30, S-58); unread counter mechanics and the tab title (Phase 4, S-31); attachment upload, classification and storage (Phase 5); message reply, edit, delete and typing themselves (Phase 3).

</domain>

<decisions>
## Implementation Decisions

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

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.3.1 to §2.3.6 (friends, user-to-user ban, personal messaging rule), §2.5.1 (personal dialog model), §2.6 (attachment access for dialog participants), §2.7 and §4.4 (unread near contacts), §4.5 (admin modals), §5 (frozen history) and Appendix B (top menu "Contacts", sidebar CONTACTS rows, Manage Room "[Ban]", "[Unban]" and "Banned users")
- `.planning/REQUIREMENTS.md` — FRND-01 to FRND-09, MSG-02, NOTF-02; related PRES-01, XMPP-04, AUTH-11
- `.planning/ROADMAP.md` — Phase 7 goal and five success criteria; Phase 8 SC1 and SC3 and Phase 9 build on this phase
- `.planning/PROJECT.md` — Key Decisions (layout follows the wireframe; Jabber obeys friends-only and ban rules; "deleted user"; rule file wins)

### Prior phase decisions
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — username rules
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — D-01 to D-04 (event envelope), D-18 (`/chats/:chatId`), D-20 and D-22 (menu and `/contacts` placeholder), D-23 (look), D-24 to D-28 (sidebar), D-29 and D-30 (right panel, members endpoint), D-34 ("Not sent" row), D-36 (AlertDialog), D-38 (lost-access pattern), D-48 and D-49 (removal events, client messages), D-50 (actions without confirmation), D-51 (write step and after-commit work)

### Decisions of other phases
- `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` — reply chip, editing in the composer, message menu, typing relay, scroll-up loading and hard delete in dialogs (S-24 to S-29)
- `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` — presence marker (D-11) and unread count and tab title for dialogs (S-31)
- `.planning/phases/05-attachments/05-CONTEXT.md` — attachment classification, limits and one attachment per message in dialogs (S-33)
- `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` — member menu split (S-37), pending-item inbox pattern (S-39), username lookup and its 404 (S-61), invitation refusal text
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — account deletion cascades on friendships, requests, bans and `dm_pairs`, and the `user.deleted` event (S-45)
- `.planning/phases/09-jabber-client-access/09-CONTEXT.md` — roster as friend list and its after-commit push from the friend and ban services (D-11, D-22)

### Data model and flows
- `.planning/research/ARCHITECTURE.md` — Pattern 6 (one table family, `dm_pairs`), Pattern 8 (presence audience through chat membership), Data Model Sketch (`friendships`, `friend_requests`, `user_bans`, `dm_pairs`), Key Data Flow 6 (friend and user ban)
- `.planning/research/PITFALLS.md` — Pitfall 12 (friend, ban and dialog state machine), Pitfall 2 (authorization on every path)
- `.planning/research/FEATURES.md` — section C (contacts and friends)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers, `app/policy.py` as sole authority, Errors table, hub update after commit, query cost
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates for entities, migrations, policy checks and tests
- `AGENTS.md` — K027, K029, K032, K035
- `.claude/CLAUDE.md` — pinned stack, Radix primitives, plain-text rendering

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/repositories/base.py`: `BaseRepository` with flush-only create and remove, for the friendship, friend request and user ban repositories.
- `backend/app/api/dependencies.py`: `current_user` for every new route.
- `backend/app/api/v1/api.py`: router registration with the prefix set once.
- `backend/app/models/user.py`: the `User` model, foreign key target for friendships, requests and bans.
- `backend/app/services/user.py`: the service pattern to follow.
- `frontend/src/api/client.ts` and `frontend/src/api/schema.d.ts`: the typed openapi-fetch client generated from the backend.
- `frontend/src/pages/SessionsPage.tsx`: a list page with row actions on TanStack Query, the pattern for the Contacts page.

### Established Patterns
- Only Phase 1 code exists. Chats, messages, the hub, `app/policy.py`, the sidebar, the right panel and the room member menu come from Phases 2 to 6.
- Backend: endpoint, service, repository layers; module-level singleton repositories and services; `response_model` on every route; 204 for no-content actions.
- Frontend: one react-router route per page under the authenticated layout (`frontend/src/App.tsx`), the top menu in `frontend/src/components/AppLayout.tsx`, TanStack Query for server state, Tailwind classes.

### Integration Points
- `app/policy.py` (Phase 2): dialog `can_post`, friend request create and accept, room invitation create and accept; asked by message send, edit, delete, upload, typing, friend request and invitation services.
- Hub (Phase 2): subscribe both users' sockets to the dialog chat on acceptance; Phase 7 events on `user:{id}`.
- Presence audience (Phase 4): exclude a dialog chat while the pair are not friends or a ban stands (D-31).
- Room invitation service (Phase 6): ban check on create and accept; pending invitations from the banned user to the banner deleted in the ban transaction, with `invitation.deleted` (D-28, D-29).
- Right-panel member menu (built here, D-39): "Send friend request" and "Ban user" items.
- Sidebar (Phase 2): CONTACTS rows, the PAST DIALOGS group and the Search filter.
- Chat list endpoint (Phase 2 and 4): returns dialogs with partner id, username and the post flag (D-18).
- Right panel (Phase 2 and 4): the dialog variant (D-20).
- Composer (Phase 2): the read-only notice (D-24).
- Phase 9 roster push: runs in the after-commit work of D-40.

</code_context>

<specifics>
## Specific Ideas

- Top menu label "Contacts", shown as "Contacts (N)" while incoming requests are pending.
- Sidebar headings "CONTACTS" and "PAST DIALOGS". Rows "● alice", "◐ bob", "○ carol (2)", "dave (read-only)", "deleted user (read-only)". CONTACTS rows carry no status suffix; Friends rows, the dialog header and the dialog panel use the Phase 4 marker ("◐ bob (AFK)", "○ carol (offline)").
- Contacts page headings: "Friends", "Incoming requests", "Outgoing requests", "Banned users". Empty lines: "No friends yet", "No incoming requests", "No outgoing requests", "No banned users".
- Form labels: "Add friend by username", "Message (optional)", [Send request]; "Ban by username", [Ban user].
- Buttons: [Message], [Remove friend], [Ban user], [Accept], [Decline], [Cancel request], [Unban].
- Dialog title "Send friend request to bob".
- Messages: "Friend request sent to bob", "bob has already sent you a friend request", "You cannot add yourself", "You are already friends with bob", "A friend request to bob is already pending", "You cannot send a friend request to this user", "You cannot invite this user", "You cannot ban yourself", "You have already banned bob".
- Read-only notice: "This conversation is read-only. You can no longer send messages here." Server refusal detail: "This conversation is read-only".
- Dialog header "@bob", "@bob (read-only)"; right panel "Members (2)".
- Confirmations: "Ban bob?" and "Remove bob from friends?" with the texts in D-35.
- Numbers: request text at most 500 characters; one pending request per pair; about 50 contacts per user, so no paging.

</specifics>

<deferred>
## Deferred Ideas

- Messaging or "message requests" from non-friends: excluded by FRND-09.
- Muting or hiding a banned user's messages in shared rooms.
- A cooldown after a declined request, or request history.
- Contact nicknames, groups, favourites, friend suggestions, mutual friends.
- Read receipts or delivery ticks in dialogs.
- Mapping friend requests and bans to XMPP roster subscriptions and blocking (Phase 9, XMPP-04).
- Bridging web dialogs to Jabber chats (Phase 10).

</deferred>

---

*Phase: 07-friends-user-bans-and-personal-dialogs*
*Context gathered: 2026-11-27*
