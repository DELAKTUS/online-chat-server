# Phase 2: Realtime Room Chat - Research

**Researched:** 2026-11-27
**Domain:** FastAPI WebSocket hub + PostgreSQL chat model (rooms, members, messages, keyset history) + React classic-chat shell (Radix, react-virtuoso, TanStack Query, zustand)
**Confidence:** HIGH for the backend realtime and data mechanics (probed on the pinned images this session); MEDIUM for frontend wiring (library surfaces probed under jsdom, browser behaviour not run)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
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

### Deferred Ideas (OUT OF SCOPE)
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
</user_constraints>

## Summary

Phase 2 builds the realtime spine every later phase extends: the unified chat tables (`chats`, `rooms`, `chat_members`, `messages`, `room_bans`), the per-chat `seq` cursor, the in-process hub with one bounded queue per socket, the `/ws` endpoint, `app/policy.py`, and the classic three-column SPA shell. CONTEXT.md has already decided nearly every product and contract question (52 decisions), so this research answers the *mechanics*: what the pinned FastAPI 0.165.0 / Starlette 1.10.0 / uvicorn 0.54.0 / SQLAlchemy 2.1.9 / Postgres 18.7 stack actually does at each decision point, and where the obvious implementation breaks.

Every load-bearing backend behaviour was probed in throwaway containers built from the project's own `chat-backend` image (exact pinned versions): closing before `accept()` yields HTTP 403 (browser sees 1006); closing after accept delivers 4401 and 1013 to the client, including from another task; uvicorn's default WebSocket implementation (`websockets-sansio` via `auto`) honours `ws_ping_interval`/`ws_ping_timeout` (20 s each) and sends close 1012 to every socket on shutdown within 0.05 s, so no lifespan close code is needed; the `app.openapi` override with a Pydantic discriminated union produces a clean TS union through the existing openapi-typescript 7.13.0; the composite owner foreign key of D-08 blocks owner leave, cascades on chat delete, and accepts Phase 6's role-pinned extension; 50 concurrent sends through `UPDATE chats SET last_seq = last_seq + 1 RETURNING` give a gapless 1..50; and the K029 plans for members (1000 rows), history (10,500 messages), resync, catalog and chat list all run on indexes in under 3 ms.

The real risks are integration seams, not libraries: (1) the WebSocket Origin check must compare against the request Host, not `PUBLIC_URL`, or a reviewer who opens `127.0.0.1:8080` gets no realtime; (2) a membership change committing during a socket's handshake can leave a stale subscription unless subscribe/unsubscribe for one user are serialised; (3) a message committed while a chat's first page is in flight is lost unless the open-chat load ends with the `after_seq` catch-up; (4) the sign-out tab's own socket receives 4401 and must not bounce to the "session ended" page; (5) backend WebSocket tests cannot use Starlette's `TestClient` against the savepoint fixture, but a 30-line in-loop ASGI driver works (probed); (6) react-virtuoso renders zero rows under jsdom unless wrapped in `VirtuosoMockContext` and awaited (probed).

**Primary recommendation:** Build the backend first as one vertical slice (migration 0004 → models → policy → room/message/session services with two-part write steps → hub + `/ws`), proven with the in-loop ASGI WebSocket driver; then the frontend shell around a module-level socket singleton that patches TanStack Query caches, with every chat load ending in an `after_seq` catch-up.


## Decisions awaiting user confirmation

None. CONTEXT.md carries no decision marked "(advisor's reading; confirm if wrong: ...)" [VERIFIED: grep of .planning/phases/02-realtime-room-chat/02-CONTEXT.md for "advisor's reading" and "confirm if wrong" returned no lines]. The whole context was chosen in autonomous mode by the advisor (header line "**Mode:** autonomous. The advisor chose every option ..."), so every decision is locked as written.

## Locked Decisions Contradicted by Evidence

None. Every locked decision that rests on platform behaviour was probed and holds:

| Decision | What was checked | Result |
|----------|------------------|--------|
| D-04 | `app.openapi` override adding a Pydantic discriminated union, then openapi-typescript 7.13.0 | Emits `ServerEvent: components["schemas"]["MessageCreated"] \| components["schemas"]["MemberLeft"]` with literal `type` on each member [VERIFIED: probe in chat-backend image + frontend/node_modules/.bin/openapi-typescript] |
| D-05 | uvicorn 0.54.0 ping defaults and the implementation `--ws auto` picks | `cfg.ws=auto`, ping 20.0/20.0; `auto` resolves to `WebSocketsSansIOProtocol`, which schedules pings and fails the connection with 1011 on timeout [VERIFIED: probe + uvicorn source in image] |
| D-06, D-07 | close codes from server to browser client | close after accept → client sees 4401 / 1013 (also when called from another task); close before accept → HTTP 403 [VERIFIED: probe] |
| D-08 | composite FK `rooms(chat_id, owner_id) → chat_members(chat_id, user_id)` | owner leave fails with `fk_rooms_owner_member`; member leave succeeds; `DELETE FROM chats` cascades through rooms and members; Phase 6's role-pinned 3-column FK via a generated `owner_role` column blocks owner demotion and still cascades [VERIFIED: probe on postgres:18.7] |
| D-33, S-08 | `CHECK (octet_length(text) <= 3072)` and NUL | 768 emoji (3,072 bytes) accepted, 769 refused by the CHECK; NUL raises psycopg `DataError` before reaching Postgres [VERIFIED: probe] |
| D-34, D-46 | `UNIQUE (chat_id, author_id, client_msg_id)` with NULLs | duplicate non-null ids refused; two NULL ids accepted [VERIFIED: probe] |
| S-02 | seq allocation under the chat row lock | 50 concurrent transactions → seq 1..50 gapless, `last_seq` = 50 [VERIFIED: probe] |

Two places need a planning note but are not contradictions:

- **D-49 vs D-05.** D-49 makes client-to-server messages a second discriminated union; D-05 says Phase 2 has none. A union with zero members cannot be declared. Phase 2 therefore ships no `ClientMessage` type: the `/ws` receive loop reads and discards every frame (logging at debug), and the `app.openapi` override is written as a loop over a tuple of named unions so Phase 3 adds `("ClientMessage", ClientMessage)` in one line. A single-member union with `Field(discriminator="type")` works (probe: invalid tag gives `union_tag_invalid`), so Phase 3 can start with just `typing`.
- **D-04 "override app.openapi" under mypy.** The FastAPI docs pattern `app.openapi = custom_openapi` fails the project's mypy with `error: Cannot assign to a method  [method-assign]` [VERIFIED: `uv run --no-sync mypy --check-untyped-defs` on a scratch file with the backend venv], and K025 forbids `# type: ignore`. Override it as a method instead: `class ChatAPI(FastAPI): def openapi(self) -> dict[str, Any]: ...` in `main.py` (same file passed mypy). This is still "overriding `app.openapi`".
- **D-51 "the route runs the write step, commits once" vs the rule file "endpoint: forbidden commit".** Read "route" as the route-facing service method: `RoomService.create_room` calls `create_write_step`, commits, then runs the returned after-commit work; the endpoint only calls the service. The Phase 8 seed calls the write steps directly. Both rules hold.
- **Rule/skill "hub created in lifespan" vs the services that publish.** See Open Question 5: a module-level `hub` singleton (the codebase's service-singleton pattern) is what services, the Phase 8 seed and tests can import; nothing in Phase 2 needs a lifespan hook because uvicorn already closes sockets with 1012 on shutdown (probed).

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ROOM-01 | Create room with unique name, description, visibility; creator is owner | Pattern 4 (two-part create write step: chats → chat_members(admin) → rooms, order forced by the D-08 FK); name CHECK + `uq_rooms_name` → 409 by constraint name (Pitfall 9); D-09/D-10 schema rules |
| ROOM-02 | Catalog of public rooms with name, description, member count | Pattern 9 (one page query + one grouped count + one membership query + one batched ban query; plans in EXPLAIN table) |
| ROOM-03 | Catalog search by text | SQLAlchemy `icontains(q, autoescape=True)` emits `ILIKE ... ESCAPE '/'` (probed); `q: str = Query("", max_length=100)` |
| ROOM-04 | Join public room unless banned | Pattern 4 join write step with `SELECT ... FOR UPDATE` on the rooms row before `policy.can_join`; `last_read_seq = chats.last_seq` (D-17); 403 texts |
| ROOM-07 | Leave; owner cannot | Pattern 5; policy 403 "The owner cannot leave the room" first, D-08 FK as backstop (probed) |
| MSG-01 | Multiline UTF-8 + emoji, ≤ 3 KB | Schema byte check + DB CHECK (probed at 3,072/3,076 bytes); NUL and blank → 422; composer `TextEncoder` byte count (jsdom has it, probed) |
| MSG-06 | Persistent, chronological | per-chat `seq` ordering; keyset history (Pattern 8) |
| MSG-08 | Offline user sees messages on next open | Persistence + history on chat open; no queue table (ARCHITECTURE Key Data Flow 1) |
| MSG-09 | Delivered within 3 s | commit → `hub.publish` → per-socket queue → writer; in-process fan-out is one `put_nowait` per subscribed socket (one per open tab of each online member) |
| MSG-10 | After reconnect, every missed message exactly once | D-44 subscribe-before-accept; `after_seq` resync loop until `has_more` false; merge by `seq`; open-chat catch-up (Pitfall 3); 1013/1012/1006 → reconnect, 4401 → stop |
| PERF-04 | Messages survive restarts | commit before publish; named volume already mounted: `- db-data:/var/lib/postgresql` [VERIFIED: docker-compose.yml:9]; uvicorn runs with `--proxy-headers --forwarded-allow-ips='*'` and no `--workers` [VERIFIED: docker-compose.yml:23]; phase-gate stop/start check |
| UI-02 | Classic layout: top menu, left list, centre messages, bottom input, right members | Frontend structure section; Radix `DropdownMenu` (Profile), `Dialog` (Create room), `AlertDialog` (Leave), `Accordion` (sidebar) — all probed under jsdom |
| UI-03 | Room list compacts accordion-style | Radix `Accordion.Root type="multiple"` controlled by `value` (probed: closed item's content not in the DOM) |
| UI-08 | Classic look | Tailwind v4 `@theme` tokens in `frontend/src/index.css` (currently only `@import "tailwindcss";`) |
| SESS-02 | Log out selected sessions; access cut at once incl. sockets | `DELETE /api/v1/sessions/{id}` scoped by user; after commit `hub.close_session(id, 4401)`; same after sign-out and password reset (D-41) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

From `~/.claude/CLAUDE.md` (global rules), `AGENTS.md`, `.claude/CLAUDE.md` and `.claude/rules/fastapi-service-architecture.md` (the rule file wins over `.planning/research/`):

- **Comments (K016):** default zero comments; only a non-obvious "why", 1–2 lines; no phase/rule/ticket references in code; migrations get a one-line title docstring only.
- **Minimalism (K006–K008):** shortest working diff; no speculative params or abstractions; no single-use helpers; no trivial wrappers.
- **Reuse (K009/K010):** reuse `BaseRepository`, `PaginatedResponse`, `current_session`, `session_service`, `errorMessage()`, `client.ts`, `test-utils.tsx`; no parallel paths.
- **No lazy imports (K012)**; no defensive `getattr` on typed fields (K013); typed code (K014); no dead code (K015); no `# noqa` (K025); no `Co-Authored-By` (K026).
- **K020:** each test must fail when its behaviour breaks; mutate to prove.
- **K021:** grep every call site when touching shared logic (`SessionService.logout` and the reset path both gain socket closes).
- **K023:** one statement = one snapshot; seq allocation (`UPDATE ... RETURNING`) and message insert are two statements in one transaction.
- **K027:** backend work follows the rule file and the `building-fastapi-services` skill: layers `endpoint → service → repository → model`; services commit once then publish; repositories flush only; every access decision in `app/policy.py`; `IntegrityError` → 409 after rollback; offset lists use `PaginatedResponse`; history uses keyset; every query param validated; `index=True` on every FK and filtered column; DB-side timestamps; WebSocket handlers open `async with SessionLocal()` per unit of work, never for the socket's life; one uvicorn worker; no Redis/broker.
- **K029:** list/count/aggregate over `messages` and `chat_members` scope from the tenant table, one query per page, and pass `EXPLAIN (ANALYZE, BUFFERS)` (this research ran them; see Pitfall 11).
- **K032:** responses carry resolved objects (`author {id, username}`, `owner {id, username}`); events carry full objects except removal events (D-48).
- **K035:** ownership lives only in `rooms.owner_id` (D-08); no derived copies.
- **K011:** the Phase 1 `/change-password` route and `HomePage` are removed, not kept as fallbacks (D-21, integration points).
- **GSD:** edits only through a GSD workflow; no commits from this research run.
- **Stack pins (.claude/CLAUDE.md):** `radix-ui 1.8.1`, `react-virtuoso 4.18.24`, `zustand 5.1.0`; plain-text message rendering, never `dangerouslySetInnerHTML`; Origin validated on the WebSocket handshake; never a token in the URL.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Room create / join / leave, catalog, members, chat list | API / Backend (services + policy) | Database (constraints) | Business rules and access decisions in `app/policy.py`; invariants are DB constraints (S-07) |
| Message send, seq allocation, history paging | API / Backend | Database (row lock, unique `(chat_id, seq)`, CHECK) | Ordering truth is the DB; the hub only notifies |
| Live fan-out, subscriptions, slow-consumer policy, socket close on logout | API / Backend (`app/realtime/`, in-process) | — | One uvicorn worker; per-socket bounded queue (D-06) |
| WebSocket auth + Origin check | API / Backend (`/ws` handler) | Frontend server (nginx passes `Host` and upgrade headers) | Cookie resolved before `accept()`; same-origin check needs the browser's Host |
| Reconnect, resync, optimistic rows, cache patching | Browser / Client | API (`after_seq` endpoint) | Client owns its cursor (`seq`); server keeps no replay buffer (S-02) |
| Layout, accordion, dialogs, composer byte counter | Browser / Client | — | Pure UI; server re-validates every input |
| Persistence across restarts | Database / Storage | — | `db-data` named volume; commit before publish |

## Standard Stack

Everything except three frontend packages is already installed and pinned by Phase 1.

### Core (installed, versions confirmed in the running image)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI / Starlette | 0.165.0 / 1.10.0 | REST + native `WebSocket` | Decided stack; native WS is enough (no Socket.IO) [VERIFIED: `print(fastapi.__version__, starlette.__version__)` in chat-backend image] |
| uvicorn[standard] | 0.54.0 (websockets 17.4) | ASGI server, WS pings, 1012 on shutdown | Decided; `auto` → websockets-sansio [VERIFIED: probe] |
| Pydantic | 2.14.4 | Schemas + discriminated event unions (`TypeAdapter`) | [VERIFIED: probe] |
| SQLAlchemy[asyncio] | 2.1.9 | ORM, `icontains(autoescape=True)`, `with_for_update()` | [VERIFIED: probe] |
| psycopg | 3.3.9 | Driver; raises `DataError` on NUL before the server | [VERIFIED: probe] |
| PostgreSQL | 18.7 (`postgres:18-alpine`) | Store, FKs, CHECKs, row locks | [VERIFIED: `select version()` in probe] |
| React / react-router / TanStack Query | 19.3.1 / 8.5.3 / 5.108.4 | SPA, routes, server cache | Installed [VERIFIED: frontend/package.json] |
| openapi-typescript + openapi-fetch | 7.13.0 + 0.17.0 | Generated REST and event types | Installed; union output probed |

### Supporting (to add in this phase, pinned by .claude/CLAUDE.md)
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| radix-ui | 1.8.1 | `Dialog` (Create room), `AlertDialog` (Leave), `DropdownMenu` (Profile ▼), `Accordion` (sidebar), `RadioGroup` optional | Namespace imports: `import { Accordion, AlertDialog, Dialog, DropdownMenu } from "radix-ui"` [VERIFIED: `export { reactAccordion as Accordion` ... in radix-ui-1.8.1/dist/index.d.ts] |
| react-virtuoso | 4.18.24 | Message list (bottom-anchored, `firstItemIndex` prepend) and 1000-row members list | Props verified in `dist/index.d.ts`: `followOutput`, `initialTopMostItemIndex`, `firstItemIndex`, `alignToBottom`, `atBottomStateChange`, `startReached`, `computeItemKey`, `VirtuosoMockContext` [VERIFIED: npm pack + .d.ts] |
| zustand | 5.1.0 | Socket status ("Reconnecting…"), pending sends | Optional peers (`immer`, `use-sync-external-store`) are marked `optional: true` — install nothing else [VERIFIED: package.json peerDependenciesMeta] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| In-loop ASGI test driver | `httpx-ws` / Starlette `TestClient` | New dev dependency, or a second event loop that breaks the savepoint `db` fixture (Pitfall 7) |
| zustand for pending rows | Optimistic rows inside the messages query cache | Mixes seq-less rows into the seq-merged list; resync and `staleTime` refetches can drop them |
| `useInfiniteQuery` for history | One query entry `{items, hasOlder}` patched with `setQueryData` | Infinite query pages fight live appends and `after_seq` merges; a flat seq-sorted array is simpler. Deviates from the `.claude/CLAUDE.md` note "`useInfiniteQuery` for history": record the deviation (K001), as Open Question 5 does for the hub |

**Installation:**
```bash
cd frontend && npm install --save-exact radix-ui@1.8.1 react-virtuoso@4.18.24 zustand@5.1.0
```

**Version verification:** `npm view` this session: radix-ui 1.8.1 (repo github.com/radix-ui/primitives), react-virtuoso 4.18.24 (published 2026-11-20, repo github.com/petyosi/react-virtuoso), zustand 5.1.0 (published 2026-11-06, repo github.com/pmndrs/zustand); none has a `postinstall` or `install` script [VERIFIED: npm registry].

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| radix-ui | npm | latest 2026-10-12 | 27.3M/wk | github.com/radix-ui/primitives | [OK] | Approved |
| react-virtuoso | npm | latest 2026-11-20 | 5.1M/wk | github.com/petyosi/react-virtuoso | [SUS] reason `too-new` (version published 7 days ago) | Flagged — planner must add checkpoint |
| zustand | npm | latest 2026-11-06 | 91.8M/wk | github.com/pmndrs/zustand | [SUS] reason `too-new` (version published 21 days ago) | Flagged — planner must add checkpoint |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** `react-virtuoso` [WARNING: flagged as suspicious — verify before using.], `zustand` [WARNING: flagged as suspicious — verify before using.] The only signal is release recency of the pinned version; both are long-established, high-download packages already pinned in `.claude/CLAUDE.md`. The planner inserts one `checkpoint:human-verify` before the `npm install` task. All three were confirmed by `gsd-tools query package-legitimacy check` and `npm view` this session; their names come from the project's pinned stack, not from a web search.

## Architecture Patterns

### System Architecture Diagram

```
 Browser tab (1..N per user)                                   nginx :80 (host :8080)
 ┌──────────────────────────────┐   REST /api/v1/*  ───────────►  location /api/   ──┐
 │ TanStack Query caches        │                                                     │
 │  chats, members, messages,   │   WS  /ws (cookie, Origin) ──►  location = /ws  ──┤ Host: $http_host
 │  catalog, sessions           │◄── frames {"type": ...} ─────   (Upgrade, long     │ Upgrade/Connection
 │ zustand: socket status,      │                                  read timeout)      │
 │  pending sends               │                                                     ▼
 │ socket singleton (backoff,   │                       ┌──────────── backend (1 uvicorn worker) ───────────┐
 │  /users/me probe, resync)    │                       │ endpoint ─► service ─► policy ─► repository ─► DB  │
 └──────────────────────────────┘                       │               │ commit                             │
                                                         │               ▼                                    │
                                                         │   after-commit work: hub.subscribe_user /          │
                                                         │   hub.publish / hub.unsubscribe_user /             │
                                                         │   hub.close_session                                │
                                                         │               │                                    │
                                                         │   Hub: topics user:{id}, chat:{id} ─► per-socket   │
                                                         │   Queue(256) ─► writer task ─► websocket.send_text │
                                                         │   full queue ─► close 1013 ; logout ─► close 4401  │
                                                         │   /ws handler: Origin==Host? cookie→session?       │
                                                         │   register user:{id} ─► policy.readable_chat_ids   │
                                                         │   ─► subscribe chat:{id} ─► accept ─► read loop    │
                                                         └───────────────────────┬────────────────────────────┘
                                                                                 ▼
                                                         PostgreSQL 18 (db-data volume): chats.last_seq row lock,
                                                         messages (chat_id, seq) unique, CHECKs, composite owner FK
```

Primary flow (MSG-09): composer → `POST /api/v1/chats/{id}/messages` → policy → `UPDATE chats ... RETURNING last_seq` → `INSERT messages` → commit → `hub.publish("chat:{id}", message.created)` → every subscribed socket's queue → writer → other tabs patch their message cache; the sender's own row is reconciled by `client_msg_id` from the 201 or the event, whichever comes first.

### Recommended Project Structure (new and changed files)

```
backend/
  migrations/versions/0004_create_chats.py   chats, rooms, chat_members, messages, room_bans (one file is fine)
  app/main.py                     ChatAPI(FastAPI) with openapi() override; include ws router (no /api/v1 prefix)
  app/policy.py                   can_read_chat, can_post, join refusal, can_leave, readable_chat_ids, banned_room_ids
  app/models/{chat,chat_member,room,message,room_ban}.py  + imports in models/models.py
  app/schemas/{chat,room,member,message,events}.py
  app/repositories/{chat,chat_member,room,message,room_ban}.py
  app/services/{room,message,chat}.py; services/session.py and services/auth.py gain socket closes
  app/realtime/__init__.py, hub.py, ws.py
  app/api/v1/endpoints/{rooms,chats,messages}.py; endpoints/sessions.py gains DELETE
  tests/test_realtime/{__init__,test_hub,test_ws}.py, tests/test_policy.py,
  tests/test_api/{test_rooms,test_chats,test_messages}.py, tests/test_services/{test_room,test_message}.py
frontend/
  nginx.conf                      location = /ws
  src/index.css                   @theme tokens
  src/ws/socket.ts                singleton client: connect, backoff+jitter, online/visible retry, 4401 stop
  src/ws/events.ts                event → cache patch (setQueryData / removeQueries / invalidate)
  src/state/chatStore.ts          zustand: socket status, pending sends by chat id
  src/components/{AppLayout,TopMenu,Sidebar,RightPanel,MessageList,MessageRow,Composer,ConfirmDialog,CreateRoomDialog}.tsx
  src/pages/{ChatPage,PublicRoomsPage,ProfilePage,PlaceholderPage,LandingRedirect}.tsx
  removed: pages/HomePage.tsx, route /change-password (form moves into ProfilePage)
docker-compose.yml               uvicorn --ws-ping-interval 20 --ws-ping-timeout 20 (explicit, Phase 4 D-06)
scripts/ws_smoke.py              end-to-end socket check through nginx (Validation Architecture)
```

Endpoint paths (discretion, within the one message route family): `POST /api/v1/rooms/` (create, 201), `GET /api/v1/rooms/?q=&skip=&limit=` (catalog), `POST /api/v1/rooms/{chat_id}/join`, `POST /api/v1/rooms/{chat_id}/leave` (204), `GET /api/v1/chats/` (chat list), `GET /api/v1/chats/{chat_id}/members`, `GET|POST /api/v1/chats/{chat_id}/messages`, `DELETE /api/v1/sessions/{session_id}` (204), `/ws` outside `/api/v1`. Prefixes are set once in `api/v1/api.py` (two routers may share `/chats`).

### Pattern 1: Hub with bounded per-socket queues (D-06, D-07)

**What:** In-process registry of connections by topic; publish serialises once and `put_nowait`s; a full queue closes that socket with 1013; closes are idempotent and run as tracked tasks; revocations for one user are serialised with that user's handshake by an `asyncio.Lock` (Pitfall 2).
**When to use:** Every server event. Services import the module-level `hub`.

```python
# app/realtime/hub.py  (shape; names are discretion)
class Connection:
    def __init__(self, websocket: WebSocket, *, user_id: int, session_id: int) -> None:
        self.websocket = websocket
        self.user_id = user_id
        self.session_id = session_id
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)
        self.topics: set[str] = set()
        self.writer: asyncio.Task[None] | None = None
        self.closing = False


class Hub:
    def __init__(self) -> None:
        self.topics: defaultdict[str, set[Connection]] = defaultdict(set)
        self.sessions: defaultdict[int, set[Connection]] = defaultdict(set)
        self.user_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.closers: set[asyncio.Task[None]] = set()

    def subscribe(self, connection: Connection, topic: str) -> None:
        self.topics[topic].add(connection)
        connection.topics.add(topic)

    def register(self, connection: Connection) -> None:
        self.sessions[connection.session_id].add(connection)
        self.subscribe(connection, f"user:{connection.user_id}")

    def unregister(self, connection: Connection) -> None:
        for topic in connection.topics:
            self.topics[topic].discard(connection)
            if not self.topics[topic]:
                del self.topics[topic]
        self.sessions[connection.session_id].discard(connection)
        if not self.sessions[connection.session_id]:
            del self.sessions[connection.session_id]

    def publish(self, topic: str, event: ServerEvent) -> None:
        connections = self.topics.get(topic)
        if not connections:
            return
        frame = server_event_adapter.dump_json(event).decode()
        for connection in list(connections):
            try:
                connection.queue.put_nowait(frame)
            except asyncio.QueueFull:
                self.close(connection, 1013)

    def subscribe_user(self, user_id: int, topic: str) -> None:
        for connection in list(self.topics.get(f"user:{user_id}", ())):
            self.subscribe(connection, topic)

    def unsubscribe_user(self, user_id: int, topic: str) -> None:
        for connection in list(self.topics.get(f"user:{user_id}", ())):
            self.topics[topic].discard(connection)
            connection.topics.discard(topic)

    def close_session(self, session_id: int, code: int) -> None:
        for connection in list(self.sessions.get(session_id, ())):
            self.close(connection, code)

    def close(self, connection: Connection, code: int) -> None:
        if connection.closing:
            return
        connection.closing = True
        if connection.writer:
            connection.writer.cancel()
        task = asyncio.create_task(connection.websocket.close(code))
        self.closers.add(task)
        task.add_done_callback(self.closers.discard)


hub = Hub()
```

Close semantics were probed: `close(1013)` from another task while the handler awaits `receive` reaches the client as 1013 and the handler sees a disconnect with code 1013 [VERIFIED: probe "close-from-other-task -> client code 1013", log `('hold-disconnect', 1013)`]. A `close()` racing a socket that is already gone raises in Starlette; the close task must tolerate that (Pitfall 6).

### Pattern 2: The `/ws` handshake (D-44, D-05, S-03)

```python
# app/realtime/ws.py
@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    origin = websocket.headers.get("origin")
    if origin is None or urlsplit(origin).netloc != websocket.headers.get("host"):
        await websocket.close()
        return
    token = websocket.cookies.get(settings.SESSION_COOKIE_NAME)
    async with SessionLocal() as db:
        session = await session_service.resolve(db, token=token) if token else None
        if session is None:
            await websocket.close()
            return
        connection = Connection(websocket, user_id=session.user_id, session_id=session.id)
        async with hub.user_locks[connection.user_id]:
            hub.register(connection)
            for chat_id in await policy.readable_chat_ids(db, user_id=connection.user_id):
                hub.subscribe(connection, f"chat:{chat_id}")
    try:
        await websocket.accept()
        connection.writer = asyncio.create_task(write_loop(connection))
        while (await websocket.receive())["type"] != "websocket.disconnect":
            logger.debug("Ignored client frame")
    finally:
        hub.unregister(connection)
        if connection.writer:
            connection.writer.cancel()
```

- Closing before `accept()` answers HTTP 403, which the browser reports as close 1006 [VERIFIED: probe "reject-before-accept -> HTTP status 403"]; hence D-07's `/users/me` probe before reconnecting.
- `websocket.cookies` and `websocket.headers` carry the session cookie, `origin` and `host` [VERIFIED: probe log `('reject-origin', 'http://evil.test', '127.0.0.1:8765', {'session': 'abc'})`].
- Starlette refuses `send` before `accept`, so frames queued during the handshake wait in the queue until the writer starts after `accept()` — exactly D-44.
- Use the raw `receive()` loop, not `receive_text()`: a binary frame makes `receive_text()` raise instead of being ignored [ASSUMED].
- If `register`/the membership read raises, the `finally` is not reached; put `hub.unregister` in a `try` around the locked block too (or move `register` inside the outer `try`).

### Pattern 3: Send a message (MSG-01, MSG-09, D-34, S-02, K023)

```python
async def send(self, db: AsyncSession, *, chat_id: int, obj_in: MessageCreate, user: User) -> Message:
    if await chat_repository.get(db, chat_id) is None:
        raise HTTPException(status_code=404, detail="Chat not found")
    if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
        raise HTTPException(status_code=403, detail="You are not a member of this chat")
    try:
        seq = await chat_repository.next_seq(db, chat_id=chat_id)
        message = await message_repository.create(
            db,
            obj_in={"chat_id": chat_id, "seq": seq, "author": user, "text": obj_in.text,
                    "client_msg_id": obj_in.client_msg_id},
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if isinstance(exc.orig, psycopg.Error) and exc.orig.diag.constraint_name == "uq_messages_client_msg":
            raise HTTPException(status_code=409, detail="Message already sent") from exc
        raise
    hub.publish(f"chat:{chat_id}", MessageCreated(message=MessageSchema.model_validate(message)))
    return message
```

- `next_seq` is one statement: `update(Chat).where(Chat.id == chat_id).values(last_seq=Chat.last_seq + 1).returning(Chat.last_seq)`; the insert is a second statement (K023). The row lock serialises sends per chat until commit; 50 concurrent sends came out gapless [VERIFIED: probe].
- Passing `"author": user` to the model and flushing keeps `message.author` loaded after `BaseRepository.create`'s `refresh` [VERIFIED: probe "after refresh author: alice"], so the `response_model` never lazy-loads.
- Map 409 by constraint name, as `AuthService.register` does (`exc.orig.diag.constraint_name == "uq_users_email"` at backend/app/services/auth.py).

### Pattern 4: Two-part create and join (D-51, D-17, ROOM-01, ROOM-04)

- **Create write step:** insert `chats(kind='room')` → `chat_members(role='admin', last_read_seq=0)` → `rooms(..., owner=user)`, each through `BaseRepository.create` (flush per call fixes the order the D-08 FK needs: inserting `rooms` before the owner's member row fails with `fk_rooms_owner_member` [VERIFIED: probe]). Duplicate name → `uq_rooms_name` → rollback → 409 "This room name is taken". Return an async closure: `hub.subscribe_user(user_id, topic)` then `hub.publish(topic, MemberJoined(member=...))`.
- **Join write step:** `room_repository.get_for_update(db, chat_id=...)` (`select(Room).where(...).with_for_update()`) → 404 if missing → ask policy (private → 403 "This room can be joined only by invitation"; banned → 403 "You are banned from this room") → read `chats.last_seq` → insert member with `last_read_seq` = that value → PK violation → 409. The rooms-row lock is the contract Phase 6 ban/removal must also take (Phase 6 carries "Pitfall 9 suggests `SELECT ... FOR UPDATE` on the room row" forward), so join-vs-ban (Phase 8 race pair 1) serialises. Lock the `rooms` row, not `chats`, so joins never queue behind message sends.
- **Service method:** run write step → commit → `await run_after_commit(work)`, where `run_after_commit` logs a warning on failure and never fails the request (rule file Errors). Shared by create, join, leave and Phase 6/7/8.
- The member row for `member.joined` is built inside the write step from values already loaded (`username` from the user, `joined_at` from the refreshed member row, role `owner` on create, `member` on join) so no read happens after commit.

### Pattern 5: Leave and the lost-access path (D-38, D-48, ROOM-07)

Service: 404 if no room or no membership → `policy.can_leave(room=room, user_id=user_id)` false → 403 "The owner cannot leave the room" → delete member row → commit → after-commit `revoke_membership(user_id, chat_id)`:

```python
async def revoke_membership(user_id: int, chat_id: int) -> None:
    topic = f"chat:{chat_id}"
    async with hub.user_locks[user_id]:
        hub.publish(f"user:{user_id}", MembershipRevoked(membership=MembershipRef(chat_id=chat_id)))
        hub.unsubscribe_user(user_id, topic)
    hub.publish(topic, MemberLeft(member=MemberRef(chat_id=chat_id, user_id=user_id)))
```

The DB backstop is real: deleting the owner's member row fails with `ForeignKeyViolation fk_rooms_owner_member` [VERIFIED: probe]. Phase 6 reuses `revoke_membership` and adds `cause`.

### Pattern 6: Ending a session closes its sockets (D-39 to D-41, SESS-02)

- `DELETE /api/v1/sessions/{session_id}`: repository `get_for_user(db, *, session_id, user_id)` (scoped by user id; another user's id → 404) → `remove` → commit → `hub.close_session(session_id, 4401)` → 204.
- Sign out: `SessionService.logout` today is `await user_session_repository.remove(db, id=session.id)` then `await db.commit()` [VERIFIED: backend/app/services/session.py:23-25]; add `hub.close_session(session_id, 4401)` after the commit (read `session.id` first).
- Password reset: `AuthService.confirm_password_reset` runs `await user_session_repository.delete_by_user(db, user_id=user.id)` [VERIFIED: backend/app/services/auth.py:181] then commits; after commit close every socket of that user with 4401 (all its sessions are gone).
- Session expiry while a socket is open (discretion): do nothing; the next REST call answers 401 and the next reconnect's `/users/me` probe stops. No timer.

### Pattern 7: Event unions in OpenAPI (D-01 to D-04, D-48, D-49)

```python
# app/schemas/events.py
class MessageCreated(BaseModel):
    type: Literal["message.created"] = "message.created"
    message: Message

class MemberJoined(BaseModel):
    type: Literal["member.joined"] = "member.joined"
    member: Member                      # chat_id, user_id, username, role, joined_at

class MemberLeft(BaseModel):
    type: Literal["member.left"] = "member.left"
    member: MemberRef                   # chat_id, user_id

class MembershipRevoked(BaseModel):
    type: Literal["membership.revoked"] = "membership.revoked"
    membership: MembershipRef           # chat_id

ServerEvent = Annotated[MessageCreated | MemberJoined | MemberLeft | MembershipRevoked, Field(discriminator="type")]
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)

# app/main.py
class ChatAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        if not self.openapi_schema:
            schema = get_openapi(title=self.title, version=self.version, routes=self.routes)
            components = schema.setdefault("components", {}).setdefault("schemas", {})
            for name, union in (("ServerEvent", ServerEvent),):
                union_schema = TypeAdapter(union).json_schema(
                    ref_template="#/components/schemas/{model}", mode="serialization"
                )
                components.update(union_schema.pop("$defs", {}))
                components[name] = union_schema
            self.openapi_schema = schema
        return self.openapi_schema
```

Probe output: `dump_json` gives `{"type":"message.created","message":{...}}` and openapi-typescript emits `ServerEvent: components["schemas"]["MessageCreated"] | components["schemas"]["MemberLeft"]` with `type: "message.created"` on each member [VERIFIED: probe]. The frontend reads `components["schemas"]["ServerEvent"]` and switches on `event.type` — no hand-written types.

### Pattern 8: Keyset history (D-19, S-02)

`GET /api/v1/chats/{chat_id}/messages?before_seq=&after_seq=&limit=` with `before_seq: int | None = Query(None, ge=1)`, `after_seq: int | None = Query(None, ge=0)`, `limit: int = Query(50, ge=1, le=100)`; both cursors given → 422 in the endpoint. Neither → newest page. Repository fetches `limit + 1` (desc for newest/`before_seq`, asc for `after_seq`); the service sets `has_more` and returns items in ascending `seq` either way, so every client path merges the same shape. Eager-load `author` at the query site. 404 unknown chat, 403 non-member (`policy.can_read_chat`).

### Pattern 9: Catalog (D-13 to D-16)

One page query: `visibility == 'public'`, optional `or_(Room.name.icontains(q, autoescape=True), Room.description.icontains(q, autoescape=True))`, `order_by(Room.name, Room.chat_id).offset(skip).limit(limit)`, owner eager-loaded; one count over the same filters; then for the page's ids: one `GROUP BY chat_id` count on `chat_members`, one `chat_members` membership read for the caller, one batched ban read `policy.banned_room_ids(db, user_id=..., chat_ids=...)` (the batched form of the join refusal). `autoescape=True` compiles to `ILIKE '%' || :q || '%' ESCAPE '/'` with `%`, `_` and `/` escaped [VERIFIED: probe compile]. The endpoint trims `q` (`Query("", max_length=100)`) and treats empty as no filter.

### Pattern 10: Members with computed role (D-30, D-42)

`select(ChatMember.chat_id, ChatMember.user_id, User.username, case((ChatMember.user_id == Room.owner_id, "owner"), else_=ChatMember.role).label("role"), ChatMember.joined_at).join(User).join(Room, Room.chat_id == ChatMember.chat_id).where(ChatMember.chat_id == chat_id)` — rows validate straight into the `Member` schema with `from_attributes=True` [VERIFIED: probe "Row -> pydantic: [{'user_id': 1, 'username': 'alice', 'role': 'owner'}]"]. No ORDER BY (D-31: the client sorts).

### Pattern 11: Frontend realtime client

- **One socket per tab, outside React** (`src/ws/socket.ts`): `start()` is idempotent (StrictMode mounts effects twice); `new WebSocket(location.origin.replace(/^http/, "ws") + "/ws")` — relative to the page, never a configured host. On `open`: set status "open", refresh the chat list (`invalidateQueries(["chats"])`), drop message caches of chats that are not open (`removeQueries`), and run the open chat's `after_seq` resync. On `close`: 4401 → `window.location.assign("/login?session=ended")`; anything else (1006, 1012, 1013, 1011) → status "reconnecting", wait `min(30 s, 0.5 s · 2^n) · random(0.5..1)`, then `GET /api/v1/users/me`; 401 → the same landing; else reconnect. `window.online` and `visibilitychange` to visible skip the wait (D-45). `stop()` (sign-out) closes with 1000 and disables reconnect **before** the logout request (Pitfall 4).
- **Event router** (`src/ws/events.ts`): `message.created` → merge into `["chats", chatId, "messages"]` if that entry exists and drop the pending row with the same `client_msg_id`; `member.joined` → patch `["chats", chatId, "members"]`; own user id → `invalidateQueries(["chats"])`; `member.left` → remove from members; `membership.revoked` → remove the chat from `["chats"]` and `removeQueries(["chats", chatId])`; a tab showing that chat navigates to `/public-rooms` with the notice.
- **Caches:** messages live in one query entry per chat, `{ items: Message[], hasOlder: boolean }`, sorted by `seq` and deduped by `seq` on every merge; `staleTime: Infinity` and `refetchOnWindowFocus: false` for every socket-patched key (Pitfall 5). Pending sends live in zustand keyed by chat id and `client_msg_id`; the list renders confirmed rows then pending rows (D-34).
- **Message list:** `<Virtuoso data={items} firstItemIndex={START - olderCount} initialTopMostItemIndex={{ index: "LAST", align: "end" }} followOutput="auto" alignToBottom computeItemKey={(_, m) => m.seq} components={{ Header: LoadOlder }} />`; [Load older] fetches `before_seq`, prepends, and adds the prepended row count to `olderCount`, which lowers `firstItemIndex` (the prop must stay positive: start from a large constant). Live `message.created` appends, `after_seq` merges and pending rows leave `olderCount` unchanged: any drop in `firstItemIndex` is applied as rows added at the top and shifts the scroll position [VERIFIED: react-virtuoso 4.18.24 `dist/index.mjs`, the `firstItemIndex` handler computes `prev - next` and a positive diff goes to the unshift path]. Phase 3 swaps the button for `startReached` on the same structure.
- **Members list:** `<Virtuoso data={sortedMembers} computeItemKey={(_, m) => m.user_id} />` in a fixed-height column; sort with one `localeCompare`-style case-insensitive comparator on the client (D-31).
- **Composer:** bytes via `new TextEncoder().encode(text).length`; Enter sends unless `event.shiftKey` or `event.nativeEvent.isComposing` (also treat `keyCode === 229` as composing for Safari [ASSUMED]); `client_msg_id` from `crypto.randomUUID()` (secure context: `http://localhost` counts as secure; a LAN IP over plain http does not [ASSUMED]).

### Anti-Patterns to Avoid
- **`await websocket.send_text` inside `publish`:** one slow socket stalls every room member; publish must only `put_nowait`.
- **`Depends(get_db)` in the WebSocket route:** holds a pool connection for the socket's life (PITFALLS 14); use `async with SessionLocal()` for the handshake only.
- **Origin compared to `settings.PUBLIC_URL`:** breaks `127.0.0.1` and LAN access (Pitfall 1).
- **Publishing before commit or before `unsubscribe` ordering is fixed:** clients see rows that roll back, or the leaver gets `member.left` instead of `membership.revoked`.
- **`app.openapi = ...` assignment:** fails mypy `[method-assign]`; subclass instead.
- **Ordering history by `created_at` or the global `messages.id`:** reconnect gaps under concurrency (ARCHITECTURE Anti-Pattern 2).
- **Optimistic rows inside the seq-sorted cache:** they have no `seq` and break dedupe/merge.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| WebSocket liveness / dead-peer detection | JS heartbeat timers, server ping loops | uvicorn `--ws-ping-interval 20 --ws-ping-timeout 20` (default; state explicitly in compose) | sansio impl already pings and fails the connection with 1011 on timeout [VERIFIED: uvicorn source in image]; background-tab JS timers are throttled |
| Closing sockets on shutdown | lifespan loop over the hub | nothing | uvicorn sends 1012 to every socket on shutdown and the server stopped in 0.15 s [VERIFIED: probe] |
| ILIKE escaping | manual `replace("%", ...)` | `column.icontains(q, autoescape=True)` | Escapes `%`, `_` and the escape char itself [VERIFIED: probe compile] |
| Event TS types | hand-written `type ServerEvent = ...` | Pydantic union → `ChatAPI.openapi()` → `npm run gen:api` | D-04; probed end to end |
| Seq allocation | `SELECT max(seq)+1`, advisory locks, sequences per chat | `UPDATE chats SET last_seq = last_seq + 1 ... RETURNING` | Row lock serialises; gapless under 50 concurrent sends [VERIFIED: probe] |
| Owner-cannot-leave invariant | trigger or service-only check | composite FK `fk_rooms_owner_member` + policy 403 | DB refuses the delete [VERIFIED: probe] |
| Virtualised lists, bottom anchoring | scroll math | react-virtuoso props listed above | Props verified in the package types |
| Accessible modals, menus, accordion | custom focus traps | Radix `AlertDialog` (focuses Cancel on open [VERIFIED: jsdom probe, activeElement "Cancel"]), `Dialog`, `DropdownMenu`, `Accordion` | Focus, Escape, aria for free |
| UUIDs for `client_msg_id` | ad-hoc random strings | `crypto.randomUUID()` + server `UUID` type | Typed, unique constraint compatible |
| Reconnect library | `reconnecting-websocket` (unmaintained per .claude/CLAUDE.md) | ~40-line singleton | D-07/D-45 need custom stop/probe rules anyway |

**Key insight:** every hard realtime property here (ordering, exactly-once after reconnect, access cut) comes from the database cursor plus commit-then-publish; the hub is a best-effort notifier, so keep it dumb and make every client path converge through `after_seq`.

## Common Pitfalls

### Pitfall 1: Origin check against PUBLIC_URL breaks realtime for some reviewers
**What goes wrong:** `PUBLIC_URL` defaults to `"http://localhost:8080"` [VERIFIED: backend/app/core/config.py:18]. A reviewer who opens `http://127.0.0.1:8080` (or a LAN IP, or another host name) signs in fine, but every `/ws` handshake is refused, so nothing is live.
**Why it happens:** "validate Origin" is read as "equal to the configured public URL".
**How to avoid:** Same-origin check: `urlsplit(origin).netloc == host header`, reject a missing Origin. In the nginx `/ws` location pass `proxy_set_header Host $http_host;` — the existing `/api/` location uses `proxy_set_header Host $host;` [VERIFIED: frontend/nginx.conf:7], and `$host` drops the port, so `localhost:8080` would never equal `localhost`. Cross-site pages still fail (their Origin differs from the Host they target); a DNS-rebinding page matches Origin and Host but the browser sends it no session cookie.
**Warning signs:** WS 403s in the nginx log while REST works; works on `localhost` only.

### Pitfall 2: Stale subscription when a leave commits during a handshake
**What goes wrong:** The handshake reads memberships (sees chat X), the user's leave in another tab commits and its after-commit unsubscribe runs (the new socket has no X subscription yet), then the handshake subscribes X. The leaver keeps receiving X's events until it reconnects — a MOD-09-class leak once Phase 6 reuses the path for bans.
**Why it happens:** Two awaits interleave on the one event loop; D-44's register-first ordering fixes the join race but not the revoke race.
**How to avoid:** Per-user `asyncio.Lock` held across "register + read memberships + subscribe" in the handshake and across "publish revoked + unsubscribe" in `revoke_membership` (Patterns 1, 2, 5). Subscribe-side after-commit work needs no lock because the socket registers on `user:{id}` first.
**Warning signs:** none in normal testing; write the test with a fake that commits a leave between the read and the subscribe.

### Pitfall 3: A message committed while the chat's first page is loading is lost
**What goes wrong:** Chat opens → `GET messages` starts (snapshot at T1) → a message commits at T2 and its event arrives before the response → no cache entry yet, event ignored → response lacks it. The message is missing until the next reconnect.
**How to avoid:** The open-chat loader ends with the same `after_seq` catch-up as reconnect, from the newest `seq` it received (usually returns an empty page). Same reasoning for the members list: refetch it on reconnect (D-30) and accept a transient miss on first open.
**Warning signs:** flaky e2e where the second browser misses one message right after opening the room.

### Pitfall 4: The signing-out tab lands on "Your session has ended"
**What goes wrong:** Sign out now closes the session's sockets with 4401 (D-41). The tab that clicked Sign out also holds a socket of that session; its 4401 handler runs `window.location.assign("/login?session=ended")` and races the mutation's `navigate("/login")`.
**How to avoid:** The sign-out mutation calls `socket.stop()` (close 1000, no reconnect) before `POST /api/v1/auth/logout`. Other tabs of the same browser correctly get 4401 and the notice (same session ended). The existing redirect lives in `client.ts`: `if (response.status === 401 && !isIdentityCall) {` / `window.location.assign("/login?session=ended");` [VERIFIED: frontend/src/api/client.ts:10-11].

### Pitfall 5: TanStack defaults wipe merged history and pending state
**What goes wrong:** The app's `new QueryClient()` has default options [VERIFIED: frontend/src/main.tsx:8], i.e. `staleTime: 0` and refetch on window focus. A focus refetch of the messages key replaces the merged list (older pages, `after_seq` merges) with the latest 50.
**How to avoid:** `staleTime: Infinity`, `refetchOnWindowFocus: false` on socket-patched keys (messages, members, chats); resync explicitly on `open`. Sign-out already drops other users' data via `queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" })` [VERIFIED: frontend/src/auth/useMe.ts:5].

### Pitfall 6: Close and writer races raise into nowhere
**What goes wrong:** `websocket.close()` on a socket the client already dropped, or `send_text` after the server sent close, raises `RuntimeError` (Starlette state checks) or `WebSocketDisconnect`; inside an unawaited task this becomes "Task exception was never retrieved", and an untracked `create_task` can be garbage-collected mid-flight.
**How to avoid:** Keep close tasks in a set with `add_done_callback(discard)`; the close coroutine and the writer loop catch exactly `RuntimeError` and `WebSocketDisconnect` and return; `closing` flag makes `close` idempotent; `unregister` runs in the handler's `finally` [exact exception types per Starlette version: ASSUMED; cover with a test that closes twice and sends after close].

### Pitfall 7: Backend WebSocket tests with Starlette TestClient
**What goes wrong:** The existing `db` fixture is an `AsyncSession` on a connection bound to the session event loop, and `conftest.py` swaps the factory with `monkeypatch.setattr(auth_module, "SessionLocal", reuse_session)` [VERIFIED: backend/tests/conftest.py:77]. Starlette's `TestClient.websocket_connect` runs the app in a separate thread and loop, so the handler would touch that connection from a different loop [ASSUMED: not run this session].
**How to avoid:** Drive the ASGI app in the same loop with a ~30-line helper (scope + two `asyncio.Queue`s). Probed against FastAPI 0.165.0: wrong Origin → `{'type': 'websocket.close', 'code': 1000}`; good → `{'type': 'websocket.accept', ...}`, a queued event arrives as `{'type': 'websocket.send', 'text': '{"type": "message.created", ...}'}`, and `websocket.disconnect` ends the handler cleanly [VERIFIED: probe]. Monkeypatch `SessionLocal` in `app.realtime.ws` the same way conftest patches `app.services.auth`.

### Pitfall 8: react-virtuoso renders nothing under jsdom
**What goes wrong:** Component tests find no message rows.
**Evidence:** jsdom 31 has no `ResizeObserver`; `<Virtuoso data={200 rows}>` renders 0 rows; inside `<VirtuosoMockContext.Provider value={{ viewportHeight: 300, itemHeight: 30 }}>` a plain list renders 10 rows synchronously, while `initialTopMostItemIndex` (number or `{ index: "LAST", align: "end" }`) renders 0 rows synchronously and the last 10 (`row-190`..`row-199`) after one tick [VERIFIED: vitest probe with the pinned versions].
**How to avoid:** Wrap Virtuoso in `VirtuosoMockContext` in tests (a `renderAt` option or a wrapper in `test-utils.tsx`) and use `await screen.findByText(...)`.

### Pitfall 9: Radix DropdownMenu does not open on fireEvent.click
**Evidence:** In jsdom, `fireEvent.click(trigger)` leaves the menu closed; `fireEvent.pointerDown(trigger, { button: 0, ctrlKey: false, pointerType: "mouse" })` or `fireEvent.keyDown(trigger, { key: "Enter" })` opens it [VERIFIED: vitest probe]. `@testing-library/user-event` is not installed; do not add it for this.

### Pitfall 10: Validation messages arrive prefixed
**What goes wrong:** A plain `ValueError` in a Pydantic validator yields `"Value error, Message is too long (max 3 KB)"`, so `errorMessage()` (which returns `detail[0].msg`) shows the wrong text and D-33's "same text" breaks [ASSUMED: Pydantic v2 prefix behaviour, not re-run].
**How to avoid:** Raise `PydanticCustomError(...)` as `UserCreate._validate_username` already does (backend/app/schemas/user.py). Same for blank text, NUL, room name format and description length.

### Pitfall 11: K029 plans need the user-side index on chat_members
**Evidence (postgres 18.7, 5,000 users, 2,000 rooms, one 1000-member room, 10,500 messages in it, `ANALYZE`d):** members of the 1000-member room — Bitmap Index Scan on `chat_members_pkey`, 0.64 ms; newest history page — Index Scan Backward on `uq_messages_chat_seq`, 0.09 ms; `before_seq < 120` — same index, 0.04 ms; `after_seq > 10400` — Bitmap Index Scan on `uq_messages_chat_seq`, 0.05 ms; catalog page with search — Index Scan on `uq_rooms_name` + Incremental Sort, 0.05 ms; member counts for 50 ids — Bitmap Index Scan on `chat_members_pkey`, HashAggregate Batches: 1, 0.29 ms; chat list and the handshake's chat-id read — Bitmap Index Scan on `ix_chat_members_user_id` [VERIFIED: EXPLAIN (ANALYZE, BUFFERS) in throwaway container]. No Seq Scan on `messages` or `chat_members`; Seq Scans appear only on `users` and `rooms`, which the rule file does not count as large.
**How to avoid:** Declare `index=True` on `chat_members.user_id`, `messages.author_id`, `rooms.owner_id`, `room_bans.user_id` (rule: every FK). The `(chat_id, seq)` unique constraint is the history index; the composite PK `(chat_id, user_id)` is the member index. Re-run the same EXPLAINs at implementation on seeded data (procedure in the skill).

### Pitfall 12: September renders as "Sept"
**Evidence:** `toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'})` gives `"3 Sept 2026"` and `"27 Nov 2026"`; `Intl.DateTimeFormat('en-GB', {hour:'2-digit', minute:'2-digit', hourCycle:'h23'})` gives `"09:05"` [VERIFIED: node v26]. The browser's own locale would give other formats entirely.
**How to avoid:** Use a fixed `en-GB` formatter (accept "Sept") or a 12-entry month array if the separator must read "Sep"; tests must not hard-code a month that differs by ICU version.

### Pitfall 13: Alembic `check` does not compare CHECK constraints
**What goes wrong:** `alembic check` catches missing tables, columns, indexes, FKs and uniques, but CHECKs are invisible to autogenerate; the project already guards this with an explicit name comparison in `test_migrations_match_models` (`assert migrated == modelled, table.name`).
**How to avoid:** Name every CHECK (`ck_rooms_name_format`, `ck_rooms_description_length`, `ck_messages_text_size`, `ck_chat_members_role`, …) identically in model and migration; give the composite FK a name (`fk_rooms_owner_member`) because Phase 6 drops and re-creates it.

## Code Examples

### nginx `/ws` location (Pitfalls 1, 20)
```nginx
location = /ws {
    proxy_pass http://backend:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
}
```
Source: nginx.org WebSocket proxying — "By default, the connection will be closed if the proxied server does not transmit any data within 60 seconds ... the proxied server can be configured to periodically send WebSocket ping frames" [CITED: https://nginx.org/en/docs/http/websocket.html]. Server pings every 20 s already keep the default alive; the explicit values satisfy D-05 and Phase 4 D-06 "well above 20 s". The page notes `proxy_http_version 1.1` is only needed before nginx 1.29.7; keeping it matches the existing `/mailpit/` block.

### In-loop ASGI WebSocket driver for pytest (verified)
```python
class AsgiSocket:
    def __init__(self, app, path: str, headers: dict[str, str]) -> None:
        self.inbox: asyncio.Queue[dict] = asyncio.Queue()
        self.outbox: asyncio.Queue[dict] = asyncio.Queue()
        scope = {"type": "websocket", "asgi": {"version": "3.0"}, "scheme": "ws", "path": path,
                 "raw_path": path.encode(), "query_string": b"", "root_path": "",
                 "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                 "client": ("127.0.0.1", 1), "server": ("test", 80), "subprotocols": [], "state": {}}
        self.task = asyncio.create_task(app(scope, self.inbox.get, self.outbox.put))
        self.inbox.put_nowait({"type": "websocket.connect"})

    async def recv(self) -> dict:
        return await asyncio.wait_for(self.outbox.get(), 2)

    async def disconnect(self, code: int = 1000) -> None:
        await self.inbox.put({"type": "websocket.disconnect", "code": code})
        await asyncio.wait_for(self.task, 2)
```
Headers for a valid handshake: `{"origin": "http://test", "host": "test", "cookie": "session=<token from the login response>"}`. A hub close appears in `outbox` as `{"type": "websocket.close", "code": 4401, ...}`.

### Virtuoso under test
```tsx
render(
  <VirtuosoMockContext.Provider value={{ viewportHeight: 300, itemHeight: 30 }}>
    <MessageList chatId={1} />
  </VirtuosoMockContext.Provider>,
);
expect(await screen.findByText(/Hello team/)).toBeTruthy();
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| uvicorn `websockets` (legacy) impl | `auto` → `websockets-sansio` when websockets is installed | present in 0.54.0 [VERIFIED: uvicorn/protocols/websockets/auto.py in image] | Pings and 1012 shutdown behave as probed; do not pin `--ws websockets` |
| `app.openapi = custom_openapi` (docs) | subclass `FastAPI` and override `openapi()` | mypy `[method-assign]` | Required by K025 (no ignores) |
| Separate `@radix-ui/react-*` packages | single `radix-ui` package with namespace exports | radix-ui 1.x | One dependency, `import { Dialog } from "radix-ui"` |
| nginx `proxy_http_version 1.1` for WS | not needed from nginx 1.29.7 | [CITED: nginx.org websocket page] | Harmless to keep |

**Deprecated/outdated:** `reconnecting-websocket` (unmaintained, per .claude/CLAUDE.md); Starlette `on_startup` hooks (removed in Starlette 1.x, per .claude/CLAUDE.md).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `websocket.receive_text()` raises on a binary frame, so the read loop should use raw `receive()` | Pattern 2 | Low: a binary frame would end one socket; the client reconnects |
| A2 | Exact exceptions from `close()`/`send_text()` on a gone socket are `RuntimeError` or `WebSocketDisconnect` | Pitfall 6 | Low: an uncaught type logs a task error; a test that closes twice and sends after close will show it |
| A3 | Starlette `TestClient` WebSocket tests would run the app on another loop and break the savepoint `db` fixture | Pitfall 7 | None for the recommendation (the in-loop driver is verified) |
| A4 | A plain `ValueError` in a Pydantic v2 validator surfaces as "Value error, ..." in `detail[0].msg` | Pitfall 10 | Medium: the composer and server texts would differ (D-33) — use `PydanticCustomError` regardless |
| A5 | Safari reports IME Enter with `keyCode 229` and `isComposing` false | Pattern 11 | Low: an IME user on Safari could send mid-composition |
| A6 | `crypto.randomUUID()` exists only in secure contexts (localhost yes, plain-http LAN IP no) | Pattern 11 | Medium for LAN access: sends would throw; use a `crypto.getRandomValues`-based v4 if LAN access matters |
| A7 | Phase 6 ban/removal will lock the same `rooms` row `FOR UPDATE` as join (rests on the 06-CONTEXT carried-forward line citing PITFALLS Pitfall 9, not on a numbered decision; Phase 8 D-25/D-26 race pair 1 tests it) | Pattern 4 | High for PERF-05: if Phase 6 locks a different row, join-vs-ban can leave a banned member |
| A8 | Phase 3 adds `typing` and Phase 4 adds `activity`/`read` as the first members of the client-message union (D-49, 03 D-24, 04 D-02) | Locked-decision notes | Low |
| A9 | The Phase 8 seed imports and calls the create/join write steps and `run_after_commit` outside HTTP (08 D-37, S-47) | Pattern 4 | Medium: write steps must not depend on request objects |
| A10 | Phase 7 extends the chat-list item with dialog partner fields and Phase 4 with unread fields (07 D-18, 04 "chat-list response gains the capped unread count") | Open Question 1 | Medium: a flat room-only item would need a breaking reshape |
| A11 | The chat list is returned unpaginated | Open Question 1 | Medium: departs from the offset-list rule as D-30 does; needs the planner's explicit choice |

## Open Questions (RESOLVED)

1. **Chat list endpoint shape and paging.** RESOLVED
   - What we know: D-42 puts the whole room object in the chat list; Phase 4 adds unread fields; Phase 7 adds dialogs with partner fields; the sidebar needs every chat; PERF-03 sizes ~20 rooms + 50 dialogs, but ROOM/3.1 allows unlimited rooms.
   - What's unclear: CONTEXT does not say whether `GET /api/v1/chats/` uses `PaginatedResponse`.
   - Recommendation: unpaginated `list[ChatListItem]` with `{chat_id, kind, room}` (`room` null for dialogs later), one query scoped by `chat_members.user_id` (plan above), recorded as a deliberate departure like D-30. A paged list would silently hide rooms past 100 in the sidebar.
   - Resolution: plan 02-08 adopts the recommendation: `GET /api/v1/chats/` returns an unpaginated `list[ChatListItem]` with `{chat_id, kind, room}` from one query scoped by `chat_members.user_id`, recorded in that plan's decisions as a deliberate departure from the offset-list rule like D-30. Plans 02-10 and 02-14 read it through `useChats()`.
2. **Join when already a member.** RESOLVED
   - Recommendation: PK violation → 409 "You are already a member of this room" (rule: duplicate → 409); the catalog shows [Open] so the UI never sends it except in races.
   - Resolution: plan 02-07 maps the `pk_chat_members` violation to 409 "You are already a member of this room" and tests the double join.
3. **`DELETE /api/v1/sessions/{id}` on the caller's own current session.** RESOLVED
   - D-39 hides the button on the current row; the API need not forbid it. Recommendation: allow (it ends the session and closes its sockets; the cookie stays but resolves to nothing, so the next request is 401).
   - Resolution: plan 02-06 allows it: the delete is scoped to the caller's own sessions and treats the current one like any other. Plan 02-12 shows [Log out] only on non-current rows (D-39).
4. **History item order.** RESOLVED
   - Recommendation: ascending `seq` for newest, `before_seq` and `after_seq` pages alike, so all merges share one shape. This is a contract choice for Phase 3, not an incidental sort.
   - Resolution: plan 02-08 returns items in ascending `seq` for every cursor and records it as a contract; plan 02-13's `mergeMessages` relies on that one order.
5. **Where the hub instance lives.** RESOLVED
   - The skill says "The hub and presence tracker are created there" (lifespan). Services, the Phase 8 seed (hub events "reach no socket") and tests all need to import it, and Phase 2 needs no startup or shutdown work (1012 is automatic). Recommendation: module-level `hub = Hub()` in `app/realtime/hub.py`, like `session_service`; record the deviation (K001). Phase 4 starts its one-second presence task in the lifespan.
   - Resolution: plan 02-02 creates the module-level `hub = Hub()` in `app/realtime/hub.py` and records the deviation from the skill's lifespan line in its SUMMARY (K001); Phase 2 adds no lifespan work.
6. **Room-name pattern reuse.** RESOLVED
   - D-09 uses the username charset; `USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}")` already exists in `backend/app/schemas/user.py`. Recommendation: reuse it (K010) without the reserved-username list, which D-09 does not extend to rooms.
   - Resolution: plan 02-05 validates room names with `USERNAME_PATTERN.fullmatch` after lowercasing, without the reserved-username list.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | testcontainers Postgres, compose, probes | ✓ | 29.8.2 | — |
| `chat-backend` image (pinned Python deps) | WS/ORM probes, `ws_smoke.py` via `docker compose exec` | ✓ | FastAPI 0.165.0, uvicorn 0.54.0, websockets 17.4 | — |
| `postgres:18-alpine` | tests, EXPLAIN checks | ✓ | 18.7 | — |
| Node (host) | `npx vitest`, `npm install`, `gen:api` | ✓ | v26.12.0 (image builds use node:24-alpine) | — |
| uv (host) | backend tests, `gen:api` | ✓ | 0.11.21 (Dockerfile pins 0.13.10) | — |
| Python (host) | `scripts/smoke.py` (stdlib) | ✓ | 3.14.3 | — |
| npm registry | three new packages | ✓ | — | — |

**Missing dependencies with no fallback:** none.
**Missing dependencies with fallback:** none.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Backend | pytest 9.2.0 + pytest-asyncio 1.5.0 (session loop) + testcontainers 4.15.0 on `postgres:18-alpine`; savepoint `db` fixture in `backend/tests/conftest.py` |
| Frontend | vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1; `fetch` stubbed in `src/test-setup.ts` |
| Config file | `backend/pyproject.toml`, `frontend/vite.config.ts` (both exist) |
| Quick run command | `cd backend && uv run pytest tests/test_realtime tests/test_api/test_messages.py -x -q` ; `cd frontend && npx vitest run src/ws` |
| Full suite command | `cd backend && uv run pytest -x -q && uv run ruff check . && uv run mypy app` ; `cd frontend && npx vitest run && npx tsc --noEmit && npx biome check .` |
| Phase gate | `docker compose up --build -d --wait`, `python3 scripts/smoke.py`, `docker compose exec -T backend python - < scripts/ws_smoke.py`, PERF-04 stop/start check, manual browser checks below |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ROOM-01 | create 201 with room object + owner; 409 "This room name is taken" (case-insensitive via lowercasing); 422 bad charset/length, description > 200 or multiline; owner row role admin; private room not in catalog | api + service | `uv run pytest tests/test_api/test_rooms.py -k create -x` | ❌ Wave 0 |
| ROOM-02 | catalog: public only, ordered by name, envelope math, member count includes owner, is_member flag | api | `uv run pytest tests/test_api/test_rooms.py -k catalog -x` | ❌ Wave 0 |
| ROOM-03 | search substring over name and description, case-insensitive; `%` and `_` literal; > 100 chars → 422 | api | `uv run pytest tests/test_api/test_rooms.py -k search -x` | ❌ Wave 0 |
| ROOM-04 | join public → member, `last_read_seq = last_seq`; private → 403 text; banned (row in `room_bans`) → 403 text + catalog `is_banned`; already member → 409 | api + policy | `uv run pytest tests/test_api/test_rooms.py tests/test_policy.py -k join -x` | ❌ Wave 0 |
| ROOM-07 | member leave 204 + `membership.revoked` to leaver's socket + `member.left` to others; owner → 403 text; DB FK blocks owner delete | api + ws + migration | `uv run pytest tests/test_api/test_rooms.py tests/test_realtime/test_ws.py -k leave -x` | ❌ Wave 0 |
| MSG-01 | 3,072-byte emoji text 201; 3,073+ bytes 422 with exact text; blank and NUL 422; multiline preserved | schema + api | `uv run pytest tests/test_api/test_messages.py -k "size or blank or nul" -x` | ❌ Wave 0 |
| MSG-01 (UI) | byte counter after 90 %; red + disabled over limit; Enter vs Shift+Enter; IME Enter ignored; pending → "Not sent" + Retry with same id | component | `npx vitest run src/components/Composer.test.tsx` | ❌ Wave 0 |
| MSG-06 | history ascending by seq; keyset `before_seq`/`after_seq` with `has_more`; both cursors → 422; non-member 403; unknown 404 | api | `uv run pytest tests/test_api/test_messages.py -k history -x` | ❌ Wave 0 |
| MSG-06 (concurrency) | N concurrent sends on separate committing connections → seq 1..N gapless (Phase 8 race pair 6 reuses it) | service, committing fixture | `uv run pytest tests/test_services/test_message.py -k concurrent -x` | ❌ Wave 0 |
| MSG-08 | messages sent while user B has no socket are returned by B's next history fetch | api | `uv run pytest tests/test_api/test_messages.py -k offline -x` | ❌ Wave 0 |
| MSG-09 | POST by A → B's socket (in-loop driver) receives `message.created` with full message incl. `author` and `client_msg_id`; publish never awaits a socket; full queue (257 frames, no reader) → close 1013 | ws + hub unit | `uv run pytest tests/test_realtime -x` | ❌ Wave 0 |
| MSG-10 | duplicate `client_msg_id` → 409 and one row; handshake subscribes before accept (event queued during handshake delivered after accept); client merge dedupes by seq, reconciles pending by `client_msg_id`; 4401 stops reconnect; 1013/1012/1006 reconnect after `/users/me` 200 | api + ws + unit (frontend) | `uv run pytest tests/test_api/test_messages.py -k duplicate -x` ; `npx vitest run src/ws` | ❌ Wave 0 |
| PERF-04 | messages survive `docker compose stop && docker compose start` | smoke (phase gate) | send via smoke, restart, fetch history — `python3 scripts/smoke.py` extension or manual step 4 | ❌ Wave 0 |
| UI-02 | top menu labels in order; Profile ▼ → "Change password" → `/profile`; sidebar sections and empty texts; right panel blocks; `/private-rooms`, `/contacts` placeholders; `/change-password` gone | component | `npx vitest run src/components` | ❌ Wave 0 |
| UI-03 | no room open → both groups open; entering a private room leaves only Private open; search forces matching groups open | component | `npx vitest run src/components/Sidebar.test.tsx` | ❌ Wave 0 |
| UI-08 | tokens in `index.css`; no avatars/bubbles/shadows | manual + grep | `grep -n "@theme" frontend/src/index.css` | ❌ Wave 0 |
| SESS-02 | DELETE own other session 204 and its socket gets 4401; another user's id 404; sign-out and password reset also close sockets with 4401; Sessions row shows [Log out] except current | api + ws + component | `uv run pytest tests/test_api/test_sessions.py tests/test_realtime/test_ws.py -k "logout or session" -x` ; `npx vitest run src/pages/SessionsPage.test.tsx` | partial (`test_sessions.py`, `SessionsPage.test.tsx` exist) |
| Security | wrong/missing Origin → handshake refused (HTTP 403 / ASGI close before accept); no cookie → refused; Origin with port compares to `Host` | ws | `uv run pytest tests/test_realtime/test_ws.py -k origin -x` | ❌ Wave 0 |
| K029 | EXPLAIN plans for members, history, resync, catalog counts, chat list | manual check (skill procedure) | seeded DB, `EXPLAIN (ANALYZE, BUFFERS)` of the compiled repository statements | n/a |

Per K020, prove each test bites: drop the publish, swap commit and publish, remove the 1013 close, remove the Origin check, remove `hub.close_session` from logout, remove the FK — each must turn a test red.

### Sampling Rate
- **Per task commit:** the task's own test file + `ruff`/`mypy` (backend) or `tsc`/`biome` (frontend).
- **Per wave merge:** full backend and frontend suites.
- **Phase gate:** full suites green, `docker compose up --build`, both smoke scripts, manual checks, then `/gsd-verify-work`.

### Manual checks (browser)
1. Two browsers (A and B) in the same public room: A's message appears in B within 3 s, in order; emoji and line breaks intact.
2. B goes offline (close all B tabs), A sends 3 messages, B reopens: all 3 visible once.
3. With B open, stop the backend for ~10 s (`docker compose stop backend`, then start): B shows "Reconnecting…", then every missed message exactly once, no duplicates; the composer stayed usable (a send during the outage ends "Not sent" + Retry, and Retry works after reconnect).
4. `docker compose stop && docker compose start`: history unchanged (PERF-04).
5. From browser A's Sessions screen, log out browser B's session: B's tabs land on `/login?session=ended` with "Your session has ended. Sign in again." within a second; the tab that signs itself out does not show that notice.
6. Enter a room: sidebar compacts to the active group; leave a room (confirm dialog, Cancel focused); the room drops from every tab of that user with "You left #name" in the tab that had it open.
7. Open the app via `http://127.0.0.1:8080` too: realtime still works (Pitfall 1).

### Wave 0 Gaps
- [ ] `tests/test_realtime/__init__.py`, `tests/test_realtime/test_hub.py`, `tests/test_realtime/test_ws.py`
- [ ] In-loop ASGI WebSocket helper (Code Examples) in `tests/conftest.py`, plus monkeypatching `SessionLocal` in `app.realtime.ws` inside the `db` fixture (same pattern as `auth_module`), plus an autouse fixture that resets hub state between tests
- [ ] A committing-connection fixture for the concurrent-send test (TRUNCATE cleanup; Phase 8 D-25 uses the same shape)
- [ ] `tests/test_policy.py`, `tests/test_api/test_rooms.py`, `test_chats.py`, `test_messages.py`, `tests/test_services/test_room.py`, `test_message.py`
- [ ] Frontend: a `FakeWebSocket` stub (`vi.stubGlobal("WebSocket", ...)`) in `src/test-setup.ts`; a `VirtuosoMockContext` wrapper in `src/test-utils.tsx`
- [ ] `npm install --save-exact radix-ui@1.8.1 react-virtuoso@4.18.24 zustand@5.1.0` (after the `checkpoint:human-verify` for the two SUS packages)
- [ ] `scripts/ws_smoke.py` (runs inside the backend container against `http://web` with `Origin: http://web`; signs in two users over REST, opens two sockets with the `websockets` client, sends, asserts delivery < 3 s, logs one session out, asserts close 4401)

## Security Domain

ASVS level 1, enforcement on (`.planning/config.json`: `"security_enforcement": true`, `"security_asvs_level": 1`, `"security_block_on": "high"`).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no change | Phase 1 cookie sessions reused for the handshake |
| V3 Session Management | yes | Server-side session rows; logout by id scoped to the owner; sockets closed with 4401 after commit on every session end (D-39 to D-41); no token in the WS URL |
| V4 Access Control | yes | Every decision in `app/policy.py` (read, post, join refusal, leave, readable chat ids for subscription, batched bans); every chat-scoped query filters `chat_id`, every user-scoped query the user id; server chooses socket topics |
| V5 Validation, Sanitization, Encoding | yes | Pydantic: UTF-8 byte limit, NUL, blank, name regex, description length/newline, `q` max 100 + ILIKE autoescape, query param bounds; DB CHECKs as backstop; React text rendering, no `dangerouslySetInnerHTML` |
| V6 Cryptography | no | — (UUIDs are identifiers, not secrets) |
| V13 API / WebSocket | yes | Origin == Host before `accept()`; malformed frames ignored; bounded outbound queue (memory DoS); uvicorn ping timeout for dead peers |

### Known Threat Patterns for FastAPI WebSocket + Postgres chat

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Cross-site WebSocket hijacking | Spoofing | Origin netloc must equal Host; reject missing Origin; SameSite=Lax cookie (Phase 1) |
| IDOR on `chat_id` (history, send, members) | Information disclosure | `policy.can_read_chat` / `can_post` on every route; 404 vs 403 per rule file |
| Stale subscription after leave (later ban) | Information disclosure | Per-user lock around handshake subscribe and revoke (Pitfall 2); unsubscribe in the same service function after commit |
| Logged-out browser keeps live feed | Elevation / Information disclosure | `hub.close_session(id, 4401)` after commit on logout, sign-out, reset |
| Slow or malicious consumer exhausts memory | Denial of service | Queue of 256 frames; full → close 1013 (D-06) |
| Oversized or NUL message crashes insert | Denial of service | Byte check + NUL check in schema (422), CHECK in DB |
| LIKE wildcard / long-pattern search | Denial of service | autoescape, `max_length=100`, page limit |
| Private room leaks via catalog | Information disclosure | `visibility = 'public'` in the single catalog query; members endpoint requires membership |
| Duplicate sends on retry | Tampering (integrity) | `UNIQUE (chat_id, author_id, client_msg_id)` → 409 + resync |
| Stored XSS via message text or room description | Tampering | plain-text React rendering, `white-space: pre-wrap` |

## Sources

### Primary (HIGH confidence — probed this session on the pinned images)
- `chat-backend:latest` image (FastAPI 0.165.0, Starlette 1.10.0, uvicorn 0.54.0, websockets 17.4, Pydantic 2.14.4, SQLAlchemy 2.1.9): handshake close codes, shutdown 1012, ping config and sansio source, discriminated union JSON/OpenAPI output, `icontains(autoescape=True)` compile, in-loop ASGI driver, ORM refresh and Row→schema
- `postgres:18-alpine` (18.7): composite FK behaviour incl. Phase 6 extension, CHECKs, NUL, client_msg_id uniqueness with NULLs, seq concurrency, EXPLAIN (ANALYZE, BUFFERS) plans
- `frontend/node_modules/.bin/openapi-typescript` 7.13.0: union output
- npm packs of radix-ui 1.8.1, react-virtuoso 4.18.24, zustand 5.1.0: export names, prop names, `VirtuosoMockContext`, peer metadata; vitest probe with the project's pinned frontend versions (jsdom behaviour of Virtuoso and Radix)
- Backend mypy (repo venv, `--no-sync`): `[method-assign]` on `app.openapi = ...`
- Repository files read this session: `backend/app/**`, `backend/tests/conftest.py`, `test_sessions.py`, `test_migrations.py`, `frontend/src/**`, `frontend/nginx.conf`, `docker-compose.yml`, `scripts/smoke.py`, rule file, skill and templates, all phase CONTEXT files 03–09

### Secondary (MEDIUM/LOW — official docs via webfetch, classify-confidence LOW)
- https://fastapi.tiangolo.com/how-to/extending-openapi/ — `custom_openapi` caching pattern
- https://nginx.org/en/docs/http/websocket.html — Upgrade/Connection headers, 60 s read timeout, pings, `proxy_http_version` note
- https://www.uvicorn.org/settings/ — fetch failed (DNS); the same facts were taken from the installed uvicorn source instead

### Tertiary (LOW)
- Training knowledge for the items in the Assumptions Log

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — every version read from the running image or npm registry; legitimacy seam run
- Architecture: HIGH (backend) / MEDIUM (frontend) — backend mechanics probed on exact versions; frontend wiring reasoned from probed library surfaces, not run in a browser
- Pitfalls: HIGH for 1, 3, 7, 8, 9, 11, 12, 13 (evidence above); MEDIUM for 2, 4, 5, 6 (reasoned from verified behaviour); 10 rests on A4

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (pinned versions; re-check only if a pin changes)
