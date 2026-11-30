# Phase 3: Message Actions and History - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Users act on messages that Phase 2 already sends and shows. A user replies to a message, and the reply shows the original quoted, or a "message deleted" note when the original is gone. A user edits their own message, and everyone sees the new text with a gray "edited" mark. A user deletes their own message, and it disappears for everyone. A user sees who is typing in the open chat. A user scrolls up through a chat of 10,000 or more messages, older pages load as they scroll, and the view never jumps while they read. The phase covers MSG-03, MSG-04, MSG-05, MSG-07, MSG-11 and UI-05, plus the "replying to" chip part of UI-06. Everything works on the shared `chat_id` + `seq` message model, so Phase 7 dialogs inherit it unchanged.

Not in this phase: admin deletion of other users' messages and its menu item (MOD-04, UI-07, Phase 6); the emoji picker, the Attach button, attachments and what happens to a deleted message's attachment (UI-06 rest, ATT-*, seam S-34, Phase 5); unread badges and the tab-title count (NOTF-01, NOTF-03, NOTF-04, Phase 4), where this phase only fixes how deletes and scrolled-up reading affect them; personal dialogs and blocking edit and delete in frozen dialogs (MSG-02, seam S-41, Phase 7); chat open position, first load and new-message resync on reconnect (seams S-60 and S-02, Phase 2); demo seed data (Phase 8).

</domain>

<decisions>
## Implementation Decisions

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

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.5.1 (one model for rooms and dialogs), §2.5.3 (replies), §2.5.4 (editing, gray "edited"), §2.5.5 (deletion), §2.5.6 and §3.3 (history, infinite scroll), §2.7.1 (unread cleared on open), §3.2 (10,000 messages), §3.5 (multiple tabs), §4.2 (chat window behaviour), §4.3 (reply in input), §4.5 (admin actions from menus), Appendix B main chat wireframe
- `.planning/REQUIREMENTS.md` — MSG-03, MSG-04, MSG-05, MSG-07, MSG-11, UI-05; neighbours MOD-04, UI-06, UI-07, ATT-04, NOTF-01, NOTF-03, NOTF-04; v2 items MSG-12, MSG-13, MSG-14
- `.planning/ROADMAP.md` — Phase 3 goal and success criteria 1 to 5
- `.planning/PROJECT.md` — Key Decisions (typing extra, deleted-user display, single-process hub, rule file wins) and Out of Scope (recovery)

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers, `app/policy.py` authority, keyset `before_seq`/`after_seq`, publish after commit, a failure after commit never fails the request, query cost (K029)
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — templates for endpoint, migration, policy check, tests and the EXPLAIN check
- `AGENTS.md` — K010 (one delete path), K029 (history query plan), K032 (quote in the same response), K035 (live quote, no copy)
- `.claude/CLAUDE.md` — pinned stack: react-virtuoso 4.18.24, radix-ui 1.8.1, @tanstack/react-query 5.108.4; plain-text rendering

### Research
- `.planning/research/ARCHITECTURE.md` — Patterns 1, 2, 4, 5 (`reply_to_seq`), Data Model Sketch (`messages`, unread count query), Key Data Flows, Anti-Patterns 2, 3, 6
- `.planning/research/PITFALLS.md` — Pitfalls 7 (reconnect), 8 (history scroll), 13 (unread), 22 (text limit, rendering), 23 (replies to deleted messages; its `reply_to_id ON DELETE SET NULL` is superseded by D-02), 24 (edit and delete permission and propagation), 27 (React WebSocket lifecycle)
- `.planning/research/FEATURES.md` — messaging rows: reply chip, edited marker, smart autoscroll with a "new messages" pill, typing as ephemeral events
- `.planning/research/STACK.md` — library choices and versions

### Prior context
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — Phase 1 decisions and UI conventions

### Decisions of other phases
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — WebSocket envelope and event catalog (S-04), composer keys and 3 KB refusal (S-19), message row (S-20), confirmation dialog (S-21), classic look (S-22), chat open position and reconnect resync (S-60), plus the settled chat model, seq cursor, transport and policy module (S-01, S-02, S-03, S-06, S-08)
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — a deleted account's messages stay with a null author and render as "deleted user" (S-44), used by reply quotes and the chip

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/repositories/base.py` `BaseRepository`: `get`, `update` (flush and refresh) and `remove` (hard delete) cover edit and delete persistence.
- `frontend/src/api/client.ts`: the openapi-fetch client over the generated schema types.
- `frontend/src/api/errors.ts` `errorMessage()`: turns a FastAPI `detail` into user text for refused edits and replies.
- @tanstack/react-query is installed: `setQueryData` patches loaded pages on `message.updated` and `message.deleted`; the infinite history query is the one D-08 re-reads.
- Phase 2 deliverables, not built yet: the `/api/v1/chats/{chat_id}/messages` route family, `hub.publish`, `app/policy.py`, the WebSocket client, the message row and the composer.

### Established Patterns
- Backend layers: endpoint, then service (policy check, commit, publish after commit, `HTTPException`), then repository.
- Frontend: react-query `useQuery`/`useMutation` over openapi-fetch, plain Tailwind with gray borders, colocated `*.test.tsx` run by vitest and Testing Library.
- No messaging, WebSocket, react-virtuoso or Radix code exists yet, and `frontend/package.json` does not list react-virtuoso or radix-ui. Phase 3 follows whatever Phase 2 sets when it lands.

### Integration Points
- `PATCH` and `DELETE` on `/api/v1/chats/{chat_id}/messages/{seq}`, guarded by new policy functions for edit and delete.
- The send command accepts `reply_to_seq`; history, resync and the new-message event return the resolved quote from one page query.
- An Alembic migration adds `reply_to_seq` to `messages`.
- The hub publishes `message.updated`, `message.deleted` and typing to `chat:{id}`; the WebSocket handler accepts the client `typing` message.
- Phase 2's message row (quote, "(edited)", "⋯" menu) and composer (reply and edit chips, Save label, typing line above it).
- Phase 4 unread logic follows D-05 and D-34. Phase 5 places [😊] and [Attach] beside the chip and adds the attachment exception of D-19. Phase 6 adds the admin branch to the delete policy and the menu condition. Phase 7 reuses all of it in dialogs.

</code_context>

<specifics>
## Specific Ideas

- Texts from the source: "message deleted", gray "edited", "[10:25] Carol replied to Bob:", "> Hello team", "[Replying to: Bob ×]", and the wireframe line "---------------- older messages ----------------" (read as a location, D-29).
- Texts decided here: "Carol replied:" with "> message deleted"; "Replying to: Bob ×"; "Cancel reply"; "Editing message ×"; "Save"; "(edited)"; "⋯" labelled "Message actions"; menu items "Reply", "Edit", "Delete"; "Alice is typing…", "Alice and Bob are typing…", "Alice, Bob and Carol are typing…", "Several people are typing…"; "Loading older messages…"; "Couldn't load older messages." with "Retry"; "Beginning of #engineering-room"; "Beginning of conversation"; "New messages (3) ↓".
- Numbers: page size 50; quote cut at 100 characters; edit text limit 3072 bytes; typing sent at most every 3 seconds, expires after 6 seconds, server drops repeats within 2 seconds; up to 3 typing names; test chat of at least 10,000 messages.

</specifics>

<deferred>
## Deferred Ideas

- Jump to the first unread message (v2 MSG-14).
- Search within a chat (v2 MSG-12) and mentions with highlighting (v2 MSG-13).
- Clicking a quote to jump to the original, including loading history around an old original.
- Viewing a message's edit history or edit time.
- "Copy text" and permalinks to messages.
- Reactions are out of scope, not deferred (REQUIREMENTS.md Out of Scope).
- Read receipts ("seen by").
- Desktop notifications for new messages (v2 NOTF-05).

</deferred>

---

*Phase: 3-Message Actions and History*
*Context gathered: 2026-11-27*
