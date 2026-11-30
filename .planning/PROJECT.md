# Online Chat Server

## What This Is

A classic web-based online chat application: user registration and authentication, public and private chat rooms, one-to-one personal messaging, contacts/friends, file and image sharing, basic moderation and administration, persistent message history, notifications and online presence indicators. It is a submission for the "AI herders jam" (requirements v4, dated 2026-04-18) and is checked by jam reviewers who clone a public GitHub repository and run `docker compose up`. It targets moderate scale: up to 300 simultaneously connected users.

## Core Value

A reviewer runs `docker compose up` in the repository root and every core requirement (document sections 1–5) works as written when they click through it.

## Requirements

### Validated

- ✓ Self-registration with email, password and a unique username; email is unique; username is immutable after registration; no email verification — Phase 1
- ✓ Sign in with email and password; login persists across browser close/reopen — Phase 1
- ✓ Sign out ends the current browser session only; other sessions stay valid — Phase 1
- ✓ Password reset by emailed link, and password change for logged-in users; passwords stored hashed; no forced periodic change — Phase 1
- ✓ Active sessions screen: list of sessions with browser/IP details; no automatic logout on inactivity — Phase 1
- ✓ The project builds and runs with `docker compose up` in the repository root — Phase 1
- ✓ A reply shows the replied-to message quoted or outlined — Phase 3
- ✓ Users edit their own messages; an edited message shows a gray "edited" indicator — Phase 3
- ✓ Messages are deleted by their author, or by room admins in room chats; deleted messages need not be recoverable — Phases 3 and 6
- ✓ The chat window scrolls to new messages only when the user is already at the bottom, never forces a scroll while the user reads older messages, and loads older history by infinite scroll — Phase 3
- ✓ Infinite scroll into old history — Phase 3
- ✓ Presence statuses online, AFK and offline, shown for contacts and room members — Phases 4 and 7
- ✓ AFK only when all open tabs have had no interaction for more than 1 minute; online when active in at least one tab; offline only when all tabs are closed or offloaded by the browser — Phase 4
- ✓ Correct behaviour when the same user has several tabs open — Phase 4
- ✓ An unread indicator appears next to a room or contact with unread messages and clears when the user opens that chat — Phases 4 and 7
- ✓ Presence changes appear with low latency — Phase 4
- ✓ Send images and arbitrary file types by upload button and by copy and paste (drag-and-drop as well) — Phase 5
- ✓ The original file name is preserved; an optional comment can be added — Phase 5
- ✓ Files and images in a room are downloadable only by its current members — Phase 5
- ✓ A file stays stored after its uploader loses room access, but the uploader can no longer see, download or manage it — Phase 5
- ✓ Files are stored on the local file system; maximum file size 20 MB, maximum image size 3 MB — Phase 5
- ✓ The input area supports multiline text, emoji, file/image attachment and reply to a message — Phase 5
- ✓ Private rooms are not in the catalog and are joined by invitation only; users can invite other users to private rooms — Phase 6
- ✓ Deleting a room permanently deletes all its messages, files and images — Phase 6
- ✓ One owner per room, always an admin and unable to lose admin rights — Phase 6
- ✓ Admins can delete messages, remove members, ban members, view the banned list with who banned each user, unban, and remove admin status from other admins except the owner — Phase 6
- ✓ The owner can do everything an admin can, remove any admin, remove any member and delete the room — Phase 6
- ✓ Removal by an admin is a ban: the user leaves the room and cannot rejoin until removed from the ban list — Phase 6
- ✓ A user who loses access to a room loses its messages in the UI and all its files and images; the files stay stored unless the room is deleted — Phase 6
- ✓ Admin actions (ban/unban user, remove member, manage admins, view banned users, delete messages, delete room) are reached from menus and done in modal dialogs — Phase 6
- ✓ Personal friend list per user — Phase 7
- ✓ Friend request by username or from a room's user list, with optional text; the recipient must confirm — Phase 7
- ✓ Remove a friend — Phase 7
- ✓ User-to-user ban: the banned user cannot contact the banning user in any way, new personal messaging between them is blocked, existing personal history stays visible but read-only (frozen), and the friendship is terminated — Phase 7
- ✓ Personal messages only between friends where neither side has banned the other — Phase 7
- ✓ A personal dialog is a chat with exactly two fixed participants and the same message and attachment features as a room; it has no admins — Phase 7
- ✓ Files and images in a personal chat are downloadable only by its two participants — Phase 7
- ✓ "Delete account": the account is removed, rooms owned by the user are deleted with all their messages, files and images permanently, and membership in other rooms is removed; the user's remaining messages show "deleted user" — Phase 8
- ✓ Up to 300 simultaneous users; a room may hold up to 1000 participants; a user may belong to an unlimited number of rooms (sizing: about 20 rooms and 50 contacts per user) — Phase 8
- ✓ Membership, room bans, file access rights, message history and admin/owner permissions stay consistent — Phase 8
- ✓ The project lives in a public GitHub repository, with a README giving run steps, ports and credentials — Phase 8
- ✓ A documented command creates demo data (demo users, a public room with 10,000+ messages, a pending friend request); a plain start creates none — Phase 8
- ✓ Log out selected sessions from the active sessions screen; a logged-out session loses access at once, including its open chat connections — Phase 2
- ✓ Any registered user can create a room with name (unique), description, visibility (public or private), owner, admins, members and a banned-users list — Phases 2 and 6
- ✓ Public room catalog showing name, description and current member count, with simple search; any authenticated user can join a public room unless banned from it — Phases 2 and 6
- ✓ Users leave rooms freely; the owner cannot leave and can only delete the room — Phases 2 and 6
- ✓ Messages carry plain text, multiline text, emoji, attachments and a reply/reference to another message; text is UTF-8 and at most 3 KB — Phases 2, 3 and 5
- ✓ Messages are stored persistently and shown in chronological order — Phase 2
- ✓ Messages sent to an offline user are persisted and shown when they next open the application — Phase 2
- ✓ A sent message reaches recipients within 3 seconds; presence updates propagate in under 2 seconds — Phases 2 and 4
- ✓ Messages remain available for years — Phase 2
- ✓ Typical web chat layout: top menu, message area in the centre, message input at the bottom, rooms and contacts list on the side — Phase 2
- ✓ After entering a room the room list compacts accordion-style; room members are shown on the right with their online statuses — Phases 2 and 4
- ✓ The look is a classic web chat, not a modern social network or collaboration suite — Phase 2
- ✓ Users connect to the server with a Jabber client using their web username and password, exchange one-to-one messages and presence with friends under the same friends-only and ban rules, and join public rooms as multi-user chats whose history is separate from the web room — Phase 9
- ✓ Servers federate: messages travel between two servers, set up in docker compose — Phase 10
- ✓ Load test of the federation: 50+ clients on server A and 50+ on server B, messaging from A to B and back — Phase 10
- ✓ Admin screens specific to Jabber: a connection dashboard and federation traffic statistics — Phase 10
- ✓ The Jabber support uses an existing XMPP library for the chosen stack (ejabberd server, slixmpp clients and bridge) — Phases 9 and 10
- ✓ Personal messages cross between the web app and Jabber clients both ways through a gateway; rooms stay unbridged — Phase 10
- ✓ The application stays usable in a room with at least 10,000 messages — Phases 3 and 8

### Active

(None — the next milestone defines its requirements through `/gsd-new-milestone`.)

### Out of Scope

- Email verification at registration — the document says it is not required
- Forced periodic password change — the document says it is not required
- Automatic logout on inactivity — the document says it is not required
- Recovery of deleted messages — the document says it is not required
- Features of a modern social network or collaboration suite beyond the document — the application must resemble a classic web chat
- Scale beyond 300 simultaneous users — the document targets moderate scale
- Cloud or object storage for files — the document requires the local file system

## Context

- **Source document:** `2026_04_18_AI_herders_jam_-_requirements_v4-stages 1.docx`. Its full text, including the ASCII wireframes, is kept at `.planning/reference/requirements-v4.txt`. Read it before any UI work.
- **Wireframes in the source (Appendix B):** sign in, register and forgot-password forms; the main chat screen (top menu, rooms and contacts column, message area, members/context column, composer); the "Manage Room" modal with tabs Members, Admins, Banned users, Invitations and Settings.
- **Top menu in the wireframe:** Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out.
- **Stages suggested by the source (Appendix A):**
  - Stage 1, key technical prototypes: authorization, one chat over WebSockets with all logged-in users, online status tracking, message queues on the server.
  - Stage 2, core functionality: chat rooms, room members, permissions, main page, private chats.
  - The rest: attachments, remove-user functionality, UI/UX polishing.
- **The jam is about driving AI agents.** The source notes that Jabber support is "rather integration than coding" with an existing library, but may be challenging for an AI agent.
- **Open point in the source, to settle during phase discussion:** "Message queues on server" in Stage 1 is not explained further. Research reads it as a bounded outbound queue per connection inside the backend process, with no external broker.
- **Differences between the source text and its wireframes** are settled in Key Decisions and `.planning/REQUIREMENTS.md`: sidebar side, "Make admin", room settings editing, "Keep me signed in".
- **Research** is in `.planning/research/`; start with `SUMMARY.md`.
- **Repository state at initialization:** greenfield. It holds only agent rules (`AGENTS.md`, `CLAUDE.md`) and one hook.

## Current State

- **Shipped:** v1.0 on 2026-11-30: 10 phases, 129 plans, 101 of 101 v1 requirements (core sections 1–5 and the Jabber section 6, including the personal-message bridge).
- **Code:** about 22,650 lines of Python (backend, FastAPI + SQLAlchemy 2.1 + Alembic) and 17,354 lines of TypeScript (React 19 SPA), 776 commits.
- **Runtime:** `docker compose up` starts nginx, the API, PostgreSQL 18, Mailpit and two federated ejabberd servers.
- **Known debt:** listed in `.planning/milestones/v1.0-MILESTONE-AUDIT.md`. The main items are race and failure paths (send racing a ban or removal, invite re-read, bridge without retry), and a mass reconnect of 300 sockets at once closing with 1013. Also deferred: the 1-in-80 history row shift (backlog 999.1), and Phase 6 review findings that were never triaged.

## Constraints

- **Tech stack (backend):** Python with FastAPI and WebSockets, PostgreSQL — chosen by the user
- **Tech stack (frontend):** React + TypeScript single-page app, talking to the backend over REST and WebSocket — chosen by the user
- **Delivery:** everything builds and runs with `docker compose up` in the repository root, from a public GitHub repository — submission rule of the jam
- **Timeline:** a few days — jam deadline; the core comes first and Jabber last
- **Verification:** jam reviewers run it themselves and click through the requirements — nothing may depend on accounts or services a reviewer does not have
- **Mail:** password reset mail goes to a mail catcher container by default, and to real SMTP when the environment variables are set — reviewers have no mail account
- **Storage:** uploaded files on the local file system; 20 MB per file, 3 MB per image — source document
- **Performance:** message delivery within 3 seconds, presence propagation under 2 seconds, 300 simultaneous users, rooms of up to 1000 participants, 10,000+ messages per room — source document
- **Jabber:** use an existing XMPP library for the stack; federation needs two servers in docker compose — source document

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Full scope: core sections 1–5 plus the advanced Jabber section 6 | The user wants everything | ✓ Good — Phase 10 |
| Core is finished and verified before Jabber; Jabber is built in the order client login, federation, load test, admin screens | Only a few days are available, and the source makes Jabber conditional on finishing the core | ✓ Good — Phase 10 |
| Backend in Python + FastAPI with PostgreSQL | User's choice | ✓ Good — v1.0 |
| Frontend as a React + TypeScript single-page app | User's choice | ✓ Good — v1.0 |
| Password reset mail through a mail catcher by default, real SMTP by environment variables | Reviewers run it with no mail account | ✓ Phase 1 |
| "Done" is judged by reviewers running `docker compose up` and clicking through the requirements | The jam's submission rule | — Pending (jam review) |
| Jabber runs on ejabberd as a separate container, with the slixmpp Python library for the load test and bridge | Research found no usable XMPP server written in Python; the user accepted this reading of "use a Jabber library" | ✓ Good — Phase 10 |
| Jabber scope: client login, one-to-one messaging, public rooms as multi-user chats, federation, load test, admin screens, and a time-boxed web-to-Jabber bridge | User's choice; research rates the bridge as the largest scope risk, so it may be dropped with the level stated in the README | ✓ Good — Phase 10 (bridge shipped for personal dialogs) |
| Personal messages from Jabber clients obey the friends-only and ban rules | User's choice; otherwise Jabber bypasses sections 2.3.5 and 2.3.6 | ✓ Good — Phase 9 |
| The site admin for the Jabber screens is an account seeded from environment variables | The source defines only room admins | ✓ Good — Phase 10 |
| Layout follows the wireframe: rooms and contacts on the left, room members on the right | The source text and wireframe disagree; the user chose the wireframe | ✓ Good — Phase 2 |
| A deleted user's messages in other rooms and personal dialogs stay, shown as "deleted user" | The source is silent; user's choice | ✓ Good — Phase 8 |
| Demo data is created only by a documented command or flag | User's choice | ✓ Good — Phase 8 |
| Extras beyond the source: typing indicators, unread count in the tab title, drag-and-drop upload | User's choice | ✓ Good — Phases 3–5 |
| One backend process with an in-process connection hub; server-side session rows instead of JWT | Research: 300 users fit one process, and the sessions screen needs revocable sessions | ✓ Good — Phase 8 capacity check; ⚠️ Revisit the 256-frame queue under a 300-socket simultaneous reconnect |
| A quote is read live from the original message and never copied; when the original is deleted the reply shows "message deleted" | A deleted message's text must not survive in replies | ✓ Good — Phase 3 |
| Typing signals are relayed and never stored: the client sends at most one every 3 s and receivers drop a name 6 s after its last signal | No stop message and no history are needed | ✓ Good — Phase 3 |
| Older history pages keep the rows on screen in place through react-virtuoso with `skipAnimationFrameInResizeObserver`; a shift of 42 px that stays on about 1 in 80 wheel-scrolled pages under host load is accepted | The remaining correction depends on a 50 ms scroll-direction window inside the library; a fix that does not is ROADMAP backlog 999.1 | ⚠️ Revisit — Phase 3 |
| Presence lives only in process memory: nothing about status or activity time is written to the database or the session row; offline comes only from a 1 s grace timer after the last socket closes | A reload must not flicker offline, and presence needs no history | ✓ Good — Phase 4 |
| A read frame is sent from the newest message in the cache, only while the page is visible and the socket is open; scroll position never changes read state | A hidden or minimised tab must keep its unread count | ✓ Good — Phase 4 |
| Attachment files live on the named volume `uploads` under UUID names and are served only through a policy-checked download route: images inline, other files as attachments with `nosniff` | The source requires local file storage; serving through the policy keeps files to current members and stops an uploaded page from running as the site | ✓ Phase 5 |
| An upload joins a message only when the message is sent; the uploader discards an unsent upload, and a startup sweep removes the rest | A deleted message's file can never be sent again, and no orphan files pile up | ✓ Phase 5 |
| The emoji picker uses native emoji | No request leaves the site's origin | ✓ Phase 5 |
| Sessions are server-side rows keyed by the SHA-256 digest of an opaque HttpOnly SameSite=Lax cookie; Keep me signed in (checked by default) gives the cookie a 30-day Max-Age, unchecked makes it end with the browser | The Sessions screen needs revocable sessions, and the database never holds a usable token | ✓ Phase 1 |
| A password reset logs out every session and a password change keeps the others; the reset link works once, expires in 60 minutes and carries its token in the URL fragment | The source's session rules; a fragment never reaches the server in a request | ✓ Phase 1 |
| nginx is the only published port and overwrites X-Forwarded-For with $remote_addr; the Mailpit inbox is served under /mailpit/ on the same origin | One origin for cookies, the API and the inbox; a client cannot spoof the address shown on the Sessions screen | ✓ Phase 1 |
| Backend code follows `.claude/rules/fastapi-service-architecture.md` and the `building-fastapi-services` skill; where the layout or code samples in `.planning/research/` differ, the rule file wins | The rule file carries the house conventions and its templates were run on the pinned stack; the research sketches were not | ✓ Good — v1.0 |
| Ban and Remove from room share one route and service; the cause travels only in the membership.revoked event and is never stored | Removal by an admin is a ban (MOD-05), so one path keeps the two identical | ✓ Good — Phase 6 |
| The owner's admin role is pinned by a composite foreign key (fk_rooms_owner_admin), not only by service checks | MOD-01 must hold for every writer, including scripts and future paths | ✓ Good — Phase 6 |
| Room delete unlinks file blobs after the commit; a failed unlink is logged and the startup sweep removes leftovers | A file-system error must not roll back a delete that ROOM-08 requires to be permanent | ✓ Good — Phase 6 |
| A friend request row exists only while it is pending; accept, decline, cancel and a ban delete it, and no request history is kept | One pending request per pair needs no status column, as for Phase 6 invitations | ✓ Good — Phase 7 |
| The banned user is not told of a user ban: no ban event reaches them, and they see the same friendship removal and read-only notice as after an unfriend | Refused attempts show generic texts, so a ban reads the same as an unfriend | ✓ Good — Phase 7 |
| A dialog counts toward the presence audience only while the pair are friends and neither has banned the other | After an unfriend or a ban each sees the other's presence only through a shared room; Phase 9 maps the same rule to Jabber subscriptions | ✓ Good — Phase 7 |
| A deleted user's username stays in a registry table forever and cannot be registered again | Federated Jabber rosters, archives and mentions trust a username as an identity | ✓ Good — Phase 8 |
| Demo data comes only from `python -m app.seed`; nothing is seeded on start | A public deployment must not ship known logins | ✓ Good — Phase 8 |
| The capacity check runs in its own compose project on port 18080 and is removed with `down -v` | It must never touch a reviewer's data | ✓ Good — Phase 8 |
| ejabberd authenticates Jabber logins against the web accounts through external auth (PLAIN only, no credential cache); there are no Jabber-side accounts | The web app stays the only account and password store | ✓ Good — Phase 9 |
| Jabber rosters are written from web friendships by the backend after each commit, and an ejabberd module refuses local non-friend traffic by reading only the roster | Friends-only and ban rules hold for Jabber without ejabberd calling the backend per stanza | ✓ Good — Phase 9 |
| Web and Jabber room histories stay separate: a public room has a matching MUC, but no web message appears in it | Bridging messages is the time-boxed Phase 10 stretch; the README states the limit | ✓ Good — Phase 9 |
| The bridge's half-day box counts work time (about 30 min), not the wall clock spent waiting for the human hand check, so the bridge shipped | User accepted the ship at Phase 10 UAT on 2026-11-30; recorded as a verification override | ✓ Good — Phase 10 |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-11-30 after v1.0 milestone*
