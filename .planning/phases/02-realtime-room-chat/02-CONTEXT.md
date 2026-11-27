# Phase 2: Realtime Room Chat - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Signed-in users get the classic main screen: the top menu, the rooms and contacts sidebar on the left with accordion compaction, messages in the centre, the composer at the bottom and the members panel on the right. Users create rooms with a unique name, a description and a visibility, and become the owner. They browse and search the public catalog, join unless banned and leave, except the owner. They send multiline UTF-8 messages of up to 3 KB. Online members get them within 3 seconds over one WebSocket per tab. Messages persist in Postgres across restarts. A user sees what was sent while they were offline, and after a reconnect sees every missed message exactly once. Logging out a session on the Sessions screen cuts that browser at once, including its socket. The phase covers ROOM-01, ROOM-02, ROOM-03, ROOM-04, ROOM-07, MSG-01, MSG-06, MSG-08, MSG-09, MSG-10, PERF-04, UI-02, UI-03, UI-08 and SESS-02.

The phase also fixes the conventions later phases extend: the WebSocket envelope and event catalog, the per-socket queue policy, the room ownership column, the room name rules, and the shared UI conventions (menu, sidebar, right panel, composer, message row, confirmation modal, classic look, lost-access landing).

Not in this phase: reply, edit, delete, typing indicator, infinite scroll-up and autoscroll rules (Phase 3); presence glyphs, AFK, unread badges, the tab-title count and the `activity` and `read` client messages (Phase 4); attachments, the emoji picker, Attach, paste and drag-and-drop (Phase 5); invitations, the Private Rooms surface, the Manage room dialog, admin, ban and remove actions, room settings edit and room delete (Phase 6); friends, the Contacts surface, personal dialogs and user bans (Phase 7); account deletion, demo data and the README (Phase 8); the site-admin menu entry and screens (Phase 10).

</domain>

<decisions>
## Implementation Decisions

### Realtime wire contract and slow-consumer policy
- **D-01:** Every WebSocket frame is one JSON object with a `type` field. Names are dotted resource plus past tense (`message.created`, `member.joined`). A payload resource sits under its own named key (`message`, `member`), never flattened beside `type`. No payload field may be named `type` at the top level. [MSG-09] [S-04] — **Reversibility:** costly — every later phase adds events in this shape and every frontend handler reads it.
- **D-02:** The Phase 2 server event catalog is four events. [MSG-09, ROOM-04, ROOM-07] [S-04]
  - `message.created` on `chat:{id}`: the full message as REST history returns it (`chat_id`, `seq`, `text`, `created_at`, `author_id` plus `author {id, username}`, `client_msg_id`).
  - `member.joined` on `chat:{id}`: `chat_id` and the full member row (`user_id`, `username`, `role`, `joined_at`). After commit, create and join subscribe every live socket of the user to `chat:{id}`, then publish `member.joined`. Room creation publishes it for the owner too. A tab that receives it for its own user id refetches its chat list, so the user's other tabs gain the room.
  - `member.left` on `chat:{id}`: `member {chat_id, user_id}` (D-48).
  - `membership.revoked` on `user:{id}`: `membership {chat_id}` (D-48). It drives the lost-access path in D-38. Phase 6 reuses it for ban, removal and room delete and adds the cause it needs for its wording.
- **D-03:** Events carry full objects, never bare ids, so no client resolves an id with a second request (K032). The one exception is a removal event, which carries only the ids that identify what is gone (D-48).
- **D-04:** The server events are one Pydantic discriminated union on `type`. It is added to the OpenAPI components by overriding `app.openapi`, so the existing `npm run gen:api` emits it into `frontend/src/api/schema.d.ts` with the REST types. If the override proves awkward, a route whose `responses` carry the union is the fallback. Both feed the same generator. No hand-written TS event types. The override is preferred over the dummy-route trick in `.claude/CLAUDE.md` so the API surface carries no fake route. [S-04]
- **D-05:** Phase 2 has no client-to-server messages. Liveness uses WebSocket protocol pings from uvicorn (`--ws-ping-interval` and `--ws-ping-timeout`, 20 s each by default), not JS timers. The server keeps reading the socket to notice disconnects. Unknown or malformed client frames are ignored and logged at debug level. `activity` and `read` are reserved names for Phase 4. The nginx `/ws` read timeout must stay above 20 s. [S-04]
- **D-06:** "Message queues on server" (Appendix A, Stage 1) means one bounded outbound queue per socket, size 256, drained by one writer task. Publish serializes an event once and puts it on each subscribed queue without waiting. A full queue closes that socket with code 1013. The client reconnects with backoff and resyncs (D-19). No event is dropped silently, and nothing waits on a slow socket. [MSG-09, MSG-10] [S-05]
- **D-07:** Close codes: 1013 means reconnect and resync; 4401 means the session is gone, do not reconnect (D-40). A close before `accept()` reaches the browser as 1006, so before reconnecting the client checks `GET /api/v1/users/me` and stops on 401. [S-04, S-23]

### Room creation, naming and ownership storage
- **D-08:** `rooms.owner_id` (NOT NULL) is the only record of ownership. `chat_members.role` is `admin` or `member`. The owner's member row has role `admin`. A composite foreign key `rooms(chat_id, owner_id)` to `chat_members(chat_id, user_id)` keeps the owner a member, so the database itself blocks the owner's leave. Phase 6 extends this foreign key with the role, pinned to `admin` on the `rooms` side, so the database also keeps the owner an admin (`06-CONTEXT.md` D-35, S-07). Ownership transfer is not built. [ROOM-01, ROOM-07] [S-09] — **Reversibility:** one-way — moving ownership to a role value needs a migration, and Phases 4, 6 and 8 read `owner_id`.
- **D-09:** A room name uses the username charset: `a-z`, `0-9`, `.`, `_`, `-`, 3 to 32 characters. The field lowercases input as the user types and the server lowercases it again. A CHECK on the format and a plain unique constraint make uniqueness case-insensitive. A duplicate answers 409 and the form shows "This room name is taken" under Name. Names display with a "#" prefix ("# engineering-room"). Phase 6 rename uses the same rules. [ROOM-01] [S-11] — **Reversibility:** costly — loosening later is a migration plus a Phase 9 mapping review; tightening would break existing names.
- **D-10:** The description is optional, single line, trimmed, at most 200 characters. The column is NOT NULL with an empty-string default and a CHECK on the length. This reads §2.4.2 as: every room has the description property, and its value may be empty. [ROOM-01] [S-11]
- **D-11:** Private is offered at creation. A private room starts with the owner as its only member, shows only in the owner's sidebar Private Rooms group and never in the catalog. `policy.can_join` refuses private rooms with 403 "This room can be joined only by invitation". Members arrive through Phase 6 invitations. No temporary direct-add path is built. [ROOM-01] [S-12]
- **D-12:** The sidebar's [Create room] button opens a Radix Dialog with Name, Description and Visibility (Public / Private radio, Public preselected). On success the user lands in the new room. [ROOM-01] [S-12]

### Public room catalog
- **D-13:** Catalog search is a case-insensitive substring match over name and description. It filters as the user types, debounced about 300 ms. The query is trimmed, at most 100 characters, and its `%` and `_` are escaped. An empty query means no filter. [ROOM-03] [S-13]
- **D-14:** The catalog is ordered by name, with id as tie-break. It uses `PaginatedResponse` with `skip`/`limit`, 50 rows per page, and a [Load more] button. Member counts and per-user flags are computed for the page's ids only, in one grouped query each (K029). [ROOM-02] [S-13]
- **D-15:** Each row shows name, description and member count. The count is every `chat_members` row including the owner, as of the fetch. It matches "Members (N)" in the right panel. The catalog is the same list for every user. Rooms the user already belongs to show [Open] instead of [Join]. [Join] adds the room to the sidebar and opens it. Counts do not update live while the catalog is open. [ROOM-02, ROOM-04] [S-13]
- **D-16:** A room the user is banned from stays in the catalog with a disabled [Join] and the text "You are banned from this room". The join API refuses with 403 and the same text. The row's banned flag comes from a batched form of the same policy check. Phase 2 reads `room_bans` but writes no bans. [ROOM-04] [S-13]

### History visibility and opening a chat
- **D-17:** Members read the full room history from the first message. This holds for new and rejoining members alike, and `policy.can_read_chat` is a plain membership check. Join and rejoin set `last_read_seq` to the chat's current `last_seq`, so a new member starts with nothing unread. [ROOM-04, MSG-08] [S-14]
- **D-18:** Every chat has its own URL, `/chats/:chatId`, for rooms now and dialogs in Phase 7. A reload keeps the open chat. Sign-in and `/` open the last open chat (stored in `localStorage` per user id) if the user can still read it, else the first room in the sidebar, else the Public Rooms catalog. A 403 or 404 when opening a chat lands on the Public Rooms catalog with the notice of D-38. [MSG-08] [S-60]
- **D-19:** Opening a chat loads the latest 50 messages, anchored at the bottom. A [Load older] button above the oldest loaded message fetches the previous 50 by `before_seq` until `has_more` is false, so every missed message is reachable. Phase 3 replaces the button with scroll-up paging on the same endpoint. While the socket is down, a thin "Reconnecting…" bar shows in the composer block (order in D-52), and the composer stays enabled because sends go over REST. On reconnect the open chat fetches `after_seq` pages until `has_more` is false and merges them by `seq`, dropping duplicates. No "new messages" marker is shown. The chat list refreshes too. [MSG-08, MSG-10] [S-60]

### Top menu, menu surfaces and classic look
- **D-20:** The top menu reads "ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out". Public Rooms and Sessions open routed pages in the centre column (`/public-rooms`, `/sessions`). The `/profile` page is reached through the Profile dropdown (D-21) and opens in the same column. The sidebar stays. The right panel shows only on chat routes. [UI-02, ROOM-02, SESS-02] [S-16]
- **D-21:** "Profile ▼" opens a Radix DropdownMenu. The trigger only opens it. The menu has a label with the username and the item "Change password", which goes to `/profile`. The `/profile` page holds the existing change-password form. The `/change-password` route and the Phase 1 header links are removed. Phase 8 adds a "Delete account" section to the `/profile` page only; the dropdown gains no item for it (`08-CONTEXT.md` D-01). Sign out stays a top-level item. [UI-02] [S-16]
- **D-22:** Private Rooms and Contacts are enabled links to placeholder routes `/private-rooms` and `/contacts`, each showing one line in the centre. Phases 6 and 7 may replace the placeholder route or retarget the entry (S-39, S-63). A future site-admin entry is a top-menu item "Admin" placed before Sign out and shown only to the site admin. Phase 10 adds it. [UI-02] [S-16]
- **D-23:** The look is dense and flat. System sans-serif at 14 px, 13 px for timestamps and member lists. White centre, light-grey side panels, 1 px gray-300 borders. One blue accent for links, primary buttons and the selected room. Square or `rounded-sm` buttons. No avatars, shadows, cards or bubbles. Status glyphs are ● ◐ ○ when Phase 4 adds them. The tokens are defined once in `frontend/src/index.css` with Tailwind v4 `@theme`. Radix primitives use the same classes. [UI-08] [S-22]

### Left sidebar
- **D-24:** The sidebar shows, in order: Search, ROOMS with the groups "Public Rooms" and "Private Rooms", CONTACTS, and [Create room]. [UI-02] [S-17]
- **D-25:** The two ROOMS groups are Radix Accordion sections (several may be open at once). With no room open, both are expanded. Entering a room leaves only the active room's group open. CONTACTS does not change. The user can reopen any group, and the next room entry compacts again. [UI-03] [S-17]
- **D-26:** The sidebar Search filters the user's own rooms by name, case-insensitively, on the client, as the user types. Phase 7 adds contacts to the same filter. While a query is active, every group with a match is forced open. It does not search the catalog. [UI-02] [S-17]
- **D-27:** Rooms in each group are in alphabetical order. The client keeps that order when it inserts a room after create or join. [UI-02] [S-17]
- **D-28:** Private Rooms lists the user's private rooms, or "No private rooms" when empty. CONTACTS shows "No contacts yet" until Phase 7. The space after a room name stays free for the Phase 4 unread count in parentheses. [UI-02, ROOM-01] [S-17]

### Right members panel
- **D-29:** The right panel shows "Room info", "Public room" or "Private room", "Owner: <name>", "Admins" with a list, and "Members (N)" with a list. The description stays in the centre header under "# room-name". Phase 4 adds the status glyphs. Phase 6 adds [Invite user] and [Manage room]. [UI-02] [S-18]
- **D-30:** One members endpoint returns every member of a room (`user_id`, `username`, `role`, `joined_at`) from one query scoped by `chat_id` and joined to users. It is a bounded collection of at most about 1000 rows, not a paginated endpoint; this deliberately departs from the offset-list rule, because Phase 4 groups the whole set by presence. Its plan is EXPLAIN-checked on a 1000-member seed. The list renders virtualised (react-virtuoso). It is patched from `member.joined` and `member.left` and refetched after a reconnect. [UI-02] [S-18]
- **D-31:** Until Phase 4 decides the final order, each group is sorted alphabetically by username, case-insensitively, by one comparator on the client. The server applies no order to this list. [UI-02] [S-18]

### Composer and message row
- **D-32:** Enter sends. Shift+Enter inserts a newline. [Send] sends. Enter during IME composition does not send. The placeholder reads "Enter to send, Shift+Enter for a new line". [MSG-01] [S-19]
- **D-33:** The composer counts UTF-8 bytes. Past 90 % of 3,072 bytes a counter shows ("2,950 / 3,072 bytes"). Over the limit the counter turns red, [Send] is disabled and the text reads "Message is too long (max 3 KB)". Empty or whitespace-only input keeps [Send] disabled. The server refuses over-limit, blank and NUL-containing text with 422, and the over-limit refusal uses the same text. Phase 5 may accept blank text when an attachment is present. [MSG-01] [S-19]
- **D-34:** The sender's message shows at once in grey as "sending". It is replaced, not duplicated, when the 201 or the `message.created` event with the same `client_msg_id` arrives. A pending row sits after confirmed rows and never moves the `seq` cursor. A failed send keeps the row with a red "Not sent" and [Retry]. Retry resends the same `client_msg_id`. `messages` stores `client_msg_id` with a unique constraint on `(chat_id, author_id, client_msg_id)`, so a retry after a lost 201 cannot duplicate the message. Such a retry answers 409 (rule file Errors). The client then runs the `after_seq` resync of the open chat. The message comes back with its `client_msg_id` and replaces the pending row. The same match reconciles pending rows during any resync. [MSG-01, MSG-10] [S-19]
- **D-35:** A row reads "[HH:MM] Name: text". Time is 24-hour in the browser's time zone, with the full date and time as a hover title. The user's own rows say "You". Every row repeats the author; there is no grouping. A centred day separator ("— 27 Nov 2026 —") sits between days. A null author renders as "deleted user". Text renders plain with line breaks kept. [MSG-06, UI-08] [S-20]

### Leaving a room, lost access and session logout
- **D-36:** Actions that delete data or cut someone's access to a room or conversation confirm in a Radix AlertDialog. Its title names the action and object ("Leave #engineering-room?"). It has a named action button ([Leave room]) and [Cancel], with first focus on Cancel. On a failed request the dialog stays open and shows the error. Leave always confirms. Session logout and sign out do not confirm. [ROOM-07] [S-21]
- **D-37:** [Leave room] sits in the right panel's "Room info" block. For the owner it is not rendered, and the block shows "You own this room and cannot leave it." The server refuses an owner's leave through policy with 403 "The owner cannot leave the room". [ROOM-07] [S-09, S-21]
- **D-38:** When a user loses access to a room, the server commits, sends `membership.revoked` to `user:{id}`, unsubscribes the user's sockets from `chat:{id}` and publishes `member.left`. In every tab of that user the room drops from the sidebar and its cached data is removed. A tab that had the room open lands on the Public Rooms catalog with a short notice ("You left #engineering-room"; Phase 6 words its other causes). A tab that missed the event reaches the same landing through the chat-list refresh or a 403/404 on the chat. There the cause is unknown, so the notice reads "You no longer have access to this room". Leave is the first cause; ban, removal and room delete reuse this path. [ROOM-07] [S-36]
- **D-39:** The Sessions screen gets a [Log out] button on every row except the current one, which keeps its "Current session" mark. There is no confirmation. `DELETE /api/v1/sessions/{id}` ends only the caller's own sessions (404 otherwise), deletes the row, and after commit closes the session's sockets. The list refetches and the row disappears. [SESS-02] [S-23]
- **D-40:** A logged-out session's sockets close with code 4401. Every tab of that browser stops reconnecting and loads `/login?session=ended`, the path `frontend/src/api/client.ts` already takes on a REST 401. The login page shows its existing notice "Your session has ended. Sign in again." The full page load clears all cached data. [SESS-02] [S-23]
- **D-41:** Every path that ends a session closes that session's sockets after commit: Sessions-screen logout, Sign out, and the password reset that ends all sessions. [SESS-02]

### Added in cross-phase reconcile
- **D-42:** One room object carries a room's own fields everywhere: `chat_id`, `name`, `description`, `visibility`, `owner_id` and `owner {id, username}`. The chat list, the create response and Phase 6 `room.updated` carry it whole. Every member row the API returns (the members endpoint, `member.joined`, later member events) has a `role` of `owner`, `admin` or `member`. `owner` is computed in the same query where `user_id = rooms.owner_id`; the DB column stays `admin` or `member` (D-08). The owner counts as an admin, so the Admins group lists the owner too, as Appendix B shows. The right panel fills "Room info" from the chat list's room object and its groups from the members response, with no extra request (K032). [UI-02, ROOM-01] [S-09, S-18]
- **D-43:** A collapsed ROOMS group still lists, under its header, every room that has unread messages, each with its "(N)" after the name (NOTF-01). Rooms with nothing unread are hidden while the group is collapsed. In Phase 2, before unread counts exist, a collapsed group shows only its header. The rest of D-25 is unchanged. [UI-03] [S-17]
- **D-44:** The `/ws` handler registers the socket on `user:{id}` first, then reads the user's memberships, subscribes the socket to each `chat:{id}`, and only then calls `accept()`. Events queued before `accept()` go out once the writer task starts. So the browser's `open` event means every topic is subscribed. The `after_seq` resync of D-19, the chat-list refresh and Phase 4's presence snapshot start on `open`, and duplicates are dropped by `seq`. A join that commits during the handshake still reaches the socket, because its after-commit subscribe walks the user's registered sockets. [MSG-10] [S-02, S-03]
- **D-45:** The reconnect hook waits with exponential backoff and jitter, but skips the wait and retries at once on the window `online` event and when the tab becomes visible. Every retry still runs the D-07 check and stops on 401. [MSG-10] [S-02, S-03]
- **D-46:** `messages.client_msg_id` is nullable in the database. The REST send schema requires it. Messages the server creates without a browser, such as the Phase 8 seed and Phase 10 bridge messages, store NULL, and their events and history rows carry `client_msg_id: null`. Postgres treats NULLs as distinct, so the unique constraint of D-34 never fires on them. [MSG-01, MSG-10] [S-02]
- **D-47:** Phase 2's migrations create `room_bans((chat_id, user_id) PK, banned_by, created_at)`, because the join refusal and the catalog flag of D-16 read it. `chat_id` references `rooms(chat_id)` ON DELETE CASCADE. `user_id` references `users` ON DELETE CASCADE, so bans of a deleted user go with that user. `banned_by` is nullable and references `users` ON DELETE SET NULL, so a ban outlives the account that issued it (`08-CONTEXT.md` D-05). `created_at` defaults to now. Phase 6 writes the rows. [ROOM-04] [S-10, S-45]
- **D-48:** A removal event (`*.left`, `*.deleted`, `membership.revoked`) names something that is gone or no longer visible. It carries only the ids that identify it, nested under the resource key, never beside `type`. The client already holds the object, so it needs no second request. The Phase 2 shapes are `{"type": "member.left", "member": {"chat_id", "user_id"}}` and `{"type": "membership.revoked", "membership": {"chat_id"}}`. Phase 6 adds `cause` inside `membership`. `member.joined` is `{"type": "member.joined", "member": {"chat_id", "user_id", "username", "role", "joined_at"}}`. Phase 3 `message.deleted`, Phase 6 `invitation.deleted`, Phase 7 `friend_request.deleted`, `friendship.deleted` and `user_ban.deleted` (`{"user_ban": {"banned_id"}}`), and Phase 8 `user.deleted` take the same form. [MSG-09, ROOM-07] [S-04]
- **D-49:** Client-to-server messages form a second Pydantic discriminated union on `type`, separate from the server-event union. Their names are bare nouns or verbs (`activity`, `read`, `typing`), never dotted, so the name alone shows the direction. The `app.openapi` override of D-04 adds this union to the OpenAPI components too, so the generated TS types cover both directions. The `/ws` handler parses incoming frames with it and ignores frames that fail (D-05). Phase 3 adds `typing` and Phase 4 adds `activity` and `read` to this union, not to the server-event union. [MSG-09] [S-04]
- **D-50:** In D-36, "delete data" means sent messages and their files, rooms, friendships and accounts. "Cut access" means leave, removal, room ban and user ban. These act at once with no confirmation: answering or withdrawing a pending invitation or friend request (Accept, Decline, Cancel request), lifting a ban (Unban), role changes (Make admin, Remove admin) and discarding an unsent upload. [UI-07] [S-21]
- **D-51:** Room create and join each have two parts, as Phase 6 D-36 has for room delete. A write step flushes in the caller's transaction, never commits, and returns its after-commit work: subscribe the user's live sockets to `chat:{id}` and publish `member.joined` (D-02). Phase 9 adds MUC creation for a public room to the create step's after-commit work. The route runs the write step, commits once, then runs the after-commit work. The Phase 8 seed runs the write steps in its own transaction and the after-commit work after its commit. A failure in after-commit work logs a warning and never fails the request; the client catches up through resync (D-19). [ROOM-01, ROOM-04] [S-03, S-47]
- **D-52:** Under the message list sits one composer block, outside the scrolling list. Top to bottom it holds: the Phase 3 typing line (`03-CONTEXT.md` D-24), the "Reconnecting…" bar while the socket is down (D-19), the Phase 5 pending attachment chip with its comment input (`05-CONTEXT.md` D-15), and the composer bar. The Phase 3 "New messages (N) ↓" pill is not in the block; it floats over the bottom edge of the message list, above the typing line (`03-CONTEXT.md` D-33). In a read-only dialog the Phase 7 notice line takes the composer bar's place (`07-CONTEXT.md` D-24). In Phase 2 the block holds only the bar and, when shown, the "Reconnecting…" bar. [UI-02, MSG-10] [S-19, S-60]

### Carried forward (locked before this discussion)
- chats(id, kind room|dm, last_seq); rooms(chat_id PK, name unique, description, visibility; ownership storage per S-09); chat_members((chat_id,user_id) PK, role, joined_at, last_read_seq); dm_pairs(user_low,user_high) unique -> chat_id; messages((chat_id,seq) unique, author_id nullable ON DELETE SET NULL, text, created_at, edited_at); one message route family serves rooms and dialogs; policy differs only in the moderation branch. Phase 2 builds the room side. [S-01] (`.planning/research/ARCHITECTURE.md` Pattern 6 and Data Model Sketch)
- `seq` is allocated under the chat row lock. History pages by keyset (`before_seq`, `limit`, page shape `{items, has_more}`), resync by `after_seq`; never OFFSET. No server replay buffer. `client_msg_id` is echoed. Publish only after commit. [S-02] (`.claude/rules/fastapi-service-architecture.md` Responses and pagination; `.claude/skills/building-fastapi-services/templates.md`)
- REST carries commands; the WebSocket carries server events. Cookie auth and an `Origin` check run before `accept()`. The server subscribes each socket to `user:{id}` and `chat:{id}` from DB membership; clients never choose topics. The hub updates after commit in the service that changes membership or sessions. One uvicorn worker, one socket per tab. [S-03] (rule file Auth; ARCHITECTURE Patterns 1, 4, 7)
- Every access decision is a function in `app/policy.py`; an inline check is a bug. [S-06] (rule file Auth)
- Phase 2 ships its own DB invariants: membership key, the owner column of D-08, the name rules of D-09, the description and message length CHECKs. [S-07] (`.planning/STATE.md` Blockers)
- Message text is at most 3072 UTF-8 bytes, enforced in the schema and by a CHECK on `octet_length`. [S-08] (REQUIREMENTS MSG-01)
- `room_bans((chat_id, user_id) PK, banned_by, created_at)`; join asks policy, which reads it. [S-10] (ARCHITECTURE Data Model Sketch)
- Layout follows the wireframe: top menu, rooms and contacts on the left, messages in the centre, composer at the bottom, members on the right. [S-15] (`.planning/PROJECT.md` Key Decisions)
- PERF-04: messages are committed before publish, and the `db` service mounts the named volume `db-data` at `/var/lib/postgresql`, so stop and start keep them. (`docker-compose.yml`)
- No Redis, RabbitMQ, Celery or extra workers; the hub lives in process memory. (`.planning/PROJECT.md` Key Decisions; rule file)
- Messages render as plain text; no markdown, no `dangerouslySetInnerHTML`. (REQUIREMENTS Out of Scope; `.claude/CLAUDE.md` Web Stack Patterns)
- Roles are exactly owner, admin and member; one owner per room; the owner is always an admin and cannot leave. (REQUIREMENTS ROOM-01, ROOM-07, MOD-01)
- Session rows behind an opaque cookie; the Sessions screen lists browser label, IP, sign-in time, expiry and a "Current session" mark. A wrong current password answers 403, not 401. (`01-CONTEXT.md` D-05, D-06; `.planning/STATE.md`)
- A deleted user's messages stay with a null author shown as "deleted user". [S-44] (`.planning/PROJECT.md` Key Decisions; REQUIREMENTS AUTH-11)
- Pinned frontend libraries: radix-ui, react-virtuoso, zustand, TanStack Query, Tailwind. Only TanStack Query and Tailwind are installed today. (`.claude/CLAUDE.md` Supporting Libraries)
- Typing indicator, tab-title unread count and drag-and-drop upload belong to Phases 3, 4 and 5. (`.planning/PROJECT.md` Key Decisions)

### Aligned with phases discussed in parallel
- Phase 6 decided: the "Private Rooms" entry opens `/private-rooms` and replaces the Phase 2 placeholder. The page has a "Pending invitations" section (rows "#core-team, invited by alice, 2026-11-27 14:05 [Accept] [Decline]", or "No pending invitations") and a "Your private rooms" section ([Open], or "No private rooms"). The menu label reads "Private Rooms (N)" while invitations are pending, and the sidebar Private Rooms group shows no invitation count. Invitations arrive live through `invitation.created` and `invitation.deleted` on `user:{id}`, never expire and are declined without confirmation. [Invite user] shows only on private rooms. [S-39] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-18 to D-24). This phase builds on it: a replaceable `/private-rooms` placeholder route, a menu entry whose label can carry a count, and a sidebar Private Rooms group whose "(N)" slot stays for unread counts only.
- Phase 7 decided: the "Contacts" entry opens a routed `/contacts` page in the centre column and replaces the Phase 2 placeholder. The sidebar stays and there is no right panel. The page has unpaged blocks in order: "Add friend by username" form, "Friends", "Incoming requests", "Outgoing requests", "Banned users", each with an empty line ("No friends yet" and so on), all updating live. The menu label reads "Contacts (N)" while N incoming requests are pending. [S-63] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-07 to D-12). This phase builds on it: a replaceable `/contacts` placeholder route on the same routed-page convention as `/public-rooms` (D-20), and the sidebar CONTACTS section with its "No contacts yet" empty state.
- Phase 4 decided: inside the Admins and Members groups, rows are ordered online, then AFK, then offline, then by username ascending; before presence exists the order is username ascending only. The right panel re-sorts at once on every presence change, keyed by user id. The Phase 6 Manage room Members tab orders by role, then status, then username, and keeps its order until reopened or searched again. [S-64] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-12 to D-14). This phase builds on it: the interim order of D-31 (username ascending, no live re-sort) is the Phase 4 order without the status key, and rows are keyed by user id.
- Phase 8 decided: `room_bans.banned_by` is nullable with ON DELETE SET NULL, and `room_bans.user_id` is ON DELETE CASCADE, declared by the migration that creates the table. The Banned users list shows "deleted user" for a null banner. [S-45] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-05). This phase builds on it: its migrations create `room_bans` with these clauses (D-47).
- Phase 8 decided: the seed creates `general` and its memberships with the write steps of the Phase 2 room create and join services, inside its one transaction. After commit it runs the room-create after-commit step, where Phase 9 creates the room's MUC. [S-47] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-37). This phase builds on it: create and join split into a write step and after-commit work (D-51).

### Claude's Discretion
- Exact route paths for room endpoints (`/rooms`, `/chats/{id}/messages`, members, join, leave) within the one message route family.
- Hub internals: data structures, idempotent close, removal from all topics, graceful close on shutdown.
- Reconnect backoff timings and jitter in the client WebSocket hook.
- Whether a socket whose session expires while open is closed at expiry or at its next reconnect.
- The placeholder line for `/private-rooms` and `/contacts`, the empty catalog and empty search texts, and the notice style on the catalog.
- Where zustand holds WebSocket-driven state versus the TanStack Query cache.
- The react-virtuoso props for bottom anchoring; their names are unverified (`.claude/CLAUDE.md`).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.2.4 (log out selected sessions), §2.4.1-2.4.5 and §2.4.8 (rooms, catalog, join and leave, lost access), §2.5.1, §2.5.2 and §2.5.6 (chat model, 3 KB, offline delivery), §3.1-3.3 (scale, 3 s, persistence), §4.1-4.3 (layout, accordion, composer), §5, Appendix A (Stage 1 "Message queues on server") and Appendix B (main screen wireframe and its labels)
- `.planning/REQUIREMENTS.md` — ROOM-01 to ROOM-04, ROOM-07, MSG-01, MSG-06, MSG-08 to MSG-10, PERF-04, UI-02, UI-03, UI-08, SESS-02, and the Out of Scope table
- `.planning/ROADMAP.md` — Phase 2 goal and five success criteria; Phases 3, 4, 6, 7 and 8 for what is excluded; Phase 8 SC1 (Profile page)
- `.planning/PROJECT.md` — Key Decisions (wireframe layout, in-process hub, rule file wins over research, deleted-user messages)
- `.planning/STATE.md` — Blockers (message queues; invariants per phase) and Phase 01 decisions

### Decisions of other phases
- `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` — D-12 to D-14: member order inside right-panel groups and the interim order before presence (S-64)
- `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` — D-18 to D-24: what the Private Rooms entry opens, pending invitations and the "Private Rooms (N)" label (S-39)
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — D-07 to D-12: what the Contacts entry opens and the "Contacts (N)" label (S-63)
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — D-01: "Delete account" lives on `/profile` only; D-05: FK delete clauses of `room_bans` (S-45); D-37: the seed runs the create and join write steps in its own transaction (S-47)
- `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` — D-24: typing line at the top of the composer block; D-33: "New messages" pill over the list (D-52)
- `.planning/phases/05-attachments/05-CONTEXT.md` — D-15: pending attachment chip in the composer block (D-52)
- `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` — D-35: the owner-admin constraint built on the D-08 foreign key
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — D-24: read-only notice in place of the composer bar (D-52)

### Prior phase
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — D-05 and D-06 (session rows, Sessions screen columns), D-07 (lowercasing pattern)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers and `app/realtime/`, Responses and pagination, Errors, ORM invariants, query cost, Auth (policy module, hub update after commit, WebSocket cookie and Origin)
- `.claude/skills/building-fastapi-services/SKILL.md` — templates and checklists for entity, migration, policy, lifespan worker, tests and EXPLAIN checks
- `.claude/skills/building-fastapi-services/templates.md` — commit-then-publish snippet with the `{"type": "message.created", "message": ...}` shape; history page shape
- `AGENTS.md` — K029, K032, K035, K011
- `.claude/CLAUDE.md` — pinned stack, Web Stack Patterns (WebSocket auth, message body CHECK, rendering, reconnect hook)

### Research
- `.planning/research/ARCHITECTURE.md` — Patterns 1 to 7, Data Model Sketch, Key Data Flows, Frontend state management, Anti-Patterns 2, 3, 6, 9
- `.planning/research/PITFALLS.md` — Pitfalls 2, 5, 6, 7, 8, 9, 14, 20, 22, 25, 26, 27, 28, 33 and the UX Pitfalls table
- `.planning/research/FEATURES.md` — sections on rooms, messaging and layout, and Open Points
- `.planning/research/SUMMARY.md` — the realtime spine phase and Gaps to Address

### Existing code to extend
- `frontend/src/components/AppLayout.tsx` — Phase 1 header replaced by the top menu
- `frontend/src/pages/SessionsPage.tsx` — table that gains the [Log out] column
- `frontend/src/pages/ChangePasswordPage.tsx` — form that moves to `/profile`
- `frontend/src/api/client.ts` and `frontend/src/pages/LoginPage.tsx` — the `/login?session=ended` redirect and notice reused by D-40
- `backend/app/services/session.py` — gains logout by id plus socket close
- `frontend/nginx.conf` — needs a `/ws` location
- `docker-compose.yml` — `db-data` volume behind PERF-04

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/repositories/base.py` `BaseRepository`: base for the chat, room, member and message repositories (flush, never commit).
- `backend/app/schemas/pagination.py` `PaginatedResponse[T]`: the catalog envelope.
- `backend/app/api/dependencies.py` `current_session` / `current_user`: cookie-to-session lookup to reuse for the WebSocket handshake.
- `backend/app/services/session.py` `SessionService`: extend with logout by id and socket close.
- `frontend/src/api/client.ts` and `npm run gen:api`: typed REST client; the 401 redirect to `/login?session=ended`.
- `frontend/src/auth/useMe.ts` `useMe` / `dropOtherUsersData`: auth guard and cache cleanup on sign-out.
- `frontend/src/api/errors.ts` `errorMessage()`: maps 422 and other errors to text.
- `frontend/src/test-utils.tsx`: frontend test helpers.

### Established Patterns
- Invariants are named DB constraints: `backend/app/models/user.py` has a CHECK regex on the username and a named unique constraint. D-09 copies it for room names.
- Identifiers are lowercased in the field and again on the server (Phase 1 D-07).
- Errors: 401 only from `current_user`; 403 when policy says no; 404 not found; 409 from a caught `IntegrityError`; 422 for validation. The SPA signs out only on 401.
- Plain Tailwind utility classes, no component kit; routed pages inside `AppLayout`'s `<Outlet />`.
- TanStack Query for server state, with other users' query keys dropped on sign-out.

### Integration Points
- `frontend/src/App.tsx`: the authenticated route tree gains `/chats/:chatId`, `/public-rooms`, `/private-rooms`, `/contacts`, `/profile`; `/` becomes the landing redirect; `/change-password` and `HomePage` go.
- `backend/app/api/v1/api.py`: new routers for rooms and chat messages; `DELETE` on the existing `/sessions` router.
- `backend/app/main.py` and `backend/app/core/lifespan.py`: `/ws` route outside `/api/v1`, hub creation and socket close on shutdown, and the `app.openapi` override for the event union.
- `backend/app/realtime/` and `backend/app/policy.py`: new; neither exists yet.
- `backend/migrations/versions`: next migration is 0004, for chats, rooms, chat_members and messages; Phase 2's migrations also create `room_bans` (D-47).
- `frontend/nginx.conf`: add `location /ws` with `Upgrade`/`Connection` headers and a read timeout above 20 s.
- `frontend/package.json`: add the pinned `radix-ui`, `react-virtuoso` and `zustand`.

</code_context>

<specifics>
## Specific Ideas

- Top menu labels, in order: "ChatLogo", "Public Rooms", "Private Rooms", "Contacts", "Sessions", "Profile ▼", "Sign out".
- Sidebar labels: "Search", "ROOMS", "Public Rooms", "Private Rooms", "CONTACTS", "[Create room]"; empty states "No private rooms" and "No contacts yet".
- Right panel labels: "Room info", "Public room" / "Private room", "Owner: <name>", "Admins", "Members (N)"; owner line "You own this room and cannot leave it."
- Centre header: "# engineering-room" with the description under it in quotes.
- Message row: "[HH:MM] Name: text"; own rows "You"; day separator "— 27 Nov 2026 —"; null author "deleted user"; status "sending", "Not sent", [Retry]; "Reconnecting…" bar.
- Composer: [Send]; placeholder "Enter to send, Shift+Enter for a new line"; counter "2,950 / 3,072 bytes"; "Message is too long (max 3 KB)".
- Texts: "This room name is taken", "You are banned from this room", "This room can be joined only by invitation", "The owner cannot leave the room", "Leave #engineering-room?", [Leave room], [Cancel], "You left #engineering-room", "You no longer have access to this room", [Load older], "Your session has ended. Sign in again."
- Numbers: 3,072 bytes; 3 s delivery; queue of 256 frames; close codes 1013 and 4401; pings every 20 s; first load 50 messages; catalog pages of 50; search debounce about 300 ms, at most 100 characters; room name 3 to 32 characters; description at most 200 characters; members list up to 1000 rows.

</specifics>

<deferred>
## Deferred Ideas

- Ownership transfer between users: no source states it.
- "Jump to first unread" and an unread divider when opening a chat: v2 MSG-14.
- Search inside a room's messages: v2 MSG-12.
- A "new messages" jump-to-bottom pill and scroll anchoring rules: Phase 3 (UI-05).
- Live member counts in the open catalog: not required by ROOM-02; would need a catalog topic outside S-03.
- Desktop notifications for messages in unfocused chats: v2 NOTF-05.
- Rate limiting of message sends: no requirement names it; revisit in the Phase 8 capacity check.
- [Log out all other sessions] and multi-select logout: not required by SESS-02.
- A manual collapse toggle for the whole sidebar ("collapsable" in the wireframe): not required by UI-03.
- One README paragraph stating the D-06 reading of "Message queues on server": the README is a Phase 8 deliverable.

</deferred>

---

*Phase: 2-Realtime Room Chat*
*Context gathered: 2026-11-27*
