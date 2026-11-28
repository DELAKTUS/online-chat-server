# Phase 3: Message Actions and History - Research

**Researched:** 2026-11-27
**Domain:** Message reply / edit / delete over the shared `chat_id` + `seq` model, typing relay over the in-process WebSocket hub, reverse infinite scroll with react-virtuoso
**Confidence:** HIGH for the backend query shape and the react-virtuoso scroll behaviour (both prototyped this session); MEDIUM for everything that lands on Phase 2 code that does not exist yet

## Summary

Phase 3 adds three REST commands and two WebSocket messages on top of the Phase 2 message stack: `reply_to_seq` on send, `PATCH` and `DELETE` on `/api/v1/chats/{chat_id}/messages/{seq}`, the server events `message.updated` and `message.deleted`, the client message `typing` and its relayed server event. On the frontend it replaces Phase 2's [Load older] button with scroll-up paging in react-virtuoso, adds the message action menu, the reply and edit chips, the typing line and the "New messages (N) ↓" pill. Nothing in this phase needs a new package: react-virtuoso, radix-ui and zustand arrive with Phase 2.

Two prototypes ran this session. (1) A throwaway `postgres:18-alpine` with 10,500 + 20,000 messages and SQLAlchemy 2.1.9 / psycopg 3.3.9: a `viewonly` self-referential relationship `Message.reply_to` on `(chat_id, reply_to_seq) -> (chat_id, seq)`, loaded with `joinedload`, emits **one** SELECT per page; `EXPLAIN (ANALYZE, BUFFERS)` shows `Index Scan Backward using uq_messages_chat_id_seq` plus a per-row index lookup for the original, about 0.1 ms, no Seq Scan on `messages`, at the newest page, the middle and the oldest page, and for the `after_seq` form. A deleted original comes back as `reply_to = None` with `reply_to_seq` still set, which is exactly the "message deleted" marker. The D-02 CHECK fires as `IntegrityError ... ck_messages_reply_to_seq`. Assigning `func.now()` to `edited_at` then flush/refresh stores a DB-side timestamp. (2) A Vite + React 19.3.1 + react-virtuoso 4.18.24 page driven by headless Chrome: `firstItemIndex` prepends keep the reader in place, `followOutput` as a callback follows only at the bottom and can force-follow an own send, height changes of rows above the viewport (edits) are compensated by Virtuoso — but **removing a row above the viewport shifts the visible content up by that row's height (20 px per removed row in the probe)**. D-31 says deletes and the reconnect re-read must never move the view, so the plan needs a small anchor-restore step around every removal while the reader is scrolled up; the probe shows the restore brings the drift back to 0.

The rest is wiring under rules the project already fixed: one policy function each for edit and delete in `app/policy.py`, commit then publish, keyset paging only, events in the Phase 2 envelope, plain-text rendering. The riskiest seams are the D-08/D-09 reconnect re-read (late pages must not undo live edits and deletes) and TanStack Query defaults: `frontend/src/main.tsx` builds `new QueryClient()` with defaults, so a history query left on defaults refetches on window focus and on reconnect and can throw away loaded pages.

**Primary recommendation:** load the quote in the history query through a `viewonly` `reply_to` relationship with `joinedload` and cut the snippet in one Python function in the schema; drive the list with react-virtuoso (`firstItemIndex`, `followOutput` callback, `startReached`, `atBottomStateChange`, `components.Header`, `computeItemKey`); wrap every row removal in an anchor-restore while not at the bottom; build the re-read as an explicit `before_seq` page loop with a per-chat deleted-seq set and an end-of-loop replay of buffered events.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Deleted messages and the reply link
- **D-01:** Deleting a message removes its row for good. Its `seq` stays a gap and is never reused. No tombstone and no placeholder stays in the stream: the message disappears from every open tab and from every later load [MSG-05, S-24]. — **Reversibility:** one-way — Phase 4 unread counts, Phase 5 attachment cleanup and Phase 6 admin delete all assume the row is gone; a tombstone later needs a migration and a "not deleted" filter in every history, resync and count query.
- **D-02:** A reply stores its original as a nullable `reply_to_seq` column on `messages`, with no foreign key. The original is always in the same chat, so a reply can never quote another chat. The server accepts a `reply_to_seq` from 1 up to the chat's current `last_seq`, and the migration adds `CHECK (reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq))`. A target in that range that no longer exists is accepted and renders as deleted [MSG-03, S-24]. — **Reversibility:** costly — a column and migration on `messages`, read by reply rendering in rooms and dialogs.
- **D-03:** The quote is read live from the original row. It is never copied onto the reply. Every message the server returns (history page, resync page, new-message event) carries `reply_to_seq` and the resolved quote: the original author and snippet, or a deleted marker. The client never makes a second call to resolve a quote [MSG-03, K032, K035].
- **D-04:** A reply to a live original reads "[10:25] Carol replied to Bob:", then "> Hello team", then the reply text. When the original is gone it reads "[10:25] Carol replied:", then "> message deleted", then the reply text. Names follow the message list rules: "You" for the viewer, "deleted user" for a deleted account [MSG-03, S-44].
- **D-05:** A deleted message stops counting as unread at once, for every user. `message.deleted` carries the fields of D-35; Phase 4 decides how badges and the tab-title count follow it [MSG-05, NOTF-01, NOTF-04, S-24].
- **D-06:** Every deleter uses one service path, one policy function and one event. The event `message.deleted` (D-35) is published to `chat:{id}` after commit, in the Phase 2 envelope [S-04]. An admin deletion (Phase 6) looks the same to others: the message just disappears. Phase 6 adds only an admin branch to the delete policy function [MSG-05, MOD-04, K010, S-24].
- **D-07:** Edit is allowed when the user is the author AND can post in the chat. Delete is allowed under the same rule; Phase 6 adds "or a room admin, in rooms only". A user who left, was removed or was banned can no longer edit or delete their old messages, and a frozen dialog (Phase 7) blocks both through the same can-post check. Both checks live in `app/policy.py` [MSG-04, MSG-05, S-06].

### Edits and deletes a tab missed or raced
- **D-08:** When a tab's WebSocket reconnects, the Phase 2 `after_seq` resync of the open chat runs first. After it finishes, the tab re-reads the range it held before the disconnect: from the newest seq it held then down to the oldest one it had loaded, in `before_seq` pages of the endpoint's largest `limit`, one page at a time. Edits and deletes made meanwhile then show. The range has no cap: a reader holding 10,000 loaded messages costs about 100 requests on a reconnect, which is accepted because reconnects are rare. This reuses the `before_seq` history endpoint: no change counter, no new endpoint, no schema change. The reader's view does not move [MSG-04, MSG-05, UI-05, S-02, S-24].
- **D-09:** An edit or delete event that arrives while that re-read runs still holds after the re-read finishes. A deleted message never comes back from a late response. A test deletes a message during a re-read and checks that it stays gone.
- **D-10:** On reconnect, cached history of chats that are not open is discarded, so the next open is the normal first load (newest 50).
- **D-11:** When the original of a reply in progress is deleted before the user sends, the reply is still sent and shows "> message deleted". When a message is deleted while its author is editing it, the save is refused, the composer keeps the typed text and a short error shows [MSG-03, MSG-04].

### Reply chip and quote
- **D-12:** Phase 3 builds the cancellable reply chip in the composer bottom bar, where Appendix B puts it. Phase 5 adds [😊] and [Attach] to its left and does not rebuild it. Phase 7 uses it unchanged in dialogs. Phase 3 delivers the chip part of UI-06 [MSG-03, UI-06, S-25].
- **D-13:** The chip shows the author only: "Replying to: Bob ×", with the same name rules as D-04. The × button (label "Cancel reply") or Esc in the composer cancels. Sending, cancelling or switching chat clears it. Choosing Reply on another message replaces the target. Choosing Reply moves focus to the composer [S-25].
- **D-14:** The quote is the first non-empty line of the original, cut at 100 characters with "…" added when cut, shown as one "> " line of plain text. The cut counts characters, never bytes, so a multi-byte character is never split. An original with empty text (an attachment-only message, Phase 5) is quoted as "> " plus the attachment's original file name, cut the same way [MSG-03, S-25].
- **D-15:** The quote is display only. Clicking it does nothing [S-25].

### Editing
- **D-16:** A user edits in the composer. Choosing Edit loads the message text into the input and shows the chip "Editing message ×" in the reply chip's slot. While editing, the Send button reads "Save". Enter saves; Esc or × cancels. Reply and edit are never active together: starting one ends the other. An unsent draft is set aside when editing starts and comes back after save or cancel [MSG-04, S-26].
- **D-17:** There is no time limit on editing. The author can edit at any time while they can post in the chat (D-07) [MSG-04, S-26].
- **D-18:** An edited message shows a gray "(edited)" right after its text, at the end of the last line. It shows only when the server's `edited_at` is set, never from client state. There is no tooltip [MSG-04, S-26].
- **D-19:** An edit changes the text only. The reply target stays fixed. Edited text obeys the 3072-byte limit of sending. Empty or whitespace-only text is refused; the user deletes instead. What counts as unchanged is D-36. An attachment's comment is editable in the same edit action; Phase 5 decides where it is stored [S-33]. An edit of an attachment message may clear its text to empty, since Phase 5 allows an attachment message with empty text; a text-only message may not [MSG-04, ATT-04, S-08, S-26].
- **D-20:** A saved edit sets `edited_at` and publishes `{"type": "message.updated", "message": <the full message as history returns it>}` to `chat:{id}` after commit, in the Phase 2 envelope [S-04]. The message object includes `edited_at`, the resolved reply quote and, from Phase 5, `attachment` with its comment. Every tab shows the new text. Loaded replies that quote that message update their quote too [MSG-04].

### Message action menu
- **D-21:** Each message row has one "⋯" button, labelled "Message actions" for screen readers, that opens a Radix DropdownMenu. The button shows on row hover, on keyboard focus inside the row and while the menu is open. On touch screens it always shows. It is never hover-only [MSG-03, MSG-04, MSG-05, S-27].
- **D-22:** On the user's own message the items are "Reply", "Edit", "Delete", in that order. On other users' messages the only item is "Reply". Items the user may not use are hidden, not disabled. Phase 6 shows the same single "Delete" item to room admins on others' messages in rooms; dialogs never get it. The menu's visibility is display only; `app/policy.py` decides [MSG-03, MSG-04, MSG-05, MOD-04, S-27].
- **D-23:** "Delete" asks for confirmation in a modal before it deletes, so own deletes and Phase 6 admin deletes look the same. The modal follows the Phase 2 confirmation convention [MSG-05, UI-07, S-21].

### Typing indicator
- **D-24:** The indicator is one gray line of fixed height directly under the message list, outside the scrolling list. It is the top item of the composer area: the Phase 2 "Reconnecting…" bar, the Phase 5 pending attachment chip and the composer bar sit below it. The line keeps its height when empty, so showing it never resizes the list. Texts: "Alice is typing…", "Alice and Bob are typing…", "Alice, Bob and Carol are typing…", and from 4 people "Several people are typing…". Names are usernames in the order people started typing, rendered as plain text. The user's own name never shows [MSG-11, S-28].
- **D-25:** While the input changes and is not empty, the client sends at most one `typing` message every 3 seconds. No typing is sent while editing an old message. Receivers drop a name 6 seconds after its last signal, or at once when a message from that user arrives in the chat. There is no stop message [MSG-11, S-28].
- **D-26:** The server relays a typing signal to `chat:{id}` only from a user who can post in that chat, never back to the sender's own tabs, and never stores it. It drops a user's signals in one chat that come within 2 seconds of the last one it relayed [MSG-11, S-03, S-06, S-28].

### Loading older history
- **D-27:** Older pages of 50 load when the reader reaches the top. Only one page loads at a time. A page with `has_more: false` marks the start of history. Prepending a page keeps the messages on screen in place [MSG-07, UI-05, S-29].
- **D-28:** The top of the list holds one row of fixed height with three states. Loading: "Loading older messages…". Failure: "Couldn't load older messages." with a "Retry" button. At the true start: "Beginning of #engineering-room" in rooms and "Beginning of conversation" in dialogs. The row keeps its height in every state [MSG-07, S-29].
- **D-29:** The wireframe line "---------------- older messages ----------------" is read as the place where older history loads. No literal "older messages" divider is drawn. Appendix B draws the line below the newest message, not above the oldest; this reading deviates from that position (K001), because a divider labelled "older messages" under the newest message marks nothing in a list ordered oldest to newest [MSG-07, S-29].
- **D-30:** SC3 is verified against a test chat seeded with at least 10,000 messages. The history query, with its reply-quote join, passes the EXPLAIN check of K029 on that data [MSG-07, K029].

### Stay at bottom and new-message notice
- **D-31:** A new message scrolls the chat only when the reader is at the bottom. Otherwise the view never moves: not for new messages, edits, deletes, the typing line or the reconnect re-read [UI-05, S-29].
- **D-32:** Sending from this tab always scrolls this tab to the bottom to show the sent message. A message the user sent from another tab counts in this tab like anyone else's [UI-05, S-29].
- **D-33:** While the reader is scrolled up and new messages arrive, a pill "New messages (3) ↓" shows with the count. The pill floats over the bottom edge of the message list, above the typing line, and never changes the list height. Clicking it jumps to the bottom. It hides at the bottom. The count resets at the bottom and on chat switch. Messages merged by the Phase 2 reconnect resync do not count and do not show the pill, since Phase 2 shows no "new messages" marker on reconnect [UI-05, S-29, S-60].
- **D-34:** Scroll position never changes read state; an open chat counts as read wherever the reader has scrolled [NOTF-03, S-29]. — **Reversibility:** costly — Phase 4 read logic builds on this rule; per-row "seen" tracking later needs new scroll wiring and a different read model.

### Added in cross-phase reconcile
- **D-35:** `message.deleted` is `{"type": "message.deleted", "message": {"chat_id", "seq", "author_id"}}`. The row is gone, so the payload holds ids only, in the removal-event form of Phase 2 D-48 that Phase 8 `user.deleted` shares. `author_id` is read inside the delete transaction and is null for a deleted account, which Phase 4 D-20 counts as not the viewer's. Tabs that do not hold the message can then lower an unread count (Phase 4 D-21) [S-24, MSG-05, NOTF-01].
- **D-36:** An edit that changes neither the text nor the attachment comment saves nothing, sets no mark and sends no event. The comment is compared after Phase 5 normalisation (trimmed, blank stored as NULL). A comment-only change is a real edit: it sets `edited_at`, shows "(edited)" and publishes `message.updated` (D-20) [S-26, MSG-04, ATT-04].

### Carried forward (locked before this discussion)
- The reply note text is exactly "message deleted" (REQUIREMENTS.md MSG-03; ROADMAP.md Phase 3 SC1).
- An edited message shows a gray "edited" indicator "similar to common chat applications" (requirements-v4.txt §2.5.4; MSG-04).
- A deleted message disappears for everyone; recovery is out of scope (ROADMAP.md Phase 3 SC2; requirements-v4.txt §2.5.5; PROJECT.md Out of Scope).
- Only the author edits a message, admins included; only deletion extends to room admins, never in dialogs (requirements-v4.txt §2.5.1, §2.5.4, §2.5.5; PITFALLS.md Pitfall 24).
- Reply row "[10:25] Carol replied to Bob:" / "> Hello team"; own messages labelled "You"; chip "[Replying to: Bob ×]" in the bottom bar next to [😊] [Attach] (requirements-v4.txt Appendix B; seam S-20 settled part; UI-06).
- Messages live in the shared `chats` / `messages` tables keyed by `(chat_id, seq)`, with nullable `author_id` and `edited_at`; no parallel tables (seam S-01).
- `seq` comes from `chats.last_seq` under the chat row lock; history pages by keyset with `before_seq` and `limit`, never OFFSET; resync uses `after_seq`; no server replay buffer; publish only after commit (seam S-02; `.claude/rules/fastapi-service-architecture.md` Responses and pagination).
- Edit and delete are REST commands; events go over WebSocket on the server-chosen `chat:{id}` topic; one uvicorn worker (seam S-03). The client `typing` message and its no-echo relay are decided here (D-25, D-26) in the S-04 convention.
- Every access decision is a function in `app/policy.py` (seam S-06).
- Message text is at most 3072 UTF-8 bytes, checked in the schema and by a DB CHECK (seam S-08).
- A deleted account's messages render as "deleted user" (seam S-44; PROJECT.md Key Decisions).
- Message text and quotes render as plain text with preserved line breaks; no markdown, no `dangerouslySetInnerHTML` (`.claude/CLAUDE.md` Web Stack Patterns).
- The message list uses react-virtuoso (`firstItemIndex`, `followOutput`, `startReached`, `atBottomStateChange`); TanStack Query holds history; Radix provides menus and dialogs (`.claude/CLAUDE.md` Supporting Libraries).
- The typing indicator is a user-chosen extra and in scope (PROJECT.md Key Decisions; MSG-11).

### Aligned with phases discussed in parallel
- Phase 2 decided: every WebSocket frame is one JSON object with a `type` field; event names are a dotted resource plus past tense; the payload resource sits under its own named key and events carry full objects; a removal event carries only the ids of what is gone, under its resource key; the server events form one Pydantic discriminated union, client-to-server messages form a second union with bare undotted names, and the `app.openapi` override puts both into `schema.d.ts` through `npm run gen:api`; the `/ws` handler ignores incoming frames that fail the client-message union; close code 1013 means reconnect and resync, 4401 means the session is gone [S-04] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-01, D-02, D-03, D-04, D-05, D-07, D-48, D-49). This phase builds on it: `message.updated` carries the full message under `message` (D-20), `message.deleted` carries ids under `message` (D-35), the typing server event joins the server-event union, and the client `typing` message joins the client-message union.
- Phase 2 decided: Enter sends and Shift+Enter adds a newline, not during IME composition; a UTF-8 byte counter shows past 90 % and over the limit turns red, disables [Send] and reads "Message is too long (max 3 KB)", the text of the server's 422; blank input keeps [Send] disabled; sends show optimistic "sending" rows reconciled by `client_msg_id`, and a failed send shows "Not sent" with [Retry] [S-19] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-32, D-33, D-34). This phase builds on it: edit mode uses the same keys, counter and refusal text, with Enter saving (D-16, D-19); the reply and edit chips sit in the composer bottom bar.
- Phase 2 decided: a row reads "[HH:MM] Name: text" in 24-hour time in the browser's time zone with the full date and time as a hover title; own rows say "You"; every row repeats the author; a centred day separator "— 27 Nov 2026 —" sits between days; a null author renders as "deleted user"; text is plain with line breaks kept [S-20] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-35). This phase builds on it: the reply header, quote line, "(edited)" mark and "⋯" button are added to that row with the same name rules (D-04, D-18, D-21).
- Phase 2 decided: actions that delete data or cut access confirm in a Radix AlertDialog whose title names the action and object, with a named action button and [Cancel], first focus on Cancel, and the error shown in the open dialog when the request fails; deleting a sent message is one of those actions [S-21] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-36, D-37, D-50). This phase builds on it: "Delete" confirms in that dialog (D-23).
- Phase 2 decided: the look is dense and flat, system sans-serif at 14 px (13 px for timestamps), white centre, light-grey side panels, 1 px gray-300 borders, one blue accent, square or `rounded-sm` buttons, no avatars, shadows, cards or bubbles, with tokens in `frontend/src/index.css` via Tailwind v4 `@theme` [S-22] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-23). This phase builds on it: the chips, menu, typing line, pill and history row use those tokens and gray secondary text.
- Phase 2 decided: each chat has its own URL `/chats/:chatId`; opening a chat loads the latest 50 messages anchored at the bottom, with a [Load older] `before_seq` button until Phase 3 replaces it with scroll-up paging; a "Reconnecting…" bar shows while the socket is down; on reconnect the open chat fetches `after_seq` pages until `has_more` is false, merges them by `seq` without duplicates and shows no new-messages marker, and the chat list refreshes [S-60] (.planning/phases/02-realtime-room-chat/02-CONTEXT.md, D-18, D-19). This phase builds on it: scroll-up paging replaces [Load older] (D-27), the re-read of the loaded range runs after that resync (D-08), and messages that resync merges do not count toward the new-messages pill (D-33).

### Claude's Discretion
- The name of the typing server event, in the Phase 2 D-01 form, and the field shape of the resolved quote.
- Whether the quote snippet is cut in SQL or in the response schema, as long as it comes from the same page query with no N+1.
- How the reconnect re-read is built (TanStack Query refetch with fixed cursors or an explicit page loop) and how events during it are held and replayed (D-08, D-09).
- The distance from the bottom that counts as "at the bottom" for D-31 and D-33.
- Wording of the error for a refused edit or reply, and whether it shows inline or as a short notice.
- Where the per-user typing rate limit is kept in the server process.

### Deferred Ideas (OUT OF SCOPE)
- Jump to the first unread message (v2 MSG-14).
- Search within a chat (v2 MSG-12) and mentions with highlighting (v2 MSG-13).
- Clicking a quote to jump to the original, including loading history around an old original.
- Viewing a message's edit history or edit time.
- "Copy text" and permalinks to messages.
- Reactions are out of scope, not deferred (REQUIREMENTS.md Out of Scope).
- Read receipts ("seen by").
- Desktop notifications for new messages (v2 NOTF-05).
</user_constraints>

### Decisions awaiting user confirmation

None. `03-CONTEXT.md` contains no decision marked "(advisor's reading; confirm if wrong: ...)" (searched this session). Every decision was chosen by the advisor in autonomous mode; all are treated as locked.

## Locked Decisions Contradicted by Evidence

None. One decision needs extra code to hold, and the evidence shows that code works:

- **D-31 ("the view never moves ... for deletes ... or the reconnect re-read")** — react-virtuoso 4.18.24 does not compensate when an item above the viewport is removed from `data`. Probe (headless Chrome, rows 20 px): removing an item 1, 3, 8, 15, 40 or 80 rows above the first visible row moved a tracked row from offset 32 px to 12 px (one row height) in every case. Height *changes* above the viewport are compensated (edit making a row 3 lines taller: tracked row unchanged), and `firstItemIndex` prepends are compensated (unchanged). With an anchor restore (capture a row about a third into the viewport and its offset before `setState`, re-measure in a `requestAnimationFrame` after commit, `scroller.scrollTop += drift`) the measured drift was `-20` each time and the tracked row stayed at its offset (72 px before, 72 px after). Also verified: removing a row while at the bottom keeps the list at the bottom with no help. So D-31 holds with this pattern (Pattern 7), and it is not a contradiction.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MSG-03 | User can reply to a message; the reply shows the original quoted, or a "message deleted" note when the original is gone | `reply_to_seq` column + CHECK (verified), `viewonly` `reply_to` relationship joined in the page query (one SELECT, verified), `quote_snippet` in the schema (Pattern 2, verified in Python), D-04 row text, reply chip (Pattern 9) |
| MSG-04 | User can edit their own message; an edited message shows a gray "edited" mark | `PATCH` + `policy.can_edit_message` + row lock; `edited_at = func.now()` DB-side (verified); `message.updated` with full message; "(edited)" from `edited_at` only; quotes of loaded replies patched from the event's `snippet` (Pattern 3) |
| MSG-05 | User can delete their own message | `DELETE` + `policy.can_delete_message` + row lock; hard delete; `message.deleted` with ids + `author_id` read in the transaction; anchor-preserving removal on the client (Pattern 7) |
| MSG-07 | Scroll back through old history, loads as they scroll, usable with 10,000+ messages | Keyset `before_seq` page with the reply join: Index Scan Backward on `uq_messages_chat_id_seq` at every depth of a 10,500-message chat (verified EXPLAIN); `startReached` + one in-flight guard + `firstItemIndex` (verified no jump); fixed-height `components.Header` row |
| MSG-11 | User sees when another participant of the open chat is typing | Client `typing` frame (≤1 per 3 s), server throttle (2 s per user+chat) before the policy check, `can_post` via `app/policy.py`, publish to `chat:{id}` excluding the sender's sockets, receivers expire names after 6 s (Pattern 6) |
| UI-05 | Chat scrolls to a new message only when at the bottom; never moves while reading older messages | `followOutput={(atBottom) => forced ? "auto" : atBottom ? "auto" : false}` (verified: 10 px up and append -> no follow; own send while scrolled up -> distance 0); pill counter from live `message.created` only; anchor restore on removals (verified) |
| UI-06 (chip part) | "Replying to" chip that can be cancelled | Composer chip slot shared by reply and edit; Radix `DropdownMenu.Content onCloseAutoFocus` must be prevented so focus lands in the composer (D-13) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

From `~/.claude/CLAUDE.md`, `AGENTS.md`, `.claude/CLAUDE.md`, `.claude/rules/fastapi-service-architecture.md` and the `building-fastapi-services` skill (all read this session):

- **Comments (K016):** default to zero comments; only a 1–2 line non-obvious "why". Migration files get a one-line title docstring only. No phase/rule ids in code.
- **K006/K007/K008/K010:** smallest working diff; no single-use helpers; one delete path for author and admin (D-06); no duplicate v1/v2 paths. Phase 3 replaces Phase 2's [Load older] button (K011: removed, not kept as fallback).
- **K012:** imports at module top, never inside functions. **K013:** no defensive `getattr` on typed fields. **K025:** no `# noqa`. **K026:** no Co-Authored-By trailers.
- **K020:** a test must fail when the behaviour it names breaks (the D-09 test must actually race a delete against a re-read page).
- **K021:** `MessageSchema` is shared by history, resync, `message.created` and `message.updated`: change it once and check every call site.
- **K023:** one statement sees one snapshot; read `author_id` before the DELETE in the same transaction (or use `RETURNING`).
- **K027 / rule file:** endpoint -> service -> repository; services commit once and publish after commit; repositories own every query, row locks and flush; every access decision is a function in `app/policy.py`; every route has `response_model` and `Depends(current_user)`; keyset on `(chat_id, seq)`, never OFFSET; every query param has a validator; timestamps DB-side; a failure after commit logs a warning and never fails the request; WebSocket handlers open `async with SessionLocal() as db:` per unit of work, never for the life of a socket.
- **K029:** the history query with its reply join passes `EXPLAIN (ANALYZE, BUFFERS)` on 10,000+ messages: no Seq Scan on `messages`, estimates within 10× at join inputs, no hash spill.
- **K032:** the quote comes in the same response as the reply; the typing event carries the username.
- **K035:** the quote is read live from the original row, never copied (D-03).
- **Rendering:** plain text only, no markdown, no `dangerouslySetInnerHTML` (`.claude/CLAUDE.md` Web Stack Patterns).
- **GSD:** file edits only inside a GSD workflow.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Reply target validation (1 ≤ `reply_to_seq` < new `seq`, same chat) | API / Backend (send service) | Database (CHECK `ck_messages_reply_to_seq`) | Seq is allocated under the chat row lock in the service; the CHECK is the invariant |
| Quote resolution (author + snippet or deleted marker) | Database (one LEFT JOIN in the page query) | API (schema cuts the snippet) | K032/K035: live read, same response, no N+1 |
| Edit / delete permission | API / Backend (`app/policy.py`) | Browser (menu visibility only) | Rule file: every access decision in policy; UI visibility is display only (D-22) |
| Edit / delete persistence + events | API / Backend (service: lock, write, commit, publish) | Database (row lock, hard delete) | Commit-then-publish (S-02) |
| Typing relay + throttle | API / Backend (`app/realtime/`) | Browser (send throttle, 6 s expiry) | Ephemeral, never stored; server must enforce can-post and no-echo |
| History paging | Database (keyset) + API | Browser (react-virtuoso, TanStack cache) | 10,000+ rows: server pages, client virtualises |
| Scroll anchoring, pill, at-bottom rule | Browser / Client | — | Pure view state |
| Reconnect re-read (D-08/D-09) | Browser / Client | API (existing `before_seq` endpoint) | No new endpoint by decision |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy (asyncio) | 2.1.9 [VERIFIED: backend/pyproject.toml:8 `"sqlalchemy[asyncio]==2.1.9",`] | `viewonly` self-relationship + `joinedload` for the quote, `with_for_update()` for edit/delete | Already the ORM; one-SELECT page verified this session |
| psycopg | 3.3.9 [VERIFIED: backend/pyproject.toml:9 `"psycopg[binary,pool]==3.3.9",`] | Driver | Already pinned |
| FastAPI / Pydantic | 0.165.0 / 2.14.4 (pinned in `backend/pyproject.toml`) | Routes, `MessageUpdate`, `computed_field` snippet, discriminated unions for events | Already pinned |
| react-virtuoso | 4.18.24 (pinned in `.claude/CLAUDE.md`; installed by Phase 2) | Reverse infinite list | Props verified in `dist/index.d.ts` this session (below) |
| radix-ui | 1.8.1 (installed by Phase 2) | `DropdownMenu` for "⋯", `AlertDialog` for delete confirm | `radix-ui/dist/index.d.ts` exports `AlertDialog` and `DropdownMenu` [VERIFIED: installed package, lines 5-6 and 21-22] |
| @tanstack/react-query | 5.108.4 [VERIFIED: frontend/package.json:13] | History cache, `setQueryData` patches | Already installed |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| zustand | 5.1.0 (installed by Phase 2) | Typing map per chat, pill count, at-bottom flag | High-frequency WS state with selectors (`.claude/CLAUDE.md`); use it only if Phase 2 put WS state there |
| testcontainers + pytest-asyncio | 4.15.0 / 1.5.0 | Real Postgres for policy, race and EXPLAIN tests | Existing fixtures in `backend/tests/conftest.py` |
| vitest + Testing Library | 5.1.2 / 16.3.3 | Chip, menu, typing text, merge logic | Existing frontend test setup |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `joinedload(Message.reply_to)` | explicit `aliased(Message)` outer join + `contains_eager` | Same SQL, more code; use only if Phase 2's model makes the relationship awkward |
| Snippet cut in Python schema | Cut in SQL (`left(split_part(...), 100)`) | SQL needs a regex for "first non-empty line" and still needs the "…" rule; Python is one testable function |
| Per-message `snippet` field | TypeScript copy of the cut rule for live patches | A TS copy duplicates the rule in two languages (K010) and must learn the Phase 5 file-name fallback too |
| Explicit re-read loop | `useInfiniteQuery` `refetch()` | `refetch()` re-reads the same *number* of pages from the newest, not the held seq range, and replaces the cache, so held old rows can drop out (D-08 wants fixed cursors) |
| Anchor restore around removals | `firstItemIndex + 1` on removal | Probe: works only for removal of the very first item; mid-list removal broke the tracked position |

**Installation:** none for Phase 3. If Phase 2 shipped without them: `npm install --save-exact react-virtuoso@4.18.24 radix-ui@1.8.1 zustand@5.1.0` in `frontend/`.

**Version verification:** `npm view react-virtuoso@4.18.24 version` -> `4.18.24` (also `dist-tags.latest`), `npm view radix-ui@1.8.1 version` -> `1.8.1`, `npm view zustand@5.1.0 version` -> `5.1.0` (also latest) — run this session.

## Package Legitimacy Audit

Phase 3 installs no package. The three frontend packages it relies on are Phase 2 installs; audit repeated here because the plan uses them.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| react-virtuoso | npm | latest 4.18.24 published 2026-11-20 | 5.06M/wk | github.com/petyosi/react-virtuoso | SUS (reason `too-new`: latest release under ~30 days) | Flagged — installed by Phase 2 |
| radix-ui | npm | latest published 2026-10-12 | 27.3M/wk | github.com/radix-ui/primitives | OK | Approved |
| zustand | npm | latest published 2026-11-06 | 91.8M/wk | github.com/pmndrs/zustand | SUS (`too-new`) | Flagged — installed by Phase 2 |

No `postinstall` script on any of the three (`npm view <pkg> scripts.postinstall` empty). **Removed (SLOP):** none. **Flagged (SUS):** `react-virtuoso` [WARNING: flagged as suspicious — verify before using.], `zustand` [WARNING: flagged as suspicious — verify before using.]. The only signal is release recency on long-established, high-download packages pinned in `.claude/CLAUDE.md`. If Phase 2 already installed them, Phase 3 needs no checkpoint; if Phase 3 has to install them, the planner adds a `checkpoint:human-verify` before the install.

## Architecture Patterns

### System Architecture Diagram

```
 Browser tab                                   backend (1 uvicorn worker)                      Postgres
 ───────────                                   ─────────────────────────                       ────────
 composer ──POST /chats/{id}/messages {text, reply_to_seq, client_msg_id}──▶ send service ──▶ UPDATE chats last_seq (row lock)
                                                   │ check 1 ≤ reply_to_seq < seq            INSERT messages (CHECK reply_to_seq < seq)
                                                   └─ commit ─▶ hub.publish chat:{id} message.created {message + reply_to quote}
 "⋯" Edit ──PATCH /chats/{id}/messages/{seq} {text}──▶ edit service: SELECT … FOR UPDATE ─▶ policy.can_edit_message
                                                   unchanged? ─▶ 200, no write, no event (D-36)
                                                   else text, edited_at=now() ─▶ commit ─▶ publish message.updated {full message}
 "⋯" Delete ─(AlertDialog)─DELETE /chats/{id}/messages/{seq}──▶ delete service: SELECT … FOR UPDATE ─▶ policy.can_delete_message
                                                   author_id read ─▶ DELETE row ─▶ commit ─▶ publish message.deleted {chat_id, seq, author_id}
 input change ──WS {"type":"typing","typing":{"chat_id"}}──▶ /ws handler: throttle (user,chat) 2 s ─▶ SessionLocal ─▶ policy.can_post
                                                   ─▶ hub.publish chat:{id} typing.started, excluding sender's sockets
 scroll to top ──GET /chats/{id}/messages?before_seq&limit──▶ repository: keyset page + LEFT JOIN users, messages(orig), users(orig author)
 WS events ──▶ client router ──▶ setQueryData (patch/remove rows, patch quotes) ──▶ Virtuoso (anchor restore if scrolled up)
 WS reconnect ──▶ Phase 2 after_seq resync ──▶ D-08 re-read loop (before_seq pages over held range) ──▶ replay buffered events
```

### Recommended Project Structure (additions only; Phase 2 owns the files)
```
backend/app/
  models/message.py            + reply_to_seq, CHECK, viewonly reply_to relationship
  schemas/message.py           + MessageQuote, snippet, MessageUpdate; send schema gains reply_to_seq
  repositories/message.py      + get_for_update(chat_id, seq); page/resync queries gain the reply joinedload
  services/message.py          + edit_message, delete_message; send validates reply_to_seq
  policy.py                    + can_edit_message, can_delete_message
  api/v1/endpoints/messages.py + PATCH, DELETE
  realtime/                    + typing client message, typing.started event, throttle, publish exclusion
backend/migrations/versions/   + 000N_add_messages_reply_to_seq.py
frontend/src/                  message row, composer, list, ws event router (Phase 2 files) + typing line, pill, chips
```

### Pattern 1: Reply column and self-relationship
**What:** nullable `reply_to_seq` with the D-02 CHECK, no FK; a `viewonly` relationship for loading only.
```python
# Verified this session on SQLAlchemy 2.1.9 / psycopg 3.3.9 / postgres:18-alpine
reply_to_seq: Mapped[int | None] = mapped_column(BigInteger)
reply_to: Mapped["Message | None"] = relationship(
    primaryjoin=lambda: and_(
        foreign(Message.chat_id) == remote(Message.chat_id),
        foreign(Message.reply_to_seq) == remote(Message.seq),
    ),
    viewonly=True,
    lazy="raise",
)
# __table_args__ adds:
CheckConstraint(
    "reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)",
    name="ck_messages_reply_to_seq",
)
```
`lazy="raise"` turns a forgotten eager load into an error instead of `MissingGreenlet` (rule file: never rely on a lazy load). The `seq` column type and the constraint naming must follow whatever Phase 2 chose for `messages`.

### Pattern 2: History page with the quote in one SELECT
```python
stmt = (
    select(Message)
    .where(Message.chat_id == chat_id, Message.seq < before_seq)
    .options(joinedload(Message.author), joinedload(Message.reply_to).joinedload(Message.author))
    .order_by(Message.seq.desc())
    .limit(limit + 1)
)
```
Emitted SQL (captured): `FROM messages LEFT OUTER JOIN users AS users_1 ON users_1.id = messages.author_id LEFT OUTER JOIN messages AS messages_1 ON messages.chat_id = messages_1.chat_id AND messages.reply_to_seq = messages_1.seq LEFT OUTER JOIN users AS users_2 ON users_2.id = messages_1.author_id WHERE messages.chat_id = … AND messages.seq < … ORDER BY messages.seq DESC LIMIT …`. The same options go on the `after_seq` resync query and on the single-message reload used for `message.created` / `message.updated` (K021: one loader option set, reused).

Snippet in the schema (D-14), verified in Python 3.13: `"é"*101` -> 100 chars + "…", `"😀"*101` -> 100 emoji + "…", leading blank and whitespace-only lines skipped, `"a\r\nb"` -> `"a"`:
```python
def quote_snippet(text: str) -> str:
    line = next((line for line in text.splitlines() if line.strip()), "")
    return line[:100] + "…" if len(line) > 100 else line
```
Python `str` indexes code points, so a multi-byte UTF-8 character is never split. Phase 5 extends the empty-text case with the attachment's file name.

Recommended wire shape (discretion: field shape of the quote):
```python
class MessageQuote(BaseModel):          # built from the original row
    seq: int
    author_id: int | None
    author: UserBrief | None            # null -> "deleted user" (S-44)
    snippet: str

class Message(...):                     # the one message schema of Phase 2, extended
    ...
    reply_to_seq: int | None
    reply_to: MessageQuote | None       # reply_to_seq set and reply_to null -> "message deleted"
    edited_at: datetime | None
    snippet: str                        # computed from text; lets clients patch quotes on message.updated
```

### Pattern 3: Edit and delete services (lock, policy, commit, publish)
```python
async def edit_message(self, db, *, chat_id: int, seq: int, obj_in: MessageUpdate, user: User) -> Message:
    if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
        raise HTTPException(status_code=403)   # Phase 2's can_post detail text
    message = await message_repository.get_for_update(db, chat_id=chat_id, seq=seq)
    if message is None:
        raise HTTPException(status_code=404, detail="This message no longer exists")
    if not await policy.can_edit_message(db, user_id=user.id, chat_id=chat_id, author_id=message.author_id):
        raise HTTPException(status_code=403, detail="You can edit only your own messages")
    if obj_in.text == message.text:
        return await self.get_message(db, chat_id=chat_id, seq=seq)      # D-36: no write, no event
    await message_repository.update(db, db_obj=message, obj_in={"text": obj_in.text, "edited_at": func.now()})
    await db.commit()
    loaded = await self.get_message(db, chat_id=chat_id, seq=seq)       # with author + reply_to loaded
    publish_after_commit(f"chat:{chat_id}", {"type": "message.updated", "message": MessageSchema.model_validate(loaded).model_dump(mode="json")})
    return loaded
```
`BaseRepository.update` sets attributes then flushes and refreshes [VERIFIED: backend/app/repositories/base.py:42-56, `setattr(db_obj, field, value)` at line 53], so passing `func.now()` as the value writes `now()` in SQL (verified in the prototype: `edited_at` came back as a `datetime`). Delete: the same order (`can_post`, `get_for_update`, `can_delete_message`), keep `author_id = message.author_id` in a local, delete through the repository, commit, publish `{"type": "message.deleted", "message": {"chat_id": chat_id, "seq": seq, "author_id": author_id}}`. Delete through `message_repository.remove(db, id=message.id)` (`obj = await db.get(self.model, id)` [VERIFIED: base.py:59]); the row loaded by `get_for_update` is in the identity map, so `db.get` returns it and no second SELECT runs [VERIFIED: probe on SQLAlchemy 2.1.9 from backend/.venv, sync `Session` on SQLite: after `select(...).with_for_update()`, `Session.get` returned the same object and sent 0 statements]. No per-entity delete method (rule file, Generics). The `FOR UPDATE` lock serialises edit-vs-delete and delete-vs-delete: the loser gets 404 (D-11).

Order of checks: ask the chat-level policy first (non-members must not learn which seqs exist), then 404, then the author check. The code above follows it; `can_edit_message` re-asks `can_post`, one extra membership read. Recommended in policy:
```python
async def can_edit_message(db, *, user_id: int, chat_id: int, author_id: int | None) -> bool:
    return author_id == user_id and await can_post(db, user_id=user_id, chat_id=chat_id)

async def can_delete_message(db, *, user_id: int, chat_id: int, author_id: int | None) -> bool:
    return author_id == user_id and await can_post(db, user_id=user_id, chat_id=chat_id)   # Phase 6 adds "or room admin"
```
Primitives, not the ORM row (K022 stamp coupling). `can_post` is Phase 2's (Phase 7 adds the frozen-dialog branch).

### Pattern 4: Reply validation on send
`reply_to_seq: int | None = Field(None, ge=1)` in the send schema. In the send service, after `UPDATE chats SET last_seq = last_seq + 1 RETURNING last_seq` gives the new `seq`, refuse `reply_to_seq >= seq` with 422 before the INSERT; the CHECK stays as the invariant. This 422 is raised in the service, not the endpoint as the rule-file Errors table says, because it needs the seq allocated under the lock (K001 deviation, recorded here). An idempotent retry (Phase 2 D-34, same `client_msg_id`) carries the same `reply_to_seq`.

### Pattern 5: Events in the Phase 2 unions
Server-event union gains `message.updated` (`message: Message`), `message.deleted` (`message: {chat_id, seq, author_id}`) and the typing event; the client-message union gains `typing`. Recommended typing names (discretion): client `{"type": "typing", "typing": {"chat_id": int}}` (payload under its own key, Phase 2 D-01); server `{"type": "typing.started", "typing": {"chat_id", "user_id", "username"}}` — dotted resource + past tense, payload under its own key, username included so the receiver renders without a lookup (K032).

### Pattern 6: Typing relay
```python
# in app/realtime/ (one worker, process memory)
if now - last_relay.get((user_id, chat_id), -inf) < settings.TYPING_RELAY_MIN_INTERVAL_SECONDS:
    return
last_relay[(user_id, chat_id)] = now
async with SessionLocal() as db:
    if not await policy.can_post(db, user_id=user_id, chat_id=chat_id):
        return
hub.publish(f"chat:{chat_id}", event, exclude_user_id=user_id)
```
Throttle before the DB check so a flood costs no queries. Record the time once the frame passes the throttle; for a user who can post this equals "the last one relayed" (D-26). The dict is keyed by `(user_id, chat_id)`; drop a user's keys when their last socket closes, or leave them (≈300 users × ~20 chats floats). The interval is a `Settings` field (rule file: tunables are settings). The hub needs an exclusion parameter (or a per-socket user id check in publish) — "never back to the sender's own tabs" covers all of the user's tabs.

Client: send at most once per 3 s per chat while the input changes, is non-empty and not in edit mode; receivers hold `Map<user_id, {username, startedAt, expiresAt}>` per chat, refresh `expiresAt = now + 6000` on each event, delete on `message.created` from that author, and one interval ticks only while the map is non-empty. Text: 1 name "Alice is typing…", 2 "Alice and Bob are typing…", 3 "Alice, Bob and Carol are typing…", 4+ "Several people are typing…", ordered by `startedAt`.

### Pattern 7: react-virtuoso list (props verified in react-virtuoso 4.18.24 `dist/index.d.ts`)
| Prop | Type (verbatim) | d.ts line |
|------|-----------------|-----------|
| `firstItemIndex` | `firstItemIndex?: number;` — "decrease the value this property in combination with `data` or `totalCount` to prepend items to the top of the list"; "should **be a positive number**" | 1755-1761 |
| `followOutput` | `followOutput?: FollowOutput;` with `FollowOutputCallback = (isAtBottom: boolean) => FollowOutputScalarType`, `FollowOutputScalarType = 'auto' \| 'smooth' \| boolean` | 1773-1791 |
| `startReached` | `startReached?: (index: number) => void;` | 1913-1916 |
| `atBottomStateChange` | `atBottomStateChange?: (atBottom: boolean) => void;` | 1680-1684 |
| `atBottomThreshold` | `atBottomThreshold?: number;` "By default `4`" (pixels) | 1685-1690 |
| `initialTopMostItemIndex` | `initialTopMostItemIndex?: IndexLocationWithAlign \| number \| undefined;` | 1844-1848 |
| `computeItemKey` | `computeItemKey?: ComputeItemKey<Data, Context>;` | 1705-1708 |
| `components` | `components?: Components<Data, Context, any>;` (`Header` used for the D-28 row) | 1701-1704 |
| `alignToBottom` | `alignToBottom?: boolean;` | 1675-1679 |
| handle | `scrollToIndex(location: IndexLocationWithAlign \| number): void;`, `autoscrollToBottom(): void;` | 563, 538 |

```tsx
// Verified in headless Chrome against react-virtuoso 4.18.24 / React 19.3.1
<Virtuoso
  data={items}
  firstItemIndex={FIRST_INDEX_BASE - prependedCount}
  initialTopMostItemIndex={items.length - 1}
  computeItemKey={(_, m) => m.seq ?? m.client_msg_id}   // pending rows have no seq yet (Phase 2 D-34)
  startReached={loadOlder}                      // guarded: one request in flight, stop at has_more=false
  atBottomStateChange={setAtBottom}             // pill resets at bottom (D-33)
  atBottomThreshold={AT_BOTTOM_PX}
  followOutput={(isAtBottom) => (consumeOwnSend() || isAtBottom ? "auto" : false)}
  components={{ Header: HistoryStatusRow }}     // fixed height: Loading / Retry / Beginning of …
  itemContent={(_, m) => <MessageRow message={m} />}
/>
```
Probe results: initial load anchored at the bottom; append at the bottom -> distance 0; scrolled up 400 px and 3 appends -> tracked row unchanged; prepend 50 via `firstItemIndex` -> tracked row unchanged; `startReached` fired at the top and loaded a page with no jump; own send while scrolled up with the force flag -> distance 0; 10 px above the bottom with the default threshold 4 -> `atBottom` false and an append did not follow. `FIRST_INDEX_BASE = 1_000_000` was used in the probe; any constant larger than the largest chat works.

**Anchor restore around removals** (deletes, the D-08 re-read merge), only when not at the bottom:
```ts
// before setQueryData: pick a row ~1/3 into the viewport, so it stays mounted after the shift
const top = scroller.getBoundingClientRect().top;
const row = [...scroller.querySelectorAll("[data-seq]")].find(
  (e) => e.getBoundingClientRect().top >= top + scroller.clientHeight / 3,
);
pending = row && { seq: row.dataset.seq, offset: row.getBoundingClientRect().top - top };
// after commit (useLayoutEffect on items) -> requestAnimationFrame:
const again = scroller.querySelector(`[data-seq="${pending.seq}"]`);
scroller.scrollTop += again.getBoundingClientRect().top - scroller.getBoundingClientRect().top - pending.offset;
```
`MessageRow` sets `data-seq` only on confirmed rows, so a pending "sending" row (no seq, Phase 2 D-34) is never picked as the anchor; pending rows sit after confirmed rows, so the key fallback to `client_msg_id` keeps them unique. Probe: drift measured `[-20,-20,-20,-20,-20]` and corrected; restoring inside `useLayoutEffect` without the rAF measured 0 drift (Virtuoso had not repositioned yet) and did not fix the jump; choosing the first partly visible row failed because it unmounts after the shift. `scrollerRef` (prop) gives the scroller element.

### Pattern 8: Reconnect re-read (D-08, D-09, D-10)
1. Before reconnecting, remember `newestHeld` and `oldestHeld` of the open chat.
2. On `open`: Phase 2 `after_seq` resync first; remove history queries of every other chat (`queryClient.removeQueries` with a predicate on the chat id) (D-10).
3. Loop: `cursor = newestHeld + 1`; fetch `before_seq=cursor, limit=<endpoint max>`; replace held rows with `seq` in `[max(pageMin, oldestHeld), cursor)` by the page rows in that range (rows below `oldestHeld` are not added); `cursor = pageMin`; stop when `cursor <= oldestHeld` or `has_more` is false. One request at a time.
4. A per-chat `deletedSeqs` set filled by every `message.deleted` is applied on every merge, so a late page never brings a row back, even for one frame (`seq` is never reused, D-01, so the set can live as long as the cache).
5. Buffer every `message.updated` / `message.deleted` received while the loop runs (apply them immediately as usual) and replay the buffer once the loop ends, so an edit or a quote change made during the loop wins over an older page.
6. Wrap each merge in the anchor restore (Pattern 7). The pill does not count re-read or resync rows (D-33).

### Pattern 9: Message menu, chips, delete confirm
- Radix `DropdownMenu` on a "⋯" button with `aria-label="Message actions"`; show it with `group-hover:` / `group-focus-within:` / `data-[state=open]:` and always on touch via Tailwind v4's `pointer-coarse:` variant (present in the repo's tailwindcss 4.3.5 build [VERIFIED: grep of frontend/node_modules/tailwindcss/dist/lib.js]).
- After "Reply" or "Edit", focus must land in the composer (D-13). Radix returns focus to the trigger on close; `DropdownMenu.Content` accepts `onCloseAutoFocus` [VERIFIED: @radix-ui/react-menu 2.2.1 `dist/index.d.ts:83` `onCloseAutoFocus?: FocusScopeProps['onUnmountAutoFocus'] | undefined;`] — call `event.preventDefault()` there and focus the composer.
- "Delete" opens the Phase 2 AlertDialog convention (title naming the action, [Delete] + [Cancel], first focus on Cancel, error in the open dialog).
- One chip slot: `{kind: "reply", seq, authorName} | {kind: "edit", seq} | null`; starting one replaces the other (D-16); the unsent draft is stored when edit starts and restored after save or cancel.
- Row: "[10:25] Carol replied to Bob:" / "> Hello team" / text; deleted original: "[10:25] Carol replied:" / "> message deleted"; gray "(edited)" only when `edited_at` is non-null.

### Anti-Patterns to Avoid
- **Copying the quote onto the reply row** — stale after edits, leaks text after delete (K035, D-03).
- **`selectinload` or per-row lookups for the quote** — two statements per page at best; D-03 discretion asks for the same page query.
- **Inline `if message.author_id != user.id` in the service** — every decision goes through `app/policy.py`.
- **Publishing before commit or failing the request when publish fails** — rule file.
- **Driving "(edited)" or "deleted" from client state** — only `edited_at` and the server's answers (D-18).
- **Holding a DB session for the socket's life in the typing path** — open `SessionLocal()` per relayed frame.
- **Leaving the history query on TanStack defaults** — `const queryClient = new QueryClient();` [VERIFIED: frontend/src/main.tsx:8] means every query refetches on window focus, mount and reconnect when stale (`shouldFetchOn` in query-core 5.108.4 `queryObserver.js:493-498`: `return value === "always" || value !== false && isStale(query, options);` [VERIFIED]; default `staleTime` is 0 [VERIFIED: `query.js:245` `isStaleByTime(staleTime = 0)`, `utils.js:34` `staleTime || 0`]). Set `staleTime: Infinity` and `refetchOnWindowFocus/refetchOnReconnect/refetchOnMount: false` on the history query; the WS events and the D-08 loop are its only updaters.
- **Removing rows above the viewport without an anchor restore** — verified one-row jump per removal.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Prepend without jump, follow-at-bottom, top trigger | Manual `scrollHeight` deltas, IntersectionObserver sentinels | react-virtuoso `firstItemIndex` / `followOutput` / `startReached` | Verified to behave; virtualises 10,000+ rows |
| Menu with keyboard nav, focus return, Esc | Custom popover | Radix `DropdownMenu` | Accessibility (D-21) |
| Confirmation modal | Custom modal | Radix `AlertDialog` (Phase 2 convention) | Focus trap, Cancel-first focus |
| Edit/delete race | App-level locks or version columns | `SELECT … FOR UPDATE` on the message row | One worker, one DB; the row lock serialises |
| Quote loading | N queries or a cache of originals | One LEFT JOIN via `joinedload` | Verified 1 SELECT, index-only lookups |
| Event schemas on the client | Hand-written TS event types | Phase 2 union in `schema.d.ts` via `npm run gen:api` | D-04 of Phase 2 |

**Key insight:** every hard part here (scroll anchoring, eager loading, row locking, menus) has a verified built-in; the only custom code worth writing is the anchor restore for removals and the re-read loop.

## Common Pitfalls

### Pitfall 1: Removing a row above the viewport moves the view
**What goes wrong:** a delete event or a re-read merge removes a message above what the reader sees; everything shifts up one row. **Why:** Virtuoso compensates size changes and prepends, not removals (probe). **How to avoid:** Pattern 7 anchor restore, only while not at the bottom. **Warning signs:** in a two-tab manual test, deleting an older message in tab A nudges tab B's view.

### Pitfall 2: Late re-read page resurrects a deleted message or undoes an edit
**How to avoid:** deleted-seq set applied on every merge + buffered-event replay after the loop (Pattern 8). The test deletes a message while a page request is held open and checks it stays gone (D-09).

### Pitfall 3: Quote of a reply not updated after the original is edited or deleted
**How to avoid:** on `message.updated` copy `message.snippet` and author into every loaded row whose `reply_to_seq` equals the seq; on `message.deleted` set those rows' `reply_to` to null.

### Pitfall 4: Edit races delete
**What goes wrong:** the ORM UPDATE hits zero rows (`StaleDataError`, 500) or a deleted message is "edited". **How to avoid:** `get_for_update` in both services; a missing row is 404 and the client keeps the composer text (D-11).

### Pitfall 5: Existence leak through 404 vs 403
**How to avoid:** check chat access (`can_post`/`can_read_chat`) before looking up the seq, so a non-member always gets 403.

### Pitfall 6: Typing frames as a DB amplifier
**How to avoid:** server throttle before the policy query; ignore malformed frames (Phase 2 D-05); never store typing.

### Pitfall 7: Focus returns to "⋯" instead of the composer
**How to avoid:** `onCloseAutoFocus={(e) => e.preventDefault()}` and focus the textarea (Pattern 9).

### Pitfall 8: History query refetched by TanStack defaults
**How to avoid:** disable automatic refetch on the history query (Anti-Patterns). Otherwise a window focus replaces the loaded pages and the list jumps.

### Pitfall 9: Header row height changes
**What goes wrong:** "Loading older messages…" -> "Couldn't load older messages. [Retry]" changes height, the list shifts. **How to avoid:** one fixed height for all three states (D-28); the Retry button fits in it.

### Pitfall 10: `startReached` double-loads
**How to avoid:** an in-flight ref and a `hasOlder` flag; ignore calls while loading or at the start.

### Pitfall 11: Grapheme clusters at the 100-character cut
**What goes wrong:** a ZWJ emoji sequence can be cut between code points. **How to avoid:** accepted: D-14 counts characters and code points never split a UTF-8 character; noted for the user, not built.

### Pitfall 12: jsdom renders no Virtuoso rows
**What goes wrong:** component tests see an empty list. **How to avoid:** wrap tests in `VirtuosoMockContext.Provider value={{ viewportHeight, itemHeight }}` (exported, documented at `dist/index.d.ts:1640-1642`); scroll behaviour itself needs a real browser (manual UAT or a Chrome probe).

## Code Examples

### Migration (one-line docstring only, K016)
```python
"""Add reply_to_seq to messages."""
def upgrade() -> None:
    op.add_column("messages", sa.Column("reply_to_seq", sa.BigInteger(), nullable=True))
    op.create_check_constraint(
        "ck_messages_reply_to_seq", "messages",
        "reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)",
    )

def downgrade() -> None:
    op.drop_constraint("ck_messages_reply_to_seq", "messages", type_="check")
    op.drop_column("messages", "reply_to_seq")
```
No index on `reply_to_seq`: the join looks the original up through `(chat_id, seq)`. The Phase 3 migration adds both the column and the CHECK (03-CONTEXT Integration Points: "An Alembic migration adds `reply_to_seq` to `messages`"); the S-01 column list carried into Phase 2 has no `reply_to_seq`.

### EXPLAIN check on 10,000+ messages (D-30, K029)
```python
sql = str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
plan = "\n".join((await db.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + sql))).scalars())
assert "Seq Scan on messages" not in plan
```
Seed with one `INSERT … SELECT … FROM generate_series(1, 10500)` (every tenth row a reply 25 back, a few rows deleted), set `chats.last_seq`, then `ANALYZE messages`. Prototype plan on that data: `Index Scan Backward using uq_messages_chat_id_seq on messages … Index Cond: ((chat_id = 1) AND (seq < 10501))` and `Index Scan using uq_messages_chat_id_seq on messages messages_1 … Index Cond: ((chat_id = 1) AND (seq = messages.reply_to_seq))`, execution ≈0.09 ms. The `Seq Scan on users` that appears on a 5-row users table is not a large-table scan.

### Typing line text
```ts
const typingText = (names: string[]) =>
  names.length === 0 ? "" :
  names.length === 1 ? `${names[0]} is typing…` :
  names.length === 2 ? `${names[0]} and ${names[1]} are typing…` :
  names.length === 3 ? `${names[0]}, ${names[1]} and ${names[2]} are typing…` :
  "Several people are typing…";
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `reply_to_id` FK `ON DELETE SET NULL` (PITFALLS.md Pitfall 23) | `reply_to_seq` without FK, CHECK, live join | D-02 of this phase | Deleted original = no join row; nothing to cascade |
| [Load older] button (Phase 2 D-19) | `startReached` scroll-up paging | This phase | Button removed (K011) |
| SQLAlchemy `lazy="joined"` on the model | `joinedload` at the query site, `lazy="raise"` | Rule file | No surprise lazy loads in async |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 2's `messages` has a unique index on `(chat_id, seq)` named so the plan uses it (S-01, S-02; Phase 2 D-34 constraint style) | Patterns 1-2, EXPLAIN | The reply join would need its own index |
| A2 | Phase 2's history, resync and event loaders share one message schema (`MessageSchema`) and one loader (Phase 2 D-02 "full message as REST history returns it") | Pattern 2 | Quote fields missing from one path (K021) |
| A3 | Phase 2's hub `publish` has no exclusion parameter; Phase 3 adds one (Phase 2 D-06, D-44 hub internals are Phase 2 discretion) | Pattern 6 | Small hub change; or filter per socket |
| A4 | Phase 2 exposes `policy.can_post(db, *, user_id, chat_id)` (S-06; Phase 7 D-25 extends it) | Pattern 3, 6 | Name/signature mismatch only |
| A5 | The history endpoint's largest `limit` is 100 (rule file `le=100` style; Phase 2 does not state it) | Pattern 8 | D-08 page count changes, not behaviour |
| A6 | Phase 2 holds history in TanStack Query (carried forward) and its WS client can send frames (Phase 2 D-05 says Phase 2 sends none) | Patterns 6-8 | Phase 3 adds `send()` to the WS client |
| A7 | `ANALYZE` inside the savepoint-joined test transaction gives the planner the 10,500-row statistics | EXPLAIN | Fall back to a one-off script against a scratch DB or the compose DB after the Phase 8 seed |
| A8 | Messages are a flat array per chat in the cache (or pages that the merge flattens) — Phase 2 discretion | Pattern 8 | Range replace across `useInfiniteQuery` pages is more code |
| A9 | TanStack Query `refetchOnWindowFocus`/`refetchOnReconnect`/`refetchOnMount` default to true | Anti-Patterns | If not, the setting is harmless |
| A10 | Anchor restore in a `requestAnimationFrame` paints without a visible one-frame flicker | Pattern 7 | Only measured positions, not frames; check by eye in UAT |
| A11 | Phase 5 adds the attachment's file name to the quote and the comment to `MessageUpdate` (file-name quote: 03-CONTEXT D-14; `attachment.original_name`: 05-CONTEXT D-21; comment in the edit request: 05-CONTEXT D-26) | Pattern 2-3 | Phase 3 code stays text-only |

## Open Questions (RESOLVED)

1. **Does Phase 2's migration already add `reply_to_seq`?** RESOLVED
   - Known: S-01 lists `messages` without `reply_to_seq` in the Phase 2 carried-forward line; ARCHITECTURE.md lists it.
   - Recommendation: the Phase 3 migration adds the column and the CHECK (03-CONTEXT Integration Points); write it against Phase 2's actual head.
   - Resolution: Phase 2 did not add it: its head is `0005_create_rooms` and no backend file mentions `reply_to`. Plan 03-01 adds `backend/migrations/versions/0006_add_messages_reply_to_seq.py` (`revision = "0006"`, `down_revision = "0005"`): a nullable BigInteger `reply_to_seq` and `ck_messages_reply_to_seq` (`reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq)`), with no foreign key.
2. **Where does the "at bottom" threshold sit?** (discretion) RESOLVED
   - Recommendation: `atBottomThreshold` about 32 px (≈1.5 rows). Probe: with the default 4 px, 10 px of scroll already counts as "reading older".
   - Resolution: plan 03-03 adopts the recommendation: `MessageList.tsx` passes `atBottomThreshold={AT_BOTTOM_PX}` with `AT_BOTTOM_PX = 32`, and its must-have states "at the bottom (within 32 px)" (D-31, D-33).
3. **Wording of refused edit/reply** (discretion) RESOLVED
   - Recommendation: show the server `detail` through the existing `errorMessage()` [VERIFIED: frontend/src/api/errors.ts] inline under the composer; 404 detail "This message no longer exists".
   - Resolution: plan 03-04 fixes the refusal texts: "This message no longer exists" (404), "You can edit only your own messages" and "You can delete only your own messages" (403). Plan 03-08 shows a refused save's `errorMessage(error)` in a line under the composer and keeps the typed text (D-11). A reply is not refused when its original is gone: plan 03-01 answers 201 with `reply_to` null and plan 03-06 sends it (D-11). A reply that fails for any other reason (including plan 03-01's 422 "The message you are replying to does not exist") takes Phase 2's "Not sent" + Retry path, and plan 03-06 keeps `reply_to_seq` in the retried body.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | testcontainers Postgres, compose | ✓ | 29.8.2 | — |
| Node | frontend build/tests | ✓ | 26.12.0 (images use node:24) | — |
| uv | backend deps/tests | ✓ | 0.11.21 | — |
| Google Chrome | optional scroll probe with playwright-core | ✓ | system install | manual UAT |
| Phase 2 code (messages, hub, policy, WS client, list, composer) | everything | ✗ (not built) | — | none: Phase 3 starts after Phase 2 |

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend); vitest 5.1.2 + Testing Library 16.3.3 + jsdom (frontend) |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]`; `frontend/vite.config.ts` `test: { environment: "jsdom", setupFiles: ["./src/test-setup.ts"] }` |
| Quick run command | `cd backend && uv run pytest tests/test_api/test_messages.py -x` / `cd frontend && npx vitest run src/<area>` |
| Full suite command | `cd backend && uv run pytest` and `cd frontend && npm test && npm run lint && npm run build` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| MSG-03 | Send with `reply_to_seq` 0, = new seq, > last_seq -> 422; valid -> 201 with quote; original deleted -> `reply_to` null with `reply_to_seq` kept; quote author null -> deleted user | API | `uv run pytest tests/test_api/test_messages.py -k reply -x` | ❌ Wave 0 |
| MSG-03 | `quote_snippet`: first non-empty line, 100 chars + "…", multi-byte safe | unit | `uv run pytest tests/test_schemas/test_message.py -x` | ❌ Wave 0 |
| MSG-03 | One SELECT per page (statement counter) and no Seq Scan on messages at 10,500 rows | repository | `uv run pytest tests/test_repositories/test_message.py -k plan -x` | ❌ Wave 0 |
| MSG-04 | Author edits -> 200, `edited_at` set, `message.updated` published after commit; unchanged text -> no write/no event; non-author 403; left/removed member 403; non-member 403 for a missing seq; blank/over-3072 422; deleted 404 | API + service | `uv run pytest tests/test_api/test_messages.py -k edit -x` | ❌ Wave 0 |
| MSG-05 | Author deletes -> 204, row gone, `message.deleted` with `author_id`; non-author 403; non-member 403 for a missing seq; second delete 404; edit vs delete race -> one 404 | API + service | `uv run pytest tests/test_api/test_messages.py -k delete -x` | ❌ Wave 0 |
| MSG-04/05 | `can_edit_message` / `can_delete_message` for author, other member, ex-member | policy | `uv run pytest tests/test_policy.py -x` | ❌ Wave 0 |
| MSG-11 | Typing relayed to other members, not to sender's tabs, dropped within 2 s, dropped for non-poster | WS (Starlette TestClient) + unit with fake clock | `uv run pytest tests/test_realtime/test_typing.py -x` | ❌ Wave 0 |
| MSG-11 | Typing text for 1/2/3/4 names, 6 s expiry, removal on message | vitest | `npx vitest run src/chat/typing` | ❌ Wave 0 |
| MSG-07 | Header row states; startReached guard; firstItemIndex decreases by page size | vitest with `VirtuosoMockContext` | `npx vitest run src/chat/MessageList` | ❌ Wave 0 |
| UI-05 / D-08 / D-09 | Merge: deleted seq never returns from a late page; buffered edit wins; rows below oldestHeld not added; pill ignores resync rows | vitest (pure functions) | `npx vitest run src/chat/merge` | ❌ Wave 0 |
| UI-05 | View never moves on append/delete/edit while scrolled up; own send scrolls down | manual UAT (two tabs) or Chrome probe | — | manual |
| UI-06 chip | Reply chip text, × and Esc cancel, focus to composer, edit replaces reply, draft restored | vitest | `npx vitest run src/chat/Composer` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** the quick command of the touched area.
- **Per wave merge:** both full suites.
- **Phase gate:** full suites green, EXPLAIN check green on 10,000+ rows, manual two-tab UAT for UI-05 before `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/test_api/test_messages.py` (extends Phase 2's file if present) — MSG-03/04/05
- [ ] `backend/tests/test_schemas/test_message.py` — snippet
- [ ] `backend/tests/test_repositories/test_message.py` — 10,500-row fixture, statement count, EXPLAIN
- [ ] `backend/tests/test_realtime/__init__.py` + `test_typing.py` — relay, exclusion, throttle
- [ ] a message fixture chain (user, room, membership, messages) on top of `backend/tests/conftest.py`
- [ ] frontend tests beside the list, composer and merge modules

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no (unchanged) | Phase 1 session cookie |
| V3 Session Management | no (unchanged) | — |
| V4 Access Control | yes | `app/policy.py` `can_edit_message`, `can_delete_message`, `can_post` for typing; chat check before seq lookup; author from DB row, never from the client |
| V5 Input Validation | yes | Pydantic: text ≤3072 bytes + not blank (reuse Phase 2 validator), `reply_to_seq ≥ 1`, path `seq` `ge=1`; typing frame parsed by the client-message union; DB CHECKs |
| V6 Cryptography | no | — |
| V11 Business logic / anti-automation | yes | Typing throttle 2 s per user+chat before any DB work |
| V14 / output encoding | yes | React text nodes only for text, quote, names; no `dangerouslySetInnerHTML` |

### Known Threat Patterns for FastAPI + WebSocket + React

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Editing or deleting someone else's message by guessing `(chat_id, seq)` | Tampering / EoP | Policy author check on the locked row |
| Ex-member edits old messages | EoP | `can_post` inside both policy functions (D-07) |
| Probing seqs of a chat you are not in | Information disclosure | Chat access check before the 404 |
| Quote leaks text of a deleted message | Information disclosure | Live join; deleted row is gone (no copy) |
| Cross-chat quote | Information disclosure | Join on the reply's own `chat_id`; CHECK |
| Typing spoofing for another chat or user | Spoofing | Server takes user id from the socket session and checks `can_post` for the given chat |
| Typing flood | DoS | Throttle before DB; malformed frames ignored |
| XSS through message text or usernames in quotes/typing line | Tampering | Plain text rendering |

## Sources

### Primary (HIGH confidence)
- react-virtuoso 4.18.24 `dist/index.d.ts` (installed in scratch, read this session) — props table lines 1675-1916, handle lines 538/563, `VirtuosoMockContext` 1640-1642
- radix-ui 1.8.1 `dist/index.d.ts`, @radix-ui/react-menu 2.2.1 `dist/index.d.ts:83`
- Prototype: SQLAlchemy 2.1.9 + psycopg 3.3.9 + postgres:18-alpine, 10,500/20,000-row chats — emitted SQL, EXPLAIN plans, CHECK, `func.now()` edit
- Prototype: Vite 8.4.0 + React 19.3.1 + react-virtuoso 4.18.24 in headless Chrome via playwright-core — prepend, follow, removal drift, anchor restore, at-bottom delete
- Repository files read: `03-CONTEXT.md`, `02-CONTEXT.md`, `04/05/06/07/08-CONTEXT.md` (grep of Phase 3 references), `REQUIREMENTS.md`, `STATE.md`, `requirements-v4.txt` §2.5, §3.2, §4.2-4.3, Appendix B, rule file, skill + templates, `backend/app/repositories/base.py`, `backend/tests/conftest.py`, `frontend/src/main.tsx`, `frontend/src/api/{client,errors}.ts`, `frontend/package.json`, `backend/pyproject.toml`
- npm registry: `npm view` versions; `gsd-tools query package-legitimacy check`

### Secondary (MEDIUM confidence)
- @tanstack/query-core 5.108.4 `queryObserver.js:493-498` (refetch rule), `query.js:245` and `utils.js:34` (`staleTime` default 0); the `refetchOn*` defaults from TanStack docs (training knowledge, A9)
- `.planning/research/ARCHITECTURE.md` Pattern 5, `PITFALLS.md` Pitfalls 7, 8, 23, 24, 27

### Tertiary (LOW confidence)
- None used for a recommendation.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all pinned, versions checked, nothing new installed
- Architecture: HIGH for query shape and scroll behaviour (prototyped); MEDIUM where it rests on unbuilt Phase 2 code (Assumptions A1-A8)
- Pitfalls: HIGH for removal drift, focus return, TanStack refetch (observed or read in source); MEDIUM for flicker (A10)

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (pinned versions; recheck if Phase 2 lands a different message model)
