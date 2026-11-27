# Cross-phase seam map (phases 2-10)

A seam is a decision area that more than one phase touches. Each seam has one owner phase. Decisions in the phase context files carry seam ids in brackets, for example [S-19]. This file is the legend for those ids.

The map was made on 2026-11-27, before phases 2 to 10 were discussed in parallel. "open" and "settled" give the status at that time. Every open seam has since been decided in its owner's context file. The "Decided in" line names the decisions the owner reported first. Later alignment passes added decisions, so the owner's context file is the authority.

Seams: 64 (48 open and 16 settled at mapping time). No seam forced one discussion to wait for another.

## Phase 2: Realtime Room Chat

### S-01 Unified chat data model (rooms and dialogs) [settled]

One table family every message feature builds on; Phase 2 creates the room side, later phases add columns/rows, never parallel tables (K010). Where room ownership is stored is decided in S-09, not here.

- Requirements: ROOM-01, MSG-02, MSG-06, MOD-01, NOTF-01
- Settled value: chats(id, kind room|dm, last_seq); rooms(chat_id PK, name unique, description, visibility; ownership storage per S-09); chat_members((chat_id,user_id) PK, role, joined_at, last_read_seq); dm_pairs(user_low,user_high) unique -> chat_id; messages((chat_id,seq) unique, author_id nullable ON DELETE SET NULL, text, created_at, edited_at); one message route family serves rooms and dialogs; policy differs only in the moderation branch.
- Source: .planning/research/ARCHITECTURE.md Pattern 6 and Data Model Sketch; requirements-v4.txt 2.5.1
- Built on by: Phase 3 (reply/edit/delete/history operate on chat_id + seq); Phase 4 (unread on chat_members.last_read_seq; presence audience = chats a user belongs to); Phase 5 (attachments keyed by chat_id, access by membership); Phase 6 (roles in chat_members.role; rooms row holds visibility; room_bans and room_invitations); Phase 7 (dialog = chat kind dm with two members and a dm_pairs row); Phase 8 (account deletion cascade runs over these tables); Phase 9 (public rooms are the source list for MUC)

### S-02 Per-chat seq cursor, keyset history and reconnect resync [settled]

Transport half is S-03, envelope half S-04. The .claude/CLAUDE.md line 'keyset pagination on a bigint identity id' is superseded by the rule file (PROJECT.md Key Decision: the rule file wins); no phase follows it.

- Requirements: MSG-06, MSG-07, MSG-08, MSG-10, NOTF-01, PERF-04
- Settled value: seq allocated by UPDATE chats SET last_seq=last_seq+1 RETURNING under the chat row lock; unique (chat_id, seq); history GET ?before_seq&limit (keyset, never OFFSET); resync GET ?after_seq=<last_seen> for open chats plus chat-list refresh; no server replay buffer; client_msg_id echoed for optimistic reconciliation; publish only after commit.
- Source: .claude/rules/fastapi-service-architecture.md Responses and pagination (keyset on (chat_id, seq) with before_seq/after_seq); .planning/research/ARCHITECTURE.md Patterns 2 and 5, Key Data Flows 1-3, Anti-Patterns 2, 3, 6; PROJECT.md Key Decision (rule file wins over research)
- Built on by: Phase 3 (infinite scroll pages with before_seq; edits/deletes made during a disconnect are not caught by after_seq and need their own catch-up, decided in Phase 3); Phase 4 (unread = seq > last_read_seq); Phase 7 (dialogs reuse the same cursor); Phase 8 (10k-message room and capacity checks exercise it); Phase 10 (bridge-injected messages must go through the same create path)

### S-03 Realtime transport: REST commands, WebSocket events, server-driven subscriptions [settled]

One WebSocket per tab; mutations are REST; the hub is updated after commit in the same service function that changes membership or sessions.

- Requirements: MSG-09, SESS-02, MOD-09
- Settled value: REST for commands, WS for server events plus a few client messages (activity, read); cookie auth and Origin check before accept; server subscribes each socket to user:{id} and chat:{id} from DB membership, clients never choose topics; hub.unsubscribe_user / hub.close_session after commit on leave, ban, removal, room delete, session logout; single uvicorn worker.
- Source: .planning/research/ARCHITECTURE.md Patterns 1, 4, 7 and Key Data Flows 5, 7; PROJECT.md Key Decision "One backend process with an in-process connection hub"; .claude/CLAUDE.md Web Stack Patterns (WebSocket auth); .claude/rules/fastapi-service-architecture.md Auth
- Built on by: Phase 3 (edit/delete/typing events ride the same sockets); Phase 4 (presence activity reports and per-connection tracking use these sockets); Phase 6 (ban/remove/room delete call hub unsubscribe (MOD-09)); Phase 7 (DM chats subscribed the same way; friend events on user:{id}); Phase 8 (account deletion closes the user's sockets; capacity check measures this path)

### S-04 WebSocket event envelope and event catalog [open]

Sources conflict: .claude/CLAUDE.md says a JSON envelope with a `type` field, ARCHITECTURE Pattern 1 sample uses {t, m}. Open: envelope shape, event naming, client->server message types, how WS types reach the generated TS types. Every later phase adds events in the Phase 2 convention. The shape of the client `activity` message follows the AFK detection mechanism decided in S-58 (Phase 4).

- Requirements: MSG-09, MSG-11, PRES-05, NOTF-03, MOD-09
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-01, D-02, D-03, D-04, D-05, D-07
- Built on by: Phase 3 (adds message.updated/deleted and typing in the Phase 2 convention); Phase 4 (adds presence, activity and read messages; activity shape per S-58); Phase 5 (message payload grows attachment fields); Phase 6 (adds membership.revoked, room.updated/deleted, invitation events); Phase 7 (adds friend request, friendship and user-ban events); Phase 8 (account deletion event)

### S-05 Reading of "Message queues on server" [open]

STATE.md Blockers names it open for Phase 2. No-broker part is fixed (PROJECT Key Decision, REQUIREMENTS Out of Scope). Research reading still to confirm: bounded asyncio.Queue per socket with a writer task, full queue closes the socket (1013) and the client resyncs; queue size.

- Requirements: MSG-09, PERF-01, PERF-02
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-06
- Built on by: Phase 4 (presence fan-out goes through the same per-socket queues); Phase 8 (capacity check observes slow-consumer drop and resync)

### S-06 Policy module as single access authority [settled]

Phases add branches to app/policy.py, never inline checks.

- Requirements: MOD-09, ATT-06, FRND-09, XMPP-04, PERF-05
- Settled value: Every access decision is a function in app/policy.py over membership, ban and friendship rows, asked by REST services, WebSocket subscription and file download alike; an inline permission check is a bug.
- Source: .claude/rules/fastapi-service-architecture.md layer table (app/policy.py) and Auth section; ARCHITECTURE.md Anti-Pattern 4, Key Data Flow 6
- Built on by: Phase 3 (edit/delete own message checks); Phase 5 (download re-checks can_read_chat each request); Phase 6 (admin/owner/ban branches); Phase 7 (DM can_post = friends and no ban either way; can_read stays true); Phase 9 (Jabber DM checks reuse the same friend/ban policy); Phase 10 (bridge passes messages through policy)

### S-07 Consistency constraints built in the phase that introduces them [settled]

Each phase ships its own DB-level invariants.

- Requirements: PERF-05, ROOM-07, MOD-01, MOD-05, ATT-06
- Settled value: Each phase ships its own DB-level invariants (membership PK, single owner, ban, file access) when it introduces them; Phase 8 adds concurrency tests only, no new model.
- Source: .planning/STATE.md Blockers/Concerns (Phases 2, 5, 6); .claude/rules/fastapi-service-architecture.md ORM ("An invariant ... is a DB constraint")
- Built on by: Phase 5 (file access constraint built with attachments); Phase 6 (ban, admin and owner invariants built with moderation); Phase 8 (PERF-05 only proves them under concurrency)

### S-08 3 KB message text limit [settled]

Verified.

- Requirements: MSG-01, MSG-04, ATT-04
- Settled value: UTF-8 byte length at most 3072 bytes, enforced in the schema and by CHECK (octet_length(body) <= 3072); a longer message is refused.
- Source: .claude/CLAUDE.md Web Stack Patterns (Message body); ARCHITECTURE.md Data Model Sketch (messages.text); REQUIREMENTS.md MSG-01
- Built on by: Phase 3 (edited text obeys the same limit); Phase 5 (attachment comment length follows S-33); Phase 7 (dialogs share the limit); Phase 10 (bridged Jabber messages above the limit must be refused or handled)

### S-09 Room roles, owner invariant and ownership source of truth [open]

Fixed by REQUIREMENTS ROOM-01, ROOM-07, MOD-01..03 and the rule file ORM section: roles owner/admin/member; creator becomes owner; exactly one owner per room enforced in the DB; owner is always an admin, cannot leave and cannot lose admin rights. Open (K035): ARCHITECTURE Data Model Sketch stores ownership twice (rooms.owner_id and chat_members.role='owner'; PITFALLS 9 adds rooms.owner_id NOT NULL) and no source names the source of truth. Phase 2 picks one: owner_id only with role admin|member, or role='owner' only with a partial unique index on (chat_id) WHERE role='owner'. No ownership transfer is not stated by any source and stays undecided.

- Requirements: ROOM-01, ROOM-07, MOD-01, MOD-02, MOD-03, PERF-05
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-08, D-37
- Built on by: Phase 4 (right panel lists Owner and Admins); Phase 6 (make/remove admin, owner protection read the chosen column); Phase 8 (owner account deletion deletes owned rooms; PERF-05 check)

### S-10 Room ban table and join refusal [settled]

Phase 2 enforces "join unless banned" (ROOM-04) before Phase 6 creates bans; which phase writes the migration is a planning detail, the shape is fixed.

- Requirements: ROOM-04, MOD-05, MOD-06, MOD-07, MOD-08
- Settled value: room_bans((chat_id,user_id) PK, banned_by, created_at); join checks it through policy; removal by an admin is a ban; Banned users tab shows who banned and when; user-to-user bans are a separate user_bans table.
- Source: ARCHITECTURE.md Data Model Sketch (room_bans, user_bans); requirements-v4.txt 2.4.8; REQUIREMENTS.md MOD-05..08
- Built on by: Phase 6 (ban, removal-as-ban, Banned users tab and unban write/read this table); Phase 7 (must stay separate from directed user_bans); Phase 9 (MUC join must refuse room-banned users if rooms are mirrored)

### S-11 Room name and description rules and rename [open]

ROOM-01 fixes uniqueness; Appendix B wireframe fixes display with a "#" prefix ("# engineering-room", "Manage Room: #engineering-room"). Open: case-insensitive uniqueness, name length and allowed characters, description length limit, rename collisions.

- Requirements: ROOM-01, ROOM-03, ROOM-09, XMPP-03
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-09, D-10
- Built on by: Phase 6 (Settings tab rename and description edit apply the same rules); Phase 8 (demo room names); Phase 9 (MUC JID: assume Phase 9 maps rooms independently of the name charset (stable id), reconcile)

### S-12 Private room behaviour before invitations exist [open]

Settled by requirements both phases read: Private is offered at creation (ROOM-01, Phase 2 SC2) and private rooms never appear in the catalog (ROOM-05, source 2.4.4). Open: how a private room behaves in Phase 2 before ROOM-06 invitations land in Phase 6 (for example owner-only until then), plus create-room field validation.

- Requirements: ROOM-01, ROOM-05, ROOM-06
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-11, D-12
- Built on by: Phase 6 (invitations build on the private rooms Phase 2 creates)

### S-13 Public room catalog contents and search [open]

Open: what search matches, member count definition, whether rooms the user is banned from are shown marked or hidden, wording of the join refusal, catalog as page or modal (see S-16).

- Requirements: ROOM-02, ROOM-03, ROOM-04, ROOM-05, ROOM-09, XMPP-03
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-13, D-14, D-15, D-16
- Built on by: Phase 6 (room switched to private leaves the catalog; join refusal for banned users); Phase 9 (MUC discovery should expose exactly the public catalog)

### S-14 History visible to new and rejoining members [open]

Source says members read room messages and lose them on lost access, but not whether a new or rejoining member sees messages from before joining.

- Requirements: ROOM-04, ROOM-07, MSG-08, ATT-06, MOD-09
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-17
- Built on by: Phase 4 (initial unread state on join); Phase 5 (whether pre-join attachments are viewable by current members); Phase 6 (invite accept and rejoin after unban follow the same rule)

### S-15 Main screen column layout [settled]

The source text says rooms and contacts on the right; the wireframe draws them left. PROJECT.md chose the wireframe.

- Requirements: UI-02, UI-03, UI-04
- Settled value: Top menu across the top (ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out); rooms and contacts list on the left; messages centre; composer bottom; room members/context panel on the right.
- Source: .planning/PROJECT.md Key Decisions ("Layout follows the wireframe"); REQUIREMENTS.md UI-02; requirements-v4.txt Appendix B
- Built on by: Phase 4 (right-panel presence (UI-04) sits in the column Phase 2 places); Phase 6 (Invite user / Manage room buttons live in the right panel); Phase 7 (contacts section lives in the left sidebar)

### S-16 Top menu bar, Public Rooms/Sessions/Profile surfaces, placeholder entries [open]

Labels and order fixed by the wireframe. Phase 2 owns the menu bar itself, what Public Rooms, Sessions and Profile open (page, modal, dropdown), Profile contents (Change password moved from the Phase 1 header), how an entry for a not-yet-built feature looks (disabled or placeholder), and where a site-admin entry slots in. What Private Rooms opens is owned by Phase 6 (S-39); what Contacts opens is owned by Phase 7 (S-63). Phase 2 assumes Phases 6 and 7 may give their entries their own surface.

- Requirements: UI-02, ROOM-02, SESS-02, AUTH-08, AUTH-10, XMPP-08, XMPP-09
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-20, D-21, D-22
- Built on by: Phase 6 (Private Rooms entry follows the menu convention; its content is S-39); Phase 7 (Contacts entry follows the menu convention; its content is S-63); Phase 8 (Delete account lives on the Profile page (Phase 8 SC1)); Phase 10 (site-admin-only entry for dashboard and federation stats)

### S-17 Left sidebar sections and accordion compaction [open]

Wireframe: Search box, ROOMS with collapsible Public/Private groups, CONTACTS, [Create room], counts in parentheses. Open: what compacts after entering a room (UI-03), what sidebar search filters, ordering.

- Requirements: UI-02, UI-03, NOTF-01, NOTF-02, FRND-01, ROOM-05
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-24, D-25, D-26, D-27, D-28
- Built on by: Phase 4 (unread badge slot next to room names); Phase 6 (Private Rooms group and pending-invitation surfacing); Phase 7 (CONTACTS section with presence and unread; clicking a contact opens the DM)

### S-18 Right panel and members list data shape (up to 1000 members) [open]

Panel structure is settled by Appendix B (Room info, visibility, Owner, Admins, Members (N), [Invite user] [Manage room]); UI-04 (Phase 4) fills owner/admins/presence. Member click actions are not in Phase 2: S-37 owns them. Order within groups is S-64 (Phase 4). The dialog variant of the panel is S-43 (Phase 7). Open for Phase 2: what the panel shows before Phase 4, the members data shape, whole list vs paged/virtualised. Must stay one batched query (K029/K032).

- Requirements: UI-02, UI-04, PERF-02, FRND-03, UI-07
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-29, D-30, D-31
- Built on by: Phase 4 (UI-04 adds visibility, owner, admins and presence markers); Phase 6 (Invite user and Manage room buttons; Members tab reuses member data); Phase 7 (friend request from the member list via S-37 menu); Phase 8 (PERF-02 1000-participant room exercises this list)

### S-19 Message composer behaviour [open]

Open: Enter vs Shift+Enter, how the 3 KB refusal shows (counter or error), disabled-state convention and wording. Edit in place vs in composer moved to S-26.

- Requirements: MSG-01, UI-02, UI-06, ATT-02, ATT-03, FRND-07
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-32, D-33, D-34
- Built on by: Phase 3 (reply and edit interactions attach to the composer); Phase 5 (UI-06 adds emoji picker, Attach, paste and drag-and-drop); Phase 7 (frozen dialog disables the composer with a notice)

### S-20 Message row rendering [open]

Settled by Appendix B: line "[HH:MM] Name: text", own messages labelled "You", reply header "X replied to Y" with a quoted line. Open: date separators, timezone, grouping, null-author rendering slot.

- Requirements: MSG-01, MSG-06, UI-08, MSG-03, MSG-04, ATT-09, AUTH-11
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-35
- Built on by: Phase 3 (adds edited mark, quoted reply, "message deleted" note, actions); Phase 5 (inline image and file card); Phase 7 (dialogs reuse the renderer); Phase 8 (author shown as "deleted user")

### S-21 Destructive action confirmation and modal convention [open]

Radix Dialog is the pinned primitive. Open: which actions ask for confirmation and how (leave room is the first, in Phase 2).

- Requirements: UI-07, ROOM-07, MSG-05, MOD-04, ROOM-08, FRND-05, FRND-06, AUTH-10
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-36, D-37
- Built on by: Phase 3 (delete message); Phase 6 (ban, remove, delete room modals); Phase 7 (remove friend, ban user); Phase 8 (delete account)

### S-22 Classic look and visual conventions [open]

UI-08. Open: density, palette, fonts, button and modal styling shared by every later screen.

- Requirements: UI-08, UI-07, UI-02
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-23
- Built on by: Phase 3 (message action styling); Phase 4 (badges and presence dots); Phase 5 (file cards and inline images); Phase 6 (Manage room dialog); Phase 7 (contacts and friend request dialogs); Phase 10 (admin dashboard screens)

### S-23 Sessions screen logout of selected sessions [open]

Mechanism settled (S-03 hub.close_session). Open: per-row vs multi-select vs "log out all others", confirmation, what the logged-out tab sees.

- Requirements: SESS-02, SESS-04, XMPP-01
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-07, D-39, D-40
- Built on by: Phase 8 (account deletion ends every session the same way); Phase 9 (whether Jabber connections appear on this screen or are cut by logout)

### S-36 Common lost-access behaviour [open]

Re-owned to Phase 2: leave (ROOM-07) is the first loss of room access and is listed with ban, removal and room delete as access-removing changes (ARCHITECTURE Pattern 4, rule file Auth). Mechanism settled in S-03. Open: the sidebar entry drops, the open chat closes, where the user lands, behaviour in the user's other tabs. Per-cause notice wording is S-59 (Phase 6).

- Requirements: ROOM-07, MOD-09, ROOM-08, ATT-07, AUTH-10
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-38
- Built on by: Phase 5 (uploader who left no longer sees files (ATT-07)); Phase 6 (removal, ban and room delete land the user the same way; wording in S-59); Phase 8 (members of rooms deleted by account deletion see the same behaviour)

### S-60 Chat open position and first load [open]

Split from S-29: Phase 2 SC4 already opens chats and shows missed messages. Open: where a chat opens (latest at bottom; jump to first unread is v2 MSG-14), what the first load shows, what happens on reconnect resync in the open chat.

- Requirements: UI-02, MSG-06, MSG-08, NOTF-03
- Decided in: `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` D-18, D-19
- Built on by: Phase 3 (scroll-up paging and autoscroll start from this position); Phase 4 (what counts as having read a chat when opening it); Phase 7 (dialogs open the same way)

## Phase 3: Message Actions and History

### S-24 Message deletion semantics and reply reference [open]

User-visible rule fixed (MSG-03, MSG-05, Phase 3 SC1-2: disappears for everyone, reply shows "message deleted"), but sources conflict on the shared model (ARCHITECTURE Pattern 5 reply_to_seq without FK vs PITFALLS 23 reply_to_id ON DELETE SET NULL); hard delete vs tombstone, unread effect and the event are undecided.

- Requirements: MSG-03, MSG-05, MOD-04, ATT-07
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-01, D-02, D-03, D-04, D-05, D-06, D-07, D-08, D-09, D-10, D-11
- Built on by: Phase 4 (unread count must agree on deleted messages); Phase 5 (attachment of a deleted message (see S-34)); Phase 6 (admin delete (MOD-04) reuses the same path and event); Phase 7 (delete in dialogs; blocked in frozen dialogs per S-41)

### S-25 Reply initiation and "Replying to" chip [open]

MSG-03 (Phase 3) needs a reply affordance; the cancellable chip is listed under UI-06 / Phase 5 SC5. Open: Phase 3 builds the chip and Phase 5 only places it, quote snippet length and author.

- Requirements: MSG-03, UI-06, MSG-02
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-12, D-13, D-14, D-15
- Built on by: Phase 5 (UI-06 completes the composer and must reuse, not rebuild, the chip); Phase 7 (same reply feature in dialogs)

### S-26 Message editing scope and interaction [open]

Open: edit in place vs in the composer (moved from S-19), time limit on edits, edited mark wording and placement, what is editable.

- Requirements: MSG-04, ATT-04, FRND-07
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-16, D-17, D-18, D-19, D-20
- Built on by: Phase 5 (whether an attachment comment is editable); Phase 7 (dialogs reuse editing; frozen dialogs block it per S-41)

### S-27 Message action menu [open]

Open: hover icons vs context menu, labels, placement.

- Requirements: MSG-03, MSG-04, MSG-05, MOD-04, UI-07
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-21, D-22, D-23
- Built on by: Phase 6 (admin "delete message" joins this menu, confirmed in a modal); Phase 7 (dialog messages use the same menu without admin items)

### S-28 Typing indicator [open]

User-chosen extra. Open: wording, placement, timeout, how many names shown.

- Requirements: MSG-11, MSG-02
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-24, D-25, D-26
- Built on by: Phase 7 (same indicator in dialogs)

### S-29 History scroll-up loading and new-messages affordance [open]

Narrowed: chat open position and first load moved to S-60 (Phase 2). Page size dropped as implementation detail (ARCHITECTURE Key Data Flow 3 limit=50). Open: loading indicator while paging up, "new messages below" pill, behaviour at the start of history.

- Requirements: MSG-07, UI-05
- Decided in: `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` D-27, D-28, D-29, D-31, D-32, D-33, D-34
- Built on by: Phase 4 (whether reading while scrolled up marks the chat read); Phase 7 (same scroll in dialogs)

## Phase 4: Presence and Unread Indicators

### S-30 Presence model, audience and markers [settled]

AFK detection mechanism removed from the settled value: sources disagree (S-58). Audience after unfriend or ban is decided by S-42.

- Requirements: PRES-01, PRES-02, PRES-03, PRES-04, PRES-05, UI-04, FRND-01
- Settled value: One WS per tab, aggregated per user: online if any tab active, AFK when connected but every tab idle over 60 s, offline when no socket (debounced about 1 s); how idle is detected is S-58; events only on derived change, to sockets subscribed to any chat the user belongs to (DM chats included), except as S-42 decides after unfriend or ban; REST snapshot on connect; markers ● online, ◐ AFK, ○ offline.
- Source: .planning/research/ARCHITECTURE.md Pattern 8 and Key Data Flow 4; .claude/CLAUDE.md Web Stack Patterns (Presence across tabs); requirements-v4.txt 2.2.2-2.2.3, section 5 Notes and Appendix B wireframe
- Built on by: Phase 6 (Manage room Members tab status column); Phase 7 (contacts presence; audience relies on the DM chat created at acceptance; S-42 may narrow it); Phase 8 (capacity check covers presence fan-out); Phase 9 (Jabber presence is a separate source unless S-51 decides otherwise)

### S-31 Unread indicator semantics and tab title count [open]

Settled: count in parentheses next to the name (Appendix B "general (3)", "Carol (2)"), own messages excluded and count capped (ARCHITECTURE Data Model Sketch), data on chat_members.last_read_seq, read event clears all tabs. Open: what "opens the chat" means (hidden tab, scrolled up), how the cap is shown (e.g. 99+), what the tab title sums, effect of edits/deletes.

- Requirements: NOTF-01, NOTF-02, NOTF-03, NOTF-04, PERF-03
- Decided in: `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` D-15, D-16, D-17, D-18, D-19, D-20, D-21, D-22, D-23, D-24, D-25, D-26
- Built on by: Phase 5 (attachment-only messages count as unread); Phase 6 (invite accept initial state; unread dropped on lost access); Phase 7 (contact unread (NOTF-02) uses the same counter and feeds the tab title); Phase 8 (bootstrap cost at ~20 rooms and 50 contacts (PERF-03))

### S-58 AFK detection mechanism [open]

Split from S-30. Sources disagree: ARCHITECTURE Pattern 8 has the client report active/idle on transitions (idle after 60 s without input); .claude/CLAUDE.md Web Stack Patterns (HIGH) and research/SUMMARY.md have throttled client activity pings with a server-side last_active map and a 1 s sweep. Open: which one, ping throttle interval. The S-04 activity message shape follows it.

- Requirements: PRES-02, PRES-03, PRES-04, PRES-05
- Decided in: `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` D-01, D-02, D-03, D-04
- Built on by: Phase 8 (capacity check includes activity traffic from 300 users)

### S-64 Member order within right-panel groups [open]

Split from S-18. Grouping (Owner, Admins, Members) is settled by Appendix B; UI-04 introduces presence in the panel. Open: order inside each group (e.g. online first, then alphabetical), and whether it re-sorts live on presence change in a 1000-member room.

- Requirements: UI-04, PRES-01, PERF-02
- Decided in: `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` D-12, D-13, D-14
- Built on by: Phase 2 (Phase 2 ships an interim order before presence exists); Phase 6 (Manage room Members tab order)

## Phase 5: Attachments

### S-32 Attachment storage and authorised download [settled]

Comment storage is left to S-33.

- Requirements: ATT-01, ATT-05, ATT-06, ATT-07, ATT-08, ATT-09, MSG-02
- Settled value: attachments(chat_id, uploader_id, storage_key uuid, original_name, size, mime, message_id NULL until sent) cascading from the chat; blobs on a named volume; download only via an API route asking policy on every request, never a static mount; size enforced while streaming (20 MB / 3 MB) plus nginx client_max_body_size; nosniff; inline only validated raster images, else Content-Disposition attachment; files stay after the uploader loses access.
- Source: .planning/research/ARCHITECTURE.md Pattern 9 and Anti-Pattern 5; .claude/CLAUDE.md Web Stack Patterns (Uploads); requirements-v4.txt 2.6.4-2.6.5
- Built on by: Phase 6 (lost access and room delete remove access via policy and cascade); Phase 7 (dialog attachments reachable only by the two participants); Phase 8 (PERF-05 file access check; account deletion purges owned-room files)

### S-33 Attachment classification and per-message shape [open]

Settled by ATT-05 / Phase 5 SC3: an image over 3 MB is refused, not sent as file. Open: how an image is detected for the 3 MB limit (MIME/content sniff vs extension), one or several attachments per message, comment vs message text and its limit.

- Requirements: ATT-01, ATT-04, ATT-05, ATT-09, MSG-02
- Decided in: `.planning/phases/05-attachments/05-CONTEXT.md` D-01, D-02, D-03, D-05, D-06, D-07, D-08, D-09
- Built on by: Phase 7 (dialogs share the same attachment features); Phase 8 (demo data and README describe limits)

### S-34 Attachment fate on message deletion and meaning of "manage" [open]

Constraint: requirements-v4.txt section 5 Notes says "Files persist after upload unless the room is deleted, even if the original uploader later loses access." Phase 5 either keeps the blob on message deletion (literal reading) or records why a deleted message's file goes too (no member can reach it). Also open: what "manage" in ATT-07 covers.

- Requirements: ATT-07, MSG-05, MOD-04, ATT-04
- Decided in: `.planning/phases/05-attachments/05-CONTEXT.md` D-25, D-26, D-27
- Built on by: Phase 6 (admin deletion of messages with files); Phase 8 (PERF-05 file access consistency)

## Phase 6: Private Rooms and Moderation

### S-35 Room deletion cascade including files [settled]

Verified.

- Requirements: ROOM-08, AUTH-10, ATT-08
- Settled value: One transaction deletes the chat and its dependent rows (attachment rows cascade); blobs unlinked after commit; startup reconcile removes orphan blobs; hub unsubscribe and a revocation event after commit.
- Source: .planning/research/ARCHITECTURE.md Pattern 9 (Deletion) and Key Data Flow 5
- Built on by: Phase 8 (account deletion deletes owned rooms through the same service (K010)); Phase 9 (MUC counterpart of a deleted room must go too if rooms are mirrored)

### S-37 Member context menu actions [open]

Labels settled by Appendix B Manage Room: [Make admin] [Ban] [Remove from room] on members, [Remove admin] [Ban] on admins, "--" on the owner, [Unban] on banned users. Open: whether the right-panel member menu repeats these actions, its entry point, and where Phase 7's Send friend request and user-ban items go.

- Requirements: UI-07, MOD-02, MOD-03, MOD-05, MOD-06, FRND-03, FRND-06
- Decided in: `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` D-07, D-08, D-09
- Built on by: Phase 7 (adds Send friend request and user-ban items; room ban and user ban must not be confusable)

### S-38 Room invitations data and rules [settled]

Wireframe shows [Invite user] on a public room; how that button behaves is open in S-39.

- Requirements: ROOM-05, ROOM-06, FRND-06
- Settled value: room_invitations(chat_id, invitee_id, inviter_id, created_at); invitations apply to private rooms only; any room member invites by username; invitee accepts or declines; a user the invitee has banned cannot invite them.
- Source: ARCHITECTURE.md Data Model Sketch (room_invitations); REQUIREMENTS.md ROOM-06, FRND-06; requirements-v4.txt 2.4.9
- Built on by: Phase 7 (FRND-06 adds a policy check on invitation create); Phase 8 (invitations of a deleted user are removed)

### S-39 Private Rooms entry, pending invitations and requests inbox UX [open]

Owns what the Private Rooms top-menu entry opens (moved from S-16). Open: where pending items appear (Private Rooms surface, sidebar section, badge), live arrival, expiry, decline visibility to the sender, invites to banned or existing members, whether [Invite user] is hidden on public rooms (wireframe vs ROOM-06).

- Requirements: ROOM-05, ROOM-06, FRND-02, FRND-04, DEPL-05, UI-02
- Decided in: `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` D-18, D-19, D-20, D-21, D-22, D-23, D-24
- Built on by: Phase 2 (Phase 2 renders the Private Rooms entry as a placeholder; Phase 6 defines its surface); Phase 7 (friend requests reuse the same inbox pattern); Phase 8 (demo pending friend request must be visible)

### S-59 Lost-access notice per cause [open]

Split from S-36. Open: notice wording and placement for removal, ban and room deletion by someone else (MOD-09), shown in real time in an open chat.

- Requirements: MOD-09, MOD-05, MOD-06, ROOM-08
- Decided in: `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` D-28, D-29, D-30
- Built on by: Phase 8 (rooms deleted by account deletion show the room-deleted notice)

### S-61 User lookup by username [open]

New. ROOM-06 (invite by username, Appendix B "Invite by username [____] [Send invite]") and FRND-02 (friend request to a username) both resolve a typed username. Open: exact match vs search/autocomplete, unknown-user message, whether a refusal reveals that an account exists (enumeration policy; Phase 1 reset flow never reveals existence). Phase 7 reuses the same input and endpoint.

- Requirements: ROOM-06, FRND-02
- Decided in: `.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md` D-25, D-26, D-27
- Built on by: Phase 7 (friend request by username reuses the lookup)

## Phase 7: Friends, User Bans and Personal Dialogs

### S-40 Friendship, user-ban and dialog model [settled]

Cancelling pending requests on ban is a PITFALLS 12 recommendation, not settled.

- Requirements: FRND-01, FRND-04, FRND-05, FRND-06, FRND-07, FRND-09, MSG-02, XMPP-04
- Settled value: Canonical pair ordering for friendships and requests; directed user_bans(banner_id, banned_id); friendship only on acceptance; acceptance creates the DM chat (dm_pairs); ban ends the friendship; can_post = friends and no ban either way, can_read stays true (frozen is derived, not stored), so after unfriend the dialog is read-only too; decided in app/policy.py for every entry point including Jabber.
- Source: ARCHITECTURE.md Data Model Sketch, Pattern 8, Key Data Flow 6; REQUIREMENTS.md FRND-04, FRND-06, FRND-07, FRND-09; PROJECT.md Key Decision (Jabber obeys friends-only and ban rules)
- Built on by: Phase 8 (demo pending request; account deletion removes friendships and bans); Phase 9 (XMPP-04 applies the same rule to Jabber messages); Phase 10 (bridge DMs follow the same rule)

### S-41 Frozen dialog operations [open]

Settled by requirements-v4.txt 2.3.5, FRND-07 and ARCHITECTURE Key Data Flow 6: read-only means no new messages and no edit or delete of own messages; viewing history and downloading its attachments stay allowed (can_read). Open: typing indicator in a frozen dialog and the notice wording.

- Requirements: FRND-07, FRND-09, FRND-06, XMPP-04
- Decided in: `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` D-23, D-24, D-25, D-26
- Built on by: Phase 8 (dialog with a deleted partner may reuse the frozen state); Phase 9 (Jabber personal messages obey the same block)

### S-42 User-to-user ban scope beyond dialogs, incl. presence [open]

"Cannot contact in any way": open whether it affects shared rooms, whether the banned user is told, refusal wording, where bans are listed, and whether presence stays visible after an unfriend or a ban (the S-30 audience via the still-readable DM chat would otherwise keep it visible). Phase 7 states any hub/audience change it needs.

- Requirements: FRND-06, FRND-07, FRND-08, XMPP-04, PRES-05
- Decided in: `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` D-14, D-27, D-28, D-29, D-30, D-31, D-32, D-33, D-34, D-35, D-36, D-37
- Built on by: Phase 4 (audience built on chat membership must allow a Phase 7 exclusion); Phase 9 (Jabber messages and presence subscriptions between the pair)

### S-43 Dialog entry points, listing of non-friend dialogs and dialog panel [open]

Contacts list shows friends only (FRND-01), yet frozen history stays visible after a ban, unfriend or partner deletion. Sole owner of how dialogs with a deleted partner are listed and labelled (removed from S-45). Open: where such dialogs are listed and labelled, and what the right panel shows in a dialog (moved from S-18).

- Requirements: FRND-01, FRND-05, FRND-07, AUTH-11, MSG-02
- Decided in: `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` D-13, D-14, D-15, D-16, D-17, D-18, D-19, D-20, D-22
- Built on by: Phase 8 (dialog with a deleted user follows the same listing rule)

### S-63 Contacts entry surface [open]

Moved from S-16. FRND-01/02/04/06/08 introduce its content in Phase 7. Open: what the Contacts top-menu entry opens (page, modal, sidebar focus) and what it holds: friends, incoming/outgoing requests, user bans and unban.

- Requirements: FRND-01, FRND-02, FRND-04, FRND-06, FRND-08, UI-02
- Decided in: `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` D-07, D-08, D-09, D-10, D-11, D-12
- Built on by: Phase 2 (Phase 2 renders the Contacts entry as a placeholder; Phase 7 defines its surface); Phase 8 (demo pending friend request must be visible here)

## Phase 8: Account Deletion and Release Readiness

### S-44 "deleted user" author display [settled]

Fate of other actor FKs is in S-45.

- Requirements: AUTH-10, AUTH-11
- Settled value: Messages in rooms not owned by the deleted user and in dialogs stay with author_id NULL and render as "deleted user".
- Source: REQUIREMENTS.md AUTH-11; PROJECT.md Key Decision ("A deleted user's messages ... stay, shown as 'deleted user'"); ARCHITECTURE.md Data Model Sketch (author_id nullable, ON DELETE SET NULL)
- Built on by: Phase 2 (messages.author_id nullable ON DELETE SET NULL from the first migration; renderer handles null author); Phase 3 (reply quotes of a deleted author); Phase 7 (dialogs survive for the other participant)

### S-45 Account deletion aftermath [open]

Settled parts: owned rooms deleted with files, memberships removed (AUTH-10), messages in other rooms and dialogs stay (S-44, AUTH-11), XMPP account removed (.claude/CLAUDE.md Auth bridge); dialog listing for the other participant is S-43. Open: confirmation flow, friendships, pending requests, invitations and bans of the deleted user, whether username and email become free again.

- Requirements: AUTH-10, AUTH-03, MOD-07, XMPP-01
- Decided in: `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` D-01, D-02, D-03, D-04, D-05, D-06, D-07, D-08, D-09, D-10, D-11, D-12, D-13, D-14
- Built on by: Phase 5 (attachments.uploader_id must not cascade-delete files in rooms the user did not own); Phase 6 (banned_by and inviter_id may become null; ban list display); Phase 7 (friendships and pending requests of a deleted user (dialog listing is S-43)); Phase 9 (XMPP account unregister and session kick; JID reuse if usernames are freed)

### S-46 README structure for reviewers [open]

Open: layout of run steps, ports table and credentials table that later phases extend.

- Requirements: DEPL-04, XMPP-06, XMPP-07, XMPP-11
- Decided in: `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` D-28, D-29, D-30, D-31
- Built on by: Phase 9 (Jabber client setup, port 5222, self-signed certificate warning); Phase 10 (load-test command, site admin credentials, supported Jabber level)

### S-47 Demo data scope and trigger [open]

Settled minimum: documented command or env flag, demo users, a public room with 10,000+ messages, a pending friend request, nothing by default. Phase 8 states the assumption: demo users are created through the same user-creation service as registration; only messages may be bulk-inserted (K035 all writers), so a Phase 9 account-sync hook covers seeded users. Open: command vs flag, credentials, whether it also seeds private rooms, dialogs, attachments, bans.

- Requirements: DEPL-05, MSG-07, FRND-04, XMPP-06
- Decided in: `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` D-15, D-16, D-17, D-18, D-19
- Built on by: Phase 9 (demo users double as Jabber logins; demo public room as MUC); Phase 10 (load-test account provisioning may reuse the seed path)

## Phase 9: Jabber Client Access

### S-48 XMPP identity and domains [settled]

Auth mechanism is S-49.

- Requirements: XMPP-01, XMPP-05, AUTH-03
- Settled value: JID localpart = immutable username, same password as the web app; vhosts a.chat.test and b.chat.test with matching network aliases; c2s 5222 exposed on the host, s2s 5269 internal.
- Source: .claude/CLAUDE.md Jabber support levels J1-J2 and Federation topology; REQUIREMENTS.md AUTH-03, XMPP-01
- Built on by: Phase 10 (federation between the two vhosts and load-test accounts)

### S-49 Jabber auth mechanism [open]

STATE.md Phase 9 spike. Open: extauth script in a derived image calling an internal backend endpoint vs internal auth synced by mod_http_api register/change_password/unregister; behaviour under login bursts. Phase 10 assumes the load-test command creates its accounts through whatever account path Phase 9 provides.

- Requirements: XMPP-01, XMPP-06, XMPP-10
- Decided in: `.planning/phases/09-jabber-client-access/09-CONTEXT.md` D-01, D-02, D-03, D-04, D-05
- Built on by: Phase 10 (site B accounts and 50+ load-test accounts per side are provisioned through the chosen variant)

### S-50 Jabber in the compose stack (server A) [open]

STATE.md blocker. Open: plain docker compose up vs profile, how a clean clone works if Jabber fails, server A ports, derived image build. Server B's host c2s port moved to S-55. Phase 10 assumes server B follows the same start rule as server A.

- Requirements: DEPL-01, XMPP-10
- Decided in: `.planning/phases/09-jabber-client-access/09-CONTEXT.md` D-06, D-07, D-08, D-09, D-10
- Built on by: Phase 8 (README run steps and ports must stay valid once Jabber is added); Phase 10 (server B and loadtest service follow the same start rule)

### S-51 Web and Jabber account coupling: presence, roster, sessions [open]

Open: does a Jabber-only login show online on the web, does the roster mirror the friend list, do password reset/session logout kick Jabber sessions, do Jabber connections appear on the Sessions screen. Phase 10 assumes the dashboard lists sessions from ejabberd connected_users_info whatever this decides.

- Requirements: XMPP-01, XMPP-02, XMPP-04, PRES-01, FRND-01, SESS-02, SESS-04, AUTH-10
- Decided in: `.planning/phases/09-jabber-client-access/09-CONTEXT.md` D-11, D-12, D-13, D-14, D-15, D-16, D-17
- Built on by: Phase 10 (connection dashboard lists the same Jabber sessions; bridge presence)

### S-52 Public rooms as MUC mapping [open]

Open: provisioned MUC per web public room (create, rename, visibility change, delete, room bans as outcasts synced) vs independent MUC service; JID scheme; private rooms excluded; separate histories unless bridged. Edge to Phase 10 is soft: Phase 10 assumes the bridge covers personal messages only, web rooms are not bridged to MUC and the README says room histories are separate; reconcile may widen scope if Phase 9 provisions one MUC per public room under a stable JID.

- Requirements: XMPP-03, XMPP-11, ROOM-04, ROOM-05, ROOM-08, ROOM-09, MOD-06
- Decided in: `.planning/phases/09-jabber-client-access/09-CONTEXT.md` D-22, D-23, D-24, D-25, D-26, D-27, D-28, D-29
- Built on by: Phase 10 (bridge scope assumes DMs only; widen to rooms on reconcile if the mapping allows)

### S-53 Friend and ban enforcement for local Jabber personal messages [open]

Rule settled by PROJECT Key Decision and XMPP-04 (S-40). Narrowed to local senders: enforcement mechanism (ejabberd hook/privacy calling backend policy vs roster limited to friends) between JIDs on the local domain. Remote-domain senders are S-62 (Phase 10). Phase 9 assumes the mechanism allows a per-domain rule so Phase 10 can let s2s 1:1 messages through.

- Requirements: XMPP-04, FRND-06, FRND-09
- Decided in: `.planning/phases/09-jabber-client-access/09-CONTEXT.md` D-11, D-18, D-19, D-20, D-21, D-22
- Built on by: Phase 10 (federation and load test rely on the mechanism admitting a per-domain rule)

## Phase 10: Federation, Load Test, Admin Screens and Bridge

### S-54 Site admin account [settled]

Phase 1 did not add users.is_admin (backend/app/models/user.py); Phase 10 adds it by migration.

- Requirements: XMPP-07, XMPP-08, XMPP-09, DEPL-04
- Settled value: users.is_admin flag on a normal user row created at first start from environment variables with documented defaults; username "admin" reserved from self-registration; separate from room admins; other users refused on admin screens.
- Source: REQUIREMENTS.md XMPP-07, XMPP-08; PROJECT.md Key Decision (site admin seeded from environment variables); 01-CONTEXT.md D-10; ARCHITECTURE.md Cross-cutting decisions (users.is_admin)
- Built on by: Phase 8 (README credentials; DEPL-05 "nothing by default" covers demo data, not the XMPP-07 admin); Phase 9 (the admin is an ordinary web user and so also a Jabber login)

### S-55 Second server topology [open]

.claude/CLAUDE.md and ARCHITECTURE Topology leave it open: B-lite (bare ejabberd with own accounts) vs second full stack; includes server B's host c2s port (moved from S-50).

- Requirements: XMPP-05, XMPP-06, XMPP-08
- Decided in: `.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md` D-01, D-02, D-03, D-04
- Built on by: Phase 9 (Phase 9 keeps domains, ports and volumes env-driven so server B is configuration)

### S-56 Federation traffic statistics source [open]

STATE.md blocker: no verified counter; must not show fixed numbers. Candidates: MAM SQL archive by remote domain, load-test/bridge counters, s2s connection counts. .claude/CLAUDE.md J1 lists MAM as must-ship, REQUIREMENTS v2 XMPP-14 defers client archive; REQUIREMENTS wins, so MAM is enabled only if chosen as the stats source.

- Requirements: XMPP-08, XMPP-09
- Decided in: `.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md` D-13, D-14, D-15, D-16
- Built on by: Phase 9 (ejabberd storage backend and module set (SQL, mod_mam) is chosen in Phase 9 config)

### S-57 Web-to-Jabber bridge identity mapping [open]

Time-boxed J4 stretch. Best research candidate: slixmpp gateway component on its own subdomain. Open: scope (DMs only vs rooms), identity mapping, loop prevention, drop criteria and README statement.

- Requirements: XMPP-11, XMPP-02, XMPP-03
- Decided in: `.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md` D-24, D-25, D-26, D-27, D-28, D-29, D-30, D-31
- Built on by: Phase 9 (Phase 9 assumes login JID = username@domain and no bridge; a gateway subdomain must not clash with its config)

### S-62 Remote-domain sender policy for Jabber personal messages [open]

Split from S-53. Remote JIDs are not web users, so friends-only cannot apply as written (PITFALLS 16 Federation identity). XMPP-05 (Phase 10) introduces them and requires messages to flow both ways. Open: the rule for s2s 1:1 delivery to local users (e.g. accept from federated domains for the demo) and how it is configured.

- Requirements: XMPP-05, XMPP-04, XMPP-06
- Decided in: `.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md` D-05, D-06, D-07, D-08
- Built on by: Phase 9 (Phase 9 enforcement must allow a per-domain rule)
