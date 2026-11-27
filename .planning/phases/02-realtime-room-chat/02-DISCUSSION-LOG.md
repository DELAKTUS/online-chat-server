# Phase 2: Realtime Room Chat - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 02-realtime-room-chat
**Areas discussed:** Realtime wire contract and slow-consumer policy, Room creation naming and ownership storage, Public room catalog, History visibility and opening a chat, Top menu surfaces and classic look, Left sidebar, Right members panel, Composer and message row, Leaving a room lost access and session logout
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Realtime wire contract and slow-consumer policy

### Q1. Envelope shape and event naming

| Option | Description | Selected |
|--------|-------------|----------|
| Flat typed object, resources under named keys | {"type": "message.created", "message": {...}, "client_msg_id": ...}; dotted resource.past-tense names | ✓ |
| type plus one data object | {"type": ..., "data": {...}} |  |
| Compact {t, m} | The ARCHITECTURE Pattern 1 sample |  |

**Advisor's choice:** Flat typed object with resources under named keys; no top-level payload field named type (D-01).
**Notes:** Prior decision. `.claude/skills/building-fastapi-services/templates.md` already publishes `{"type": "message.created", "message": ...}`. `.claude/CLAUDE.md` asks for a `type` field. The rule file says it wins over ARCHITECTURE samples, which rules out `{t, m}`. Pydantic discriminated unions take this shape directly.

### Q2. Event payloads and the Phase 2 catalog

| Option | Description | Selected |
|--------|-------------|----------|
| Full objects; message.created, member.joined, member.left; leaver's tabs learn from member.left | No membership.revoked until Phase 6 |  |
| Full objects plus membership.revoked on user:{id} for the user's own leave | Explicit self-event | ✓ |
| Minimal {chat_id, seq} notifications | Client fetches each message by REST |  |
| Only message.created | Panels and sidebar refetch on their own |  |

**Advisor's choice:** Full objects (K032); catalog message.created, member.joined, member.left and membership.revoked on user:{id} (D-02, D-03).
**Revised after review:** `client_msg_id` moved inside the message object, so history items carry it too and resync can reconcile pending rows (templates.md publishes only `message`). Create and join now subscribe the user's live sockets to `chat:{id}` after commit and before `member.joined`; without it the user's other tabs never get the event (ARCHITECTURE Pattern 4).
**Notes:** **Override of the advisor pick (option 1).** The Q35 pick sends membership.revoked on leave, and S-36 needs one lost-access path that Phase 6 reuses for ban, removal and room delete. Using member.left for the leaver's own tabs would give the client two paths and depend on publish-before-unsubscribe ordering. membership.revoked carries only chat_id now; Phase 6 adds the cause it needs. Minimal notifications were rejected: a 1000-member room would trigger up to 1000 GETs per message (MSG-09, K032). Added by the advisor: member.joined is published on create and join, and a tab seeing its own user id refetches its chat list, so the user's other tabs gain the room (source §3.5 multi-tab).

### Q3. How WS types reach the generated TS types

| Option | Description | Selected |
|--------|-------------|----------|
| Discriminated union added to OpenAPI by overriding app.openapi | Existing gen:api emits it; no fake route | ✓ |
| Same union through a dummy route's responses | FastAPI builds the refs itself |  |
| Hand-written TS union | Kept in sync by review |  |
| Separate JSON Schema dump and second generator | Second .d.ts file |  |

**Advisor's choice:** app.openapi override; the dummy route is the fallback (D-04).
**Revised after review:** D-04 now records why it departs from the dummy-route trick in `.claude/CLAUDE.md`: no fake route in the API surface (K001).
**Notes:** Prior decision. `.claude/CLAUDE.md` (openapi-typescript row) prescribes exposing the union through OpenAPI. `frontend/package.json` gen:api already generates from `app.openapi()`. A second generator would duplicate it (K009, K010).

### Q4. Client-to-server messages and unknown frames

| Option | Description | Selected |
|--------|-------------|----------|
| None in Phase 2; uvicorn protocol pings; unknown frames ignored and logged | activity and read reserved for Phase 4 | ✓ |
| App-level ping/pong heartbeat | Client timer plus server watchdog |  |
| Unknown or malformed frames close the socket | 1003/1008 |  |

**Advisor's choice:** No client messages; protocol pings at the uvicorn defaults of 20 s; unknown frames ignored (D-05).
**Notes:** Best practice. uvicorn settings document `--ws-ping-interval` and `--ws-ping-timeout` at 20 s. ARCHITECTURE Pattern 8 says protocol pings, not JS timers that background tabs throttle. Closing on unknown frames would cause reconnect loops on version skew.

### Q5. Reading of "Message queues on server" and the full-queue policy

| Option | Description | Selected |
|--------|-------------|----------|
| Bounded queue of 256 per socket, writer task, full queue closes with 1013, client resyncs | README states the reading | ✓ |
| Drop the oldest event and keep the socket | Silent loss |  |
| Publisher waits with a timeout before closing | Async, blocking publish |  |

**Advisor's choice:** Bounded queue of 256, close with 1013 on overflow, reconnect and after_seq resync (D-06, D-07).
**Revised after review:** the README sentence moved to Deferred Ideas. The README is a Phase 8 deliverable and this phase excludes it.
**Notes:** Requirement. MSG-10 demands every missed message exactly once, which rules out dropping. Matches ARCHITECTURE Pattern 3 and the no-broker Key Decision in `.planning/PROJECT.md`. 1013 is the IANA "Try Again Later" code. Settles the Phase 2 blocker in `.planning/STATE.md`. Added by the advisor (D-07): a close before accept arrives as 1006, so the client checks `/api/v1/users/me` before reconnecting (from the Q37 analysis, PITFALLS 5).

---

## Room creation, naming and ownership storage

### Q6. Source of truth for room ownership

| Option | Description | Selected |
|--------|-------------|----------|
| rooms.owner_id NOT NULL only; role admin|member; owner row is admin; composite FK to chat_members | DB enforces exactly one owner | ✓ |
| role = owner only, partial unique index | DB enforces at most one owner |  |
| Both columns kept in sync | Two writers for one fact |  |

**Advisor's choice:** rooms.owner_id with a composite FK; role is admin or member (D-08).
**Revised after review:** "owner keeps admin rights" is no longer called a policy-only check. The rule file asks for invariants as DB constraints, and S-07 gives the owner and admin invariants to Phase 6, so Phase 6 decides their DB-level enforcement.
**Notes:** Requirement. MOD-01 and the rule file ORM section ask for exactly one owner as a DB constraint; only a NOT NULL column gives "at least one". The composite FK backs ROOM-07 (owner cannot leave). Two copies are ruled out by K035. Rated one-way. Revised in cross-phase reconcile: Phase 6 D-35 has decided the owner-admin enforcement, extending this foreign key with the role pinned to `admin`; D-08 now names it instead of leaving it open.

### Q7. Room name charset and uniqueness

| Option | Description | Selected |
|--------|-------------|----------|
| Username charset, 3-32, lowercased, CHECK plus UNIQUE | Shown as "# name" | ✓ |
| Free text 1-50, unique on lower(name) | Needs normalization rules |  |
| Free text, case-sensitive unique | "General" and "general" coexist |  |

**Advisor's choice:** Username charset, 3 to 32 characters, lowercased, plain unique constraint (D-09).
**Notes:** Prior decision. Every wireframe name is a lowercase slug with "#" (Appendix B). Reuses the `ck_users_username_format` pattern in `backend/app/models/user.py` and Phase 1 D-07. PITFALLS 9 names the case-sensitive bug. Duplicate is caught as IntegrityError and answered 409 per the rule file.

### Q8. Description rules

| Option | Description | Selected |
|--------|-------------|----------|
| Optional, single line, up to 200, NOT NULL DEFAULT '' | CHECK on length | ✓ |
| Required, up to 500, multiline | Textarea |  |
| Optional, up to 1000, multiline | Truncation in three places |  |

**Advisor's choice:** Optional single line, at most 200 characters (D-10).
**Revised after review:** D-10 now states the reading of §2.4.2 (the property always exists, its value may be empty), which was only in these notes.
**Notes:** Requirement. Appendix B shows the description on one line in the catalog, the header and the Settings input. The room always has the property (§2.4.2); an empty value never blocks a reviewer.

### Q9. Private rooms before invitations

| Option | Description | Selected |
|--------|-------------|----------|
| Offered at creation; owner-only; never in the catalog; can_join refuses | Members arrive in Phase 6 | ✓ |
| Private shown but disabled until Phase 6 | Conflicts with ROOM-01 and SC2 |  |
| Temporary direct-add by username | Scope creep into ROOM-06 |  |

**Advisor's choice:** Owner-only private rooms; join refused (D-11).
**Notes:** Requirement. ROOM-01 and SC2 offer visibility at creation; §2.4.4 says invitation only. No temporary path to remove later (K011). Added by the advisor: the refusal is 403 "This room can be joined only by invitation", per the rule file Errors table (policy says no is 403).

### Q10. Create-room flow

| Option | Description | Selected |
|--------|-------------|----------|
| [Create room] opens a Radix Dialog; land in the new room; 409 under Name | Pinned radix-ui | ✓ |
| Native <dialog> | No dependency, second modal style |  |
| Centre-pane page | Route instead of modal |  |
| Inline form in the sidebar | Cramped |  |

**Advisor's choice:** Radix Dialog with Name, Description, Visibility; land in the room (D-12).
**Notes:** Requirement. Appendix B puts [Create room] in the sidebar; §4.5 uses modal dialogs; the Settings tab shows the same three fields. radix-ui is pinned in `.claude/CLAUDE.md` and Phase 6 needs it.

---

## Public room catalog

### Q11. What search matches and when

| Option | Description | Selected |
|--------|-------------|----------|
| Name and description, case-insensitive substring, as the user types (debounced) | max 100 chars, escaped wildcards | ✓ |
| Name only, as the user types | Descriptions not searchable |  |
| Name and description on Enter or a button | Explicit submit |  |

**Advisor's choice:** Name and description, live with about 300 ms debounce (D-13).
**Notes:** Judgment. §2.4.3 asks only for "simple search"; matching both shown fields is least likely to look broken. The rule file requires max_length on free-text params; PITFALLS 25 requires escaped wildcards.

### Q12. Order and paging

| Option | Description | Selected |
|--------|-------------|----------|
| Alphabetical by name, PaginatedResponse 50, [Load more] | Stable offset pages | ✓ |
| Most members first, then name | Counts every public room before LIMIT |  |
| Alphabetical with numbered pages | Pager component |  |
| Newest first, one page of 100 | Rooms past 100 unreachable |  |

**Advisor's choice:** Alphabetical, pages of 50, [Load more] (D-14).
**Notes:** Prior decision. The rule file fixes `PaginatedResponse` with skip/limit. A unique name gives a stable order and lets counts run for page ids only (K029).

### Q13. Row content, member count, Join

| Option | Description | Selected |
|--------|-------------|----------|
| Count all members incl. owner at fetch time; joined rooms show [Open]; Join opens the room | Same list for every user | ✓ |
| Joined rooms hidden; Join stays on the catalog | Per-user list |  |
| Live counts from member events | Needs a catalog topic |  |

**Advisor's choice:** Fetch-time count; [Open] for joined rooms; Join opens the room (D-15).
**Notes:** Requirement. §2.4.3 "current number of members"; the count matches "Members (N)". Live counts need a topic S-03 does not have. A same-for-everyone list keeps Phase 9 MUC discovery aligned.

### Q14. Banned user in the catalog

| Option | Description | Selected |
|--------|-------------|----------|
| Shown with disabled [Join] and "You are banned from this room"; API 403 with the same text | Batched policy flag | ✓ |
| Hidden from that user | Ban becomes invisible |  |
| Shown normally; Join fails with 403 | Error on first click |  |

**Advisor's choice:** Disabled [Join] with "You are banned from this room" (D-16).
**Notes:** Requirement. §2.4.3 and §2.4.5: public rooms are joinable "unless banned"; nothing hides them. PITFALLS 25 warns against a Join that fails with an error. The flag comes from policy (S-06).

---

## History visibility and opening a chat

### Q15. History for new and rejoining members

| Option | Description | Selected |
|--------|-------------|----------|
| Full history for everyone; join sets last_read_seq to last_seq | Access = current membership | ✓ |
| Only from joined_at onward | Lower bound in every query |  |
| Full for public, from joined_at for private | Two rules |  |

**Advisor's choice:** Full history; join and rejoin start with nothing unread (D-17).
**Notes:** Requirement. §2.4.8, §2.6.4 and §5 tie access to current membership and never to join time. can_read_chat stays one membership check. Setting last_read_seq on join keeps Phase 4 unread sane.

### Q16. Landing after sign-in or reload

| Option | Description | Selected |
|--------|-------------|----------|
| Per-chat URL /chats/:chatId; last open chat, else first sidebar room, else catalog | localStorage keyed by user id | ✓ |
| Always the first sidebar room, or the catalog | Reload loses place |  |
| Empty centre with a prompt | Blank landing |  |

**Advisor's choice:** Per-chat URL with the fallback chain (D-18).
**Revised after review:** a 403 or 404 on a chat now lands on the Public Rooms catalog with the D-38 notice instead of redirecting to `/`. The two decisions sent the user to different places.
**Notes:** Judgment. Reviewers test MSG-08 and MSG-10 by reloading; the URL keeps the place. One route for rooms and dialogs mirrors S-01. The 403/404 redirect is needed anyway for lost access (§2.4.8).

### Q17. First load and reconnect in the open chat

| Option | Description | Selected |
|--------|-------------|----------|
| Latest 50 at the bottom; "Reconnecting…" bar; composer enabled; after_seq loop and merge by seq | No marker | ✓ |
| Same, plus an "N new messages" divider | Overlaps Phase 4 and MSG-14 |  |
| Same, composer disabled while disconnected | Contradicts REST sends |  |

**Advisor's choice:** Latest 50, "Reconnecting…" bar, after_seq merge with dedupe, no marker (D-19).
**Revised after review:** added a [Load older] button that pages by `before_seq`. With only the latest 50, a user who missed more than 50 messages could not reach them in Phase 2 (MSG-08, MSG-10, SC4). Phase 3 replaces the button with scroll-up paging on the same endpoint.
**Notes:** Prior decision. Uses the S-02 resync exactly; dedupe on seq gives "exactly once" (MSG-10). S-03 puts sends on REST, so the composer stays enabled. Revised in cross-phase reconcile: "above the composer" was too loose once Phases 3 and 5 placed the typing line and the attachment chip in the same area; D-19 now points to the full order in D-52.

---

## Top menu surfaces and classic look

### Q18. Where Public Rooms and Sessions open

| Option | Description | Selected |
|--------|-------------|----------|
| Routed pages in the centre column; sidebar stays; right panel only on chat routes | Back button works | ✓ |
| Full-width pages replacing the shell | Two layouts |  |
| Modal dialogs | No URL |  |

**Advisor's choice:** Routed centre-column pages (D-20).
**Revised after review:** D-20 no longer says the Profile entry opens a page; the trigger opens the dropdown (D-21), whose item leads to `/profile`.
**Notes:** Prior decision. S-15 fixes one shell with a persistent side list (§4.1, Appendix B). `SessionsPage` moves in unchanged. §4.5 reserves modals for admin actions.

### Q19. "Profile ▼" and Change password

| Option | Description | Selected |
|--------|-------------|----------|
| Dropdown; "Change password" opens a modal | Conflicts with Phase 8 SC1 |  |
| Radix DropdownMenu with username label and "Change password" item going to /profile | Phase 8 can add Delete account | ✓ |
| Plain Profile link; ▼ dropped | Wireframe mismatch |  |

**Advisor's choice:** Radix DropdownMenu; the form moves to /profile; /change-password removed (D-21).
**Notes:** Requirement. Appendix B shows "Profile ▼"; ROADMAP Phase 8 SC1 says "from the Profile page". The old route is removed rather than kept beside the new one (K011). Ends the Phase 1 interim header links (`.planning/STATE.md`). Revised in cross-phase reconcile: Phase 8 D-01 makes the `/profile` section the only entry point for Delete account, so D-21 no longer offers the dropdown for it.

### Q20. Entries for unbuilt features and the site-admin slot

| Option | Description | Selected |
|--------|-------------|----------|
| Enabled links to placeholder routes; "Admin" item before Sign out for the site admin only | Later phases replace route content | ✓ |
| Disabled entries with "Coming soon"; admin in the Profile dropdown | Disabled controls hide tooltips |  |
| Private Rooms and Contacts focus sidebar sections | Decides S-39 and S-63 content |  |

**Advisor's choice:** Placeholder routes /private-rooms and /contacts; "Admin" before Sign out, added in Phase 10 (D-22).
**Revised after review:** D-22 no longer forbids menu changes. Phases 6 and 7 may replace the placeholder route or retarget the entry, since S-39 and S-63 are theirs.
**Notes:** Judgment. Leaves S-39 (Phase 6) and S-63 (Phase 7) free to define their surfaces. Wireframe labels stay unchanged for normal users.

### Q21. Classic look

| Option | Description | Selected |
|--------|-------------|----------|
| Dense and flat: system sans 13-14 px, grey panels, 1 px borders, one blue accent, no avatars or shadows; tokens in @theme | Matches the wireframe | ✓ |
| IRC-like monospace message area | Hurts emoji and long text |  |
| Soft modern with bubbles and avatars | Fails UI-08 |  |

**Advisor's choice:** Dense and flat, tokens once in index.css (D-23).
**Notes:** Requirement. UI-08 and §5 ("classic web chat rather than a modern social network"). Tailwind v4 `@theme` holds the tokens every later phase reuses.

---

## Left sidebar

### Q22. What compacts after entering a room

| Option | Description | Selected |
|--------|-------------|----------|
| ROOMS groups as a multi-open Radix Accordion; only the active room's group stays open; CONTACTS unchanged | User can reopen groups | ✓ |
| Whole sidebar collapses to an icon strip | Not an accordion; hides unread badges |  |
| Every group collapses to its header plus the active row | Breaks the accordion pattern |  |

**Advisor's choice:** Accordion over the two ROOMS groups (D-25).
**Notes:** Requirement. §4.1.1 "the room list becomes compacted in accordion style" (UI-03); Appendix B draws "> Public Rooms" and "> Private Rooms" as collapsible groups.

### Q23. What sidebar Search filters

| Option | Description | Selected |
|--------|-------------|----------|
| The user's own rooms (contacts from Phase 7) on the client; matching groups forced open | No endpoint | ✓ |
| Jumps to the catalog with the query | Duplicates catalog search |  |
| Both, with a "Search public rooms" link | Two behaviours |  |

**Advisor's choice:** Client-side filter of own rooms (D-26).
**Notes:** Judgment. The box sits over the rooms and contacts column (Appendix B); catalog search has its own home (ROOM-03). §3.1 sizes about 20 rooms per user.

### Q24. Room order within groups

| Option | Description | Selected |
|--------|-------------|----------|
| Alphabetical by name | Stable | ✓ |
| Most recent message first, live | Rows move under the pointer |  |
| Join order | Meaningless to users |  |

**Advisor's choice:** Alphabetical (D-27).
**Notes:** Judgment. No source sets an order. Stable and classic; Phase 4 unread badges give the activity signal.

### Q25. Private Rooms and CONTACTS in Phase 2

| Option | Description | Selected |
|--------|-------------|----------|
| Both rendered; "No contacts yet" empty state | Layout fixed now | ✓ |
| Private rendered; CONTACTS hidden | UI-02 incomplete |  |
| Both hidden | Private rooms have nowhere to show |  |

**Advisor's choice:** Both rendered with empty states (D-28).
**Notes:** Requirement. ROOM-01 creates private rooms in Phase 2; UI-02 names "the rooms and contacts list on the left".

---

## Right members panel

### Q26. Panel content in Phase 2

| Option | Description | Selected |
|--------|-------------|----------|
| Appendix B structure without presence; description stays in the centre header | Glyphs in Phase 4, buttons in Phase 6 | ✓ |
| Only "Members (N)" | Panel rebuilt in Phase 4 |  |
| Appendix B structure plus [Leave room] | Leave placement decided in Q34 |  |

**Advisor's choice:** Wireframe structure without presence (D-29).
**Notes:** Requirement. §4.1.1 and Appendix B fix the panel. Roles come from the same member rows, so nothing extra is queried. [Leave room] lands in this panel anyway through Q34.

### Q27. Members data shape and freshness

| Option | Description | Selected |
|--------|-------------|----------|
| One full list (up to about 1000 rows), one query, virtualised, patched from member events, refetched on reconnect | Bounded collection | ✓ |
| Keyset-paged members | Breaks Phase 4 presence grouping |  |
| Full list refetched on every event | Thundering herd |  |

**Advisor's choice:** One full list, patched from events (D-30).
**Notes:** Prior decision. K029 and K032 ask for one batched query with usernames. Phase 4 groups by in-memory presence, which needs the whole set. The departure from the rule file's offset-list cap is recorded in D-30 (K001).

### Q28. Interim order inside groups

| Option | Description | Selected |
|--------|-------------|----------|
| Alphabetical by username, case-insensitive, one client comparator | No server ORDER BY | ✓ |
| Join order | Throwaway |  |
| Role first, then alphabetical | Repeats Owner and Admins sections |  |

**Advisor's choice:** Alphabetical on the client (D-31).
**Notes:** Judgment. Interim until S-64 (Phase 4). The list is patched on the client, so one comparator there; a server sort nobody consumes is avoided.

---

## Composer and message row

### Q29. Send and newline keys

| Option | Description | Selected |
|--------|-------------|----------|
| Enter sends, Shift+Enter newline, [Send] sends | IME guard and placeholder hint | ✓ |
| Ctrl/Cmd+Enter sends | Email-form feel |  |
| Enter sends with a toggle | Speculative setting |  |

**Advisor's choice:** Enter sends, Shift+Enter newline (D-32).
**Notes:** Best practice. §4.3 asks only for multiline entry; this is the web-chat convention. MDN `KeyboardEvent.isComposing` covers the IME case.

### Q30. Over-limit and empty messages

| Option | Description | Selected |
|--------|-------------|----------|
| Byte counter past 90 %, red and [Send] disabled over the limit, same text as the server 422 | TextEncoder byte count | ✓ |
| No counter; server 422 shown inline | Learn the limit after sending |  |
| Hard cap in the textarea | Silent truncation |  |

**Advisor's choice:** Byte counter and disabled [Send]; server refuses over-limit, blank and NUL text (D-33).
**Revised after review:** D-33 notes that Phase 5 may accept blank text when an attachment is present (ATT-04 optional comment).
**Notes:** Requirement. MSG-01 and S-08 (3072 bytes); SC3 says a longer message "is refused". PITFALLS 22 prescribes byte counting and NUL rejection.

### Q31. Optimistic send and failed send

| Option | Description | Selected |
|--------|-------------|----------|
| Shown at once as "sending", reconciled by client_msg_id; failure keeps the row with "Not sent" and [Retry] | Idempotent retry | ✓ |
| Shown only after the 201 | No pending state |  |
| Shown at once; failure removes the row and restores the text | Clobbers new draft |  |

**Advisor's choice:** Optimistic row with [Retry] (D-34).
**Revised after review:** a duplicate retry answers 409 per the rule file; the client then runs the after_seq resync, and the returned message, carrying its `client_msg_id`, replaces the pending row. Before, a missed event left a stuck "Not sent" row beside the confirmed message (MSG-10).
**Notes:** Prior decision. S-02 echoes client_msg_id for this. Added by the advisor: messages store client_msg_id with a unique constraint on (chat_id, author_id, client_msg_id) so a retry cannot duplicate (from the advisor rationale and PITFALLS 7). This adds a column to the S-01 table; S-01 allows later columns, not parallel tables.

### Q32. Time, day changes, grouping

| Option | Description | Selected |
|--------|-------------|----------|
| "[HH:MM]" local 24-hour, hover with full date, day separator, author on every row | Wireframe format | ✓ |
| No separators; older rows show "[DD.MM HH:MM]" | No year |  |
| Group consecutive messages by author | Contradicts Appendix B |  |

**Advisor's choice:** "[HH:MM]" with day separators, no grouping, null author as "deleted user" (D-35).
**Notes:** Requirement. Appendix B row "[10:21] Bob: Hello team". Day separators keep 10,000+ message history unambiguous. The null-author slot follows S-44.

---

## Leaving a room, lost access and session logout

### Q33. Confirmation convention

| Option | Description | Selected |
|--------|-------------|----------|
| Delete-data or access-losing actions confirm in a Radix AlertDialog; leave always confirms; logout and sign out do not | First focus on Cancel | ✓ |
| Leave confirms only for private rooms | Rule depends on visibility |  |
| No confirmations in Phase 2 | Convention left open |  |

**Advisor's choice:** AlertDialog convention; leave confirms (D-36).
**Notes:** Judgment. S-21 needs one rule that Phases 3, 6, 7 and 8 inherit. §2.4.5 "leave freely" is about permission, not UI. A logout is undone by signing in again.

### Q34. Leave placement and the owner

| Option | Description | Selected |
|--------|-------------|----------|
| [Leave room] in the right panel "Room info"; hidden for the owner with "You own this room and cannot leave it."; server refuses | Visible rule | ✓ |
| Shown disabled with a tooltip | Disabled-tooltip a11y trap |  |
| Shown to everyone; server refuses the owner | Action that always fails |  |

**Advisor's choice:** Right panel button, hidden for the owner (D-37).
**Notes:** Requirement. ROOM-07; Appendix B puts room actions in the right panel. **Partial override:** the advisor named 409 for the server refusal; the rule file Errors table maps a policy refusal to 403, so the owner's leave answers 403 "The owner cannot leave the room".

### Q35. Lost-access behaviour in every tab

| Option | Description | Selected |
|--------|-------------|----------|
| membership.revoked on user:{id}; room drops from every tab; open chat lands on the catalog with a notice; resync path converges | One path for every cause | ✓ |
| Read-only banner over the loaded messages | Content stays visible |  |
| Land on the first remaining room, no notice | Silent jump |  |

**Advisor's choice:** membership.revoked and a catalog landing with a notice (D-38).
**Revised after review:** a tab that missed the event does not know the cause, so its notice reads "You no longer have access to this room". D-18 now sends a 403/404 to the same landing.
**Notes:** Requirement. §2.4.8 and §2.6.4: a user who loses access loses the messages "through the UI". Mechanism per S-03 and rule file Auth (hub update after commit). This pick is why Q2 was overridden. Per-cause wording stays with Phase 6 (S-59).

### Q36. Sessions screen logout controls

| Option | Description | Selected |
|--------|-------------|----------|
| [Log out] on every row except the current one; no confirmation; scoped DELETE | Row disappears | ✓ |
| Per-row plus [Log out all other sessions] | Extra endpoint |  |
| Checkboxes plus [Log out selected] | Selection state |  |
| Per-row including the current row | Easy self-logout |  |

**Advisor's choice:** Per-row [Log out], current row excluded (D-39).
**Notes:** Judgment. SESS-02 and §2.2.4 "log out selected sessions"; a click selects one session. The DELETE is scoped to the caller's own sessions to avoid an IDOR.

### Q37. What the logged-out browser sees

| Option | Description | Selected |
|--------|-------------|----------|
| Close with 4401; every tab goes to /login?session=ended with the existing notice | Reuses the REST 401 path | ✓ |
| Same close with a new "ended from another device" notice | Can be wrong for other causes |  |
| Silent redirect | Unexplained jump |  |
| Wait for the next REST 401 | Fails SC5 |  |

**Advisor's choice:** 4401 close and the existing "Your session has ended. Sign in again." notice (D-40).
**Notes:** Prior decision. Reuses `frontend/src/api/client.ts` and `frontend/src/pages/LoginPage.tsx`. RFC 6455 §7.4.2 reserves 4000-4999 for applications. SC5 needs the cut "at once".

### Added by the advisor: which paths close sockets

| Option | Description | Selected |
|--------|-------------|----------|
| Every session-ending path closes that session's sockets: Sessions-screen logout, Sign out, password reset | One rule | ✓ |
| Only Sessions-screen logout closes sockets | Other paths leave live sockets | |

**Advisor's choice:** Every session-ending path closes sockets after commit (D-41).
**Notes:** Not raised by ANALYSIS. Rule file Auth: a change that removes access, including session logout, updates the hub after commit. Phase 1 password reset ends all sessions (SESS-04) but had no sockets to close; the hub arrives now, so the drift is fixed at every call site (K021).

---

## Claude's Discretion

- Route paths for room endpoints within the one message route family.
- Hub internals, idempotent close and shutdown handling.
- Reconnect backoff timings.
- Which migration creates `room_bans`. (Revised after review: the CONTEXT.md integration point no longer fixes it in 0004.) Revised in cross-phase reconcile: no longer discretion. D-16 reads the table, so Phase 2 creates it with the Phase 8 FK clauses (D-47).
- Closing a socket at session expiry versus at its next reconnect.
- Placeholder, empty-state and notice wording not fixed in CONTEXT.md.
- The split between zustand and the TanStack Query cache.
- react-virtuoso prop names for bottom anchoring.

## Deferred Ideas

- Ownership transfer.
- Jump to first unread and an unread divider (v2 MSG-14).
- Search inside a room (v2 MSG-12).
- Jump-to-bottom pill and scroll anchoring (Phase 3, UI-05).
- Live member counts in the catalog.
- Desktop notifications (v2 NOTF-05).
- Message send rate limiting (revisit in Phase 8).
- Log out all other sessions and multi-select logout.
- A whole-sidebar collapse toggle.
- README paragraph on the queue reading (Phase 8). Revised after review: moved out of D-06.

## Added in cross-phase reconcile

Phases 2 to 10 were discussed in parallel. Cross-phase checkers found facts that consumers of Phase 2 seams need and that this file did not give. Each answer below is a new decision; no existing decision changed. The "Assumed from phases discussed in parallel" subsection is now "Aligned with phases discussed in parallel" and cites the owner decisions of Phases 4, 6 and 7 (S-64, S-39, S-63).

### Where the owner and the room visibility reach the client [S-09, S-18]

| Option | Description | Selected |
|--------|-------------|----------|
| One room object (with `owner_id` and `owner {id, username}`) in the chat list, create response and `room.updated`; member rows carry an API role `owner`, `admin` or `member` computed from `rooms.owner_id` | One shape for every consumer; DB keeps D-08 | ✓ |
| Members response carries a top-level `owner_id` beside the rows | Every consumer joins two fields to label the owner row |  |
| A separate room-detail request for the panel | Second request per screen, against K032 |  |

**Advisor's choice:** D-42.
**Notes:** Phase 4 needs the owner and roles from one response; Phase 6 D-11 shows "Owner" from the same member list and D-33 sends "the full room object". A computed role keeps `rooms.owner_id` the single source of truth (K035) while the API speaks the three roles of ROOM-01. Appendix B lists the owner under Admins too ("Admins - alice - dave").

### What a collapsed ROOMS group shows [S-17]

| Option | Description | Selected |
|--------|-------------|----------|
| Collapsed group still lists rooms with unread messages, each with "(N)" | Count stays next to the room name (NOTF-01) | ✓ |
| Header sum such as "Public Rooms (5)" | Cheaper, but the count leaves the room's name |  |
| Hide all rows when collapsed | Hides unread rooms; breaks Phase 4's NOTF-01 need |  |

**Advisor's choice:** D-43.
**Notes:** Phase 4 withdrew its D-26 and left this to Phase 2. Its need is that a room's count stays next to its name in every sidebar state. UI-03 compaction still hides quiet rooms.

### When a socket counts as subscribed, and immediate reconnect triggers [S-02, S-03]

| Option | Description | Selected |
|--------|-------------|----------|
| Register on `user:{id}`, subscribe chat topics, then `accept()`; `open` means subscribed | Resync and snapshot fetched on `open` miss nothing | ✓ |
| Accept first, then subscribe and send a "ready" event | Adds an event and a client wait |  |
| Accept first, subscribe after, no signal | Events between `open` and subscribe are lost |  |

**Advisor's choice:** D-44. For retries: skip the backoff wait on the window `online` event and on the tab becoming visible (D-45).
**Notes:** Phase 4 D-08 fetches the presence snapshot "after the new socket is open and subscribed" and needs immediate retries. Registering on `user:{id}` before reading memberships closes the race with a join committed mid-handshake. Duplicates from queued events are dropped by `seq`, as D-19 already does.

### `client_msg_id` for messages not sent from a browser [S-02]

| Option | Description | Selected |
|--------|-------------|----------|
| Nullable column; REST send schema requires it; server-made messages store NULL | NULLs are distinct in Postgres, so no conflict | ✓ |
| NOT NULL; seed and bridge generate ids | Invented ids with no client to reconcile |  |

**Advisor's choice:** D-46.
**Notes:** Phase 8 D-19 bulk-inserts 10,500 seed messages. Phase 10 D-26 sends bridge messages through the same create path with no browser.

### Second pass

The second pass answers four more consumer needs (D-47 to D-51) and revises D-03.

### Which phase creates `room_bans`, and its FK clauses [S-10, S-45]

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 2 creates it with `chat_id` and `user_id` CASCADE and `banned_by` nullable SET NULL | D-16 already reads it; clauses follow Phase 8 D-05 | ✓ |
| Leave it to discretion, Phase 6 creates it | D-16 has no table to read; planner guesses the clauses |  |
| Phase 2 creates it with `banned_by` NOT NULL | Blocks account deletion of a user who banned someone |  |

**Advisor's choice:** D-47.
**Notes:** Revised in cross-phase reconcile: the discretion line "Which migration creates `room_bans`" is removed. The join refusal and catalog flag of D-16 cannot run without the table. Phase 8 D-05 fixes the delete clauses for whichever migration creates it. `chat_id` references `rooms(chat_id)`, so only rooms can carry bans and room delete removes them.

### Payload of id-only removal events [S-04]

| Option | Description | Selected |
|--------|-------------|----------|
| Ids nested under the resource key (`"member": {"chat_id", "user_id"}`) | Same envelope as every other event; matches Phase 3 D-35 and Phase 8 D-14 | ✓ |
| Bare ids beside `type` | Breaks D-01 |  |
| Full object of the removed resource | The row is gone or no longer visible; nothing to send |  |

**Advisor's choice:** D-48. D-03 is revised to name the exception.
**Notes:** Revised in cross-phase reconcile: D-03 said events never carry bare ids, yet `member.left` and `membership.revoked` carry ids only, and Phases 3, 6, 7 and 8 each guessed a shape. The client already holds the object it removes, so ids cause no second request (K032).
Revised in cross-phase reconcile: the D-02 bullets for `member.left` and `membership.revoked` now name the nested D-48 shape. They read as flat ids, and Phase 6 D-29 adds `cause` inside `membership`.
Revised in cross-phase reconcile: D-48 lists Phase 7 `user_ban.deleted` (`user_ban {banned_id}`) with the other id-only removal events, as Phase 7 D-38 defines it.

### Client-to-server message types [S-04]

| Option | Description | Selected |
|--------|-------------|----------|
| Second discriminated union, bare names, same `app.openapi` override | Direction is clear from the name and the type; one generator | ✓ |
| Client messages join the server-event union | Server could be typed to send `typing`, client to send `message.created` |  |
| Hand-written TS types for client messages | Breaks D-04 |  |

**Advisor's choice:** D-49.
**Notes:** S-04 left client messages open. Phase 3 put its client `typing` message in the server-event union; Phase 4 names `activity` and `read` with no home. Bare names match what Phases 3 and 4 already use.

### Which actions skip confirmation [S-21]

| Option | Description | Selected |
|--------|-------------|----------|
| Name the exempt actions: Accept, Decline, Cancel request, Unban, role changes, discarding an unsent upload | Matches Phase 5 D-11, Phase 6 D-04, D-16, D-20 and Phase 7 D-35 | ✓ |
| Confirm every row delete | Decline and Cancel would confirm, against Phases 6 and 7 |  |

**Advisor's choice:** D-50.
**Notes:** These actions answer or withdraw a pending request, restore access, or discard something never sent. None removes a message, file, room, friendship, account or anyone's access.

### Room create and join as callable steps [S-03, S-47]

| Option | Description | Selected |
|--------|-------------|----------|
| Write step that never commits plus after-commit work; the route commits once between them | Same split as Phase 6 D-36; the seed and Phase 9 MUC sync hook in | ✓ |
| Services commit and publish themselves | The seed cannot run them inside its one transaction |  |
| Seed writes rows directly | A second create path for rooms (K010) |  |

**Advisor's choice:** D-51.
**Notes:** Phase 8 D-37 runs the create and join write steps inside its seed transaction and the create after-commit step after commit. Phase 9 D-23 creates the MUC in that after-commit step. An after-commit failure only warns, because the data is committed and clients catch up through resync.

### Composer block order [S-19, S-60]

| Option | Description | Selected |
|--------|-------------|----------|
| One composer block: typing line, "Reconnecting…" bar, pending attachment chip, composer bar; the pill floats over the list | Matches Phase 3 D-24, D-33 and Phase 5 D-15 as written | ✓ |
| "Reconnecting…" bar as a banner over the top of the message list | Moves away from where sends happen; Phases 3 and 5 already place it below the typing line |  |
| Leave the order to each phase | Three phases each add one element above the composer; a planner would guess the order |  |

**Advisor's choice:** D-52.
**Notes:** Phase 3 D-24 makes the typing line the top item of the composer area, with the "Reconnecting…" bar, the attachment chip and the bar below it. Phase 5 D-15 states the same order. Phase 3 D-33 floats the pill over the list's bottom edge. Phase 7 D-24 replaces the composer with a notice in read-only dialogs. D-52 records the one order all of them use.
