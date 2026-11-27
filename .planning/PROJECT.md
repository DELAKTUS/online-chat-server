# Online Chat Server

## What This Is

A classic web-based online chat application: user registration and authentication, public and private chat rooms, one-to-one personal messaging, contacts/friends, file and image sharing, basic moderation and administration, persistent message history, notifications and online presence indicators. It is a submission for the "AI herders jam" (requirements v4, dated 2026-04-18) and is checked by jam reviewers who clone a public GitHub repository and run `docker compose up`. It targets moderate scale: up to 300 simultaneously connected users.

## Core Value

A reviewer runs `docker compose up` in the repository root and every core requirement (document sections 1–5) works as written when they click through it.

## Requirements

### Validated

(None yet — ship to validate)

### Active

**Accounts and authentication**

- [ ] Self-registration with email, password and a unique username; email is unique; username is immutable after registration; no email verification
- [ ] Sign in with email and password; login persists across browser close/reopen
- [ ] Sign out ends the current browser session only; other sessions stay valid
- [ ] Password reset by emailed link, and password change for logged-in users; passwords stored hashed; no forced periodic change
- [ ] "Delete account": the account is removed, rooms owned by the user are deleted with all their messages, files and images permanently, and membership in other rooms is removed

**Presence and sessions**

- [ ] Presence statuses online, AFK and offline, shown for contacts and room members
- [ ] AFK only when all open tabs have had no interaction for more than 1 minute; online when active in at least one tab; offline only when all tabs are closed or offloaded by the browser
- [ ] Correct behaviour when the same user has several tabs open
- [ ] Active sessions screen: list of sessions with browser/IP details, log out selected sessions; no automatic logout on inactivity

**Contacts / friends**

- [ ] Personal friend list per user
- [ ] Friend request by username or from a room's user list, with optional text; the recipient must confirm
- [ ] Remove a friend
- [ ] User-to-user ban: the banned user cannot contact the banning user in any way, new personal messaging between them is blocked, existing personal history stays visible but read-only (frozen), and the friendship is terminated
- [ ] Personal messages only between friends where neither side has banned the other

**Chat rooms**

- [ ] Any registered user can create a room with name (unique), description, visibility (public or private), owner, admins, members and a banned-users list
- [ ] Public room catalog showing name, description and current member count, with simple search; any authenticated user can join a public room unless banned from it
- [ ] Private rooms are not in the catalog and are joined by invitation only; users can invite other users to private rooms
- [ ] Users leave rooms freely; the owner cannot leave and can only delete the room
- [ ] Deleting a room permanently deletes all its messages, files and images
- [ ] One owner per room, always an admin and unable to lose admin rights
- [ ] Admins can delete messages, remove members, ban members, view the banned list with who banned each user, unban, and remove admin status from other admins except the owner
- [ ] The owner can do everything an admin can, remove any admin, remove any member and delete the room
- [ ] Removal by an admin is a ban: the user leaves the room and cannot rejoin until removed from the ban list
- [ ] A user who loses access to a room loses its messages in the UI and all its files and images; the files stay stored unless the room is deleted

**Messaging**

- [ ] A personal dialog is a chat with exactly two fixed participants and the same message and attachment features as a room; it has no admins
- [ ] Messages carry plain text, multiline text, emoji, attachments and a reply/reference to another message; text is UTF-8 and at most 3 KB
- [ ] A reply shows the replied-to message quoted or outlined
- [ ] Users edit their own messages; an edited message shows a gray "edited" indicator
- [ ] Messages are deleted by their author, or by room admins in room chats; deleted messages need not be recoverable
- [ ] Messages are stored persistently and shown in chronological order, with infinite scroll into old history
- [ ] Messages sent to an offline user are persisted and shown when they next open the application

**Attachments**

- [ ] Send images and arbitrary file types by upload button and by copy and paste
- [ ] The original file name is preserved; an optional comment can be added
- [ ] Files and images are downloadable only by current room members or the participants of the personal chat
- [ ] A file stays stored after its uploader loses room access, but the uploader can no longer see, download or manage it
- [ ] Files are stored on the local file system; maximum file size 20 MB, maximum image size 3 MB

**Notifications**

- [ ] An unread indicator appears next to a room or contact with unread messages and clears when the user opens that chat
- [ ] Presence changes appear with low latency

**Capacity, performance, reliability**

- [ ] Up to 300 simultaneous users; a room may hold up to 1000 participants; a user may belong to an unlimited number of rooms (sizing: about 20 rooms and 50 contacts per user)
- [ ] A sent message reaches recipients within 3 seconds; presence updates propagate in under 2 seconds
- [ ] The application stays usable in a room with at least 10,000 messages
- [ ] Messages remain available for years
- [ ] Membership, room bans, file access rights, message history and admin/owner permissions stay consistent

**User interface**

- [ ] Typical web chat layout: top menu, message area in the centre, message input at the bottom, rooms and contacts list on the side
- [ ] After entering a room the room list compacts accordion-style; room members are shown on the right with their online statuses
- [ ] The chat window scrolls to new messages only when the user is already at the bottom, never forces a scroll while the user reads older messages, and loads older history by infinite scroll
- [ ] The input area supports multiline text, emoji, file/image attachment and reply to a message
- [ ] Admin actions (ban/unban user, remove member, manage admins, view banned users, delete messages, delete room) are reached from menus and done in modal dialogs
- [ ] The look is a classic web chat, not a modern social network or collaboration suite

**Jabber (XMPP) — advanced, built after the core**

- [ ] Users can connect to the server with a Jabber client
- [ ] Servers federate: messages travel between two servers, set up in docker compose
- [ ] Load test of the federation: 50+ clients on server A and 50+ on server B, messaging from A to B and back
- [ ] Admin screens specific to Jabber: a connection dashboard and federation traffic statistics
- [ ] The Jabber support uses an existing XMPP library for the chosen stack

**Delivery**

- [ ] The project lives in a public GitHub repository
- [ ] The project builds and runs with `docker compose up` in the repository root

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
- **Open points in the source, to settle during phase discussion:**
  - Section 4.1.1 says rooms and contacts are on the right; the wireframe draws that column on the left (labelled "RIGHT SIDEBAR") with members/context on the right.
  - "Message queues on server" in Stage 1 is not explained further.
  - The wireframe shows a "Make admin" action; section 2.4.7 lists only removing admin status.
  - The wireframe's Settings tab edits room name, description and visibility; section 2 does not describe editing a room.
  - The sign-in wireframe has a "Keep me signed in" checkbox; section 2.1.3 only requires persistent login.
- **Repository state at initialization:** greenfield. It holds only agent rules (`AGENTS.md`, `CLAUDE.md`) and one hook.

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
| Full scope: core sections 1–5 plus the advanced Jabber section 6 | The user wants everything | — Pending |
| Core is finished and verified before Jabber; Jabber is built in the order client login, federation, load test, admin screens | Only a few days are available, and the source makes Jabber conditional on finishing the core | — Pending |
| Backend in Python + FastAPI with PostgreSQL | User's choice | — Pending |
| Frontend as a React + TypeScript single-page app | User's choice | — Pending |
| Password reset mail through a mail catcher by default, real SMTP by environment variables | Reviewers run it with no mail account | — Pending |
| "Done" is judged by reviewers running `docker compose up` and clicking through the requirements | The jam's submission rule | — Pending |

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
*Last updated: 2026-11-27 after initialization*
