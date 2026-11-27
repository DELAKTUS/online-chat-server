# Phase 3: Message Actions and History - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 3-Message Actions and History
**Areas discussed:** Deleted message and reply link, Edits and deletes a tab missed or raced, Reply chip and quote, Editing and edited mark, Message action menu, Typing indicator, Loading older history, Stay at bottom and new-message notice
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Deleted message and reply link

### What does deleting a message do to its row?

| Option | Description | Selected |
|--------|-------------|----------|
| Hard delete | The row is removed; its seq stays a permanent gap | ✓ |
| Soft tombstone | `deleted_at` set, text cleared, row hidden from history and counts, kept to resolve replies | |
| Placeholder in the stream | Row kept and shown as "message deleted" at its position | |

**Advisor's choice:** Hard delete.
**Notes:** requirements-v4.txt §2.5.5 says deleted messages need not be recoverable; ROADMAP Phase 3 SC2 says the message disappears for everyone. The placeholder fails SC2. A tombstone adds a "not deleted" filter to every history, resync and count query with no requirement behind it (K035). The planned unread COUNT works unchanged. `last_seq` only grows, so gaps are harmless. Rated one-way because Phases 4 to 6 build on it.

### How does a reply store its link to the original?

| Option | Description | Selected |
|--------|-------------|----------|
| `reply_to_seq`, no FK | Nullable integer, same chat; a missing row renders "message deleted" | ✓ |
| `reply_to_id` FK ON DELETE SET NULL plus a flag | DB-enforced link while the original exists; a second column remembers it was a reply | |
| Composite FK to a tombstone | Full referential integrity; needs a tombstone | |

**Advisor's choice:** `reply_to_seq`, no FK.
**Notes:** Seam S-01 addresses messages by `chat_id` + `seq`; ARCHITECTURE.md Pattern 5 already sketches `reply_to_seq`. PITFALLS.md Pitfall 23's SET NULL would erase the reply fact that MSG-03 needs to render "message deleted". Same-chat scoping is structural, which closes Pitfall 23's cross-chat leak. Refinement, recorded: the advisor's pick said the target's existence is validated at create, but its own pick for the reply race (below) accepts a reply whose target was just deleted. The advisor settled on the range check: `reply_to_seq` from 1 to the chat's current `last_seq`. A missing target in range renders as deleted.
Revised after review: the range is also a DB invariant, so the migration adds `CHECK (reply_to_seq IS NULL OR (reply_to_seq >= 1 AND reply_to_seq < seq))` (rule file ORM: an invariant is a DB constraint) (D-02).

### What does the reply header show when the original is gone?

| Option | Description | Selected |
|--------|-------------|----------|
| "Carol replied:" then "> message deleted" | No stored copy; keeps the header, quote and text layout | ✓ |
| Keep "Carol replied to Bob:" by storing the original author | Header unchanged in both states; one more column | |
| "Carol replied to a deleted message" on one line | Compact; drops the exact note text | |

**Advisor's choice:** "Carol replied:" then "> message deleted".
**Notes:** MSG-03 and SC1 fix the note text "message deleted". The wireframe shows "Carol replied to Bob:" only for a live original. Storing the author would add a copy that no requirement asks for (K035) and interact with the deleted-user rule (S-44). The third option breaks the exact wording.

### How does deleting an unread message affect other users' unread counts?

| Option | Description | Selected |
|--------|-------------|----------|
| Stops counting at once | On `message.deleted` the client re-reads that chat's count when its badge is not zero | ✓ |
| Stops counting from the next refresh | No live badge change | |
| Keeps counting until the chat opens | Needs deleted rows in the count | |

**Advisor's choice:** Stops counting at once.
**Notes:** requirements-v4.txt §2.7.1 ties the indicator to unread messages, and a deleted message is not one. Hard delete already makes the server count right; the re-read keeps the live badge and tab title (NOTF-04) right without client arithmetic. The third option is impossible with hard delete. Phase 4 implements the re-read.
Revised after review: Phase 4 owns how badges follow a delete (S-31), so D-05 keeps only the effect and the event fields `chat_id` and `seq`; the re-read mechanism is dropped.
Revised in cross-phase reconcile: Phase 4 D-21 lowers counts in tabs that do not hold the message, so the event also carries `author_id`; D-05 now points to the payload in D-35.

### One delete path and one event for every deleter?

| Option | Description | Selected |
|--------|-------------|----------|
| One path, one `message.deleted` {chat_id, seq}, author and admin look the same | Phase 6 adds only a policy branch | ✓ |
| Same path, event carries the deleter, "removed by admin" line shown | Visible moderation; needs a placeholder | |
| Separate admin path and event | Two execution paths | |

**Advisor's choice:** One path, one event, identical result.
**Notes:** requirements-v4.txt §2.5.5 lists author and room admins with no difference in effect; SC2 says the message disappears; K010 forbids parallel paths; seam S-06 keeps the rule in `app/policy.py`.
Revised after review: the event name follows the Phase 2 convention, since S-04 is still open there (D-06, D-20).
Revised in cross-phase reconcile: Phase 2 D-01 and D-03 put the payload under a named key and send full objects, so `message.updated` carries the full message under `message` (D-20), and `message.deleted` carries `chat_id`, `seq` and `author_id` under `message` (D-06, D-35).

### Delete permission (raised by ANALYSIS, decided by the advisor)

| Option | Description | Selected |
|--------|-------------|----------|
| Author only | As listed in ANALYSIS carried_forward | |
| Author AND can post in the chat | Same rule as edit; Phase 6 adds the room-admin branch | ✓ |

**Advisor's choice:** Author AND can post.
**Notes:** Override of the ANALYSIS carried-forward line "Delete requires author". The seam slice says Phase 7 blocks delete in frozen dialogs (S-41), which needs the can-post check in the delete policy. requirements-v4.txt §2.6.5 also says a user who lost access can no longer manage what they left in the room. One rule for edit and delete is simpler.

---

## Edits and deletes a tab missed or raced

### How does a reconnecting tab catch up with edits and deletes?

| Option | Description | Selected |
|--------|-------------|----------|
| Re-read the loaded history | Re-fetch the open chat's loaded pages with the existing `before_seq` endpoint | ✓ |
| Per-chat change counter | `changed_seq` on messages and `GET ?changed_after`; needs tombstones | |
| Drop history and refetch the newest page | Refresh notice for a reader scrolled up | |
| Accept staleness until reopen | No code | |

**Advisor's choice:** Re-read the loaded history, on reconnect only, over the whole loaded range.
**Notes:** Seam S-02 gives this decision to Phase 3: `after_seq` finds only new rows, so SC2 needs the loaded pages refreshed. TanStack Query v5 refetches the loaded pages of an infinite query in order (tanstack.com/query/v5 infinite queries guide). The change counter forces tombstones (rejected in Q1). The last two options leave a deleted message on screen. Two refinements to the advisor's pick, recorded: (1) the advisor also re-read on `visibilitychange`; dropped, because a hidden tab keeps its socket and still receives events, and a frozen tab's socket reconnects anyway; (2) the re-read covers every message from the newest down to the oldest one previously loaded, not the same number of pages, so many new messages cannot push the reader's messages out of the window and move the view (UI-05). The advisor's warning about events during the re-read became D-09 with a test.
Revised after review: D-08 runs after the Phase 2 `after_seq` resync and covers only the range held before the disconnect, in `before_seq` pages of the largest `limit`, with no cap on the range (cost accepted, reconnects are rare). D-10 now discards cached history of chats that are not open, so the next open is the normal first load and matches the S-60 assumption.

### What happens when the reply target or the message under edit is deleted first?

| Option | Description | Selected |
|--------|-------------|----------|
| Reply still sent with "> message deleted"; edit save refused | No live chip logic; typed text kept | ✓ |
| Chip or editor closes on the delete event; a raced reply is refused | Strict; two code paths | |
| Both refused only on send | One server check; reply context lost on send | |

**Advisor's choice:** Reply still sent; edit save refused.
**Notes:** MSG-03 and SC1 already define how a reply to a missing original looks. Nothing is lost: the composer keeps the edit text after the refusal. Fits `reply_to_seq` without an FK.

---

## Reply chip and quote

### Who builds the "Replying to" chip?

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 3 builds it in the composer bar | Phase 5 adds [😊] and [Attach] beside it | ✓ |
| Phase 3 temporary marker, Phase 5 final chip | Built twice | |
| Phase 3 builds it outside the bar, Phase 5 moves it | Moved later | |

**Advisor's choice:** Phase 3 builds it in the bar.
**Notes:** Appendix B puts "[Replying to: Bob ×]" in the bottom bar; seam S-25 says Phase 5 and Phase 7 reuse it; K010.

### What does the quote show?

| Option | Description | Selected |
|--------|-------------|----------|
| First line, cut to about 100 characters with an ellipsis | One "> " line | ✓ |
| Up to 2 to 3 lines | More context, uneven rows | |
| Full original | Up to 3 KB in every reply | |

**Advisor's choice:** First line, cut at 100 characters.
**Notes:** requirements-v4.txt §2.5.3 asks for a quote; the wireframe shows one "> Hello team" line; PITFALLS.md Pitfall 23 asks for a short snippet in the page query. The advisor fixed "about 100" to exactly 100 characters, counted as characters, from the first non-empty line. The quote is read live (K035).
Revised after review: an original with empty text (attachment-only, Phase 5) is quoted by its attachment's original file name, so the quote line is never empty (D-14).

### What does the chip contain, and how is it cancelled?

| Option | Description | Selected |
|--------|-------------|----------|
| Author only; × or Esc cancels | Wireframe text word for word | ✓ |
| Author plus a snippet; × or Esc cancels | Wider chip | |
| Author only; only × cancels | No keyboard cancel | |

**Advisor's choice:** Author only; × or Esc cancels.
**Notes:** Appendix B and UI-06. Esc is the common chat cancel key and helps keyboard users.

### What happens when the user clicks a quote?

| Option | Description | Selected |
|--------|-------------|----------|
| Nothing; display only | No scroll risk | ✓ |
| Scroll to the original if loaded | Works only sometimes | |
| Load history around the original | Needs a new window endpoint | |

**Advisor's choice:** Display only.
**Notes:** Judgment. §2.5.3 and MSG-03 ask only for a visible quote. Jumping moves the list next to the never-jump work of SC4, and the full version needs a fetch outside the S-02 contract. Deferred.

---

## Editing and edited mark

### Where does the user edit?

| Option | Description | Selected |
|--------|-------------|----------|
| In place | Row text becomes a textarea | |
| In the composer with an "Editing message ×" chip | Reuses the one input | ✓ |
| In place plus Up-arrow shortcut | Power-user path | |

**Advisor's choice:** In the composer.
**Notes:** §2.5.4 does not say where. The composer already holds the 3 KB check and multiline keys (K009, K010). react-virtuoso unmounts rows off screen, so an in-row draft can be lost. The advisor added "Save" on the Send button while editing so a user cannot mistake it for sending a new message (judgment).

### Time limit on editing?

| Option | Description | Selected |
|--------|-------------|----------|
| No limit while the user can post | Literal requirement | ✓ |
| 15 minutes | Not required | |
| 24 hours | Not required | |

**Advisor's choice:** No limit.
**Notes:** §2.5.4 sets no window; the can-post check already covers lost access and frozen dialogs.

### How does the edited mark read, and where?

| Option | Description | Selected |
|--------|-------------|----------|
| Gray "(edited)" after the text | Keeps the time-first wireframe line | ✓ |
| Gray "edited" next to the time | Splits "[10:21]" from the name | |
| Either, plus a tooltip with the edit time | Not required | |

**Advisor's choice:** Gray "(edited)" after the text.
**Notes:** §2.5.4 "similar to common chat applications"; Appendix B puts the time first. Driven by server `edited_at` (Pitfall 24).

### What may an edit change?

| Option | Description | Selected |
|--------|-------------|----------|
| Text only; blank refused; no-op saves nothing; attachment comment editable | One rule for every message | ✓ |
| As above, attachment comment not editable | Special case | |
| Clearing the text deletes the message | Hidden destructive action | |

**Advisor's choice:** Text only, one rule.
**Notes:** §2.5.4; under S-01 an attachment comment is message text. ATT-04 makes the comment optional, so Phase 5 adds the exception that an attachment message may have empty text. Clear-to-delete is ruled out because deletion is irreversible (§2.5.5).
Revised after review: D-19 now says an edit of an attachment message may clear its text to empty while a text-only message may not, and leaves comment storage to Phase 5 (S-33).
Revised in cross-phase reconcile: Phase 5 D-26 edits the comment in this action, so the no-op rule now covers text and comment together (D-19 points to D-36).

---

## Message action menu

### How is the menu opened?

| Option | Description | Selected |
|--------|-------------|----------|
| Inline Reply, Edit, Delete buttons on hover and focus | Not a menu | |
| One "⋯" button opening a Radix DropdownMenu | Hover, focus, open state, always on touch | ✓ |
| Right-click context menu with "⋯" fallback | Two menus | |

**Advisor's choice:** One "⋯" Radix DropdownMenu.
**Notes:** requirements-v4.txt §4.5 and UI-07 put admin actions in menus, so Phase 6 admin "Delete" needs a menu. Radix gives keyboard opening and focus return; Tailwind v4 `hover:` applies only on hover-capable devices, so the trigger also shows on focus and on touch (tailwindcss.com upgrade guide).

### Which items, labels and order?

| Option | Description | Selected |
|--------|-------------|----------|
| Own: "Reply", "Edit", "Delete"; others: "Reply"; hidden when not allowed | Phase 6 widens the "Delete" condition | ✓ |
| Same items, disabled when not allowed | Greyed dead items | |
| First option plus "Copy text" | Not required | |

**Advisor's choice:** Hidden items, Reply, Edit, Delete.
**Notes:** §2.5.3 to §2.5.5. Destructive item last. The confirmation modal for "Delete" follows the Phase 2 convention (S-21), so own and admin deletes look the same.

---

## Typing indicator

### Where and how worded?

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed-height gray line above the composer, outside the list | Cannot move the list | ✓ |
| Line at the bottom of the list | Hidden when scrolled up; resizes the list | |
| Next to the chat title | Easy to miss | |

**Advisor's choice:** Fixed-height line above the composer.
**Notes:** Judgment. Appendix B has no slot for it; SC4 forbids moving the list. Plain text.
Revised in cross-phase reconcile: Phase 2 D-19 puts a "Reconnecting…" bar above the composer and Phase 5 D-15 puts the pending attachment chip above the composer bar, so D-24 now places the typing line directly under the message list, above both.

### How many names?

| Option | Description | Selected |
|--------|-------------|----------|
| Up to 3 names, then "Several people are typing…" | No plural edge cases | ✓ |
| Up to 2 names, then "and 3 others" | Plural branch | |
| Count only | Does not say who | |

**Advisor's choice:** Up to 3 names.
**Notes:** Judgment. Rooms hold up to 1000 members (§3.1), so the text needs a cap. Dialogs always show the single form.

### When does it start and stop?

| Option | Description | Selected |
|--------|-------------|----------|
| Heartbeat every 3 s, 6 s expiry, cleared on that user's message, server drops repeats within 2 s | One message type, cannot get stuck | ✓ |
| Explicit start and stop with a 10 s expiry | A lost stop leaves the name shown | |
| One signal per keystroke, 1 s debounce, 3 s expiry | Flickers, more fan-out | |

**Advisor's choice:** Heartbeat only.
**Notes:** Revised after review: S-03 names only `activity` and `read` as client messages, so the `typing` message and the no-echo rule are decisions of this phase (D-25, D-26), not carried forward. Builds on seam S-03 (events on `chat:{id}`) and the presence design of deriving state from timestamps (PITFALLS.md presence). The advisor changed the listed option in two places: no "clear when the input empties" (it needs a stop message) and a 6 s expiry instead of 5 s for jitter. The server checks can-post before relaying (S-06). The advisor added that no typing is sent while editing an old message (judgment: editing is not writing a new message).

---

## Loading older history

### What shows while a page loads, and on failure?

| Option | Description | Selected |
|--------|-------------|----------|
| Gray "Loading older messages…" row; failure "Couldn't load older messages." with "Retry" | Visible and recoverable | ✓ |
| Spinner, retry on next scroll | Stuck at the top after an error | |
| Nothing, error toast | Looks broken | |

**Advisor's choice:** Text row with Retry.
**Notes:** Best practice: `startReached` fires on reaching the start, so a reader parked at the top needs an explicit Retry (virtuoso.dev Virtuoso API reference). Fixed height so swapping states never moves the view (UI-05). Pitfall 8 in-flight guard.

### What marks the start of history, and what is the "older messages" line?

| Option | Description | Selected |
|--------|-------------|----------|
| Wireframe line read as where older history loads; "Beginning of #room-name" / "Beginning of conversation" at the start | One more state of the same row | ✓ |
| Literal "older messages" separator, no start marker | Wireframe draws it below the newest message | |
| No marker | End looks like a broken load | |

**Advisor's choice:** Start marker, wireframe line read as a location.
**Notes:** Appendix B draws the line under the newest reply, so a literal top divider contradicts the drawing. A page shorter than 50 marks the start (Pitfall 8).
Revised after review: the start is marked by `has_more: false`, the page shape Phase 2 and the history template already return (D-27). D-29 now states that the wireframe draws the line below the newest message and why the reading deviates from that position (K001). The label comes from chat data, so dialogs reuse it.

---

## Stay at bottom and new-message notice

### Does sending one's own message scroll to the bottom?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, any own message from any tab | Moves other tabs | |
| No, the notice appears | Send looks lost | |
| Yes, only for messages sent from this tab | Other tabs treat it like anyone else's | ✓ |

**Advisor's choice:** Only from this tab.
**Notes:** §4.2 and UI-05 forbid forced autoscroll; §3.5 requires multiple tabs to work. A send in this tab is the reader's own action.

### How does a reader scrolled up learn about new messages?

| Option | Description | Selected |
|--------|-------------|----------|
| "New messages ↓" pill with a count | Jumps to bottom; hides at bottom | ✓ |
| "Jump to latest" whenever not at the bottom | Says nothing about new messages | |
| No notice | Looks like lost delivery | |

**Advisor's choice:** Pill with a count.
**Notes:** Best practice: §4.2 "standard chat behavior"; FEATURES.md recommends the pill. The advisor fixed the label as "New messages (3) ↓" to avoid a plural branch.
Revised after review: the pill floats over the bottom edge of the list, above the typing line, and never changes the list height, so the two never share space (D-33).
Revised in cross-phase reconcile: Phase 2 owns the reconnect resync of the open chat (S-60, 02-CONTEXT.md D-19) and shows no "new messages" marker for it, so messages merged by that resync neither count toward the pill nor show it (D-33).

### Do new messages in an open chat count as read while the reader is scrolled up?

| Option | Description | Selected |
|--------|-------------|----------|
| No, badge rises until the bottom | Badge on the open chat | |
| Yes, an open visible chat marks read wherever the scroll is | Hidden tab does not mark read | ✓ |
| Read only when scrolled into view | Per-row tracking | |

**Advisor's choice:** Open and visible means read.
**Notes:** §2.7.1 and NOTF-03 clear the indicator when the chat is opened, not by scroll. ARCHITECTURE.md models read state as one `last_read_seq` per member. The pill carries the in-chat signal. Rated costly because Phase 4 builds on it.
Revised after review: hidden-tab read rules belong to Phase 4 (S-31, NOTF-03, NOTF-04), so D-34 keeps only "scroll position never changes read state".

---

## Claude's Discretion

- Renaming events and the `typing` message if the Phase 2 convention differs, and the quote's field shape.
  Revised in cross-phase reconcile: Phase 2 D-01 and D-49 fix the convention, and `message.updated`, `message.deleted` and the client `typing` message already fit it; only the typing server event's name and the quote's field shape stay open.
- Where the quote snippet is cut (SQL or schema), with no N+1.
- How the reconnect re-read is built and how events during it are held and replayed.
- The "at the bottom" distance.
- Error wording for a refused edit or reply.
- Where the typing rate limit is kept.

Revised after review: the fallback delete modal copy was removed; S-21 is Phase 2's seam, and D-23 only needs a confirmation in its convention.

## Deferred Ideas

- Jump to the first unread message (v2 MSG-14).
- Search within a chat (v2 MSG-12) and mentions (v2 MSG-13).
- Clicking a quote to jump to the original.
- Edit history or edit time of a message.
- "Copy text" and permalinks.
- Revised after review: reactions are out of scope (REQUIREMENTS.md Out of Scope), not deferred.
- Read receipts.
- Desktop notifications for new messages (v2 NOTF-05).

## Added in cross-phase reconcile

### What does `message.deleted` carry? [S-24]

| Option | Description | Selected |
|--------|-------------|----------|
| `chat_id`, `seq` and nullable `author_id` under `message` | Tabs that do not hold the message can still apply the Phase 4 count rule | ✓ |
| `chat_id` and `seq` only | Tabs re-read the count from the server on every delete | |
| The full deleted message | The row is gone; text has no use after deletion | |

**Advisor's choice:** Ids plus nullable `author_id` under `message` (D-35).
**Notes:** Phase 4 D-21 lowers a count only for a deleted message after the read cursor that the viewer did not write, and most chats are not open, so the tab lacks the row. Phase 4 D-20 counts a null author as not the viewer's. Phase 2 D-01 puts the payload under a named key; ids only follow the precedent of Phase 8 D-14 (`user.deleted`) for a resource that no longer exists.
Revised in cross-phase reconcile: Phase 2 D-48 now defines the removal-event form (ids only, under the resource key) and lists `message.deleted` in it, so D-35 cites that form instead of calling the payload an exception to Phase 2 D-03.

### What counts as an unchanged edit when the message has an attachment comment? [S-26]

| Option | Description | Selected |
|--------|-------------|----------|
| No-op only when text and comment are both unchanged | A comment-only change sets `edited_at` and sends `message.updated` | ✓ |
| No-op when the text is unchanged | Silently drops comment-only edits | |

**Advisor's choice:** Text and comment together (D-36).
**Notes:** Phase 5 D-26 edits the comment in the Phase 3 edit action with the same "edited" mark and puts it in the `message.updated` payload. The comment is compared after Phase 5 D-07 normalisation, so trailing spaces alone do not count as an edit.
