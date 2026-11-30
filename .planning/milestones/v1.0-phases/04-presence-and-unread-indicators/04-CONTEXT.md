# Phase 4: Presence and Unread Indicators - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Users see who is online, AFK or offline, correctly across several tabs, and which rooms hold unread messages. The phase delivers four things. Presence is tracked per tab and combined per user, and each change reaches other users within 2 seconds. The right panel shows the room's visibility, owner, admins and members, each with a presence marker. Each room in the left list shows an unread count that clears when the user opens the room, in every tab at once. The browser tab title shows the number of unread messages. The phase covers PRES-01 to PRES-05, UI-04, NOTF-01, NOTF-03 and NOTF-04.

Phase 4 also fixes the unread rules later phases build on: what counts, when a chat is read, and what the title adds up.

Not in this phase: unread indicators on contacts (NOTF-02) and presence in the contacts list (FRND-01), both Phase 7; who still sees a user's presence after an unfriend or a user ban (S-42, Phase 7); the status column of the Manage room Members tab (Phase 6); the typing indicator (MSG-11, Phase 3); the "new messages below" affordance (S-29, Phase 3); Jabber presence (Phase 9); proof of presence and unread cost at 300 users, 1000-member rooms and 20 rooms plus 50 contacts per user (PERF-01 to PERF-03, Phase 8); the members payload shape and list virtualisation (S-18, Phase 2).

</domain>

<decisions>
## Implementation Decisions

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

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.2.1-2.2.3 (presence states, AFK rule, multiple tabs), §2.7 (unread indicators, presence speed), §3.2 (2-second presence), §3.5 (multiple tabs), §4.1.1 (members with statuses), §4.2 (scroll rules), §4.4 (unread near names), §5 (offline and multi-tab notes), Appendix B (main screen: sidebar counts, right panel, member markers; Manage Room Members tab)
- `.planning/REQUIREMENTS.md` — PRES-01 to PRES-05, UI-04, NOTF-01, NOTF-03, NOTF-04; NOTF-02 and FRND-01 (Phase 7); PERF-01 to PERF-03 (Phase 8); NOTF-05 and MSG-14 (v2)
- `.planning/ROADMAP.md` — Phase 4 goal and success criteria 1-4
- `.planning/PROJECT.md` — Key Decisions: layout follows the wireframe, one process with an in-process hub, tab-title unread count, rule file wins over research

### Presence and unread design
- `.planning/research/ARCHITECTURE.md` — Pattern 8 (per-tab presence; its client-timer variant is replaced by D-01), Key Data Flow 4 (presence snapshot), Data Model Sketch (unread count query, read event), frontend activity hook
- `.planning/research/PITFALLS.md` — Pitfall 3 (per-connection presence, throttled pings, 1-second sweep, server pings, reload debounce), Pitfall 13 (unread in one grouped query, cross-tab sync, "99+"), Pitfall 26 (presence fan-out, 1000-member lists), status-by-colour pitfall
- `.planning/research/FEATURES.md` — section B (presence), room member list with live presence, unread indicators, tab-title count
- `.planning/research/SUMMARY.md` — presence definition
- `.planning/research/STACK.md` — zustand, react-virtuoso, Radix versions

### Backend and repo conventions
- `.claude/rules/fastapi-service-architecture.md` — `app/realtime/` holds hub, presence and `/ws`; one worker, no Redis; WebSocket handlers open one DB session per unit of work; publish after commit never fails the request; keyset on `(chat_id, seq)`
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — endpoint, lifespan worker and test templates; query plan check
- `.claude/CLAUDE.md` — Web Stack Patterns (presence across tabs), pinned stack
- `AGENTS.md` — K029 (batched counts), K032 (related data in the same response), K035 (read cursor in `chat_members`)
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — D-05 (no per-request session writes), D-07 (lowercase usernames)

### Decisions of other phases
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — WebSocket envelope, removal events and the client-message union (D-01 to D-05, D-07, D-48, D-49), per-socket queue (D-06), ownership in `rooms.owner_id` (D-08, D-37), room object and API member roles (D-42), join cursor (D-17), chat open position and resync (D-18, D-19), subscribe before `open` and reconnect hook (D-44, D-45), look (D-23), sidebar and collapsed groups (D-24 to D-28, D-43), right panel and members endpoint (D-29 to D-31)
- `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` — hard delete and the `message.deleted` payload with `author_id` (D-01 to D-06, D-35), history paging and the "New messages" pill that leaves read state alone (D-27, D-28, D-31 to D-34)
- `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` — Manage room Members tab status column and order (D-11), invitation acceptance (D-20), lost-access causes (D-14, D-29)
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — presence audience after an unfriend or a user ban (D-27 to D-31, D-36, D-37); CONTACTS rows show the glyph without the visible suffix (D-13)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- uvicorn WebSocket protocol pings (`--ws-ping-interval`, `--ws-ping-timeout`): find dead browsers with no JavaScript heartbeat (D-06). The backend command in `docker-compose.yml` does not set them yet.
- `backend/app/core/lifespan.py`: an empty lifespan; the Phase 2 hub and the Phase 4 one-second presence check start and stop here.
- `frontend/src/main.tsx`: the shared `QueryClient`; unread counts live in the chat-list query data and are patched on read, message and delete events.
- `frontend/index.html`: `<title>Chat</title>` is the base title the count prefixes (D-24).
- Tailwind 4 is installed for markers and counts. zustand, react-virtuoso and Radix are pinned in `.claude/CLAUDE.md` but not yet in `frontend/package.json`.

### Established Patterns
- No request writes to the session row (Phase 1 D-05). Presence stays in process memory (ARCHITECTURE Pattern 8); only the read cursor persists, in `chat_members.last_read_seq`.
- Thin routes; services own the commit and publish after it; access checks live in `app/policy.py`.
- REST shapes reach the frontend as generated types (`npm run gen:api`), which covers the presence snapshot and the unread fields of the chat list.

### Integration Points
- `app/realtime/presence.py` (planned): fed by the `/ws` handler Phase 2 creates; publishes status changes through the Phase 2 hub.
- The Phase 2 chat-list response: gains the capped unread count and the read cursor per chat, from one grouped query.
- The Phase 2 room members response (S-18): gives API roles `owner`, `admin` and `member`; the Admins group takes `owner` and `admin` rows; the Owner line and visibility come from the chat list's room object (Phase 2 D-42); presence comes from the tracker or the snapshot.
- `read` handling: updates `chat_members.last_read_seq` forward only and sends the read event to `user:{id}`.
- Join path (Phase 2 public join, Phase 6 invitation acceptance): sets the starting cursor (D-22).
- `frontend/nginx.conf`: has no `/ws` location yet; Phase 2 adds it, and its timeouts must exceed the ping interval.
- Frontend: an activity hook on the WebSocket client singleton; the sidebar room rows; the right panel; one title effect in the app layout (`frontend/src/components/AppLayout.tsx` is the current shell).

</code_context>

<specifics>
## Specific Ideas

- Wireframe labels kept exactly: "Room info", "Public room" ("Private room" for private rooms), "Owner: ● alice" (marker added, D-10), "Admins", "Members (38)", "[Invite user]", "[Manage room]", "Public Rooms", "Private Rooms".
- Markers exactly: "● alice", "◐ carol (AFK)", "○ mike (offline)".
- Unread counts exactly: "general (3)", "core-team (1)", "general (99+)".
- Tab title exactly: "(5) Chat", "(99+) Chat", "Chat".
- Numbers: idle after more than 60 seconds; presence check every 1 second; activity at most every 5 seconds; `idle_ms` clamped to 0-61000; a socket with no activity message after 5 seconds counts as idle; offline debounce about 1 second; protocol ping every 20 seconds with a 20-second timeout; count cap 100; presence change visible within 2 seconds.
- Reviewer checks to pass: with two tabs, online while either tab is used; AFK only after more than 1 minute without interaction in both; offline only after both close; the open, visible room never collects a count; reading in one tab clears the count and title in the other.

</specifics>

<deferred>
## Deferred Ideas

- Desktop notifications for chats not in focus (NOTF-05, v2).
- Jump to the first unread message and an unread divider (MSG-14, v2).
- Flashing tab title or a favicon badge.
- A "last seen" time for offline users.
- A status the user picks (away, do not disturb, invisible).
- Muting a room so it shows no count and stays out of the title.
- A separate mention count (MSG-13, v2).
- An unread total on collapsed group headers.
- Batched re-sorting of the member list, only if the Phase 8 load test shows live re-sorting is disruptive in 1000-member rooms.

</deferred>

---

*Phase: 4-Presence and Unread Indicators*
*Context gathered: 2026-11-27*
