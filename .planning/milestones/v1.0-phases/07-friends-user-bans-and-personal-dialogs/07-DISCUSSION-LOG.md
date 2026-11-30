# Phase 7: Friends, User Bans and Personal Dialogs - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 07-friends-user-bans-and-personal-dialogs
**Areas discussed:** Friend request rules and edge cases, Contacts top-menu surface, Sidebar CONTACTS list and dialogs without a friendship, Dialog screen, Frozen dialog behaviour and notice, User-ban reach and presence, Remove friend and ban entry points
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Friend request rules and edge cases

### Q1. A sends a request to B while B's request to A is pending

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-accept | Crossing request completes the friendship at once |  |
| Refuse with 409 and offer [Accept] [Decline] | "bob has already sent you a friend request" with buttons acting on B's request | ✓ |
| Redirect to B's incoming request | Same 409, plus a navigation side effect |  |

**Advisor's choice:** Refuse with 409 and offer [Accept] [Decline] (D-02).
**Notes:** requirements-v4 §2.3.3 and FRND-04 need explicit acceptance by the recipient. The unique pair constraint gives 409 on the race with no extra code (rule file Errors table). Keeps the PITFALLS 12 guard of one pending row per pair, without its auto-accept suggestion.

**Revised after review:** the 409 carried no request id. The client finds B's request in the incoming-requests cache behind the menu count, and the member-list dialog shows the same buttons (D-02).

### Q2. Limit and display of the optional request text

| Option | Description | Selected |
|--------|-------------|----------|
| 200 characters, incoming row only | Smallest UI; sender cannot see what they wrote |  |
| 500 characters, incoming and outgoing rows | Room for a short note; one response shape for both lists | ✓ |
| 3 KB bytes like a message | Byte counting in the client for a short note |  |

**Advisor's choice:** 500 characters, shown on incoming and outgoing rows (D-03).
**Notes:** Judgment: §2.3.2 sets no limit. A character limit in one schema field is the simplest check. Blank text is stored as no text. Plain text rendering per .claude/CLAUDE.md.

### Q3. Friend request from a room member list

| Option | Description | Selected |
|--------|-------------|----------|
| Same form, username fixed, optional text included | One endpoint and one set of refusal texts | ✓ |
| Send at once without text | Loses the optional text on this path |  |
| Form plus per-member disabled states | Needs friendship data on a 1000-member list (K029, K032) |  |

**Advisor's choice:** Same form with the username fixed, opened in a small dialog "Send friend request to bob" (D-06).
**Notes:** §2.3.2 offers optional text on both paths; PITFALLS 12 asks for one service. Reconciled with Q8: the username path is an inline form on the Contacts page, so the member-list path opens the same fields in a Radix Dialog. The item is hidden on your own row by a client check. Not an override.

**Revised after review:** Phase 6 D-07 and D-08 build no right-panel member menu and leave it to this phase. The menu is now D-39, owned here, with user-level items only.

### Q4. Cancel and resend

| Option | Description | Selected |
|--------|-------------|----------|
| Sender can cancel; resend at once after decline | Request row exists only while pending | ✓ |
| Cancel; 24 hour cooldown after decline | Needs stored declines and a partial index; not testable by clicking |  |
| No cancel; resend after decline | Mistaken requests stay pending |  |

**Advisor's choice:** Sender can cancel; resend allowed at once (D-01, D-04).
**Notes:** Judgment: the source is silent. Least state; the user ban (FRND-06) is the remedy for an unwanted sender. Rated costly in CONTEXT because adding history later needs a migration.

**Revised after review:** D-01 is rated one-way, because its undo needs a migration. It also records that it departs from the ARCHITECTURE sketch's status column.

### Q5. Refusal texts for self, friend and pending

| Option | Description | Selected |
|--------|-------------|----------|
| Specific text per case | Clear, but leaves the ban case open |  |
| One generic text for all | Looks broken for self and friend cases |  |
| Specific for self, friend, pending; generic for a ban | Ban wording left to the ban area | ✓ |

**Advisor's choice:** Specific texts for self, friend and pending; the ban case uses the generic text decided in Q19 (D-05).
**Notes:** Rule file Errors table: 422 for self, 409 for friend and pending, 403 for policy. The sender already sees these states in their own lists, so nothing leaks.

**Revised after review:** Phase 6 D-27 expected friend requests to reuse "You cannot invite this user". D-05 keeps its own text, which fits a friend request better, and says so.

---

## Contacts top-menu surface

### Q6. What the "Contacts" entry opens

| Option | Description | Selected |
|--------|-------------|----------|
| Routed page at /contacts | Fills the Phase 2 placeholder route; reloadable; same pattern as Sessions | ✓ |
| Modal with tabs like Manage Room | §4.5 puts modals on admin actions; reopens the Phase 2 menu draft |  |
| Focus the sidebar CONTACTS section | Too small for requests, bans and the form |  |

**Advisor's choice:** Routed page at /contacts (D-07).
**Notes:** Prior decision: 02-CONTEXT.md D-20 and D-22 make Contacts a link to a placeholder route that this phase fills. Settles S-63.

### Q7. Sections of the Contacts page

| Option | Description | Selected |
|--------|-------------|----------|
| One page: Friends, Incoming requests, Outgoing requests, Banned users | Everything visible at once; wireframe label "Banned users" | ✓ |
| Tabs Friends / Requests / Banned users | Pending items hidden behind a tab |  |
| Tabs with "Blocked users" | Renames the source's "ban" |  |

**Advisor's choice:** One scrolling page with four headed sections and empty lines (D-08, D-10).
**Notes:** §2.3.1 to §2.3.5, FRND-01, FRND-04, FRND-08; §3 sizing of about 50 contacts makes paging unnecessary. The Phase 8 demo pending request is visible without a click. Banned rows show username and date and drop "Banned by", which is always the viewer.

**Revised after review:** D-08 now records that unpaged lists depart from the rule file's offset-list rule, as 02-CONTEXT.md D-30 does, with the reason.

### Q8. Where "add a friend by username" is entered

| Option | Description | Selected |
|--------|-------------|----------|
| Form at the top of the Contacts page | Mirrors the wireframe "Invite by username [____] [Send invite]" | ✓ |
| [Add contact] button in the sidebar opening a modal | Changes the Phase 2 sidebar order |  |
| Both | Two paths for one action |  |

**Advisor's choice:** Form at the top of the Contacts page (D-09).
**Notes:** FRND-02; Appendix B input pattern; leaves 02-CONTEXT.md D-24 sidebar order untouched.

### Decided without advice: incoming request count on the menu entry

| Option | Description | Selected |
|--------|-------------|----------|
| "Contacts (N)" while requests are pending | Same "(N)" convention as unread counts; live | ✓ |
| No indicator | Reviewer must open the page to see a request | |

**Advisor's choice:** "Contacts (N)" (D-11).
**Notes:** ANALYSIS raised the badge under S-39 and ADVICE did not answer it. Decided here because S-63 owns the Contacts entry. Judgment: a reviewer and the Phase 8 demo request need a visible sign. Reuses the Appendix B "(N)" form.

**Revised after review:** the S-39 assumption line now asks for the same "(N)" form Phase 6 D-18 and D-19 draft for "Private Rooms (1)", so one pending-item pattern results.

---

## Sidebar CONTACTS list and dialogs without a friendship

### Q9. Where a dialog with a non-friend is listed

| Option | Description | Selected |
|--------|-------------|----------|
| In CONTACTS below friends, greyed | CONTACTS stops being the friend list; Remove friend looks failed |  |
| Separate group under CONTACTS, shown when non-empty | CONTACTS stays the friend list; dialog stays one click away | ✓ |
| Only on the Contacts page | Dialog vanishes from the sidebar after a ban |  |
| In CONTACTS only while unread | Row jumps between homes |  |

**Advisor's choice:** Separate group "PAST DIALOGS" below CONTACTS (D-15).
**Notes:** Only option that meets FRND-01 (contacts = friends), FRND-07 and §2.3.5 (history visible to both) and §2.7 (unread near the contact) together. Phase 8 reuses it for deleted partners. Settles S-43.

### Q10. Label of such a row

| Option | Description | Selected |
|--------|-------------|----------|
| Reason marker per viewer | Three direction-dependent labels; can reveal a ban |  |
| Neutral "(read-only)" for every cause; "deleted user" for a deleted partner | One label from the derived frozen state | ✓ |
| Username only, greyed | Colour-only signal |  |

**Advisor's choice:** "bob (read-only)" and "deleted user (read-only)" (D-16).
**Notes:** Judgment: §2.3.5 uses "read-only/frozen" and asks for no reason. "deleted user" follows AUTH-11 and S-44. Not colour-only.

### Q11. Presence and unread on such a row

| Option | Description | Selected |
|--------|-------------|----------|
| No presence; unread count kept | Unread left before the freeze still shows; no presence to a banned user | ✓ |
| Neither | Pre-freeze unread has no marker; tab title disagrees |  |
| Both | Leaks the banner's presence |  |

**Advisor's choice:** No presence glyph; unread count kept (D-16).
**Notes:** §2.7, NOTF-02, NOTF-04. Coherent with Q21.

### Decided without advice: order of CONTACTS rows

| Option | Description | Selected |
|--------|-------------|----------|
| Alphabetical by username | Same rule as rooms in 02-CONTEXT.md D-27 | ✓ |
| By presence, then name | Rows move on every status change | |

**Advisor's choice:** Alphabetical (D-13, D-15).
**Notes:** Judgment, to match the room order Phase 2 drafted. Deleted partners sort last in PAST DIALOGS.

**Revised after review:** Phase 2 owns sidebar ordering (S-17), so the S-17 assumption line now names this order.

---

## Dialog screen: header, right panel and entry points

### Q12. Centre header in a dialog

| Option | Description | Selected |
|--------|-------------|----------|
| "● bob" | Looks like a contact row; frozen state not shown |  |
| "Dialog with bob" | Wordier than "# room" |  |
| "@bob" with glyph; "(read-only)" when frozen | Parallels "# room"; shows the freeze at a glance | ✓ |

**Advisor's choice:** "@bob" with glyph; "@bob (read-only)" without glyph when frozen (D-19).
**Notes:** Appendix B room header; FRND-07. The glyph is dropped when frozen to match Q21. Settles S-43.

### Q13. Right panel in a dialog

| Option | Description | Selected |
|--------|-------------|----------|
| Partner card with [Remove friend] [Ban user] | Per-state button matrix; duplicates Contacts actions |  |
| "Members (2)" with both participants, no actions | §2.5.1 "fixed participant list of two users"; reuses the members endpoint | ✓ |
| Panel hidden | Breaks the three-column layout (S-15) |  |

**Advisor's choice:** "Members (2)", no actions (D-20).
**Notes:** MSG-02, §2.5.1, §5; 02-CONTEXT.md D-20 and D-30. Settles S-43.

**Revised after review:** D-20 did not cover a deleted partner, whose membership row is gone. The panel shows a "deleted user" row taken from the chat list's null partner.

### Q14. Entry points to a dialog

| Option | Description | Selected |
|--------|-------------|----------|
| Sidebar only | Contacts page cannot start a chat |  |
| Sidebar plus [Message] on Contacts Friends rows | Two links to one route from one data source | ✓ |
| Plus "Send message" in the room member menu | Needs friendship data per member and S-37 coupling |  |

**Advisor's choice:** Sidebar rows plus [Message] on Friends rows (D-22).
**Notes:** Judgment: FRND-01, NOTF-02; 02-CONTEXT.md D-18 route. Settles S-43.

---

## Frozen dialog behaviour and notice

### Q15. Notice that replaces the composer

| Option | Description | Selected |
|--------|-------------|----------|
| One neutral text for every cause and both sides | Reads straight off can_post; no ban leak | ✓ |
| Reason text for banner and after unfriend | Per-viewer reason field in the API |  |
| Reason text on both sides, "bob has banned you" | Tells the banned user |  |

**Advisor's choice:** One neutral text: "This conversation is read-only. You can no longer send messages here." (D-24).
**Notes:** FRND-07; S-40 (frozen is derived). Wording adjusted from the advisor's "…send messages to bob." so it holds for the Phase 8 deleted partner without a name. Same option, text-only change. Settles S-41.

### Q16. Typing indicator in a frozen dialog

| Option | Description | Selected |
|--------|-------------|----------|
| Server drops typing frames when can_post is false | Same gate as REST and WS sends; closes the stale-tab bypass | ✓ |
| Client only | A stale tab can still show "bob is typing" |  |

**Advisor's choice:** Server drops the frames (D-25).
**Notes:** PITFALLS Pitfall 2 and Pitfall 12; §2.3.5 "in any way". Settles the open S-41 typing question.

### Q17. Freeze while the dialog is open or a send is in flight

| Option | Description | Selected |
|--------|-------------|----------|
| Live flip; draft discarded; in-flight send shows "Not sent" with the 403 text | Reuses the friend and ban events and the Phase 2 failed-send row | ✓ |
| Live flip; draft kept read-only | Third composer state |  |
| No live flip | Composer looks open until a send fails |  |

**Advisor's choice:** Live flip (D-26).
**Notes:** 02-CONTEXT.md D-34 and D-38; S-03 events. Settles S-41.

---

## User-ban reach beyond the dialog, presence and refusal wording

### Q18. Effect on shared rooms

| Option | Description | Selected |
|--------|-------------|----------|
| None | §2.3.5 is personal; room-side contact paths already go through policy | ✓ |
| Client-side mute of the banned user | Breaks reply context and unread counts |  |
| Block replies and quotes in shared rooms | Policy check on the room hot path; leaks anyway |  |

**Advisor's choice:** No effect on shared rooms (D-27).
**Notes:** §2.3.5 lists personal effects; §2.4.8 rooms have their own ban; PITFALLS 12 "shared rooms unaffected". This is a reading of "in any way": friend requests from a member list and room invitations are blocked, room messages are not. Settles S-42.

**Revised after review:** D-27 now marks this as the advisor's reading of §2.3.5, to confirm if wrong.

### Q19. Is the banned user told; refusal wording

| Option | Description | Selected |
|--------|-------------|----------|
| Not told; generic refusals; neutral notice | XEP-0191 polite blocking; matches Jabber | ✓ |
| Told implicitly ("does not accept contact from you") | Text only a ban produces |  |
| Told explicitly ("alice has banned you") | Invites harassment; extra event and states |  |

**Advisor's choice:** Not told (D-30).
**Notes:** Best practice: XEP-0191 (polite blocking). Ban events go only to the banner (D-38), so the client of the banned user never learns of the ban. Settles S-42.

### Q20. Pending items at ban time; may the banner still contact the banned user

| Option | Description | Selected |
|--------|-------------|----------|
| Cancel requests and invitations both ways; nothing new either way until unban | One symmetric predicate, same as FRND-09 | ✓ |
| Cancel requests only; banner may still invite | Second predicate; stale invitation in the banner's inbox |  |
| Cancel nothing | Banner still sees contact from the banned user |  |

**Advisor's choice:** Cancel both ways; neither side contacts the other until unban (D-28, D-29).
**Notes:** FRND-06, FRND-09; PITFALLS 12. Extends the settled S-38 invitation rule to the reverse direction; S-42 owns ban scope. Accept paths keep the check against a race with the ban.

**Revised after review:** S-38 is settled by Phase 6 and FRND-06 blocks only the banned user. Invitations stay one-directional: the ban deletes invitations from the banned user to the banner and sends `invitation.deleted`; the banner may still invite. Friend requests stay blocked both ways (D-28, D-29).

### Q21. Presence between the pair after an unfriend or a ban

| Option | Description | Selected |
|--------|-------------|----------|
| Hidden after either; only shared rooms show it | DM counts toward the audience only while friends and no ban | ✓ |
| Hidden after a ban only | Two rules for one frozen dialog |  |
| Kept in both cases | Banned user watches the banner come online |  |

**Advisor's choice:** Hidden after either (D-31).
**Notes:** PRES-01 and FRND-01 tie presence to contacts and room members; XEP-0191 and RFC 6121 behave the same, so Phase 9 matches. Phase 4 must keep the dialog audience filterable. Settles the S-30 audience question in S-42.

### Q22. UI name of the user-to-user ban

| Option | Description | Selected |
|--------|-------------|----------|
| "Ban user" / "Unban user", list "Banned users" | Source verb; no explanation of effect |  |
| "Block" / "Unblock" | Departs from the source wording |  |
| "Ban user" with a confirmation listing the effect | Source verb; effect explained; guards a non-restorable action | ✓ |

**Advisor's choice:** "Ban user" with a confirmation listing the effect (D-32, D-35).
**Notes:** §2.3.5 and FRND-06 use "ban"; §4.5 modal pattern; 02-CONTEXT.md D-36 AlertDialog. Row button kept as [Unban] rather than "Unban user", to match the Appendix B "[Unban]" label; the Contacts page heading already gives context. Recorded as a label override.

**Revised after review:** Phase 6 D-07 to D-09 keep room bans in the Manage room dialog only. D-32 no longer assumes a room ban in the member menu; that menu holds no room action (D-39).

---

## Remove friend and ban: entry points and the other side's view

### Q23. Where a user can ban another user

| Option | Description | Selected |
|--------|-------------|----------|
| From friend surfaces only | Cannot ban a request spammer or a room member |  |
| Friend surfaces plus incoming request and room member menu | Covers both reviewer scenarios |  |
| Those plus "Ban by username" on Banned users | Any user, any contact path | ✓ |

**Advisor's choice:** All of these: the "⋯" menu of a CONTACTS row, Friends and Incoming request rows on the Contacts page, "Ban by username", and "Ban user" in the room member menu (D-14, D-33).
**Notes:** §2.3.5 does not limit bans to friends; FRND-06. Two overrides inside the pick: the dialog right panel is not a ban place, to stay coherent with Q13 (no actions in the dialog panel); the incoming request button is labelled [Ban user] instead of [Decline and ban], because the ban deletes the request anyway and one label is enough. The sidebar "⋯" menu also gives ROADMAP SC2 its literal "removes a friend from it [the sidebar contacts list]".

**Revised after review:** the room member menu is the one this phase builds (D-39), not a Phase 6 placement.

### Q24. What the removed friend sees

| Option | Description | Selected |
|--------|-------------|----------|
| Nothing announced; row leaves live; neutral notice | Built on decided events and derived can_post | ✓ |
| Notice "bob removed you from friends" | Needs a stored actor (K035) |  |
| No live change | Composer fails on send |  |

**Advisor's choice:** Nothing announced (D-37).
**Notes:** S-03 events, S-40 derived frozen state, AGENTS.md K035. The dialog moves to PAST DIALOGS (Q9), which closes the reopen gap the advisor noted.

---

## Revisions after review without a question above

- D-12: **Revised after review:** the events reference pointed to D-35; it now points to D-38.
- D-38: **Revised after review:** `friendship.created` carries the partner's current presence status, because presence events carry only changes and a new friend's glyph had no source. The event list also names Phase 6's `invitation.deleted` sent by the ban.
- D-39: **Revised after review:** new decision. Phase 6 leaves the right-panel member menu to this phase.
- S-21 assumption: **Revised after review:** Decline, Cancel request and Unban delete a row without confirmation, so the line names that exemption from 02-CONTEXT.md D-36.

## Revised in cross-phase reconcile

- D-05: **Revised in cross-phase reconcile:** Phase 6 owns the username lookup (`06-CONTEXT.md` D-25, D-26). There is no lookup endpoint; the friend-request route resolves the username through the shared Phase 6 service helper, and an unknown name answers 404 'No user named "bob"'.
- D-34: **Revised in cross-phase reconcile:** the same Phase 6 helper and 404 serve "Ban by username".
- D-10: **Revised in cross-phase reconcile:** Phase 4 owns the presence marker (`04-CONTEXT.md` D-11). Friends rows on the Contacts page use it, suffix included ("◐ bob (AFK)").
- D-13: **Revised in cross-phase reconcile:** CONTACTS rows reuse the Phase 4 glyph and its screen-reader status word but keep no visible "(AFK)" or "(offline)" suffix. Appendix B draws these rows as "◐ Bob" and "○ Carol (2)", and the source document wins over the Phase 4 note that Phase 7 reuses the whole marker. A combined form such as "○ carol (offline) (2)" was considered and rejected: it is not in the wireframe and puts two parenthesised values side by side.
- D-19: **Revised in cross-phase reconcile:** the dialog header uses the Phase 4 marker, suffix included, while the pair are friends.
- D-20: **Revised in cross-phase reconcile:** the partner row in the dialog panel uses the Phase 4 marker, suffix included, as the room panel does, while the pair are friends.
- D-26: **Revised in cross-phase reconcile:** Phase 3 edits in the composer with an "Editing message ×" chip (`03-CONTEXT.md` D-16), so the freeze cancels that edit instead of closing an edit box.
- D-35: unchanged. Phase 2 D-36 confirms actions that delete data or cut access and exempts only session logout and sign out. This phase keeps Accept, Decline, Cancel request and Unban without confirmation, as Phase 6 D-20 does for invitation decline, and records the reading in its S-21 line. Phase 2 D-36 should name the exemption.
- Specifics: **Revised in cross-phase reconcile:** the row examples state where the status suffix shows and where it does not.
- D-38: **Revised in cross-phase reconcile:** every event now names its payload key (`friend_request`, `friendship`, `user_ban`), as `02-CONTEXT.md` D-01 requires. `friend_request.deleted` and `friendship.deleted` keep id-only payloads and say so as an intended exception to `02-CONTEXT.md` D-03, the same way `03-CONTEXT.md` D-35 and `08-CONTEXT.md` D-14 do.
- D-24: **Revised in cross-phase reconcile:** Phase 3 gives every message row one "⋯" button and hides unusable items (`03-CONTEXT.md` D-21, D-22). In a read-only dialog no item is left, so the button is not rendered rather than opening an empty menu.
- D-26: **Revised in cross-phase reconcile:** the live freeze removes the "⋯" button together with the menu items, as D-24 now states.
- D-13: unchanged after a second check. Appendix B draws CONTACTS rows without a status suffix ("◐ Bob", "○ Carol (2)") and member rows with it ("◐ Carol (AFK)"). `04-CONTEXT.md` D-11 should name this compact form of its marker; that edit belongs to Phase 4.
- The aligned lines for S-17, S-18, S-24, S-26, S-31 and S-45 were rechecked against the owner files: they now cite Phase 2 D-42 and D-43, Phase 3 D-35 and D-36, and Phase 8 D-36, the `message.deleted` payload includes `author_id`, and the withdrawn Phase 4 D-26 is no longer cited.
- "Assumed from phases discussed in parallel" became "Aligned with phases discussed in parallel", one line per decision of the owner phase, each checked against the owner's context file.
- D-05: **Revised in cross-phase reconcile:** `06-CONTEXT.md` D-27 no longer says friend requests reuse "You cannot invite this user", so the sentence that replaced that note now only says invitations keep their own text.
- D-38: **Revised in cross-phase reconcile:** `02-CONTEXT.md` D-48 makes every `*.deleted` event carry only its identifying ids under the resource key. `user_ban.deleted` now carries `{"user_ban": {"banned_id"}}` instead of the full ban; `friend_request.deleted` and `friendship.deleted` already matched. The last D-38 line no longer calls these payloads an exception to D-03; it cites the removal-event rule of D-03 and D-48.
- S-04 and S-21 aligned lines: **Revised in cross-phase reconcile:** they now cite `02-CONTEXT.md` D-48 and D-49 (removal events, client-message union) and D-50, which names Accept, Decline, Cancel request and Unban as acting without confirmation. The note that Phase 2 D-36 should name the exemption is dropped.
- Phase 9 aligned line added: `09-CONTEXT.md` D-11 and D-22 push roster changes after commit from the accept, remove friend and ban services.

## Added in cross-phase reconcile

- D-40: two-part friend and ban services. Phase 9 needs a hook point for its roster push in accept, remove friend and ban (`09-CONTEXT.md` D-22), and the Phase 8 seed creates the demo request inside its one transaction (`08-CONTEXT.md` D-16, D-17, D-22). Options: (a) each service commits itself and publishes after; (b) a write step that flushes in the caller's transaction and returns its after-commit work, as `02-CONTEXT.md` D-51 does for room create and join. Chosen: (b), for request create, accept, remove friend and ban. It gives Phase 9 one place for the push and lets the seed reuse the write step without a second commit. Decline, cancel and unban need neither and stay plain.

## Claude's Discretion

- Endpoint paths and verbs; combined or separate list endpoints for the Contacts page.
- Policy function names.
- Clamping long request text in rows.
- Row order inside the Contacts page lists.
- How the client syncs the sidebar, Contacts page and open dialog from events.
- Indexes for ban and friendship lookups, EXPLAIN-checked.

## Deferred Ideas

- Messaging or message requests from non-friends (excluded by FRND-09).
- Muting a banned user's messages in shared rooms.
- Request cooldown or request history.
- Contact nicknames, groups, favourites, suggestions, mutual friends.
- Read receipts in dialogs.
- XMPP roster and blocking mapping (Phase 9); dialog bridge to Jabber (Phase 10).
