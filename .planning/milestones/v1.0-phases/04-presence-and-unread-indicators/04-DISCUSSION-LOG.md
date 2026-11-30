# Phase 4: Presence and Unread Indicators - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 4-Presence and Unread Indicators
**Areas discussed:** Idle detection, Offline detection, Right panel markers, Member order, When a room counts as read, What counts toward unread, Tab title and collapsed groups

**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Idle detection: who decides AFK and what counts as interaction

### Q1: Who decides that a tab has gone idle?

| Option | Description | Selected |
|--------|-------------|----------|
| Server-side sweep | Tab sends throttled activity; server keeps last activity per connection; a 1 s check marks a connection idle after 60 s | ✓ |
| Client-side transitions | Tab sends active/idle on change after its own 60 s timer (ARCHITECTURE Pattern 8) |  |
| Hybrid | Server decides, but the tab also sends idle at once when hidden |  |

**Advisor's choice:** Server-side sweep (D-01, S-58).
**Notes:** Prior decision: `.claude/CLAUDE.md` Web Stack Patterns (HIGH), PITFALLS Pitfall 3, SUMMARY.md. Best practice: Chrome delays timers in hidden pages and runs none in frozen pages (developer.chrome.com, timer throttling and Page Lifecycle), so a tab timer can fire late or never. The hybrid shows AFK on tab switch, which breaks PRES-03 and requirements-v4 §2.2.2. ARCHITECTURE Pattern 8's transition variant is treated as replaced.

### Q2: How often may a tab send activity, and how is AFK kept exact?

| Option | Description | Selected |
|--------|-------------|----------|
| 10 s, leading and trailing | Fewest messages; AFK shows 60-71 s after the last interaction |  |
| 5 s, leading and trailing | AFK shows 60-66 s after the last interaction |  |
| 5 s, leading and trailing, with idle_ms | Each message carries the time since the last interaction; server back-dates last activity; AFK at 60-61 s | ✓ |
| 15-30 s, threshold raised | Least traffic; AFK up to about 2 minutes late |  |

**Advisor's choice:** 5 s, leading and trailing, with `idle_ms`; server clamps `idle_ms` to 0-61000 (D-02).
**Notes:** Requirement: PRES-03 (never early) and PRES-05 (within 2 s). PITFALLS Pitfall 3 proposes a 5-10 s throttle. **Override of part of the advisor pick:** the advisor clamped `idle_ms` to 0-5000. The clamp is widened to 0-60000 so the first message after a reconnect can report true idle time (see Q2b). Any value of 60000 or more already means idle, and a user can only affect their own presence, so the wider bound gives away nothing. Revised after review: the clamp is 0-61000, not 0-60000. D-01 makes a connection idle only after more than 60 s, so a value of exactly 60000 left a reconnecting idle tab online until the next sweep.

### Q2b: What state does a new or reconnected socket start in? (raised by the advisor, not in the analysis)

| Option | Description | Selected |
|--------|-------------|----------|
| Active at connect | Simplest; a hidden tab that reconnects after a server restart or network loss shows an idle user online for 60 s |  |
| Idle until the first activity message | A freshly opened tab flickers offline, AFK, online to other users |  |
| Counted from its first activity message | Tab sends one activity message right after connecting with its true idle time; page load in a visible tab counts as interaction | ✓ |

**Advisor's choice:** Counted from its first activity message (D-03).
**Notes:** Judgment. A server restart reconnects every open tab at once; "active at connect" would show every idle user online for a minute, which a reviewer restarting the stack can see and which contradicts PRES-02. The chosen rule needs the wider `idle_ms` clamp from Q2. Revised after review: a socket with no activity message 5 seconds after opening counts as idle, so an open tab never leaves its user offline (PRES-04, §2.2.3); a tab loaded hidden with no interaction reports the maximum `idle_ms`. This was a discretion item before.

### Q3: Which browser events count as interaction?

| Option | Description | Selected |
|--------|-------------|----------|
| Input only | keydown, pointerdown, pointermove, wheel |  |
| Input plus becoming visible and focus | Switching to the tab counts as interaction | ✓ |
| Input plus sends, no mouse moves | Fewer callbacks; readers moving the mouse go AFK |  |

**Advisor's choice:** Input plus the tab becoming visible and the window gaining focus; scroll excluded (D-04).
**Notes:** Judgment from requirements-v4 §2.2.2 ("interacted with any of their open browser tabs") and PRES-02. The 5 s throttle makes the listener set free in traffic. Scroll is excluded because autoscroll on new messages fires it without the user. ARCHITECTURE line 295 listed scroll; that entry is dropped.

---

## Offline detection for closed, sleeping and discarded tabs

### Q4: How long may a silently dead browser stay shown online or AFK?

| Option | Description | Selected |
|--------|-------------|----------|
| About 21-41 s | uvicorn defaults, ping 20 s, timeout 20 s, written out in compose | ✓ |
| About 11-21 s | Ping 10 s, timeout 10 s |  |
| About 6-15 s | Ping 5 s, timeout 5-10 s; risk of false offline on slow links |  |
| 60 s or more | Rely on TCP; a half-open socket may stay online for hours |  |

**Advisor's choice:** About 21-41 s with explicit uvicorn ping 20 s / timeout 20 s (D-06).
**Notes:** Best practice: uvicorn settings and websockets keepalive docs (browsers answer pings without JS and expose no ping to page code). Requirement: PRES-04 ties offline to tabs being closed or offloaded; PRES-05's 2 s covers propagation. Clean close and a killed browser are detected at once (D-05). Changing to 10/10 later is a two-flag edit. Reuse of uvicorn pings follows K009.

### Q5: While this tab's own socket reconnects, what do its markers for other users do?

| Option | Description | Selected |
|--------|-------------|----------|
| Keep, then replace from the snapshot | Last known markers stay; the REST snapshot replaces them after the socket is subscribed | ✓ |
| Grey out as unknown | A fourth visual state until the snapshot arrives |  |
| Keep, banner only | No snapshot refresh; missed changes stay wrong |  |

**Advisor's choice:** Keep, then replace from the snapshot (D-08).
**Notes:** Requirement: requirements-v4 §2.2.1 and PRES-01 allow only three statuses. Prior decision: S-30 snapshot on connect, S-02 resync. The snapshot is fetched after subscription so no change falls into the gap. Revised after review: the extra reconnect triggers (back online, tab visible) moved out of D-08 into an "Assumes Phase 2" need, because the reconnect hook is Phase 2's (S-02, S-03).

---

## Right panel: presence markers on owner, admins and members

### Q6: Do Owner and Admins carry markers, and does Members list them too?

| Option | Description | Selected |
|--------|-------------|----------|
| Markers everywhere; Members lists everyone | N counts all members; owner and admins appear twice, as in the wireframe | ✓ |
| Markers everywhere; Members lists plain members only | N counts only plain members |  |
| Markers only in Members | Owner and Admins stay plain text |  |

**Advisor's choice:** Markers on every name in all three groups; "Members (N)" lists and counts everyone (D-10).
**Notes:** Requirement: UI-04 and SC1 ("each marked"); requirements-v4 §4.1.1; Appendix B lists the owner under Members too. Option 3 risks a literal SC1 failure. Revised after review: "Admins" also lists the owner, as the wireframe and §2.4.7 do, so the owner appears three times. The sentence on one response moved from D-09 to the S-18 need, because the members data shape is Phase 2's.

### Q7: How is each status drawn?

| Option | Description | Selected |
|--------|-------------|----------|
| Glyph plus suffix, as the wireframe | "● alice", "◐ carol (AFK)", "○ mike (offline)" | ✓ |
| Coloured dot plus suffix | Green, amber, grey |  |
| Glyph or dot only, status in a tooltip | Most compact |  |

**Advisor's choice:** Glyph plus suffix as the wireframe; glyph hidden from screen readers, status word read instead (D-11).
**Notes:** Requirement: Appendix B, requirements-v4 §2.2.1. Prior decision: PITFALLS status-by-colour pitfall (keep glyphs, add text). Best practice: WCAG 2.2 SC 1.4.1 Use of Color. Revised in cross-phase reconcile: Appendix B draws sidebar CONTACTS rows without a suffix ("◐ Bob", "○ Carol (2)"), and Phase 7 D-13 follows it, so D-11 allows a glyph-only variant there; the screen-reader status word stays. Revised in cross-phase reconcile: Phase 6 D-11 shows the status word alone in the Manage room Members tab Status column, as Appendix B draws it, so D-11 no longer says Phase 6 reuses the glyph marker.

---

## Member order inside panel groups and live re-sorting

### Q8: In what order are names listed inside Admins and Members?

| Option | Description | Selected |
|--------|-------------|----------|
| Status first, then username | Online, AFK, offline; each by username | ✓ |
| Username only | Stable rows; online users scattered in big rooms |  |
| Connected first, then offline | Online and AFK mixed |  |

**Advisor's choice:** Status first, then username ascending; Phase 2 interim is username ascending (D-12, S-64).
**Notes:** Judgment. Appendix B lists online, then AFK, then offline. In a 1000-member room (PERF-02) alphabetical order hides who is online. Usernames are lowercase (Phase 1 D-07), so a plain compare works. The choice assumes the client holds the whole member list (S-18).

### Q9: When a member's status changes, does the list re-sort at once?

| Option | Description | Selected |
|--------|-------------|----------|
| Live re-sort | Order always matches markers; rows keyed by user id | ✓ |
| Update marker in place, re-sort on reopen | Rows never move; status-first order drifts |  |
| Live, batched every few seconds | Fewer jumps; marker and position disagree for a while |  |

**Advisor's choice:** Right panel re-sorts live, rows and actions keyed by user id (D-13); the Phase 6 Manage room Members tab keeps its opened order and updates status in place (D-14).
**Notes:** Judgment. Best practice: react-virtuoso keys rows by index by default (virtuoso.dev item keys); reorder bugs seen in Rocket.Chat PR 43857 and ShieldBattery issue 1511. The Manage room tab freezes order because its rows carry Ban and Remove from room. Batching solves a problem no requirement names; deferred to the Phase 8 load test. Revised after review: the Manage room Members tab orders by role first, then status, then username, to match the wireframe; how its status cells update is left to Phase 6.

---

## When a room counts as read

### Q10: Does a room open in a hidden tab count as read?

| Option | Description | Selected |
|--------|-------------|----------|
| Only while the page is visible | Becoming visible marks the open room read | ✓ |
| Only while visible and focused | Side-by-side windows collect badges |  |
| Yes, open in any tab is enough | A background tab swallows messages in every tab |  |

**Advisor's choice:** Only while the page is visible (D-15, S-31).
**Notes:** Requirement: requirements-v4 §2.7.1, NOTF-03. Prior decision: PITFALLS Pitfall 13 ("open and visible"). Best practice: MDN `Document.visibilityState`.

### Q11: Is a message read when it arrives while the user is scrolled up?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes | Open and visible means read up to the latest message | ✓ |
| No, only at the bottom | The open room collects a badge while the user watches it |  |
| No badge here, cursor waits for the bottom | Tabs disagree; breaks cross-tab clearing |  |

**Advisor's choice:** Yes (D-16, S-31).
**Notes:** Requirement: §2.7.1 ties clearing to opening; §4.2 and UI-05 keep scroll separate; §3.5 multiple tabs. Prior decision: S-31 read event clears all tabs; Pitfall 13 warning sign "two tabs disagree". Revised after review: D-16 now says only that Phase 3's affordance (S-29) must not use the read cursor; how it works is Phase 3's.

### Q12: How far does opening move the cursor when unread exceeds the first page?

| Option | Description | Selected |
|--------|-------------|----------|
| To the latest message | Whole indicator clears on open | ✓ |
| To the newest rendered message | Same while chats open at the bottom; partial clear otherwise |  |

**Advisor's choice:** To the latest message; cursor moves forward only and never past the chat's last message (D-17, S-31).
**Notes:** Requirement: NOTF-03. Assumes S-60 opens chats at the bottom. Revised after review: D-17 says "the newest message the tab knows of"; because the chat opens at its latest message (S-60), that is the latest message, as chosen here.

### Q13: Does sending a message move the read cursor?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes | A second writer of the cursor in the send path |  |
| No | Only the read message moves it | ✓ |

**Advisor's choice:** No (D-18, S-31).
**Notes:** Judgment. The composer exists only in the open, visible chat, which is already read (D-15, D-16), and own messages never count. A second writer adds nothing (K006, K010). If the Phase 10 bridge lets posts arrive from elsewhere, it can revisit this.

---

## What counts toward unread and how the number is shown

### Q14: How is a capped count shown?

| Option | Description | Selected |
|--------|-------------|----------|
| "(99+)" with a server cap of 100 | Usual chat convention | ✓ |
| "(9+)" | Busy rooms always show 9+ |  |
| "(999+)" | Ten times more rows per count in the bootstrap query |  |

**Advisor's choice:** "general (99+)" with a server cap of 100 (D-19, S-31).
**Notes:** Prior decision: ARCHITECTURE Data Model Sketch (LIMIT 100), PITFALLS Pitfall 13 ("99+"); Appendix B count format; PERF-03 and K029 for bootstrap cost.

### Q15: Which messages count as unread?

| Option | Description | Selected |
|--------|-------------|----------|
| Every message not written by the viewer | Text, attachment-only and author-deleted messages all count | ✓ |
| Attachment-only only with a comment | Files without a comment never raise a badge |  |
| Only messages with a live author | Author-deleted messages silently dropped |  |

**Advisor's choice:** Every message not written by the viewer, with a null author counted (D-20, S-31).
**Notes:** Requirement: §2.7.1 (no exceptions), §2.5.2 (attachments are message content), §2.6.3 (comment optional), §2.1.5 and S-01 (author set to null on account deletion). The ARCHITECTURE count sketch (`author_id <> :me`) drops null authors and must change.

### Q16: What do edits and deletes do to the count?

| Option | Description | Selected |
|--------|-------------|----------|
| Deletes drop at once; edits never change counts | Badge always matches history | ✓ |
| Deletes drop at the next refresh | Stale badge for a deleted message until then |  |
| Deletes at once; an unread edit counted once | Same behaviour as the first option |  |

**Advisor's choice:** Deletes drop at once in every tab, capped counts wait for the refresh; edits never change counts (D-21, S-31).
**Notes:** Judgment. Requirement §2.5.5 allows hard delete; an edit keeps its seq, so it cannot add a count. The hard delete or tombstone choice stays with Phase 3 (S-24). Revised after review: a tab holds only counts for chats that are not open, so the delete event also carries the author id, and the tab uses each chat's read cursor to lower a count only for a counted message. Revised in cross-phase reconcile: Phase 3 owns the `message.deleted` payload and fixes it as `chat_id` and `seq` only (03-CONTEXT.md D-06), so the event carries no author id. A tab lowers the count for a message it knows and refetches the chat list for one it does not (D-27). Revised in cross-phase reconcile: Phase 3 D-35 now adds `author_id` (null for a deleted account) to the payload, so D-21 and D-27 lower the count from `seq` and `author_id` with no refetch.

### Q17: What count does a room show right after joining or rejoining?

| Option | Description | Selected |
|--------|-------------|----------|
| Zero on join and rejoin | Cursor starts at the room's latest message | ✓ |
| History counts up to the cap | Every join of a busy room shows (99+) |  |
| Zero on first join, old cursor kept on rejoin | Keeps state after leaving; conflicts with S-01 and K035 |  |

**Advisor's choice:** Zero on join and rejoin; Phase 6 invitation acceptance uses the same rule (D-22, S-31).
**Notes:** Judgment. Prior decision: S-01, S-02; K035 (no copy kept after leaving). Holds whatever S-14 decides.

### Q17b: What happens to a chat's count when the user loses access? (raised by the advisor for Phase 6, not in the analysis)

| Option | Description | Selected |
|--------|-------------|----------|
| Chat and count leave at once | Title and list drop the chat with the removal event | ✓ |
| Count stays until the next refresh | Title counts messages the user can no longer read |  |

**Advisor's choice:** Chat and count leave at once (D-23, S-31).
**Notes:** Requirement: §5 ("If a user loses access to a room, they lose access to its messages"). S-31 lists "unread dropped on lost access" as a Phase 6 dependency, so the rule is set here.

---

## Browser tab title and collapsed sidebar groups

### Q18: What does the tab title look like?

| Option | Description | Selected |
|--------|-------------|----------|
| "(5) Chat", "Chat" at zero | Count first, visible in narrow tabs | ✓ |
| "(5) #general - Chat" | Changes on every navigation |  |
| "Chat (5)" | Count cut off in narrow tabs |  |

**Advisor's choice:** "(5) Chat", and "Chat" at zero (D-24, S-31).
**Notes:** Requirement: NOTF-04. Base title `<title>Chat</title>` exists in `frontend/index.html`. Best practice: react.dev `<title>` notes undefined behaviour with several title elements, so one title effect is used.

### Q19: What does the title number add up?

| Option | Description | Selected |
|--------|-------------|----------|
| Sum of all chat counts, badge cap | Exact below 100, "(99+)" above | ✓ |
| Sum of capped counts, uncapped display | Can show a wrong number |  |
| Number of chats with unread | Contradicts NOTF-04 |  |

**Advisor's choice:** Sum of all chat counts with the "(99+)" cap; personal dialogs join in Phase 7 with no change (D-25, S-31).
**Notes:** Requirement: NOTF-04 counts messages. Prior decision: per-chat cap of 100 (ARCHITECTURE, Pitfall 13); S-01 (dialogs share the chat tables).

### Q20: What shows when a group holding unread rooms is collapsed?

| Option | Description | Selected |
|--------|-------------|----------|
| Unread rooms and the open room stay listed | Each keeps its own count | ✓ |
| Group header shows a total | Indicator no longer next to the room |  |
| Nothing extra | No indicator near the room in the compacted state |  |

**Advisor's choice:** Unread rooms and the open room stay listed under the collapsed header (D-26, S-31).
**Notes:** Requirement: §2.7.1 ("near the corresponding room"), §4.4 ("near room names"), UI-03 (compaction after entering a room), Appendix B per-room counts. Best practice: Slack and Discord keep unread and open conversations under collapsed sections. Revised after review: D-26 is withdrawn. Collapsed-group behaviour is accordion compaction (UI-03, S-17), which Phase 2 owns; this phase keeps only the need that a room's count stays visible next to its name in every sidebar state.

---

## Added in cross-phase reconcile

### Q21: How does a tab lower an unread count when `message.deleted` carries only `chat_id` and `seq`? [S-31, S-24]

| Option | Description | Selected |
|--------|-------------|----------|
| Ask Phase 3 to add the author id | Phase 3 owns the payload and fixed it as `chat_id` and `seq` (03-CONTEXT.md D-06) |  |
| Lower the count for every delete after the cursor | Wrong when the viewer's own message sat after the cursor (D-18 lets it) |  |
| Always refetch the chat list on a delete after the cursor | Correct, but a spam delete in a 1000-member room makes every member's tab refetch at once |  |
| Known message: lower locally; unknown message: refetch | Lower by one when the tab holds the message or counted it from a live event and the viewer did not write it; refetch the chat list otherwise, one refetch per burst | ✓ |

**Advisor's choice:** Known message lowers the count locally, unknown message refetches the chat list (D-27, S-31).
**Notes:** Prior decisions: Phase 3 D-01 (hard delete, so the server count skips the row), D-05 (unread effect handed to Phase 4), D-06 (payload `chat_id`, `seq`); this phase D-18 and D-20. Judgment: a message deleted soon after it was posted, the common spam case, was received live by every open tab, so no refetch happens; only tabs loaded after the message refetch, and the grouped chat-list query is already the reconnect path (K029). Revised in cross-phase reconcile: D-21 now points to this rule. Revised in cross-phase reconcile: Phase 3 owns the payload and its D-35 now carries `author_id`, null for a deleted account. D-27 now lowers the count by one for every delete after the cursor whose author is not the viewer (null counts as not the viewer's), never below zero and never from the cap of 100. The refetch path is dropped.

---

## Claude's Discretion

- Event and field names within the Phase 2 envelope.
- Coalescing of presence events within the 2-second budget, and of `read` sends while messages stream in.
- Exact nginx `/ws` timeouts above the ping interval.
- Where member presence travels (members response or snapshot) and how client state splits between the query cache and a store.
- Test design for the sweep, the clamp, two tabs, a stopped client and author-less messages.

## Deferred Ideas

- Desktop notifications (NOTF-05, v2).
- Jump to the first unread message (MSG-14, v2).
- Flashing title or favicon badge.
- "Last seen" for offline users.
- User-picked status.
- Per-room mute.
- Separate mention count (MSG-13, v2).
- Unread totals on collapsed group headers.
- Batched member re-sorting, only if the Phase 8 load test needs it.
