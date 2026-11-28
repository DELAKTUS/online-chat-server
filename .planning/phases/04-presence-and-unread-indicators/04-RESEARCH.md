# Phase 4: Presence and Unread Indicators - Research

**Researched:** 2026-11-27
**Domain:** Per-tab presence aggregation over the in-process WebSocket hub (FastAPI/Starlette + uvicorn), unread read-cursor counts in PostgreSQL, React presence/unread UI and tab title
**Confidence:** HIGH for the server mechanics (probed this session), MEDIUM for wiring into Phase 2 code that does not exist yet

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Idle detection: who decides AFK and what counts as interaction
- **D-01:** The server decides when a tab is idle, not the tab [S-58]. The server keeps a last-activity time per connection and checks every connection once per second. A connection is idle when more than 60 seconds have passed since its last activity. A user is AFK when they have at least one connection and every connection is idle (PRES-03). A tab's own timers never decide a status, because browsers delay or stop timers in hidden and frozen tabs. This replaces the "report active/idle on transitions" variant in ARCHITECTURE Pattern 8. — **Reversibility:** costly — undoing it changes the client activity message, the presence tracker, the client hook and the Phase 8 traffic numbers.
- **D-02:** A tab reports interaction with an `activity` message that carries `idle_ms`: the milliseconds since the last interaction in that tab [S-58]. The message uses the Phase 2 envelope (S-04). A tab sends at most one activity message per 5 seconds. The first interaction after a quiet period is sent at once. The last interaction of each 5-second window is sent at the end of the window. The server sets the connection's last activity to the receive time minus `idle_ms`, and never moves it backward. The server clamps `idle_ms` to 0 to 61000, so a reported value of 60000 or more starts the connection idle. Result: AFK shows 60 to 61 seconds after the last real interaction, and the return to online shows within network latency (PRES-03, PRES-05). Worst case traffic is about 60 messages per second with all 300 users moving the mouse.
- **D-03:** Right after its socket opens, each tab sends one activity message with the time since its last interaction [S-58]. Loading the page in a visible tab counts as an interaction. A tab loaded while hidden, with no interaction yet, reports the maximum `idle_ms` and starts idle. The socket counts toward the user's presence from that first message. So a hidden tab that reconnects after a server restart or a network loss stays idle, and a freshly opened tab shows online without passing through AFK. A socket that has sent no activity message 5 seconds after opening counts as idle from then on, so an open tab never leaves its user offline (PRES-04).
- **D-04:** These events count as interaction with a tab: `keydown`, `pointerdown`, `pointermove`, `wheel`, the tab becoming visible, and the window gaining focus (PRES-02). Scroll events do not count, because the message list scrolls itself when new messages arrive. A tab becoming hidden is never treated as idle by itself; only 60 seconds without interaction makes it idle (PRES-03).

### Offline detection for closed, sleeping and discarded tabs
- **D-05:** Closing a tab or killing the browser closes its socket at once. When that was the user's last socket, the user turns offline after the settled 1-second debounce (PRES-04, PRES-05).
- **D-06:** A browser that dies silently (laptop sleep, network loss, power loss) is found by WebSocket protocol pings from uvicorn: a ping every 20 seconds, with 20 seconds to answer. The compose command states both values explicitly. Such a user turns offline 21 to 41 seconds after the browser died. No JavaScript heartbeat is built. The nginx `/ws` read and send timeouts stay well above the 20-second ping interval. Accepted limit: the 2-second bound (PRES-05) covers propagation of a change, not detection of a dead browser, and no option reaches 2 seconds for a dead peer.
- **D-07:** A frozen background tab keeps its socket, because the browser answers protocol pings without running page code. It shows AFK after 60 seconds and never offline while the browser keeps it. A tab the browser discards closes its socket and counts as gone ("closed/offloaded by browser", PRES-04).
- **D-08:** While a tab's own socket reconnects, its presence markers for other users keep their last known values. After the new socket is open and subscribed, the tab fetches the REST presence snapshot and replaces every marker; presence events that arrive later overwrite the snapshot. No fourth "unknown" marker exists (PRES-01).

### Right panel: presence markers on owner, admins and members
- **D-09:** The right panel shows, top to bottom: "Room info", "Public room" or "Private room", "Owner: ● alice", "Admins" with one row per admin, "Members (38)" with one row per member, then the room action buttons (UI-04).
- **D-10:** Every name carries a presence marker: the Owner line, each Admins row and each Members row (UI-04, SC1). "Admins" lists every admin, owner included, and "Members (N)" lists everyone in the room, owner and admins included; N counts everyone. Both follow the Appendix B wireframe and §2.4.7 (the owner is always an admin). The owner therefore appears three times and each other admin twice.
- **D-11:** A status is drawn as glyph plus name, with a text suffix for the two non-online states: "● alice", "◐ carol (AFK)", "○ mike (offline)" (PRES-01). The marker replaces the "-" bullet the wireframe draws in the Admins list. Colour is optional decoration and never the only carrier of the status. Screen readers skip the glyph and read the status word, "online" included. Phase 7 reuses this marker. The Phase 6 Manage room Members tab shows the status word alone ("online", "AFK", "offline") in its Status column, as Appendix B draws it. Sidebar CONTACTS rows (Phase 7) show the glyph and the screen-reader status word but no visible suffix, as Appendix B draws them ("◐ Bob", "○ Carol (2)"); every other place keeps the suffix.

### Member order inside panel groups and live re-sorting
- **D-12:** Inside the Admins group and the Members group, rows are ordered online first, then AFK, then offline; inside each status, by username in ascending order [S-64] (UI-04). Before presence exists, the Phase 2 panel uses the same order without the status key: username ascending.
- **D-13:** The right panel re-sorts at once on every presence change [S-64]. Rows are identified by user id, and any row action targets the user id, never the row position, so a row that moves under the pointer cannot send an action to the wrong user. Changes are not batched.
- **D-14:** The Phase 6 Manage room Members tab orders rows by role (Owner, Admin, Member), then by the D-12 status order, then by username, as in the Appendix B wireframe. It keeps the order it had when it was opened or last searched [S-64]. Its rows carry Ban and Remove from room buttons, and a row that moves just before a click could hit the wrong person.

### When a room counts as read
- **D-15:** A chat counts as read only while it is open in a tab whose page is visible [S-31] (NOTF-03). A tab that becomes visible with a chat open marks that chat read at once. Messages that arrive in a chat open in a hidden tab (a background tab or a minimised window) stay unread in every tab. Window focus is not required, so two windows side by side both count as seen.
- **D-16:** In an open, visible chat every arriving message is read at once, also while the user is scrolled up in older history [S-31]. Scroll position never changes read state; the Phase 3 affordance must not use the read cursor. — **Reversibility:** costly — Phase 3's affordance and Phase 7's contact unread are built on this rule.
- **D-17:** Opening a chat moves the read cursor to the newest message the tab knows of, so the whole indicator clears on open, however many unread messages lie above the first page [S-31] (NOTF-03). The cursor only moves forward and never past the chat's last message, so a stale tab cannot bring a badge back.
- **D-18:** Only the `read` message from a tab moves the cursor after joining [S-31]. Sending a message does not move it; own messages never count anyway. The server stores the cursor and tells all of the user's sockets, so every tab clears the indicator and the title together.

### What counts toward unread and how the number is shown
- **D-19:** The indicator is the count in parentheses after the name: "general (3)" [S-31] (NOTF-01). A count of 100 or more shows as "general (99+)". The server caps each chat's count at 100. At zero there are no parentheses.
- **D-20:** Every message after the read cursor that the viewer did not write counts [S-31]: text, attachment-only messages (Phase 5) and messages whose author account was deleted (author empty) (NOTF-01). A message with no author counts as "not the viewer's"; a naive "author is not me" filter would drop it.
- **D-21:** When an unread message is deleted, it leaves the count in every tab of every member without a reload [S-31]. `message.deleted` carries `chat_id`, `seq` and `author_id`, which is null for a deleted account (Phase 3 D-35), so a tab lowers the count as D-27 says. A capped count of 100 is not lowered; the next chat-list refresh corrects it. An edit never changes a count and never makes a read message unread.
- **D-22:** Joining a room and rejoining it after leaving both start the read cursor at the room's latest message, so a room shows no unread count right after joining [S-31]. Phase 6 invitation acceptance follows the same rule. This holds whatever Phase 2 decides about history visible to new members (S-14).
- **D-23:** When the user loses access to a chat (leave, removal, room ban, room deletion), the chat leaves the list and its count leaves the tab title at once [S-31].

### Browser tab title
- **D-24:** The tab title is "(5) Chat" when the user has unread messages and "Chat" at zero [S-31] (NOTF-04). Every tab of the user shows the same title.
- **D-25:** The title number is the sum of the counts of all the user's chats: rooms now, personal dialogs from Phase 7 [S-31] (NOTF-04). It uses the badge cap: a sum of 100 or more shows as "(99+) Chat". The sum counts messages, not chats with unread messages.
- **D-26:** Withdrawn after review. What a collapsed room group shows is accordion compaction (UI-03, S-17), which Phase 2 owns. This phase's need is in the S-17 line below.
- **D-27:** A tab acts on `message.deleted` only when the seq is after that chat's read cursor [S-31, S-24]. It then lowers that chat's count by one when `author_id` is not the viewer; a null `author_id` counts as not the viewer's (D-20). This holds whether or not the tab holds the message, so no refetch is needed. The count never drops below zero, and a capped count of 100 is not lowered (D-21). The server count already skips the deleted row (Phase 3 D-01, D-05), so the next chat-list refresh agrees.

### Carried forward (locked before this discussion)
- Presence model [S-30]: one WebSocket per tab, combined per user; online if any tab is active, AFK when connected and every tab idle over 60 seconds, offline when no socket is left, debounced about 1 second so a reload does not flap; events only on a change of the combined status, sent to sockets subscribed to any chat the user belongs to (personal dialogs included), subject to S-42; a REST presence snapshot on connect; markers ● online, ◐ AFK, ○ offline. Source: `.planning/research/ARCHITECTURE.md` Pattern 8 and Key Data Flow 4; `.claude/CLAUDE.md` Web Stack Patterns; `.planning/reference/requirements-v4.txt` §2.2.2-2.2.3, §5, Appendix B.
- The status words are exactly "online", "AFK" and "offline". Source: requirements-v4 §2.2.1, PRES-01.
- Unread data [S-31 settled part]: `chat_members.last_read_seq` per member; unread is messages after it written by someone else; capped on the server; shown as a count in parentheses; a read event reaches all of the user's sockets. Source: `.planning/research/ARCHITECTURE.md` Data Model Sketch; requirements-v4 Appendix B; `.planning/research/PITFALLS.md` Pitfall 13.
- NOTF-04 counts unread messages, not chats with unread messages. Source: `.planning/REQUIREMENTS.md` NOTF-04.
- Unified chat tables [S-01]: `chats`, `chat_members` with `last_read_seq`, `messages` keyed by `(chat_id, seq)` with a nullable `author_id`. Rooms and personal dialogs share them. Source: Phase 2, settled.
- Per-chat seq cursor [S-02]: unread is `seq > last_read_seq`; after a reconnect the client refreshes the chat list and loads newer messages of open chats with `after_seq`; no server replay buffer; publish only after commit. Source: Phase 2, settled; `.claude/rules/fastapi-service-architecture.md`.
- Transport [S-03]: REST for commands; WebSocket for server events plus the `activity` and `read` client messages; cookie auth and Origin check before accept; the server chooses each socket's subscriptions from membership; one uvicorn worker; in-process hub; no Redis or broker. Source: Phase 2, settled; `.planning/PROJECT.md` Key Decisions.
- Layout [S-15]: rooms and contacts on the left, messages in the centre, members panel on the right. Source: Phase 2, settled; `.planning/PROJECT.md` Key Decisions.
- Right panel grouping Owner / Admins / Members follows Appendix B. Source: requirements-v4 Appendix B; S-18 note.
- Usernames are stored and shown lowercase, so the wireframe's "Alice" shows as "alice". Source: `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` D-07.
- Presence lives only in process memory. Source: `.planning/research/ARCHITECTURE.md` Pattern 8 ("In-memory only").
- Nothing writes to the session row per request. Source: `01-CONTEXT.md` D-05.
- The tab-title unread count is a project Key Decision and is now NOTF-04. Source: `.planning/PROJECT.md` Key Decisions.
- Unread counts for all of a user's chats come with the chat list from one grouped query, never one count per chat, and are refreshed on reconnect. New messages in chats that are not open raise the local count. Source: `.planning/research/PITFALLS.md` Pitfall 13; `AGENTS.md` K029, K032.
- Plain text rendering and a classic look. Source: UI-08; requirements-v4 §5.

### Aligned with phases discussed in parallel
- Phase 2 decided: each WebSocket frame is one JSON object with a `type` field, named as a dotted resource plus past tense (e.g. `message.created`); the payload sits under a named resource key and events carry full objects; the server events form one Pydantic discriminated union, emitted into the generated TS types through an `app.openapi` override; a removal event carries only the ids of what is gone, under the resource key; client-to-server messages form a second Pydantic discriminated union with bare names (`activity`, `read`, `typing`), also emitted through the `app.openapi` override and parsed by the `/ws` handler; frames that fail to parse are ignored; close code 1013 means reconnect and resync, 4401 means stop [S-04] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-01, D-02, D-03, D-04, D-05, D-07, D-48, D-49). This phase builds on it: a presence-change event and a read-state event named in that convention and added to the server-event union, and the client messages `activity` (with `idle_ms`) and `read` added to the client-message union.
- Phase 2 decided: each socket has one bounded outbound queue of 256 frames, drained by one writer task; publish serializes an event once and puts it on every subscribed queue without waiting; a full queue closes that socket with code 1013, and the client reconnects with backoff and resyncs [S-05] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-06). This phase builds on it: presence and read events go through the same queue as message events; a socket closed for a full queue rebuilds presence from the snapshot (D-08) and unread from the chat-list refresh.
- Phase 2 decided: `rooms.owner_id` NOT NULL is the only ownership record, and the DB column `chat_members.role` is `admin` or `member` (the owner's row is `admin`); API member rows report the owner as role `owner`, computed in the query; the owner counts as an admin and is listed under Admins; there is no ownership transfer, and the owner sees "You own this room and cannot leave it." [S-09] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-08, D-37, D-42). This phase builds on it: "Admins" lists the member rows with API role `owner` or `admin`, so the owner is included (D-10); the "Owner:" line and the visibility come from the chat list's room object (`owner {id, username}`, `visibility`), with no extra request (K032).
- Phase 2 decided: new and rejoining members read the full room history; join and rejoin set `last_read_seq` to the chat's current `last_seq`, so a new member starts with nothing unread [S-14] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-17). This phase builds on it: D-22 states the same rule, and Phase 6 invitation acceptance follows it.
- Phase 2 decided: the sidebar shows Search, then ROOMS with Radix Accordion groups "Public Rooms" and "Private Rooms", then CONTACTS and [Create room]; entering a room leaves only the active room's group open, and rooms are alphabetical; the space after a room name holds the Phase 4 "(N)"; a collapsed group still lists every room with unread messages, each with its "(N)", and hides the rest [S-17] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-24, D-25, D-26, D-27, D-28, D-43). This phase builds on it: the count "(N)" sits in that space (D-19), and a room's count stays visible in every sidebar state, collapsed groups included (NOTF-01).
- Phase 2 decided: the panel shows "Room info", "Public room"/"Private room", "Owner: <name>", "Admins" (owner included) and "Members (N)"; one unpaginated members endpoint returns up to about 1000 rows (`user_id`, `username`, `role` owner|admin|member, `joined_at`); the list renders virtualised, is patched by `member.joined`/`member.left` and is refetched after reconnect; the interim order is username ascending, case-insensitive, on the client; room info comes from the chat list's room object (`visibility`, `owner {id, username}`) [S-18] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-29, D-30, D-31, D-42). This phase builds on it: the client holds the whole member list, so D-12 orders it on the client from the presence map and replaces the interim order, and D-13 re-sorts it live.
- Phase 2 decided: the look is dense and flat, system sans-serif at 14 px and 13 px for timestamps and member lists, light-grey side panels and 1 px gray-300 borders, one blue accent, no avatars, shadows or bubbles; status glyphs are ● ◐ ○; tokens are defined once in `frontend/src/index.css` with Tailwind v4 `@theme` [S-22] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-23). This phase builds on it: glyphs, counts and any status colour use those tokens; Phase 4 adds no visual system.
- Phase 3 decided: a delete removes the row for good and leaves a seq gap, with no tombstone; the message stops counting as unread at once; one event `{"type": "message.deleted", "message": {"chat_id", "seq", "author_id"}}` (author_id is null for a deleted account) goes to `chat:{id}` after commit, for author and admin deletes alike [S-24] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-01, D-02, D-03, D-04, D-05, D-06, D-35). This phase builds on it: the server count needs no "not deleted" filter, and tabs lower counts from `seq` and `author_id` (D-21, D-27).
- Phase 3 decided: older pages of 50 load at the top behind a fixed-height status row; the pill "New messages (3) ↓" keeps its own count, which resets at the bottom and on chat switch, and does not use the read cursor; scroll position never changes read state, so an open chat counts as read wherever the reader has scrolled [S-29] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-27, D-28, D-31, D-32, D-33, D-34). This phase builds on it: D-16.
- Phase 7 decided: a dialog counts toward the presence audience only while the pair are friends and neither has banned the other; after an unfriend or a ban, each sees the other's presence only through a shared room; a user ban does not touch rooms, and the banned user is not told [S-42] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-27, D-28, D-29, D-30, D-31, D-36, D-37). This phase builds on it: the presence audience is computed in one place from chat subscriptions, and it leaves out a dialog unless the pair are friends and neither has banned the other.
- Phase 2 decided: each chat has the URL `/chats/:chatId` and opens with its latest 50 messages anchored at the bottom, with no new-messages marker; on reconnect the open chat fetches `after_seq` pages until `has_more` is false and merges them by seq, and the chat list refreshes; the browser `open` event fires only after every topic is subscribed, so the presence snapshot starts on `open`; the reconnect hook retries at once on window `online` and when the tab becomes visible [S-60] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-18, D-19, D-44, D-45). This phase builds on it: a chat opens at its latest message, so D-17 clears the whole indicator on open; D-08 fetches the snapshot on `open`; a returning tab reconnects at once.

### Claude's Discretion
- Exact names of the presence and read events and of the `activity` and `read` message fields, within the Phase 2 convention.
- Whether presence events are coalesced over a short window (Pitfall 26 suggests 250-500 ms), as long as every change still reaches others within 2 seconds.
- How `read` sends are coalesced while messages stream into an open chat.
- The exact nginx `/ws` timeout values, as long as they stay well above the ping interval.
- Whether member presence rides in the members response or comes only from the snapshot; how the presence map and unread counts split between the query cache and a small store.
- Test design: a fake clock for the sweep and the `idle_ms` clamp, two-tab browser tests for PRES-02 to PRES-04, a stopped-client test for D-06, and a count test with an author-less message (D-20).

### Deferred Ideas (OUT OF SCOPE)
- Desktop notifications for chats not in focus (NOTF-05, v2).
- Jump to the first unread message and an unread divider (MSG-14, v2).
- Flashing tab title or a favicon badge.
- A "last seen" time for offline users.
- A status the user picks (away, do not disturb, invisible).
- Muting a room so it shows no count and stays out of the title.
- A separate mention count (MSG-13, v2).
- An unread total on collapsed group headers.
- Batched re-sorting of the member list, only if the Phase 8 load test shows live re-sorting is disruptive in 1000-member rooms.
</user_constraints>

### Decisions awaiting user confirmation
None. 04-CONTEXT.md has no decision marked "(advisor's reading; confirm if wrong: ...)" [VERIFIED: grep of 04-CONTEXT.md for "confirm if wrong" returned nothing]. Note that this phase builds on Phase 7 D-31 (presence audience excludes dialogs of non-friends), which is not marked either.

## Locked Decisions Contradicted by Evidence
None. Two notes for the planner, neither contradicts a decision:
- **D-08 wording vs. a fetch race.** "Presence events that arrive later overwrite the snapshot" is correct only if events that arrive *while the snapshot request is in flight* are replayed after the snapshot is applied. Applied naively (replace the map when the response lands), an event generated after the server built the snapshot but delivered before the HTTP response is lost. The fix (buffer and replay, Pattern 4) keeps D-08's intent with no server change.
- **D-07 rests on an unverified browser behaviour** (a frozen tab still answers protocol pings). Chrome's Page Lifecycle guide says "JavaScript timers and fetch callbacks don't run" in frozen pages and tells developers to "close any open Web Socket connections" before freezing; it says nothing about pong replies [CITED: developer.chrome.com/docs/web-platform/page-lifecycle-api]. If a browser does not answer, that tab's socket fails the ping after 20-40 s and the user shows offline while the frozen tab stays in the tab strip, which §2.2.3 ("closed/offloaded by browser as inactive") arguably allows. Logged as A5; no plan change.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PRES-01 | Every contact and room member shown online, AFK or offline | Pattern 4 (snapshot + events into one presence map), Pattern 6 (marker component), Pitfall 4 (joiner visibility) |
| PRES-02 | Online while active in at least one tab | Pattern 1 (tracker: online if any counted connection active within 60 s), Pattern 2 (activity hook, D-04 events) |
| PRES-03 | AFK only when no tab had interaction for more than 1 minute | Pattern 1 (server sweep every 1 s, ">" 60 s), Pattern 2 (idle_ms, D-02 clamp), prototype run this session (AFK at 61.0 s) |
| PRES-04 | Offline only when no open tab | Pattern 1 (offline only via 1 s grace timer after the last socket closes), D-06 ping probe (dead peer detected after interval + timeout) |
| PRES-05 | Presence change visible within 2 s | Pitfall 1 (offline grace must be a timer, not the 1 s sweep), activity handled at once, events only on change |
| UI-04 | Right panel: visibility, owner, admins, members with presence | Pattern 6 (grouping from Phase 2 room object and member rows, D-12 sort, D-13 live re-sort keyed by user id) |
| NOTF-01 | Unread indicator next to a room name | Pattern 3 (one capped LATERAL count with the chat list; EXPLAIN on 508,000 messages: 2.5 ms), Pattern 5 (client patch rules, D-19/D-20/D-21/D-27) |
| NOTF-03 | Indicator clears when the chat is opened | Pattern 3 (forward-only clamped cursor UPDATE then a separate count, K023), Pattern 5 (read on open, on visible, on new message, on socket open) |
| NOTF-04 | Tab title shows the unread count | Pattern 5 (document.title effect, sum of capped counts, "(99+) Chat"), Pitfall 10 (no second React <title>) |
</phase_requirements>

## Summary

Phase 4 adds three things on top of the Phase 2 realtime spine: a server-side presence tracker fed by per-tab `activity` messages, a read cursor (`chat_members.last_read_seq`) that only the `read` client message moves, and the client UI that shows markers, counts and the title. Everything the context locks is implementable with the pinned stack and no new package. The decisive mechanics were probed this session: uvicorn 0.54.0's default WebSocket implementation (`websockets-sansio`, chosen by `--ws auto` because `websockets` 17.4 is installed) does send keepalive pings and fails a silent peer after interval plus timeout; a dead raw-socket client was disconnected after 2.01 s with `--ws-ping-interval 1 --ws-ping-timeout 1`, while a normal client stayed open. A capped LATERAL unread query over 38 chats and 508,000 messages ran in 2.5 ms on `postgres:18-alpine` using the `(chat_id, seq)` unique index, with no Seq Scan on `messages`. A tracker prototype with a fake clock reproduced the locked timings: AFK 61.0 s after the last interaction with a 1 s sweep, no flap on a reload within the 1 s grace, offline after the grace, and an unreported socket counting as idle after 5 s.

Three design gaps are not covered by the context and must be planned explicitly. (1) The offline debounce must run on its own per-user timer (`loop.call_later`), not on the 1 s sweep, or the offline event lands up to 2 s after close plus delivery and misses PRES-05. (2) Presence visibility has to grow when someone joins a room: existing members need the joiner's status and the joiner needs theirs, so the join's after-commit work publishes the joiner's current status to `chat:{id}` and the joining user's tabs refetch the snapshot on their own `member.joined`. (3) The REST snapshot races with in-flight events; buffer events during the fetch and replay them after applying the snapshot.

**Primary recommendation:** Build one `PresenceTracker` in `app/realtime/presence.py` (monotonic clock injected, 1 s sweep for idle, per-user `call_later` grace for offline, publish only on a change of the published status, audience = de-duplicated union of the user's chat topics captured at last close), one `read` service path (policy check, forward-only clamped `UPDATE ... RETURNING`, then a separate capped count, commit, publish `read_state.updated` to `user:{id}`), add `unread_count` and `last_read_seq` to the Phase 2 chat list from one LATERAL query, and keep counts in the TanStack chat-list cache and presence in one zustand map.

## Project Constraints (from CLAUDE.md)

- Backend layering `endpoint -> service -> repository -> model`; `app/realtime/` holds hub, presence and `/ws` and must hold no business rules or DB writes [VERIFIED: .claude/rules/fastapi-service-architecture.md "Layers" table].
- One uvicorn worker, no Redis or broker; presence lives in process memory [VERIFIED: rule file "Layers"; .claude/CLAUDE.md "What NOT to Use"].
- Every access decision is a function in `app/policy.py`; inline checks are bugs [VERIFIED: rule file "Auth"].
- WebSocket handlers open `async with SessionLocal() as db:` per unit of work, never for the life of a socket [VERIFIED: rule file "ORM"].
- A failure after commit (hub publish) never fails the request; log a warning [VERIFIED: rule file "Errors"].
- Every timeout is a typed `Settings` field; no literal at a call site; defaults work with no `.env` [VERIFIED: rule file "Config"].
- K023: one statement sees one snapshot; a write observed downstream goes in a separate ordered statement, covered by a test that fails if visibility breaks [VERIFIED: AGENTS.md K023].
- K029: counts for a whole chat list in one query, EXPLAIN (ANALYZE, BUFFERS) on demo-sized data before merge; no Seq Scan on a large table, estimates within 10x, no hash spill [VERIFIED: AGENTS.md K029; rule file "Query cost"].
- K032: related data the client needs comes in the same response (unread counts ride the chat list) [VERIFIED: AGENTS.md K032].
- K035: the read cursor's source of truth is `chat_members.last_read_seq`; no derived copy [VERIFIED: AGENTS.md K035; 04-CONTEXT carried-forward S-31].
- K006/K008/K016: smallest diff, no single-use helpers, no comments except a 1-2 line "why", no docstrings beyond a one-line migration title [VERIFIED: ~/.claude/CLAUDE.md].
- K012: no lazy imports; K013: no defensive getattr on typed fields; K025: no `# noqa` [VERIFIED: ~/.claude/CLAUDE.md]. Note ruff selects `PLC0415` (import outside top level) [VERIFIED: backend/pyproject.toml `select = ["E", "F", "I", "B", "UP", "PLC0415"]`].
- K020: every test must fail when its behaviour breaks; mutate to prove it [VERIFIED: AGENTS.md K020].
- K026: no `Co-Authored-By` in commits [VERIFIED: ~/.claude/CLAUDE.md].
- Plain-text rendering, classic look, tokens in `frontend/src/index.css` `@theme` (Phase 2 D-23) [VERIFIED: 02-CONTEXT.md D-23].
- GSD workflow: file edits only through a GSD command [VERIFIED: .claude/CLAUDE.md "GSD Workflow Enforcement"].

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Deciding idle / AFK / offline | API / Backend (`app/realtime/presence.py`, in memory) | Browser (reports interaction age only) | D-01: browsers throttle or freeze timers; the server clock is the only reliable one |
| Detecting dead browsers | API / Backend (uvicorn protocol pings) | — | D-06; no JS heartbeat |
| Presence audience and fan-out | API / Backend (hub topic union; `services/presence.py` for the snapshot) | `app/policy.py` (who may see whose presence) | Server chooses subscriptions (S-03); `app/realtime/` holds mechanics only, no business rule (rule file "Layers"), so Phase 7 D-31 reaches the in-memory audience as data, e.g. a per-socket presence-topic set the friendship and ban services update after commit [ASSUMED: mechanism is Phase 7's to settle] |
| Presence snapshot | API / Backend (REST `GET /api/v1/presence`) | Browser (buffer + replay) | D-08 |
| Read cursor and unread counts | Database (`chat_members.last_read_seq`, capped count query) | API (read service, chat list) | K035 source of truth; K029 one query |
| Read-state sync across tabs | API (publish to `user:{id}` after commit) | Browser (patch chat-list cache) | D-18 |
| Interaction capture, throttle | Browser (activity module on the WS client singleton) | — | D-02 to D-04 |
| Marker rendering, panel grouping and sort | Browser | — | Phase 2 D-30: client holds the whole member list; D-12/D-13 |
| Unread increments for non-open chats, title | Browser (TanStack chat-list cache, document.title) | — | D-19 to D-27 |

## Standard Stack

No new package. Everything below is pinned already (backend) or added by Phase 2 (frontend).

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| uvicorn[standard] | 0.54.0 | Protocol ping/pong liveness via `--ws-ping-interval` / `--ws-ping-timeout` | Flags exist with defaults 20.0 / 20.0 [VERIFIED: uvicorn 0.54.0 source, main.py options and config.py `ws_ping_interval: float | None = 20.0`, `ws_ping_timeout: float | None = 20.0`]; pinned in backend/pyproject.toml line 7 `"uvicorn[standard]==0.54.0"` |
| websockets | 17.4 (transitive, from uv.lock) | Makes `--ws auto` select `WebSocketsSansIOProtocol` | [VERIFIED: backend/uv.lock `name = "websockets"` `version = "17.4"`; uvicorn auto.py imports `websockets_sansio_impl` when `websockets` imports] |
| FastAPI / Starlette | 0.165.0 / 1.10.0 | `WebSocket`, `WebSocketDisconnect`, Pydantic discriminated unions | Already in use |
| SQLAlchemy async + psycopg | 2.1.9 / 3.3.9 | Cursor UPDATE and LATERAL count | Already in use |
| Python asyncio | 3.13 stdlib | `loop.call_later` for the offline grace, a named sweep task | No dependency needed |
| zustand | 5.1.0 (added by Phase 2) | Presence map with per-row selectors | Pinned in .claude/CLAUDE.md; Phase 2 adds it [VERIFIED: npm registry `npm view zustand@5.1.0 version` = 5.1.0] |
| @tanstack/react-query | 5.108.4 | Chat-list cache holds `unread_count` and `last_read_seq`; patched with `setQueryData` | Already installed [VERIFIED: frontend/package.json] |
| react-virtuoso | 4.18.24 (added by Phase 2) | Virtualised member list; keys by user id | Phase 2 D-30 [VERIFIED: npm registry 4.18.24 exists] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Page Visibility API (browser) | — | `document.visibilityState`, `visibilitychange` for D-04 and D-15 | Activity hook and read-on-visible |
| `performance.now()` (browser) | — | Monotonic interaction timestamps for `idle_ms` | Never `Date.now()` for intervals |
| `time.monotonic()` (Python) | — | Server activity clock | Inject as a callable for fake-clock tests |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Snapshot-only presence + server push on join | `status` field on member rows and `member.joined` | Two presence sources racing each other and a change to the Phase 2 member contract; rejected |
| Per-user `call_later` offline grace | Offline check inside the 1 s sweep | Up to ~2 s before the event is even sent; misses PRES-05 |
| Capped LATERAL count | Plain `GROUP BY` count over all unread rows | Uncapped scan: 30,224 rows vs 1,652 in the probe; grows with a long absence |
| Coalescing presence events 250-500 ms (Pitfall 26) | No coalescing | Events fire only on aggregate transitions, which are rare; coalescing adds a timer and latency for no measured need (K006) |

**Installation:** none.

## Package Legitimacy Audit

This phase installs no external package. zustand 5.1.0 and react-virtuoso 4.18.24 are Phase 2 installs; both resolve on the npm registry at the pinned versions (checked this session).

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| (none new) | — | — | — | — | — | — |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
 Browser tab (one WebSocket each)                      Backend process (1 uvicorn worker)                       PostgreSQL
 ------------------------------                        --------------------------------                         ----------
 keydown/pointerdown/pointermove/wheel/                 /ws reader loop (Phase 2)
 visible/focus --> lastInteraction                        | parse ClientMessage union (ignore bad frames)
   |  throttle 5 s (leading + trailing)                   |
   +-- {"type":"activity","activity":{"idle_ms":n}} --->  +--> PresenceTracker.activity(conn, idle_ms)
   |   (also right after socket open, D-03)               |      last_activity = max(prev, now - clamp(idle_ms))
   |                                                      |      status(user) changed vs published? --yes--> hub.publish_union(user's chat topics,
   |                                                      |                                                     presence.changed)
   |                                                      |   1 s sweep task: unreported sockets idle after 5 s; idle > 60 s -> AFK
   |                                                      |   socket close: last one? -> capture topics, call_later(1 s) -> offline
   |                                                      |   uvicorn ping 20 s / timeout 20 s -> dead peer -> close -> same path
   |                                                      |
 chat open + page visible --> read(chat_id, seq) ----->  +--> read service (SessionLocal per unit) ----------------> policy.can_read_chat
   (on open, on visible, on new message, on ws open)            UPDATE chat_members ... GREATEST/LEAST RETURNING ---> cursor (forward only, <= last_seq)
                                                                SELECT capped count (separate statement, K023) ----> (chat_id, seq) index
                                                                commit -> hub.publish("user:{id}", read_state.updated)
 <-- presence.changed / read_state.updated / message.created / message.deleted / membership.revoked (one queue per socket)
   |
   +--> zustand presence map (snapshot + buffered replay) --> right panel groups (sorted), Owner line, Phase 6/7 reuse
   +--> TanStack chat-list cache (unread_count, last_read_seq) --> sidebar "(N)" / "(99+)", document.title "(N) Chat"

 REST: GET /api/v1/presence on ws open and on own member.joined;  chat list (Phase 2) with unread_count + last_read_seq from one LATERAL query
```

### Recommended Project Structure
Paths for Phase 2 modules are assumptions (A1, A6); follow whatever Phase 2 actually names them.
```
backend/app/
├── realtime/presence.py      # PresenceTracker: clock, sweep, grace timers, published map, audience
├── realtime/hub.py           # (Phase 2) + publish to a de-duplicated union of topics
├── realtime/ws.py            # (Phase 2) + dispatch activity -> tracker, read -> read service; tracker.opened/closed
├── schemas/<realtime union>  # (Phase 2) + ActivityMessage, ReadMessage; PresenceChanged, ReadStateUpdated events
├── schemas/presence.py       # PresenceStatus(str, Enum), UserPresence {user_id, status}
├── services/<chat or member> # (Phase 2) + mark_read; chat list gains unread fields; join after-commit publishes presence
├── repositories/<chat_member># (Phase 2) + advance_read_cursor, count_unread, chat-list LATERAL
├── services/presence.py      # snapshot: caller's chat ids via repository + tracker's published map; asks policy
├── policy.py                 # + presence visibility predicate (Phase 7 extends it with D-31)
├── api/v1/endpoints/presence.py  # GET /presence, thin: calls services/presence.py
└── core/config.py            # PRESENCE_* settings
frontend/src/
├── realtime/activity.ts      # listeners + D-02 throttle, attached once to the WS client singleton
├── realtime/presence.ts      # zustand store: map, applySnapshot with replay, apply event
├── components/PresenceMarker.tsx  # "● alice" / "◐ carol (AFK)" / "○ mike (offline)" + sr text
├── chat/unread.ts            # cache patchers for message.created / message.deleted / read_state.updated, formatCount
└── components/AppLayout.tsx  # title effect
```

### Pattern 1: Presence tracker (server)
**What:** Per connection: `opened_at`, `last_activity: float | None` (None until the first `activity` message), the hub's topic set. Per user: the last *published* status. Status = offline if no counted connection, online if any counted connection's `now - last_activity <= IDLE`, else AFK. Only a grace timer publishes offline; the sweep and `activity` publish online/AFK changes.
**When to use:** The only place presence is computed. Phase 6's Members tab, Phase 7 contacts and the snapshot read its published map.
**Example (prototype run this session; fake clock; all asserts passed):**
```python
# Source: scratch prototype tracker_sketch.py, run 2026-11-27 (python 3.13, asyncio)
def status(self, user_id: int) -> str:
    now = self.now()
    counted = [c for c in self.conns.get(user_id, ()) if c.last_activity is not None]
    if not counted:
        return "offline"
    return "online" if any(now - c.last_activity <= IDLE_S for c in counted) else "afk"

def _emit_if_changed(self, user_id: int) -> None:
    status = self.status(user_id)
    if status == "offline":
        return  # only the grace timer publishes offline
    if status != self.published.get(user_id, "offline"):
        self.published[user_id] = status
        self.publish(self._topics(user_id), user_id, status)

def activity(self, conn: Conn, idle_ms: int) -> None:
    at = self.now() - min(max(idle_ms, 0), MAX_IDLE_MS) / 1000
    conn.last_activity = at if conn.last_activity is None else max(conn.last_activity, at)
    self._emit_if_changed(conn.user_id)

def closed(self, conn: Conn) -> None:
    left = self.conns.get(conn.user_id, set())
    left.discard(conn)
    if left:
        self._emit_if_changed(conn.user_id)
        return
    del self.conns[conn.user_id]
    self.last_topics[conn.user_id] = set(conn.topics)
    loop = asyncio.get_running_loop()
    self.pending_offline[conn.user_id] = loop.call_later(OFFLINE_GRACE_S, self._settle_offline, conn.user_id)

def sweep(self) -> None:  # every PRESENCE_SWEEP_SECONDS
    now = self.now()
    for user_id, conns in list(self.conns.items()):
        for c in conns:
            if c.last_activity is None and now - c.opened_at >= FIRST_ACTIVITY_S:
                c.last_activity = float("-inf")
        self._emit_if_changed(user_id)
```
`opened()` adds the connection and cancels a pending offline handle; `_settle_offline` publishes offline to the captured `last_topics` only if the user still has no connection and was not already published offline. Observed run: events `online, afk, online, afk, online, offline` for user 1 and `afk` for an unreported socket after 5 s; AFK fired 61.0 s after the last interaction [VERIFIED: prototype run this session].
Notes:
- `IDLE` comparison is `<=` for online, so idle means "more than 60 s" (D-01) [VERIFIED: prototype — online at 60 s, AFK at 61 s].
- `MAX_IDLE_MS` = 61000 (D-02); derive it from the idle setting plus one second instead of a second literal.
- Settings (rule file "Config"): `PRESENCE_IDLE_SECONDS = 60`, `PRESENCE_SWEEP_SECONDS = 1`, `PRESENCE_OFFLINE_GRACE_SECONDS = 1`, `PRESENCE_FIRST_ACTIVITY_SECONDS = 5` [ASSUMED: names are discretion].
- The sweep is a named task started and cancelled in `core/lifespan.py` (currently an empty `yield` at line 9 [VERIFIED: backend/app/core/lifespan.py:9]), per the skill's "Lifespan and workers" (name the task, cancel and await on shutdown, report unexpected exits) [VERIFIED: .claude/skills/building-fastapi-services/SKILL.md].
- The `/ws` handler calls `opened` after subscribing (D-44) and `closed` in its `finally` block, for normal closes, 1013 queue-full closes, 4401 logouts and ping-timeout failures alike.

### Pattern 2: Activity reporting (client)
**What:** One module attached to the WS client singleton, not to a component (StrictMode double effects, Pitfall 27).
```ts
// Source: D-02..D-04 applied; pattern, not run in this session
const THROTTLE_MS = 5000;
const MAX_IDLE_MS = 61000;
let lastInteraction = document.visibilityState === "visible" ? performance.now() : Number.NEGATIVE_INFINITY;
let lastSent = Number.NEGATIVE_INFINITY;
let trailing: number | undefined;

function idleMs() {
  return Math.min(MAX_IDLE_MS, Math.round(performance.now() - lastInteraction));
}
function flush() {
  trailing = undefined;
  lastSent = performance.now();
  sendIfOpen({ type: "activity", activity: { idle_ms: idleMs() } });
}
function onInteraction() {
  lastInteraction = performance.now();
  if (performance.now() - lastSent >= THROTTLE_MS) flush();
  else trailing ??= window.setTimeout(flush, THROTTLE_MS - (performance.now() - lastSent));
}
for (const type of ["keydown", "pointerdown", "pointermove", "wheel"]) {
  window.addEventListener(type, onInteraction, { capture: true, passive: true });
}
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") onInteraction();
});
window.addEventListener("focus", onInteraction);
// on every socket "open", before anything else: clearTimeout(trailing); flush();
// (flush sets lastSent, so the next interaction falls into the trailing window: D-02)
```
- A hidden tab never gets input events, so its trailing timer only matters if it fires late; `idle_ms` is computed at send time, so a late send is still correct. Chrome throttles hidden-page timers to once per second, and to once per minute after 5 minutes hidden [CITED: developer.chrome.com/blog/timer-throttling-in-chrome-88].
- `scroll` is deliberately absent (D-04).
- Number of listeners: `pointermove` fires at display rate; the handler only stores a number and at most arms one timer, so it causes no React render.

### Pattern 3: Unread counts and the read cursor (database)
**Chat list counts, one statement for all chats (K029).** Run this session on `postgres:18-alpine` with 200 chats, 508,000 messages, 20,917 memberships, user in 38 chats:
```sql
-- Source: EXPLAIN (ANALYZE, BUFFERS) run 2026-11-27, scratch container research-p04-pg
SELECT cm.chat_id, cm.last_read_seq, count(u.seq) AS unread_count
FROM chat_members cm
LEFT JOIN LATERAL (
  SELECT m.seq FROM messages m
  WHERE m.chat_id = cm.chat_id AND m.seq > cm.last_read_seq
    AND m.author_id IS DISTINCT FROM cm.user_id
  LIMIT 100
) u ON true
WHERE cm.user_id = :me
GROUP BY cm.chat_id, cm.last_read_seq;
```
Plan: `Bitmap Index Scan on ix_chat_members_user_id`, then per chat `Limit -> Index Scan using uq_messages_chat_seq ... Index Cond: ((chat_id = cm.chat_id) AND (seq > cm.last_read_seq)) Filter: (author_id IS DISTINCT FROM cm.user_id)`, `HashAggregate ... Batches: 1`, `Buffers: shared hit=234`, `Execution Time: 2.469 ms`. The uncapped `GROUP BY` variant read 30,224 rows and 619 buffers in 7.3 ms [VERIFIED: probe this session]. Results showed caps and exact counts: `1 | 0 | 100`, `3 | 2500 | 0`, `4 | 2480 | 20`.
- `IS DISTINCT FROM` counts author-less messages (D-20); `author_id <> :me` would silently drop them (NULL comparison).
- No "not deleted" filter: deletes remove the row (Phase 3 D-01).
- The plan needs an index on `chat_members(user_id)` (the PK `(chat_id, user_id)` does not serve `WHERE user_id = ...`) — A3. Ship it in the same query as the Phase 2 chat list (or as one batched query over the page's chat ids); never one count per chat.
- In SQLAlchemy: a `select(...).lateral()` subquery joined with `.outerjoin(sub, true())`; compile with literal binds and re-run EXPLAIN per the skill's "Query plan check".

**Read cursor, two statements in one transaction (K023):**
```sql
-- Source: probe this session (BEGIN ... ROLLBACK)
UPDATE chat_members cm
SET last_read_seq = GREATEST(cm.last_read_seq, LEAST(:seq, c.last_seq))
FROM chats c
WHERE c.id = cm.chat_id AND cm.chat_id = :chat_id AND cm.user_id = :me
RETURNING cm.last_read_seq;
-- then, as a separate statement:
SELECT count(*) FROM (
  SELECT 1 FROM messages m JOIN chat_members cm ON cm.chat_id = m.chat_id
  WHERE cm.chat_id = :chat_id AND cm.user_id = :me
    AND m.seq > cm.last_read_seq AND m.author_id IS DISTINCT FROM cm.user_id
  LIMIT 100) s;
```
Observed: `seq = 99999` clamped to the chat's `last_seq` 2500; `seq = 5` afterwards left it at 2500 (forward only); a non-member got `UPDATE 0`. Putting the UPDATE in a CTE beside the count made the count read the old cursor (returned 0 where the new cursor gave 100), which is exactly K023 [VERIFIED: probe this session].
Service flow: ask `policy.can_read_chat` (rule: no inline check) -> UPDATE -> if the cursor did not move, stop -> count -> commit -> `hub.publish(f"user:{user_id}", read_state.updated)` with `{"chat_id", "last_read_seq", "unread_count"}`. A publish failure logs a warning and never raises.

### Pattern 4: Presence snapshot and visibility
- `GET /api/v1/presence` returns `[{"user_id": 7, "status": "online" | "afk"}]` for every user who shares a chat with the caller and whose *published* status is not offline; absent means offline. Bounded by connected users (<= ~300), so a plain list response, like the Phase 2 members endpoint's deliberate departure from the offset rule.
- Compute in `services/presence.py` (the endpoint runs no query, rule file "Layers"): the caller's chat ids from `chat_members` (one indexed query through a repository); for each user in the tracker's published map that is not offline, intersect that user's live topics (or captured `last_topics` during the grace) with the caller's chat topics. The visibility rule is a predicate in `app/policy.py` that the service asks; the tracker supplies only status and topic sets. Phase 7 adds its dialog exclusion (D-31) to that predicate and feeds the same rule to the in-memory event audience as data, since `app/realtime/` may hold no business rule and cannot read friendship or ban rows [ASSUMED: exact Phase 7 mechanism].
- Read the *published* map, not a fresh `status()`, so the snapshot and the event stream never disagree.
- Client on socket `open` (after D-44 subscriptions) and on its own `member.joined`: start buffering `presence.changed` events, fetch, replace the map with the snapshot, replay the buffer in arrival order, stop buffering. Events for one user arrive in publish order on one socket, so the last replayed value is the newest.
- Join (Phase 2 D-51 after-commit work, reused by Phase 6 accept): after subscribing the joiner's sockets, publish the joiner's current published status to `chat:{id}` if it is not offline, so existing members' panels show the new row correctly.

### Pattern 5: Unread on the client and the tab title
Counts and cursors live in the chat-list query data (context Reusable Assets). Handlers:
- `message.created` (chat X, message m): own message -> nothing. Else if X is this tab's open chat and `document.visibilityState === "visible"` -> queue a `read` with `m.seq`, no increment. Else if `m.seq > last_read_seq` and `unread_count < 100` -> `unread_count + 1`. `author_id === null` counts (D-20).
- `message.deleted` (D-27): if `seq > last_read_seq`, `author_id !== me` (null counts as not mine), `0 < unread_count < 100` -> `unread_count - 1`.
- `read_state.updated`: set `last_read_seq` and `unread_count` from the event (absolute values, every tab agrees).
- Sending `read` with seq s: the sending tab sets that chat's `unread_count` to 0 and `last_read_seq` to max(current, s) in its own cache at once. The server publishes nothing when the cursor did not move, so a stale-high cached count (e.g. an older chat-list response landing after a `read_state.updated`, Pitfall 9) would otherwise stay with the chat open (D-17).
- `membership.revoked`: Phase 2 removes the chat from the list; the title follows because it is derived (D-23).
- Send `read` with the newest seq the tab holds: when a chat opens (after the first page loads), when the tab becomes visible with a chat open, on each new message in the open visible chat, and on every socket `open` while a chat is open and visible. Coalesce: send at once if none went out in the last second, else one trailing send with the highest seq [ASSUMED: 1 s is discretion].
- Display: `n >= 100 ? "99+" : String(n)` for both the sidebar "(N)" and the title.
- Title: one effect in `AppLayout` setting `document.title` to `"(" + label + ") Chat"` or `"Chat"`, resetting to `"Chat"` on unmount. The base title is `<title>Chat</title>` [VERIFIED: frontend/index.html:6].

### Pattern 6: Right panel and the marker
- Room info: visibility and `owner {id, username}` from the chat list's room object (Phase 2 D-42); Admins = member rows with role `owner` or `admin`; Members (N) = all rows, N = row count (D-10).
- Sort inside each group: status rank (online 0, afk 1, offline 2) then username ascending; one comparator reused for both groups; the panel re-renders on any presence change and re-sorts (D-13). 1000 rows sort in well under a frame [ASSUMED]. Virtuoso items keyed by `user_id` (`computeItemKey`) [ASSUMED: prop name, Phase 2 verifies react-virtuoso props].
- Marker: `<span aria-hidden="true">●</span> alice<span className="sr-only"> online</span>`; AFK renders `◐ carol (AFK)` and offline `○ mike (offline)` as visible text, glyph hidden from screen readers (D-11). One component with a prop to hide the visible suffix for Phase 7 CONTACTS rows is Phase 7's change, not this phase's (K006).

### Anti-Patterns to Avoid
- **Client decides AFK** with its own 60 s timer: forbidden by D-01; hidden-tab timers are throttled.
- **Boolean online per user** set on connect and cleared on any disconnect (Pitfall 3): closing one of two tabs turns the user offline.
- **One presence event per topic**: a member of three shared rooms gets three copies; publish once to the union of connections.
- **Status on member rows plus the snapshot**: two sources race; keep one map.
- **Count in a CTE with the cursor UPDATE**: K023, proved this session.
- **Second React `<title>`** next to the static one (Pitfall 10).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Dead-browser detection | JS heartbeat messages and server timers | uvicorn `--ws-ping-interval 20 --ws-ping-timeout 20` | Probed: silent peer failed after interval + timeout; browser answers pings without page JS (D-06) |
| Offline debounce | A polling loop | `asyncio.get_running_loop().call_later` with `TimerHandle.cancel()` on reconnect | Precise 1 s, cancellable |
| Count cap | Python-side counting | `LIMIT 100` inside a LATERAL subquery | Bounded index reads per chat |
| Forward-only cursor | Read-then-write in Python | `GREATEST(..., LEAST(:seq, c.last_seq))` in one UPDATE | Race-safe under concurrent tabs |
| Client message validation | Manual dict checks | The Phase 2 client-message Pydantic union | Bad frames are ignored by contract (D-49) |
| Per-row re-render control | Hand-written subscription bus | zustand selectors | Pinned already |

**Key insight:** every piece of state here already has a natural owner: the socket layer owns liveness, the server clock owns idleness, the membership row owns the cursor. Code that copies any of them elsewhere (client timers, a cached count table, a per-user online flag) creates the bugs Pitfall 3 and Pitfall 13 list.

## Common Pitfalls

### Pitfall 1: Offline debounce on the 1 s sweep
**What goes wrong:** A tab closes at t=0.3; the sweep runs at t=1.0 (0.7 s elapsed, too early) and at t=2.0, so the offline event leaves at ~2.0 s, before network delay.
**How to avoid:** Per-user `call_later(PRESENCE_OFFLINE_GRACE_SECONDS)`; the sweep handles only idle and the 5 s first-activity rule.
**Warning signs:** offline shows 2-3 s after a close in UAT.

### Pitfall 2: Snapshot overwrites newer events
**What goes wrong:** An AFK -> online change happens while the snapshot request is in flight; its event lands first and the older snapshot then overwrites it, leaving the marker wrong until the next change (which may never come).
**How to avoid:** Pattern 4 buffer-and-replay; snapshot reads the published map.

### Pitfall 3: No audience left when the last socket closes
**What goes wrong:** The offline event is computed from the user's sockets' topics, but there are none after the close, so nobody is told.
**How to avoid:** Capture the closing connection's topic set into `last_topics` before removing it (prototype does this).

### Pitfall 4: New co-members never learn each other's status
**What goes wrong:** Bob joins #general; Alice's panel shows "○ bob (offline)" although Bob is online, because Bob's status was never sent to Alice (no shared chat before). Bob's tab shows everyone in #general offline for the same reason.
**How to avoid:** Pattern 4 join rules (server publishes the joiner's status to `chat:{id}`; the joiner's tabs refetch the snapshot on their own `member.joined`). Phase 7 `friendship.created` already carries `partner.status` for dialogs.

### Pitfall 5: Uncounted sockets publish "offline"
**What goes wrong:** During a reload, the new socket opens before the old one closes; it has not sent `activity` yet; the old one closes; the status computes "offline" and is published immediately, flapping.
**How to avoid:** `_emit_if_changed` never publishes offline; only the grace timer does, and only when no connection at all remains.

### Pitfall 6: `idle_ms` bounds in the schema
**What goes wrong:** `idle_ms: int = Field(ge=0, le=61000)` makes a frame with 3,600,000 (tab hidden for an hour) fail validation, and D-49 ignores failed frames, so the socket never counts (it becomes idle after 5 s by the D-03 fallback, by luck).
**How to avoid:** Plain `int` in the schema; clamp in the tracker (D-02).

### Pitfall 7: Read not resent after reconnect
**What goes wrong:** A message arrives while the socket is down; the user is looking at the open chat; after reconnect the after_seq resync shows it, but no `read` goes out, so other tabs and the next reload show "(1)".
**How to avoid:** Send `read` on every socket `open` when a chat is open and visible, after the resync merges (Phase 2 D-19).

### Pitfall 8: Flicker of "(1)" in other tabs
**What goes wrong:** Tab A has #general open and visible; tab B shows another chat. A message arrives; tab B increments to "(1)" and the title to "(1) Chat" until A's `read_state.updated` comes back (one round trip).
**How to avoid:** Accept it: it is one RTT and self-corrects with absolute values. Do not add per-tab coordination (BroadcastChannel is out of the stack pattern).

### Pitfall 9: Count races with a chat-list refresh
**What goes wrong:** A message committed after the chat-list query snapshot but delivered over WS before the HTTP response is lost when the response replaces the cache (undercount by one until the chat is opened).
**How to avoid:** Accept; the window is one query on reconnect. Same for a message that commits between the read UPDATE and the count, which the open tab then reads again at once (D-16).

### Pitfall 10: Two document titles
**What goes wrong:** React 19 hoists a rendered `<title>` into `<head>`; "If more than one component renders a `<title>` tag at the same time ... the behavior of browsers and search engines is undefined" [CITED: react.dev/reference/react-dom/components/title]. index.html already has one.
**How to avoid:** `useEffect` setting `document.title`.

### Pitfall 11: Test fixture does not cover the WS session
**What goes wrong:** The `read` handler opens `SessionLocal()`; tests run inside a savepoint session. The existing conftest patches `SessionLocal` only for the auth module: `monkeypatch.setattr(auth_module, "SessionLocal", reuse_session)` [VERIFIED: backend/tests/conftest.py:77]. A read test would hit a fresh session outside the rolled-back transaction.
**How to avoid:** Test the read service with the `db` fixture directly, and patch the realtime module's `SessionLocal` the same way for handler tests.

### Pitfall 12: Read spam drives DB load
**What goes wrong:** A hostile client sends thousands of `read` frames per second.
**How to avoid:** Process `read` inline in the socket's reader loop (no task per frame), so one socket has at most one DB unit in flight; uvicorn's sansio implementation (what `--ws auto` selects) pauses reading after each received message until the app drains its queue, so one socket buffers at most the frames of one transport read; `--ws-max-queue` does not apply, it is read only by the legacy `websockets_impl.py` [VERIFIED: uvicorn 0.54.0 websockets_sansio_impl.py lines 87, 308, 551-555; `max_queue` used only at websockets_impl.py:113]. Skip the count and publish when the cursor did not move; the sending tab clears its own count (Pattern 5).

### Pitfall 13: Reload longer than the grace
**What goes wrong:** On a slow machine a reload (page load, `/users/me`, socket handshake with membership subscription, first `activity`) exceeds 1 s and contacts see offline then online.
**How to avoid:** Measure in UAT; the grace is a setting. Do not raise it past ~1 s without re-checking the 2 s budget.

## Code Examples

### Dead-peer probe (the D-06 mechanism, verified)
```python
# Source: scratch probe run 2026-11-27; uvicorn 0.54.0, websockets 17.4, fastapi 0.165.0
# server: uvicorn probe_ping_app:app --ws-ping-interval 1 --ws-ping-timeout 1
@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    t = time.monotonic()
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect as e:
        print(f"disconnect code={e.code} after={time.monotonic()-t:.2f}s")
# raw TCP client: completes the upgrade, then never reads or answers pings
# output: "disconnect code=1005 after=2.01s"; a websockets client stayed OPEN for 6 s
```
In uvicorn's sansio implementation the next ping is scheduled only after a pong when a timeout is set, and a missing pong calls `self.conn.fail(1011, "keepalive ping timeout")` [VERIFIED: uvicorn/protocols/websockets/websockets_sansio_impl.py lines 342-370]. With 20/20 a dead browser is detected 20-40 s after its last pong; plus the 1 s grace that is the 21-41 s of D-06. The app observed code 1005 (no status) on the disconnect, so do not branch on the code.

### Compose command change
Current line [VERIFIED: docker-compose.yml:23]: `command: ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]` — append `--ws-ping-interval 20 --ws-ping-timeout 20` (D-06 asks for explicit values even though they equal the defaults). nginx `/ws` (added by Phase 2) gets `proxy_read_timeout 120s; proxy_send_timeout 120s;` [ASSUMED: value is discretion; anything well above 20 s works because pings and pongs cross nginx every 20 s].

### Wire shapes (names are discretion; recommended)
```json
{"type": "activity", "activity": {"idle_ms": 1834}}
{"type": "read", "read": {"chat_id": 12, "seq": 4031}}
{"type": "presence.changed", "presence": {"user_id": 7, "status": "afk"}}
{"type": "read_state.updated", "read_state": {"chat_id": 12, "last_read_seq": 4031, "unread_count": 0}}
```
Client frames nest their payload under a key named like the `type` too: Phase 2 D-01 covers every WebSocket frame ("never flattened beside `type`") and 04-CONTEXT D-02 puts `activity` in that envelope [VERIFIED: 02-CONTEXT.md D-01, D-49]. Phase 3's `typing` frame should follow the same form.
Status wire values `online | afk | offline` as a `str, Enum` in the schema module; the UI maps `afk` to the text "AFK" (D-11). Phase 7's `friendship.created` `partner.status` uses the same enum.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Client reports active/idle transitions (ARCHITECTURE Pattern 8) | Client reports interaction age (`idle_ms`), server sweep decides | D-01/D-02 this phase | Background throttling cannot delay AFK or online |
| `--ws auto` resolving to the legacy websockets implementation | `--ws auto` resolves to `WebSocketsSansIOProtocol` when `websockets` is installed | present in uvicorn 0.54.0 | Keepalive is implemented by uvicorn itself; flags still apply [VERIFIED: uvicorn auto.py] |

**Deprecated/outdated:** the ARCHITECTURE.md frontend sketch lists `scroll` as an activity event and a client-side 60 s idle timer; both are superseded by D-01 and D-04.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | The Phase 2 hub keeps a topic -> connections map and each connection's topic set, and every socket of a user is subscribed to all of that user's chats (Phase 2 D-02, D-44; hub internals are Phase 2 discretion) | Patterns 1, 4 | Audience needs a DB membership read per transition instead |
| A2 | The Phase 2 chat list is one repository query per page that can take the LATERAL join (S-31, Phase 2 chat list) | Pattern 3 | Second batched query over the page's chat ids, still K029-compliant |
| A3 | Phase 2's `chat_members` migration indexes `user_id` (rule: `index=True` on every FK) | Pattern 3 | Seq scan on `chat_members`; add the index in this phase's migration |
| A4 | Phase 2 establishes how WebSocket handlers are tested against the savepoint DB (TestClient vs real uvicorn) | Validation | Handler-level tests need their own harness; tracker and service tests do not |
| A5 | Browsers answer protocol pings for frozen tabs (D-07) | Locked notes | Frozen-tab users show offline after 20-40 s instead of AFK; acceptable reading of §2.2.3 |
| A6 | The Phase 2 WS client is a module singleton exposing send and an `open` hook (D-44, D-45, Pitfall 27) | Pattern 2, 5 | Activity and read wiring moves to wherever Phase 2 put the socket |
| A7 | zustand and react-virtuoso are installed by Phase 2 (02-CONTEXT integration points) | Standard Stack | Phase 4 adds them at the pinned versions |
| A8 | Tailwind 4 ships the `sr-only` utility | Pattern 6 | Use an equivalent visually-hidden class in `index.css` |
| A9 | A reload completes within the 1 s grace on reviewer machines | Pitfall 13 | Visible offline/online flap on reload |
| A10 | Sorting 1000 rows per presence change stays under one frame | Pattern 6 | Deferred "batched re-sorting" idea becomes necessary (Phase 8 check) |
| A11 | Settings names `PRESENCE_*` and the 1 s read coalescing | Patterns 1, 5 | None; discretion |

## Open Questions (RESOLVED)

1. **How are WebSocket handlers tested?** RESOLVED
   - What we know: tracker and read service can be tested without a socket; the conftest patches `SessionLocal` per module.
   - What's unclear: the Phase 2 WS test harness (A4).
   - Recommendation: plan Phase 4 handler tests on whatever Phase 2 ships; put the timing-heavy logic in the tracker so most tests are pure unit tests.
   - Resolution: Phase 2 shipped the harness, the `ws_connect` fixture and `AsgiSocket` in `backend/tests/conftest.py` (04-PATTERNS.md, Backend tests). Plans 01 and 02 test the activity and read frames through it (`test_activity.py`, `test_read.py`, reusing the `test_typing.py` helper shapes), and plan 01 tests the timing rules on the tracker with a fake clock (`test_presence.py`); the `fresh_hub` fixture also resets the tracker.
2. **Where does the tracker instance live?** RESOLVED
   - Recommendation: next to the Phase 2 hub instance, created in `lifespan`, the same way (module singleton or `app.state`).
   - Resolution: a module singleton `presence` in `backend/app/realtime/presence.py`, beside the `hub` singleton in `hub.py`; the lifespan starts its sweep task and cancels it on shutdown (plan 01), and plan 03 reads its `published` map for the snapshot.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | testcontainers, compose UAT | ✓ | 29.8.2 | — |
| uv | backend tests on host | ✓ | 0.11.21 (Dockerfile uses 0.13.10) | — |
| Node | frontend tests on host | ✓ | v26.12.0 (vitest 5 supports 22.12/24/26) | — |
| postgres:18-alpine image | tests, plan check | ✓ (pulled and run this session) | 18 | — |
| Running compose stack on :8080 | manual UAT | ✓ (do not restart during parallel research) | Phase 1 build | — |
| Playwright | two-tab browser automation | ✗ (not in package.json) | — | Manual UAT checklist below; pinned 1.65.1 in .claude/CLAUDE.md if a later phase adds it |

**Missing dependencies with no fallback:** none.
**Missing dependencies with fallback:** Playwright (manual two-tab checks).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Backend | pytest 9.2.0 + pytest-asyncio 1.5.0 (session loop) + testcontainers 4.15.0 on `postgres:18-alpine` [VERIFIED: backend/pyproject.toml] |
| Frontend | vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom 31.0.1 [VERIFIED: frontend/package.json] |
| Config | `backend/pyproject.toml` `[tool.pytest.ini_options]`; `frontend/vite.config.ts` `test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }` |
| Quick run | `cd backend && uv run pytest tests/test_realtime -x -q` ; `cd frontend && npx vitest run src/realtime src/chat` |
| Full suite | `cd backend && uv run pytest -x -q && uv run ruff check . && uv run mypy app` ; `cd frontend && npx vitest run && npx tsc --noEmit && npx biome check .` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| PRES-02 | two connections, one active -> online; activity in either keeps online | unit (fake clock, recording publisher) | `pytest tests/test_realtime/test_presence.py -k online -x` | ❌ Wave 0 |
| PRES-03 | AFK only when every counted connection idle > 60 s; 60 s still online, 61 s AFK; hidden-load socket starts idle; unreported socket idle after 5 s; `idle_ms` clamp (-5, 0, 60000, 3600000); last activity never moves back | unit | `pytest tests/test_realtime/test_presence.py -k "afk or clamp or first_activity" -x` | ❌ Wave 0 |
| PRES-04 | offline only after the last connection closes plus grace; reload within grace emits nothing; uncounted socket never publishes offline | unit (grace setting 0.05 s, real loop) | `pytest tests/test_realtime/test_presence.py -k offline -x` | ❌ Wave 0 |
| PRES-05 | events only on a change; one event per connection across several shared topics; offline audience from captured topics | unit | `pytest tests/test_realtime/test_presence.py -k audience -x` | ❌ Wave 0 |
| PRES-01 | snapshot lists only users sharing a chat, only non-offline, from the published map; 401 without cookie; join publishes joiner status to the chat topic | api + service | `pytest tests/test_api/test_presence.py -x` | ❌ Wave 0 |
| NOTF-01 | chat list `unread_count`: counts others' and author-less messages, not own, capped at 100, deleted rows gone | repository + api | `pytest tests/test_repositories -k unread -x` | ❌ Wave 0 |
| NOTF-03 | read: forward only, clamped to `last_seq`, non-member refused, count after the UPDATE (mutating to one CTE must fail the test, K023), publish to `user:{id}` after commit, no publish when unchanged | service | `pytest tests/test_services -k read -x` | ❌ Wave 0 |
| NOTF-01/03 (client) | message.created/deleted/read_state.updated patch rules incl. null author, cap, open+visible chat, D-27; sending `read` clears the own count with no event back | component/unit | `npx vitest run src/chat` | ❌ Wave 0 |
| PRES-02/03 (client) | activity module: first interaction immediate, open-time send then interaction 1 s later gives no second send until 5 s, trailing at window end with correct `idle_ms`, hidden load sends 61000, scroll ignored (vi.useFakeTimers + stubbed `performance.now` and `visibilityState`) | unit | `npx vitest run src/realtime` | ❌ Wave 0 |
| UI-04 | panel groups, owner three times, order online/AFK/offline then username, re-sort on presence change, marker texts and sr text | component | `npx vitest run src/components` | ❌ Wave 0 |
| NOTF-04 | title "(5) Chat", "(99+) Chat" at a sum of 100+, "Chat" at 0 and after sign-out | component | `npx vitest run src/components/AppLayout` | ❌ Wave 0 |
| K029 | chat-list unread query plan on demo-sized data | manual plan check | skill "Query plan check" against the compose DB after seeding (read-only EXPLAIN) | — |

### Manual checks (browser; cannot be automated cheaply without Playwright)
1. SC2: user A in two tabs of one browser, user B in another browser watching the right panel. Use tab 1 -> "● a"; leave both tabs untouched 61+ s -> "◐ a (AFK)"; move the mouse in tab 2 -> "● a" within ~1 s; close tab 1 -> stays "● a"; close tab 2 -> "○ a (offline)" within 2 s (stopwatch).
2. SC3: same setup, time each change against 2 s.
3. D-06: disconnect A's network (Wi-Fi off) -> offline after 21-41 s.
4. Reload A's only tab -> B sees no flicker (Pitfall 13).
5. SC4: B posts 3 messages into a room A has closed -> "general (3)" and "(3) Chat" in both of A's tabs; A opens it in tab 1 -> both tabs clear together; with A's tab hidden (another app focused, minimised) messages stay unread until the tab is shown.
6. 100+ unread shows "(99+)" (seed via repeated sends or the Phase 8 seed).

### Sampling Rate
- Per task commit: that task's test file plus `ruff`/`mypy` or `tsc`/`biome`.
- Per wave merge: full backend and frontend suites.
- Phase gate: full suites green, plan check read, manual checks 1-5 done, then `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/test_realtime/__init__.py` and `test_presence.py` (tracker with injected clock and a list-collecting publisher)
- [ ] read service and chat-list unread tests (directories exist: `tests/test_services`, `tests/test_repositories`, `tests/test_api`)
- [ ] fixtures: a room with two members and messages by both plus one with `author_id = NULL` (reuse Phase 2 fixtures)
- [ ] frontend: `src/realtime/*.test.ts`, `src/chat/*.test.ts`, panel and title component tests; `test-utils.tsx` `renderAt` already exists [VERIFIED: frontend/src/test-utils.tsx]

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes (inherited) | `/ws` cookie auth and Origin check before `accept()` (Phase 2); `GET /presence` uses `current_user` |
| V3 Session Management | yes (inherited) | 4401 close on logout ends presence through the same `closed` path |
| V4 Access Control | yes | `policy.can_read_chat` before moving a cursor; snapshot and event audience limited to users sharing a chat; Phase 7 dialog exclusion in the same predicate |
| V5 Input Validation | yes | client-message Pydantic union; `idle_ms` clamped, not trusted; `seq` clamped by SQL to `[current, last_seq]`; `chat_id` never trusted (scoped UPDATE + policy) |
| V6 Cryptography | no | — |
| V11 Business logic / DoS | yes | events only on change; inline sequential `read` handling; uvicorn sansio read pause per received message; outbound queue 256 closes slow sockets (Phase 2 D-06) |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Presence of strangers disclosed via snapshot or events | Information disclosure | Visibility = shares a chat (and Phase 7 friends-only for dialogs); test a user with no shared chat gets nothing |
| Forged `read` for a foreign chat | Tampering | Policy check; UPDATE scoped by session user id; 0 rows -> ignored |
| Spoofed "online" via `idle_ms` | Spoofing (own status only) | Only affects the sender's own presence; clamp bounds it |
| Read/activity flood | Denial of service | Sequential handling per socket, no-op skip, Phase 8 capacity check |

## Sources

### Primary (HIGH confidence, executed or opened this session)
- uvicorn 0.54.0 source in a scratch venv: `main.py` options, `config.py` defaults, `protocols/websockets/auto.py`, `websockets_sansio_impl.py` keepalive code
- Ping probe: FastAPI 0.165.0 + uvicorn 0.54.0 + websockets 17.4, dead raw client disconnected after 2.01 s (code 1005), live client stayed open
- PostgreSQL 18 (`postgres:18-alpine`) probe: LATERAL capped count EXPLAIN, uncapped comparison, cursor UPDATE clamp, K023 CTE demonstration
- Tracker prototype with fake clock (all assertions passed)
- Repo files: 04/02/03/06/07/08-CONTEXT.md, REQUIREMENTS.md, ROADMAP.md, requirements-v4.txt §2.2, §2.7, Appendix B, rule file, skill and templates, docker-compose.yml, nginx.conf, lifespan.py, db/base.py, conftest.py, package.json, index.html
- npm registry: zustand 5.1.0, react-virtuoso 4.18.24

### Secondary (MEDIUM confidence)
- react.dev/reference/react-dom/components/title — multiple titles undefined
- developer.chrome.com/blog/timer-throttling-in-chrome-88 — hidden-page timer throttling tiers
- developer.chrome.com/docs/web-platform/page-lifecycle-api — frozen and discarded states

### Tertiary (LOW confidence)
- Browser pong behaviour for frozen tabs (A5): not found in any fetched source

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new packages; uvicorn flags and implementation read from source and exercised.
- Architecture: MEDIUM-HIGH — tracker and SQL proven in prototypes; integration points depend on Phase 2 code not yet written (A1, A2, A4, A6).
- Pitfalls: HIGH for 1-7 and 10-11 (derived from probes, code and docs); MEDIUM for 8, 9, 13 (timing judgments).

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (stable stack; re-check if Phase 2 lands with different hub or chat-list shapes)
