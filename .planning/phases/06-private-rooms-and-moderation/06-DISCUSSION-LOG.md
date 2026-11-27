# Phase 6: Private Rooms and Moderation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 6-Private Rooms and Moderation
**Areas discussed:** Admin and owner powers, Member menus and the Manage room dialog, Ban removal and unban, Private Rooms entry and invitations, Finding a user by username, Lost-access notice per cause, Room settings and deletion
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Admin and owner powers

### Q1. Can a non-owner admin ban or remove another non-owner admin?

| Option | Description | Selected |
|--------|-------------|----------|
| Owner only | Only the owner bans or removes an admin. A non-owner admin sees only [Remove admin] on other admin rows. | ✓ |
| Any admin | Any admin bans or removes any non-owner admin; [Ban] on admin rows for all admins. |  |
| Two steps for all | Admin rows never show [Ban]; everyone demotes first, then bans. |  |

**Advisor's choice:** Owner only (D-01, D-02).
**Notes:** requirements-v4 §2.4.7 gives admins "ban members" and "remove members" and gives only the owner "remove any admin"; that clause adds something only if plain admins cannot. The Appendix B row "dave Admin [Remove admin] [Ban]" can only be the owner's view. PITFALLS Pitfall 9 recommends the same. Demote-then-ban stays open, because both steps are listed admin powers. The source is silent on this business rule (K017). Revised after review: the confirm-if-wrong clause is removed from D-02; the decision states its basis in the source and stays locked.

### Q2. What does "The owner may remove any admin" mean in the UI?

| Option | Description | Selected |
|--------|-------------|----------|
| [Ban] on the admin row | Owner sees exactly [Remove admin] [Ban]; the ban deletes the membership row and its role. | ✓ |
| Demotion only | Same [Remove admin] that admins have. |  |
| Three actions | Owner gets [Remove admin] [Ban] [Remove from room] on admin rows. |  |

**Advisor's choice:** [Ban] on the admin row removes the admin from the room (D-01, D-02).
**Notes:** §2.4.8 and S-10: removal by an admin is a ban, so "remove" and "ban" write the same row. Demotion-only repeats the admin list. A third button repeats [Ban] and is not in the wireframe.

### Q3. Which tabs does a non-owner admin see, and can a plain member open Manage room?

| Option | Description | Selected |
|--------|-------------|----------|
| Settings owner-only, hidden | Admins see Members, Admins, Banned users, Invitations; plain members have no [Manage room]. | ✓ |
| Settings read-only for admins | Inputs disabled; Save and Delete owner-only. |  |
| Admins edit settings | Only Delete stays owner-only. |  |
| Members open the dialog | Read-only Members tab and the Invitations tab for members. |  |

**Advisor's choice:** Settings owner-only and hidden; [Manage room] for owner and admins only (D-05).
**Notes:** REQUIREMENTS ROOM-08 and ROOM-09 name only the owner; §2.4.7 gives admins no settings power. UI-07 is met in full for the owner. Members invite through [Invite user] (S-38). Refusal texts added by the advisor's judgment (D-03, D-05).

### Q4. What happens when an admin loses rights while their dialog is open?

| Option | Description | Selected |
|--------|-------------|----------|
| Live close with a notice | Event closes the dialog and shows a short notice; ban and removal reuse the revocation path; 403 stays as backstop. | advisor's pick, overridden |
| Dialog stays, tabs replaced | Event replaces the dialog's tabs with "You are no longer an admin of #engineering-room." and only [X]; ban and removal reuse the revocation path; 403 stays as backstop. | ✓ |
| Drop to member view | Moderation tabs vanish, dialog stays. |  |
| Nothing until next action | Next action gets 403, then the dialog reloads. |  |

**Advisor's choice:** Live update through `member.updated`, with one change: the dialog stays open and its tabs give way to "You are no longer an admin of #engineering-room." with only [X] (D-04, D-06).
**Notes:** Override of the notice placement. The advisor said "close and show a short notice" but named no place for it. No toast exists, and toasts were rejected in Q15 and Q22. Putting the line in the dialog the user is looking at needs no new primitive. Ban, removal and room delete follow Phase 2 D-38 (S-03, MOD-09). `member.updated` is also needed so the right-panel Admins list follows Make admin and Remove admin live; named by Phase 2 D-01 (resource plus past tense).

### Added by the advisor: do Make admin, Remove admin and Unban confirm?

| Option | Description | Selected |
|--------|-------------|----------|
| No confirmation | They act at once inside the Manage room modal. | ✓ |
| Confirm each | AlertDialog for every role change and unban. | |

**Advisor's choice:** No confirmation (D-04, D-16).
**Notes:** Not raised in ANALYSIS; decided from Phase 2 D-36, which confirms only actions that delete data or cut access. These three do neither, and each undoes in one click. §4.5 "manage admins ... through modal dialogs" is met by the Manage room dialog itself.

---

## Member menus and the Manage room dialog

### Q5. Does the right-panel member list repeat the moderation actions?

| Option | Description | Selected |
|--------|-------------|----------|
| Manage room only | No moderation menu on right-panel names in this phase; Phase 7 adds its own entry. | ✓ |
| Repeat in a menu | Right-panel row menu with the same actions and modals. |  |
| Single "Manage…" item | Opens the dialog focused on that member. |  |

**Advisor's choice:** Manage room only (D-07).
**Notes:** Appendix B puts every member action in the Members table, reached from [Manage room]; §4.5 and UI-07 are met. A second copy doubles the role-gated surface (K010) and puts room ban beside the later user ban. Seam S-37. Revised after review: D-07 now states which menu serves each §4.5 action ([Manage room] and the dialog's tab bar; the message menu for delete messages), since the earlier note only asserted that §4.5 was met.

### Q6. How does a user open the member menu on a right-panel row?

| Option | Description | Selected |
|--------|-------------|----------|
| Click on the username | Radix DropdownMenu, opens by keyboard too. | ✓ |
| Hover "⋮" button | Appears on hover or focus. |  |
| Right-click | Radix ContextMenu with a click fallback. |  |

**Advisor's choice:** Click on the username (D-08).
**Notes:** Best practice: Radix DropdownMenu Trigger opens on Enter, Space and ArrowDown (radix-ui.com docs); ContextMenu documents no keyboard open; hover-only buttons fail on touch and in click-through. Same primitive as Profile ▼ (Phase 2 D-21). Phase 6 builds no menu; this fixes the trigger for Phase 7 (S-37).

### Q7. Where do Phase 7's friend-request and user-ban items go, and how are the two bans kept apart?

| Option | Description | Selected |
|--------|-------------|----------|
| Separate surfaces | Member menu holds user-level items only; room ban stays in Manage room with bare [Ban]; room-ban titles name the room. | ✓ |
| One grouped menu | User items, separator, then "Ban from room" and "Remove from room". |  |
| Bare [Ban] everywhere | Phase 7 labels its user ban differently. |  |

**Advisor's choice:** Separate surfaces with room-naming titles (D-08, D-09).
**Notes:** Source names both actions "ban" (§2.3.5, §2.4.8), so separation comes from place and title, not synonyms. Phase 2 D-36 already makes titles name the object: "Ban bob from #engineering-room?". Seam S-37.

### Q8. How does the Members tab search work for up to 1000 members?

| Option | Description | Selected |
|--------|-------------|----------|
| Client filter over the right-panel list | Same bounded members query and cache, substring match, virtualised table. | ✓ |
| Server search with paging | Separate paged endpoint in the tab. |  |
| Client prefix filter, no virtualisation | 1000 rows in the DOM. |  |

**Advisor's choice:** Client filter over the right-panel list (D-11).
**Notes:** Phase 2 D-30 fixes one bounded members endpoint (about 1000 rows) patched live; reusing it keeps one source of truth (K009, K035). react-virtuoso is pinned. TableVirtuoso props are unverified and left to research.
**Revised in cross-phase reconcile:** D-11 pointed at the right-panel order, which re-sorts live (`04-CONTEXT.md` D-13). Phase 4 owns S-64 and D-14 there freezes the Members tab order while it is open, so a row cannot move under a [Ban] or [Remove from room] click. D-11 now follows D-14: sort on open and on search, update rows in place, append joined members at the end.

### Q9. What does the room see after an admin deletes someone else's message?

| Option | Description | Selected |
|--------|-------------|----------|
| Same as author deletion | One route and event, room-only policy branch; title "Delete bob's message?"; nothing names the admin. | ✓ |
| "Deleted by an admin" placeholder | Tombstone with the deleter. |  |
| No trace | Disappears; modal names the author. |  |

**Advisor's choice:** Same as author deletion, with the author-naming title (D-13).
**Notes:** §2.5.5 lets room admins delete; nothing asks for attribution. The MSG-03 reply note is Phase 3's rendering (S-24). One path (K010). Title follows Phase 2 D-36.

---

## Ban, removal and unban

### Q10. Do [Ban] and [Remove from room] differ in effect?

| Option | Description | Selected |
|--------|-------------|----------|
| Same effect, different texts | One service function; both delete membership and write a ban row; only confirmation text differs. | ✓ |
| Same effect, marked rows | Banned users tab marks "Removed" or "Banned". |  |
| Same effect, one button in the menu | Menu shows one, tab keeps both. |  |

**Advisor's choice:** Same effect, one service function (D-14).
**Notes:** §2.4.8 and MOD-05: removal is a ban; the wireframe draws both buttons. A stored kind column would reopen settled S-10. Addition from Q23: the button's cause rides only in `membership.revoked` so the notice can say "removed" or "banned"; nothing stores it.

### Q11. Can an admin ban a user who is not a current member?

| Option | Description | Selected |
|--------|-------------|----------|
| Members only | No add field in the Banned users tab; non-member target refused. | ✓ |
| Ban by username | Add field reusing the lookup. |  |
| Former members only | Needs membership history. |  |

**Advisor's choice:** Members only; a non-member target answers 404 "bob is not a member of this room" (D-15).
**Notes:** MOD-06 and §2.4.7 say "ban members"; the wireframe tab has no input. The advisor allowed "404 or 409"; 404 is chosen because the missing thing is the membership (rule file Errors).

### Q12. What does [Unban] give back?

| Option | Description | Selected |
|--------|-------------|----------|
| Lifts the block only | Public: rejoin from catalog. Private: needs a new invitation. | ✓ |
| Restores membership | User is back at once. |  |
| Private rooms get an auto-invitation | Unban creates a pending invitation. |  |

**Advisor's choice:** Lifts the block only (D-16).
**Notes:** §2.4.8 "cannot rejoin ... unless removed from the ban list" makes rejoining the user's act; §2.4.4 private rooms only by invitation. One rule for both room types.

### Q13. How does the Banned users tab order and format rows?

| Option | Description | Selected |
|--------|-------------|----------|
| Oldest first, "YYYY-MM-DD HH:mm" | Ban time ascending, 24-hour browser time, null banned_by as "deleted user". | ✓ |
| Newest first, same format | Recent bans on top. |  |
| Alphabetical | By username. |  |
| Newest first, relative time | "2 hours ago" with hover. |  |

**Advisor's choice:** Oldest first, "YYYY-MM-DD HH:mm" (D-17).
**Notes:** Appendix B sample lists mike 13:25 above eve 13:40: ascending time, not alphabetical. Phase 2 D-35 sets 24-hour browser time. "deleted user" from PROJECT.md Key Decisions. Page size 50 with [Load more] and the empty text "No banned users" added by judgment, matching Phase 2 D-14. Revised after review: the open point on live updates is decided in D-17. The tab refetches on open and after the viewer's own action, because `chat:{id}` reaches every member and the ban list is for admins only.

---

## Private Rooms entry and invitations

### Q14. What does the "Private Rooms" entry open, and where do pending invitations show?

| Option | Description | Selected |
|--------|-------------|----------|
| Private Rooms page with an inbox | `/private-rooms` lists private rooms and "Pending invitations"; menu shows "Private Rooms (n)". | ✓ |
| Sidebar "Invitations (n)" section | Inline Accept and Decline in the sidebar. |  |
| Badges in menu and sidebar | Inbox on the page. |  |

**Advisor's choice:** Private Rooms page with an inbox and a count on the menu entry (D-18, D-19, D-20).
**Notes:** Phase 2 D-20 and D-22 make menu entries open routed pages and reserve `/private-rooms`; D-28 reserves the sidebar "(n)" for unread counts. FEATURES Open Point 6 asks for an inbox. Seam S-39.

### Q15. How does a new invitation reach an online invitee?

| Option | Description | Selected |
|--------|-------------|----------|
| Event plus toast | Inbox, badge and a toast. |  |
| Event, no toast | `invitation.created` and `invitation.deleted` on `user:{id}` patch the cache in every tab. | ✓ |
| No live event | Shows on next load. |  |

**Advisor's choice:** Event, no toast (D-21).
**Notes:** Phase 2 D-01, D-03 and the `user:{id}` topic already exist; §3.5 asks for multi-tab consistency. No toast primitive exists and none is required. Seam S-39. Revised after review: the events no longer carry an invitation `id`; they key on `(chat_id, invitee_id)`, because the settled S-38 table has no `id` column.

### Q16. How long does an invitation live, and what does the inviter see?

| Option | Description | Selected |
|--------|-------------|----------|
| No expiry, pending list with Cancel | Invitations tab lists pending rows with [Cancel]. |  |
| No expiry, wireframe field only | Accept or decline deletes the row; inviter not told; no list. | ✓ |
| Expiry after a fixed time | Pending and declined states. |  |

**Advisor's choice:** No expiry, wireframe field only (D-22).
**Notes:** §2.4.9 and the wireframe Invitations tab hold only the field; the settled S-38 table has no status column. Expiry and states add stored state no requirement uses (K035, K006). Seam S-39.

### Q17. Which invites are refused, and with what message?

| Option | Description | Selected |
|--------|-------------|----------|
| Specific refusals | 404 unknown, 409 member or duplicate, 403 banned; accept rechecks through policy. | ✓ |
| Idempotent duplicate | Duplicate succeeds silently. |  |
| Admin invite unbans | Side-effect unban for admins. |  |

**Advisor's choice:** Specific refusals (D-23), with two changes to the advisor's pick.
**Notes:** Rule file Errors: 403 policy, 409 duplicate from a unique key, 404 missing. Override 1: the pick said "a room ban deletes the user's pending invitation in the ban transaction". Under Q11 only members are banned, and a member never holds a pending invitation, so that step could never run; it is dropped. Accept still asks policy. Override 2: the unknown-user text is Q20's 'No user named "bob"', not "User not found", so one text serves both. The success line "Invitation sent to bob." is added by judgment. Seam S-39.

### Q18. What does [Invite user] do on a public room?

| Option | Description | Selected |
|--------|-------------|----------|
| Hidden on public rooms | Shown to every member of a private room; opens the shared invite form; Invitations tab explains on public rooms. | ✓ |
| Shown but disabled | Hint "Public rooms are joined from the catalog". |  |
| Shown, refused on submit | Server error after typing. |  |

**Advisor's choice:** Hidden on public rooms (D-24).
**Notes:** S-38: invitations apply to private rooms only (§2.4.4, §2.4.9). Disabled buttons lose focus and hints for keyboard users (MDN "disabled"). Follows Phase 2 D-37 hide-and-explain. The server also refuses with 403. Seam S-39. Revised after review: D-24 now records that hiding the button departs from Appendix B, which shows [Invite user] and the Invitations field on the public #engineering-room.

---

## Finding a user by username

### Q19. Exact match or suggestions?

| Option | Description | Selected |
|--------|-------------|----------|
| Exact match, case-insensitive | Lowercased as at registration; resolved on submit; no search endpoint. | ✓ |
| Prefix autocomplete over all users | After 2+ characters, 10 suggestions. |  |
| Scoped autocomplete | Shared rooms and friends only. |  |

**Advisor's choice:** Exact match (D-25).
**Notes:** Wireframe "Invite by username [____] [Send invite]"; ROOM-06 and FRND-02 say "by username". Reuses `USERNAME_PATTERN` and the Phase 1 D-07 lowercasing; adds only `get_by_username`. Seam S-61. Revised after review: D-25 now says there is no standalone lookup endpoint. Each action route resolves the username on the server, and one service helper gives the shared 404, so Phase 7 knows what to call.

### Q20. What does an unknown username show, and may it reveal that an account exists?

| Option | Description | Selected |
|--------|-------------|----------|
| Say it plainly | 404 'No user named "bob"'. | ✓ |
| Always "Invitation sent" | As the email reset flow does. |  |
| One generic refusal | "Cannot invite this user" for every failure. |  |

**Advisor's choice:** Say it plainly (D-26).
**Notes:** Usernames are public: member lists show them and registration refuses a taken one (Phase 1 D-07). The Phase 1 non-disclosure rule protects private emails. 404 fits the rule file. OWASP enumeration guidance targets login secrets, not public handles. Seam S-61.

### Q21. What does the inviter see when the invitee has banned them?

| Option | Description | Selected |
|--------|-------------|----------|
| Generic 403 | "You cannot invite this user"; the ban stays hidden. | ✓ |
| Explicit | "This user has blocked you". |  |
| Fake success | Invite silently dropped. |  |

**Advisor's choice:** Generic 403 (D-27).
**Notes:** §2.3.5 and FRND-06 bar contact but do not ask to tell the banned user. 403 is the policy refusal of the rule file. Phase 7 adds the branch. Seam S-61. Revised after review: D-27 no longer sets the friend-request text, which belongs to Phase 7 (FRND-06).

---

## Lost-access notice per cause

### Q22. Where does the notice appear?

| Option | Description | Selected |
|--------|-------------|----------|
| Inline on the catalog landing | Top of the Public Rooms catalog, status role, stays until navigation. | ✓ |
| AlertDialog with [OK] | Modal over the catalog. |  |
| Self-dismissing toast | Banner for a few seconds. |  |
| Placeholder in the message area | Chat stays mounted. |  |

**Advisor's choice:** Inline on the catalog landing (D-28).
**Notes:** Phase 2 D-38 already lands the tab on the catalog with a short notice; an inline line cannot vanish before a reviewer looks; `frontend/src/pages/LoginPage.tsx` shows the same pattern. Seam S-59.

### Q23. What wording per cause, and does it name the admin?

| Option | Description | Selected |
|--------|-------------|----------|
| Name the cause | "You were removed from …", "You were banned from …", "… was deleted by its owner." | ✓ |
| Name the admin | "dave banned you from …" |  |
| One text for all | "You no longer have access to …" |  |

**Advisor's choice:** Name the cause, with the generic text only for a tab that missed the event (D-29).
**Notes:** §2.4.7 and MOD-07 show "Banned by" only to admins. "By its owner" stays true for Phase 8 account deletion. Phase 2 D-02 lets this phase add the cause to `membership.revoked`. "You deleted #engineering-room." for the owner's own tabs is added by judgment, so the deleting owner is not told the room was deleted "by its owner". Seam S-59. Revised after review: the missed-event text is Phase 2's "You no longer have access to this room" (Phase 2 D-38), unchanged. On that path the cause is unknown and the room may be gone from the chat list.

### Q24. Who sees the notice?

| Option | Description | Selected |
|--------|-------------|----------|
| Every open tab | Notice everywhere, room open or not. |  |
| Only tabs with the room open | Other tabs drop the sidebar entry silently. | ✓ |
| Every tab, stored for offline users | Shown once at next sign-in. |  |

**Advisor's choice:** Only tabs with the room open (D-30).
**Notes:** Phase 2 D-38 decides it. Stored notices add state no requirement asks for (§2.7 covers only unread; K035). Seam S-59.

---

## Room settings and deletion

### Q25. What happens to pending invitations when a private room goes public?

| Option | Description | Selected |
|--------|-------------|----------|
| Delete them in the switch | Same transaction; invitees get `invitation.deleted`. | ✓ |
| Keep them | Accept becomes a direct join. |  |
| Refuse the switch | 409 while invitations are pending. |  |

**Advisor's choice:** Delete them in the switch (D-32).
**Notes:** S-38: invitations exist only for private rooms. Invitees can join from the catalog, so nobody loses access. A late accept gets 404.

### Q26. How do name, description and visibility changes reach other users?

| Option | Description | Selected |
|--------|-------------|----------|
| Live and silent | `room.updated` on `chat:{id}` with the full room. | ✓ |
| Live with a notice | "Room renamed to …" to members. |  |
| Next load only | No event. |  |

**Advisor's choice:** Live and silent (D-33).
**Notes:** Phase 2 D-01, D-03 and `chat:{id}` topics; the catalog stays fetch-time (Phase 2 D-15) and a stale [Join] gets the D-11 refusal. Notices need a message kind the model lacks. [ Save changes ] saving all three fields with no confirmation is the advisor's judgment (D-31). Revised after review: the success line "Changes saved." under the form is fixed in D-31, no longer left to discretion.

### Q27. Where can the owner delete the room?

| Option | Description | Selected |
|--------|-------------|----------|
| Settings tab only | [ Delete room ] with an AlertDialog. | ✓ |
| Also a room menu item | Owner-only item in the right panel or header. |  |

**Advisor's choice:** Settings tab only (D-34).
**Notes:** Appendix B Settings tab places [ Delete room ]; §4.5 and UI-07 are met by the dialog. ROOM-08 limits it to the owner. The service is shared with Phase 8 (S-35). Confirmation text follows Phase 2 D-36.

---

---

## Owner role invariant

### Added after review: how is "the owner keeps admin rights" enforced in the database?

| Option | Description | Selected |
|--------|-------------|----------|
| Named DB constraint | The Phase 2 composite foreign key from `rooms` to `chat_members` gains the role, pinned to `admin`; D-03's 403 stays the user message. | ✓ |
| Policy check only | D-03's 403 alone. | |

**Advisor's choice:** Named DB constraint (D-35).
**Notes:** Revised after review: this was left to Claude's discretion and misquoted `02-CONTEXT.md` D-08. D-08 hands the DB-level enforcement to Phase 6, and the rule file ORM section and settled S-07 require invariants as DB constraints.

## Added in cross-phase reconcile

### Can the room-deletion service run inside a caller's transaction? [S-35]

Phase 8 deletes every owned room through this service inside its one account-deletion transaction (`08-CONTEXT.md` D-13, D-14). The service was described only as committing its own transaction and then doing after-commit work.

| Option | Description | Selected |
|--------|-------------|----------|
| Non-committing step plus after-commit work | The step deletes rows in the caller's transaction and returns blob keys, members to revoke and invitees to notify. The route commits once and runs the work; Phase 8 runs the step per room and the work once after its commit. | ✓ |
| One commit per room | Phase 8 calls the committing service N times. A failure midway leaves the account half deleted. | |
| Phase 8 deletes rooms itself | Duplicates the cascade and the after-commit work (K010). | |

**Advisor's choice:** Non-committing step plus after-commit work (D-36).
**Notes:** Matches the rule that a service commits once and then publishes to the hub. Account deletion stays atomic. Phase 9 already expects an after-commit hook for the MUC destroy (`09-CONTEXT.md` D-23). The startup reconcile still covers blobs left by a crash after commit.

### Decisions revised to match the other phases' current files

- D-04: Revised in cross-phase reconcile: `member.updated` now states its shape, the member row under the key `member` with `role` of `owner`, `admin` or `member`, as `02-CONTEXT.md` D-42 and D-48 set for member events.
- D-14: Revised in cross-phase reconcile: names the Phase 9 MUC outcast as part of the ban's after-commit work (`09-CONTEXT.md` D-27).
- D-16: Revised in cross-phase reconcile: unban commits, then runs after-commit work where Phase 9 clears the MUC outcast (`09-CONTEXT.md` D-27). Phase 9 listed unban as the one service with no stated hook. Still no hub event, as D-17 keeps the ban list off `chat:{id}`.
- D-20: Revised in cross-phase reconcile: accept runs the Phase 2 join write step and its after-commit work (`02-CONTEXT.md` D-51), so subscription, `member.joined` and the starting read cursor come from one join path (K010).
- D-21: Revised in cross-phase reconcile: `invitation.created` nests the invitation under `invitation` and carries the Phase 2 room object (`02-CONTEXT.md` D-42, "one room object everywhere") plus `inviter_id` beside `inviter` (K032), in place of `chat {id, name}`. `invitation.deleted` is `invitation {chat_id}` per `02-CONTEXT.md` D-48. Phase 7's user ban and Phase 8's account deletion also send it (`07-CONTEXT.md` D-28, `08-CONTEXT.md` D-36).
- D-27: Revised in cross-phase reconcile: notes that Phase 7's ban deletes pending invitations from the banned user to the banner (`07-CONTEXT.md` D-28, D-29).
- D-29: Revised in cross-phase reconcile: `cause` sits inside the `membership` object of `membership.revoked`, per `02-CONTEXT.md` D-48.
- D-33: Revised in cross-phase reconcile: `room.updated` is sent after commit with the room under the key `room` (`02-CONTEXT.md` D-42); Phase 9 adds its MUC title, create and destroy step to the same after-commit work (`09-CONTEXT.md` D-23).
- Aligned lines: Revised in cross-phase reconcile: Phase 2 now creates `room_bans` with its FK clauses (`02-CONTEXT.md` D-47), so the Phase 8 line and Claude's Discretion no longer hedge on it; Phase 3 `message.deleted` carries `author_id` (`03-CONTEXT.md` D-35); Phase 2 D-42, D-48, D-49, D-50 and D-51 and Phase 9 D-23, D-27 are recorded.
- D-16: Revised in cross-phase reconcile: "deletes the `room_bans` row and nothing else" read as "no after-commit work" to Phase 9 (`09-CONTEXT.md` D-27). It now reads "deletes only the `room_bans` row in its transaction", beside the after-commit step where Phase 9 clears the MUC outcast.
- Aligned lines: Revised in cross-phase reconcile: the Phase 3 `message.deleted` line now says `author_id` is null for a deleted account (`03-CONTEXT.md` D-35).

## Claude's Discretion

- Route paths, and whether [Ban] and [Remove from room] share one route.
- Locking for join, accept, ban and role-change races (PITFALLS Pitfall 9).
- Which Phase 6 migration creates `room_invitations`; `room_bans` comes from Phase 2 (`02-CONTEXT.md` D-47).
- react-virtuoso table props; styling of the demotion line and the catalog notice.

## Deferred Ideas

- Pending-invitations list with [Cancel]; username autocomplete; ban by username for non-members.
- Toasts or stored notifications; system lines in the timeline for moderation events.
- A second delete-room entry; ownership transfer; ban reasons, timed bans, muting, audit log; invitation links.
