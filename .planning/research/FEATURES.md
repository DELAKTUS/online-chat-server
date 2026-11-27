# Feature Landscape

**Domain:** Classic web chat server (rooms, personal messaging, friends, presence, attachments, moderation) with Jabber/XMPP client access and server-to-server federation
**Researched:** 2026-11-27
**Overall confidence:** HIGH for the core (derived directly from requirements-v4 and long-standing chat conventions); MEDIUM for the Jabber section (integration approach verified against Prosody/ejabberd/slixmpp docs, but no end-to-end reference implementation found for this exact stack)

## How to read this file

The source document is unusually prescriptive. For this project, "table stakes" has two layers:

1. **Spec-mandated** — written in requirements-v4. Reviewers click through these. Missing one is a failed jam check, regardless of what other chat products do.
2. **Implied by the domain** — not written in the spec, but a reviewer using a "classic web chat" will assume it. Missing one makes the product feel broken even though no requirement line fails.

Complexity: LOW = under half a day for an agent, MEDIUM = about a day or touches several layers, HIGH = multi-day, cross-cutting, or high risk of rework.

## Table Stakes

### A. Accounts and sessions (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Register: email + password + unique username; username immutable | Spec 2.1.1-2.1.2 | LOW | Unique constraints on email and username at the DB level, case-insensitive (store a lowercase-normalized column or use a `citext`/functional unique index). Race-safe: rely on the constraint, not a pre-check. |
| Sign in with email + password, "Keep me signed in" | Spec 2.1.3; wireframe checkbox | LOW | Persistent login across browser restart means a long-lived cookie. Checkbox semantic is an open question (see Open Points); simplest is to always persist. |
| Server-side session records, one per browser | Spec 2.1.3 + 2.2.4 (sign out affects only current session) | MEDIUM | Opaque session token in an HttpOnly, SameSite cookie, with a `sessions` table row (user agent, IP, created, last seen). Stateless JWT cannot satisfy "log out selected sessions" without a denylist, so DB-backed sessions are the right fit. |
| Sign out current session only | Spec 2.1.3 | LOW | Delete only the current session row and close only that session's WebSockets. |
| Active sessions screen: list, browser/IP, revoke selected | Spec 2.2.4 | MEDIUM | Revoking a session must also kick its live WebSocket(s) immediately, not just fail the next REST call. Mark "current session". Parse User-Agent into a readable browser/OS label. |
| Password change (logged in) | Spec 2.1.4 | LOW | Require current password. Decide whether to revoke other sessions (recommended: keep spec-literal behavior, do not revoke). |
| Password reset by emailed link | Spec 2.1.4; wireframe | MEDIUM | Single-use, expiring token stored hashed. Do not reveal whether the email exists. Mail goes to a mail-catcher container by default (PROJECT.md constraint) and to real SMTP when env vars are set. Reviewers need the catcher's web UI port documented. |
| Password hashing | Spec 2.1.4 | LOW | argon2id or bcrypt through a maintained library. |
| Delete account with cascade | Spec 2.1.5 | MEDIUM | Delete owned rooms with all messages and files (including files on disk), remove memberships elsewhere. Decide what happens to the user's messages in other rooms and personal dialogs (spec silent; see Open Points). Must also end their sessions and WebSockets and remove friendships. |

### B. Presence (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Three states online / AFK / offline shown on contacts and room members | Spec 2.2.1 | MEDIUM | Wireframe icons: filled circle, half circle, empty circle. |
| Per-tab activity tracking aggregated per user | Spec 2.2.2-2.2.3 | HIGH | The hardest table-stakes item in the core. Each tab reports activity (throttled input/visibility events) over its own socket; the server keeps per-connection last-activity and derives user state: online if any connection active within 60 s, AFK if connections exist but all idle over 60 s, offline at zero connections. Needs a server-side idle timer, not only client messages, so a tab that is throttled or frozen by the browser still flips to AFK. Closed or discarded tabs rely on WebSocket close plus heartbeat timeout. |
| Presence fan-out under 2 s | Spec 3.2 | MEDIUM | Push only to interested parties (contacts, co-members of open rooms), debounce flapping, and do not broadcast to a 1000-member room per transition in a naive loop. |
| Multi-tab correctness | Spec 2.2.3 | MEDIUM | Covered by the aggregation above; needs explicit multi-tab tests. |

### C. Contacts and friends (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Friend request by username, with optional text | Spec 2.3.2 | LOW | |
| Friend request from a room's member list | Spec 2.3.2; wireframe member panel | LOW | Reuses the same endpoint; needs a UI action on a member row. |
| Accept / decline / cancel; pending lists (incoming and outgoing) | Spec 2.3.3 | LOW | Accept/decline is implied by "requires confirmation". |
| Remove friend | Spec 2.3.4 | LOW | Decide effect on the personal dialog: history stays, new messaging blocked (spec 2.3.6 says only friends can DM). |
| User-to-user ban | Spec 2.3.5 | MEDIUM | Effects: friendship ended, new DMs blocked, existing history visible but frozen read-only, and the banned user "cannot contact in any way" (also blocks friend requests, room invites from the banned user to the banner). Needs an enforcement check in every path: friend request, DM send, invitation. Unban is not in the spec but a ban list screen with unban is expected. |
| DM allowed only when friends and neither side banned | Spec 2.3.6 | LOW | One central permission function used by REST, WebSocket and later XMPP. |
| Contacts list with presence and unread badges | Spec 2.7, wireframe | LOW | |

### D. Rooms and moderation (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Create room: unique name, description, public/private | Spec 2.4.1-2.4.2 | LOW | Case-insensitive uniqueness. |
| Public room catalog with name, description, member count, search | Spec 2.4.3 | LOW | Member count by indexed count or maintained counter; simple `ILIKE` search is enough at this scale. |
| Join public room freely unless banned | Spec 2.4.3 | LOW | |
| Private rooms hidden from catalog, join by invitation only | Spec 2.4.4, 2.4.9 | MEDIUM | Needs an invitation entity (pending/accepted/declined) and a place for the invitee to see and accept it; the wireframe's Invitations tab only shows "invite by username". Decide whether invitation adds directly or requires acceptance (spec says "join only by invitation"; accept step is safer and gives the invitee a visible inbox). |
| Leave room; owner cannot leave, only delete | Spec 2.4.5 | LOW | |
| Delete room: permanently remove messages and files | Spec 2.4.6 | MEDIUM | Must delete files from disk as well as rows; do it so a crash mid-way leaves no orphaned access (soft-delete flag first, then purge job, or delete DB rows in a transaction and queue disk removal). |
| Roles: one owner (always admin), admins, members | Spec 2.4.7 | MEDIUM | A single permission matrix module, unit-tested. Owner cannot lose admin; admins cannot demote owner; admin can demote other admins; owner can remove any admin. |
| Admin actions: delete message, remove member, ban member, view banned list with banner, unban, remove admin | Spec 2.4.7 | MEDIUM | Removal equals ban (spec 2.4.8): user leaves and cannot rejoin until unbanned. Banned list shows who banned and when (wireframe). |
| Make admin | Wireframe (not in spec text) | LOW | Include; the wireframe shows it and removal without grant would be absurd. |
| Edit room settings (name, description, visibility) | Wireframe Settings tab (not in spec text) | LOW | Include. Renaming must keep uniqueness; making a room private must not eject members. |
| Loss of access hides room, history and files from the removed user | Spec 2.4.8, 2.6.5 | MEDIUM | Authorization must be evaluated per request and per WebSocket subscription; on ban/removal, immediately unsubscribe the user's live sockets from that room. |
| "Manage room" modal with tabs Members / Admins / Banned users / Invitations / Settings | Wireframe, spec 4.5 | MEDIUM | All admin actions through menus and modal dialogs (spec 4.5). |
| Room member list with live presence on the right | Spec 4.1.1, wireframe | MEDIUM | Up to 1000 members: needs virtualized list and incremental presence updates. |

### E. Messaging (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Personal dialog modeled as a two-participant chat sharing the room message pipeline | Spec 2.5.1 | MEDIUM | Model both as a `chat` with `kind` and a participant set so send, edit, delete, reply, attachments, unread and history are one implementation, not two. This is the single largest scope-saver in the core. |
| Text up to 3 KB UTF-8, multiline, emoji | Spec 2.5.2 | LOW | Enforce 3 KB as bytes, server-side. Emoji via native Unicode plus an input picker. |
| Reply to a message with quoted preview; "Replying to: Bob x" composer chip | Spec 2.5.3, wireframe | MEDIUM | Reply references a message id; the preview must handle replied-to messages that were deleted. |
| Edit own message with gray "edited" marker | Spec 2.5.4 | LOW | Broadcast edit events; keep an `edited_at`. |
| Delete own message; admins delete any in rooms | Spec 2.5.5 | LOW | Hard delete acceptable (spec: not recoverable), but replies pointing to it need a defined placeholder. |
| Persistent chronological history with infinite scroll upward | Spec 2.5.6, 3.3, 4.2 | MEDIUM | Keyset pagination on `(chat_id, id)` rather than OFFSET; usable with 10,000+ messages (spec 3.2). Index `(chat_id, id DESC)`. |
| Offline delivery: messages stored and shown when recipient next opens the app | Spec 2.5.6 | LOW | Falls out of persistence plus unread tracking; no separate queue needed. |
| Delivery within 3 s | Spec 3.2 | MEDIUM | Single-process in-memory fan-out is fine for 300 users; see Open Points about "message queues on server". |
| Reconnect with gap recovery | Implied: a chat that loses messages on a WebSocket blip is broken | MEDIUM | On reconnect the client asks for messages after its last seen id per open chat. Without this, every network hiccup silently drops messages. Also idempotent send with a client-generated id to avoid duplicates on retry. |

### F. Attachments (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Upload by button and by paste | Spec 2.6.2 | MEDIUM | Paste handler on the composer for clipboard images and files. |
| Images and arbitrary files, original filename preserved, optional comment | Spec 2.6.1, 2.6.3 | LOW | Store under a generated id on disk; keep original name in the DB. Never trust the client filename for the path. |
| Limits: 20 MB per file, 3 MB per image | Spec 3.4 | LOW | Enforce server-side while streaming, and cap at the reverse proxy; show a clear client error. Define "image" by detected content type. |
| Access control: only current members / DM participants can download | Spec 2.6.4 | MEDIUM | Downloads go through an authorized endpoint, never a public static directory. Cookie auth covers `<img src>`. |
| File remains after uploader loses access, uploader loses access to it | Spec 2.6.5 | LOW | Falls out of room-scoped authorization. |
| Inline image display, file card for other types (wireframe: name plus comment) | Wireframe | LOW | |
| Safe serving | Implied | MEDIUM | `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment` for non-image types, never serve user HTML or SVG inline from the app origin. This is the stored-XSS vector most chat apps get wrong. |

### G. Notifications and UI (spec-mandated)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Unread indicators on rooms and contacts, cleared on open | Spec 2.7.1, 4.4 | MEDIUM | Server-authoritative per-user per-chat last-read marker so counts survive reloads and sync across tabs and devices. Wireframe shows counts in parentheses. |
| Classic layout: top menu, sidebar with rooms and contacts, center messages, bottom composer, members column | Spec 4.1, wireframe | MEDIUM | Top menu per wireframe: Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out. |
| Accordion compaction of room list after entering a room | Spec 4.1.1 | LOW | |
| Smart autoscroll: follow only when already at bottom; never yank while reading history | Spec 4.2 | MEDIUM | Classic source of bugs, especially combined with prepending older messages (must preserve scroll anchor). Add a "new messages" jump-to-bottom pill. |
| Multiline composer: Enter sends, Shift+Enter newline | Spec 4.3 | LOW | |
| Emoji input | Spec 4.3 | LOW | Native picker library or a small custom grid; avoid heavy dependencies. |
| Sign in, register, forgot-password screens | Wireframe | LOW | Confirm-password field on register per wireframe. |

### H. Delivery and reviewer experience (spec-mandated or implied)

| Feature | Why expected | Complexity | Notes |
|---------|--------------|------------|-------|
| `docker compose up` from repo root brings up everything | Spec 7 | MEDIUM | Includes automatic DB migrations on start, healthchecks and `depends_on` conditions, no host prerequisites. First-run failures are the most likely reviewer-facing defect. |
| Mail catcher service for reset emails | PROJECT.md | LOW | Mailpit or MailHog on a documented port. |
| Persistent volumes for database and uploads | Spec 3.3, 3.4 | LOW | |
| Seed data / demo accounts (optional but strongly implied by "reviewers click through") | Implied | LOW | Pre-created users, a public room with long history (10,000+ messages) to demonstrate infinite scroll, a pending friend request. Reviewers will not hand-create 10,000 messages. Gate behind an env flag so production-style runs stay clean. |
| README with exact run steps, ports, demo credentials | Spec 7 | LOW | |

## Differentiators

Not required. Cheap ones that raise perceived quality in a click-through review are worth picking; the rest are deferred.

| Feature | Value proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Typing indicators | Makes the chat feel live; classic chat staple | LOW | Ephemeral WebSocket events, never persisted. |
| Message search within a chat (Postgres full-text) | Useful with 10,000+ message rooms | MEDIUM | Spec asks only for room catalog search. Worth it only if time remains; `tsvector` column plus GIN index. |
| Unread count in browser tab title and favicon badge | Cheap and noticeable | LOW | |
| Desktop notifications (Notification API) | Expected from chat apps; permission prompt is easy | LOW | Only for messages in non-focused chats. |
| Drag-and-drop upload and upload progress | Natural next step after paste/button | LOW | |
| Image lightbox / thumbnail generation | Faster scroll with image-heavy rooms | MEDIUM | Thumbnails need Pillow and a storage layout decision. |
| Jump to first unread / unread divider line | Pleasant for reading backlog | MEDIUM | Needs the stored last-read marker, which already exists. |
| @mentions with highlight | Common in rooms | MEDIUM | Needs parse plus a mention badge distinct from unread. Skip unless time remains. |
| Rate limiting on login, reset and message send | Real-world hardening; visible in security review | LOW | Counters in memory are enough for single instance. |
| Load-test and health scripts committed to repo | Evidence for the 300-user and 3 s claims | MEDIUM | Same tooling feeds the federation load test. |
| Jabber integration: web accounts are real JIDs (same credentials) | The core differentiator of this product versus a generic chat clone | HIGH | See Jabber section. |
| Single identity across web and Jabber clients (messages sent from a Jabber client appear in the web UI and vice versa) | Genuine interoperability rather than a side demo | HIGH | Depends on the bridge design. |

## Jabber (XMPP) and Federation Features

Build only after the core is verified (PROJECT.md decision). The source says "choose jabber protocol support level you can afford", so a support ladder is the right unit of planning. Each level builds on the previous one.

### Support ladder (recommended)

| Level | Capability | Standards | Complexity | Recommendation |
|-------|-----------|-----------|------------|----------------|
| J0 | Server reachable by a standard client; login with existing web credentials | RFC 6120 SASL (PLAIN over TLS or SCRAM), STARTTLS | MEDIUM | Required floor for "connect with a Jabber client". |
| J1 | One-to-one messaging and presence between XMPP clients and web users; roster equals friend list | RFC 6121; roster, presence subscribe/subscribed | HIGH | Required. Friend request maps to presence subscription request; acceptance maps to subscribed. Gives a coherent story rather than two parallel social graphs. |
| J2 | Rooms as multi-user chats | XEP-0045 (MUC) | HIGH | Strongly recommended for public rooms: it is what makes the Jabber integration feel real. Maps owner/admin/member and bans to MUC affiliations. Private room invitations map to MUC invites. |
| J3 | Server-to-server federation of messages between two servers | RFC 6120 s2s, DNS/dialback or TLS cert auth | HIGH | Required for the "advanced" claim; start with one-to-one messages across servers, MUC across servers optional. |
| J4 | Federation load test: 50+ clients on server A, 50+ on server B, bidirectional | scripted clients | MEDIUM | Required for "most advanced possible implementation". |
| J5 | Admin screens: connection dashboard and federation traffic statistics | server admin API | MEDIUM | Required by spec section 6. |
| J6 | Offline delivery, message archive, carbons, stream management, chat states | XEP-0160, XEP-0313, XEP-0280, XEP-0198, XEP-0085 | MEDIUM each | Defer. Mobile-friendly clients benefit from XEP-0198 and carbons, but the spec does not ask. Offline messages are covered by the existing persistence. |

### Key facts shaping the Jabber features (MEDIUM confidence)

- Python XMPP libraries (slixmpp and aioxmpp) are client and component libraries, not complete XMPP servers. Writing a spec-compliant server with s2s, TLS, SASL, dialback and rosters in FastAPI is not realistic in a few days. The credible route is a real XMPP server container (Prosody or ejabberd) per "server", with the FastAPI app integrating as an external component (XEP-0114, port 5347 by default in both) or as an authentication and storage backend. slixmpp provides a `ComponentXMPP` class for this and implements XEP-0114 for components. The spec's wording "use jabber library available for your tech stack" is therefore satisfied by slixmpp acting as the integration layer. This is an architecture decision for the stack and architecture researchers; it is flagged here because it dictates which Jabber features are feasible.
- Federation needs two full stacks in one `docker compose` (two app instances, two XMPP servers, two databases or two schemas) with resolvable hostnames on a shared network. Server-to-server TLS and dialback need either lenient dev settings or self-generated certs; document the choice. Test with real federation traffic, not only a loopback.
- Both candidate servers expose statistics APIs usable for the dashboard: ejabberd has `incoming_s2s_number` and `outgoing_s2s_number` commands via `mod_http_api`, and a Prometheus module; Prosody has community modules. The "connection dashboard" and "federation statistics" screens should read from that API rather than reinvent counters. Verify the exact commands for the chosen server and version before planning that phase.

### Federation features worth defining explicitly

| Feature | Complexity | Notes |
|---------|-----------|-------|
| Remote contact addressing (`user@other-server`) in the web UI | MEDIUM | Spec silent. Minimum viable: add a remote JID as a contact through a presence subscription and show it in the contacts list with presence. Without this, federation is invisible to web users. Decide scope early. |
| Federated 1:1 messaging between web users on different servers | HIGH | Message leaves the web UI, goes through the local XMPP server over s2s, arrives at the remote bridge, appears in the recipient's web UI. Needs delivery to offline recipients to end up in history. |
| Federated rooms (remote users join a MUC on the other server) | HIGH | Defer unless time is available; 1:1 meets "messages travel between two servers". |
| Mapping of user-to-user ban to XMPP blocking | MEDIUM | XEP-0191 blocking commands are the standard counterpart; also enforce on inbound federated messages, or the ban is bypassable through Jabber. |
| Admin dashboard: current C2S sessions (user, resource, IP, since), S2S links (remote domain, direction, status), message counts per direction | MEDIUM | Requires a site-wide admin role, which the spec never defines (see Open Points). |
| Federation traffic statistics: counts and rate per remote domain, over time | MEDIUM | Poll the server stats API on an interval into a small table or chart. |
| Load test harness | MEDIUM | Script of 100+ simulated clients (slixmpp or aioxmpp based, async), two groups with bidirectional messaging, reports delivery success rate and latency; run via a compose profile. |

## Anti-Features

Explicitly do NOT build. Each is either out of scope in the spec, contrary to the "classic web chat, not a social network or collaboration suite" requirement, or a cost sink under a days-long deadline.

| Anti-Feature | Why avoid | What to do instead |
|--------------|-----------|-------------------|
| Email verification at registration | Spec says not required; reviewers have no mailbox | Accept any unique email; only the reset flow sends mail. |
| Forced periodic password changes, automatic inactivity logout | Spec says not required | Sessions persist until revoked or expired naturally. |
| Message recovery / undelete / trash | Spec says not required | Hard delete. |
| Reactions, threads, polls, message pinning, stickers, GIF search | Social/collaboration features; spec forbids the "modern social network" feel | Reply-with-quote only. |
| Voice or video calls, screen sharing | Huge scope, not in spec | None. |
| End-to-end encryption | Conflicts with server-side history, offline delivery, admin deletion, and XMPP interop | TLS in transit; document that history is server-side. |
| OAuth / social login / SSO | Reviewers should not need external accounts (PROJECT.md constraint) | Email + password only. |
| Cloud or object storage (S3) for files | Spec requires local file system | Docker volume. |
| Rich text / markdown editor, link unfurling | Adds sanitization and SSRF risk for little gain | Plain text with auto-linking at most, escaped by React. |
| Message retention policies, auto-expiry | Spec wants messages kept for years | Keep everything until room delete. |
| Push notifications to mobile, native apps | Out of scope | Browser Notification API at most. |
| Bots, integrations, webhooks, slash commands | Collaboration-suite territory | None. |
| Horizontal scaling infrastructure (Redis pub/sub, Kafka, multi-instance sticky sessions) | 300 users fits one process; extra moving parts fail on reviewers' machines | Single backend process with in-process connection manager; keep a thin interface so a broker could be swapped in. Revisit only if load tests miss the 3 s target. |
| Rich user profiles, avatars, bios, custom status text | Not in spec | Username only. |
| Per-room custom roles beyond owner/admin/member | Spec defines exactly three | None. |
| Moderation reporting queues, audit log UI, spam filters | Not in spec; the banned list with "banned by" is the only audit surface | None. |
| Changing username | Spec: immutable | None. |
| Full XMPP server implemented in Python from scratch | Weeks of protocol work; high interop risk | Use a real XMPP server container and integrate. |
| Jabber features beyond the ladder (OMEMO, file upload XEP-0363, PubSub, Jingle) | No spec requirement, each is a project of its own | Stop at J5. |

## Feature Dependencies

```
Sessions table ──→ Sign out current only ──→ Active sessions screen
       └──────────→ WebSocket auth (per-session kick on revoke)
Chat model (kind: room | dm, participants) ──→ send/edit/delete/reply ──→ attachments
       │                                    └→ history pagination ──→ infinite scroll UI
       │                                    └→ unread markers ──→ unread badges, tab title
       └→ permission function (membership, bans, friends) ──→ REST, WebSocket, XMPP bridge
Friend requests ──→ Friend list ──→ DM allowed
User-to-user ban ──→ ends friendship, freezes DM history, blocks requests/invites
Rooms ──→ membership ──→ roles (owner/admin/member) ──→ room ban list ──→ Manage Room modal
Private rooms ──→ invitations (entity + inbox) ──→ join
WebSocket gateway ──→ presence aggregation (per-connection activity) ──→ presence fan-out
Attachments ──→ authorized download endpoint ──→ depends on room membership / DM participation
Room delete / account delete ──→ file purge on disk
Seed data ──→ makes history/infinite-scroll/presence reviewable
Core complete and verified ──→ Jabber J0 ──→ J1 ──→ J2 ──→ J3 federation ──→ J4 load test ──→ J5 admin screens
Site-wide admin role (undefined in spec) ──→ J5 dashboard and federation stats
J1 roster mapping ──→ friend model must be finalized first
J3 federation ──→ compose with two stacks, hostnames, s2s TLS/dialback decisions
```

## MVP Recommendation

Phase order follows the dependency graph and the "core before Jabber" decision.

1. Accounts, DB-backed sessions, sign in/out, WebSocket auth, one global test chat (spec Stage 1 prototype) with presence aggregation. Rationale: sessions and the WebSocket gateway are the foundation for presence, kick-on-revoke, and later XMPP identity.
2. Chat model with rooms and DMs on one pipeline, messages (text, reply, edit, delete), history pagination, unread markers. Rationale: this is where the single-implementation decision pays off.
3. Friends, user bans, room roles, bans, invitations, Manage Room modal. Rationale: all permission logic in one tested module before it is reused by attachments and XMPP.
4. Attachments with authorized download, then account deletion and room deletion cascades (including disk purge).
5. UI polish for the wireframe, autoscroll behavior, password reset with mail catcher, seed data, README, compose hardening. Pick two or three differentiators: typing indicators, tab-title unread count, drag-and-drop.
6. Jabber J0 to J2 on a real XMPP server with the app bridged via slixmpp component.
7. Federation J3, load test J4, admin screens J5.

Defer: message search, mentions, thumbnails, Jabber J6 extensions, federated rooms.

## Open Points to Settle Before or During Requirements

These come from the source ambiguities plus gaps found in this research. Each affects scope and should become an explicit decision.

| # | Question | Recommended default |
|---|----------|--------------------|
| 1 | Sidebar side: spec 4.1.1 says right, wireframe draws left | Follow the wireframe (left sidebar, right members panel); it is the more detailed source. Record the decision. |
| 2 | "Message queues on server" (Stage 1) | Treat as the in-process per-connection outbound queue plus persistent store; no external broker. |
| 3 | "Keep me signed in" checkbox vs "persistent login" | Checkbox on = long-lived cookie; off = session cookie. Costs little and honors both the wireframe and the spec. |
| 4 | What happens to a deleted user's messages in other rooms and in DMs | Keep messages, show author as "deleted user" in remaining chats; spec only says account and owned rooms are removed. Confirm. |
| 5 | Who is a site-wide admin for the Jabber dashboard | Spec defines only room admins. Introduce a minimal `is_site_admin` flag, set for a seeded admin account or the first registered user, via env. |
| 6 | Do invitations require acceptance | Yes, with an invitation inbox in the UI. |
| 7 | Do password change and reset revoke other sessions | Reset: yes (security expectation). Change: no (spec-literal). Note as a deliberate choice. |
| 8 | How remote federated users appear in the web UI | Minimum: remote JIDs as contacts via presence subscription; no remote room membership. |
| 9 | Unban for user-to-user ban | Provide it; the spec defines a ban but no reversal path. |
| 10 | Message deletion visible effect on replies | Show "message deleted" placeholder in quoted preview. |

## Sources

- /Users/razmik.zakharyan/Desktop/Chat/.planning/reference/requirements-v4.txt (primary; HIGH confidence for everything marked "Spec")
- /Users/razmik.zakharyan/Desktop/Chat/.planning/PROJECT.md (constraints, decisions; HIGH)
- Domain conventions for classic web chat (IRC-style channels, early web chat, Slack/Discord moderation models, XMPP MUC affiliations): established practice, author knowledge; MEDIUM
- Prosody component docs (https://prosody.im/doc/components, https://prosody.im/doc/modules/mod_component): external components via XEP-0114, port 5347; MEDIUM-HIGH
- slixmpp `ComponentXMPP` (https://github.com/poezio/slixmpp/blob/master/slixmpp/componentxmpp.py) and release notes: component protocol support, no TLS on component links; MEDIUM-HIGH
- ejabberd API reference (https://docs.ejabberd.im/developer/ejabberd-api/admin-api/): `incoming_s2s_number`, `outgoing_s2s_number`, `mod_http_api`; MEDIUM-HIGH. Note: one search result referenced a mod_prometheus issue after a recent ejabberd upgrade; pin the server version and test the stats endpoints before relying on them.
- XMPP standards: RFC 6120/6121, XEP-0045 (MUC), XEP-0114 (component protocol), XEP-0191 (blocking), XEP-0160, XEP-0198, XEP-0280, XEP-0313, XEP-0085; author knowledge, not re-fetched this session; MEDIUM
