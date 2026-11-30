# Requirements: Online Chat Server

**Defined:** 2026-11-27
**Core Value:** A reviewer runs `docker compose up` in the repository root and every core requirement (document sections 1–5) works as written when they click through it.

## v1 Requirements

Requirements for the jam submission. Each maps to roadmap phases. The source document is `.planning/reference/requirements-v4.txt`.

### Accounts and Authentication

- [x] **AUTH-01**: User can register with an email, a password and a username; no email verification is required
- [x] **AUTH-02**: Registration is refused when the email or the username is already taken (compared without regard to letter case)
- [x] **AUTH-03**: A username is 3–32 characters from `a-z`, `0-9`, `.`, `_`, `-`, so that it also works as a Jabber address, and it cannot be changed after registration
- [x] **AUTH-04**: User can sign in with email and password
- [x] **AUTH-05**: User stays signed in after closing and reopening the browser; the sign-in form has a "Keep me signed in" checkbox, checked by default, and unchecking it ends the login when the browser closes
- [x] **AUTH-06**: User can sign out, which ends only the current browser session; sessions in other browsers stay signed in
- [x] **AUTH-07**: User can request a password reset by email and set a new password through the emailed link, which works once and expires
- [x] **AUTH-08**: Signed-in user can change their password after entering the current one
- [x] **AUTH-09**: Passwords are stored only in hashed form
- [x] **AUTH-10**: User can delete their account: the account is removed, every room they own is deleted with all its messages, files and images, and their membership in other rooms is removed
- [x] **AUTH-11**: After an account is deleted, that user's messages in other users' rooms and in personal dialogs remain and show the author as "deleted user"
- [x] **AUTH-12**: Repeated failed sign-in attempts and repeated password reset requests are rate limited

### Sessions

- [x] **SESS-01**: User can view a list of their active sessions with browser and IP details, with the current session marked
- [x] **SESS-02**: User can log out selected sessions from that list; a logged-out session loses access at once, including its open chat connections
- [x] **SESS-03**: A session stays valid until the user logs it out or it expires; there is no logout for inactivity
- [x] **SESS-04**: A password reset logs out all of the user's sessions; a password change keeps the other sessions signed in

### Presence

- [x] **PRES-01**: User sees every contact and every room member as online, AFK or offline
- [x] **PRES-02**: A user appears online while they are active in at least one open browser tab
- [x] **PRES-03**: A user appears AFK only when none of their open tabs has had any interaction for more than 1 minute
- [x] **PRES-04**: A user appears offline only when they have no open tab with the application
- [x] **PRES-05**: A presence change is visible to other users within 2 seconds

### Contacts and Friends

- [x] **FRND-01**: User has a personal friend list, shown as the contacts list with each friend's presence
- [x] **FRND-02**: User can send a friend request to a username, with an optional text
- [x] **FRND-03**: User can send a friend request from the member list of a room
- [x] **FRND-04**: The recipient can accept or decline a friend request; the two users become friends only on acceptance
- [x] **FRND-05**: User can remove a friend from their friend list
- [x] **FRND-06**: User can ban another user; the ban ends their friendship, and the banned user can no longer send them personal messages, friend requests or room invitations
- [x] **FRND-07**: After a user-to-user ban, the existing personal message history stays visible to both users and is read-only
- [x] **FRND-08**: User can lift a ban they placed
- [x] **FRND-09**: Two users can exchange personal messages only while they are friends and neither has banned the other

### Chat Rooms

- [x] **ROOM-01**: User can create a room with a unique name, a description and a visibility of public or private, and becomes its owner
- [x] **ROOM-02**: User can browse a catalog of public rooms showing each room's name, description and current number of members
- [x] **ROOM-03**: User can search the public room catalog by text
- [x] **ROOM-04**: User can join any public room unless they are banned from it
- [x] **ROOM-05**: A private room does not appear in the catalog and can be joined only through an invitation
- [x] **ROOM-06**: A room member can invite another user to a private room by username; the invited user sees the invitation and accepts or declines it
- [x] **ROOM-07**: User can leave a room they are a member of; the owner cannot leave their own room
- [x] **ROOM-08**: The owner can delete the room, which permanently deletes all its messages, files and images
- [x] **ROOM-09**: The owner can change the room's name, description and visibility; making a room private keeps its current members

### Room Roles and Moderation

- [x] **MOD-01**: Each room has exactly one owner, who is always an admin and cannot lose admin rights
- [x] **MOD-02**: An admin can give admin rights to a room member
- [x] **MOD-03**: An admin can remove admin rights from another admin, but not from the owner
- [x] **MOD-04**: An admin can delete any message in the room
- [x] **MOD-05**: An admin can remove a member from the room; a removed member is banned and cannot rejoin until taken off the ban list
- [x] **MOD-06**: An admin can ban a member from the room
- [x] **MOD-07**: An admin can view the room's banned users with who banned each one and when
- [x] **MOD-08**: An admin can remove a user from the room's ban list
- [x] **MOD-09**: A user who loses access to a room at once loses its messages, files and images in the interface, in direct requests and on already open connections

### Messaging

- [x] **MSG-01**: A room member can send a message of plain or multiline UTF-8 text with emoji, up to 3 KB
- [x] **MSG-02**: A personal dialog works like a room with exactly two participants and the same message and attachment features, without admins
- [x] **MSG-03**: User can reply to a message; the reply shows the original message quoted, or a "message deleted" note when the original is gone
- [x] **MSG-04**: User can edit their own message; an edited message shows a gray "edited" mark
- [x] **MSG-05**: User can delete their own message
- [x] **MSG-06**: Messages are stored persistently and shown in chronological order
- [x] **MSG-07**: User can scroll back through old history, which loads as they scroll, and it stays usable in a chat with 10,000 or more messages
- [x] **MSG-08**: Messages sent while a user was offline are shown when the user next opens the application
- [x] **MSG-09**: A sent message reaches online recipients within 3 seconds
- [x] **MSG-10**: After a lost connection is restored, the user sees every message sent in the meantime, each exactly once
- [x] **MSG-11**: User sees when another participant of the open chat is typing

### Attachments

- [x] **ATT-01**: User can attach images and files of any type to a message with an upload button
- [x] **ATT-02**: User can attach an image or file by pasting it into the message input
- [x] **ATT-03**: User can attach a file by dragging it onto the chat
- [x] **ATT-04**: An attachment keeps its original file name, and the sender can add an optional comment to it
- [x] **ATT-05**: A file larger than 20 MB or an image larger than 3 MB is refused with a clear message
- [x] **ATT-06**: An attachment can be viewed or downloaded only by current members of its room or the two participants of its personal dialog
- [x] **ATT-07**: A file stays stored after its uploader loses access to the room; the uploader can then no longer see, download or manage it
- [x] **ATT-08**: Uploaded files are stored on the server's local file system and survive a restart
- [x] **ATT-09**: Images are shown inside the message; other files are shown as a card with name and comment and are downloaded instead of opened in the browser

### Notifications

- [x] **NOTF-01**: A room with unread messages shows an unread indicator next to its name
- [x] **NOTF-02**: A contact with unread personal messages shows an unread indicator next to their name
- [x] **NOTF-03**: The unread indicator of a chat clears when the user opens that chat
- [x] **NOTF-04**: The browser tab title shows the number of unread messages

### User Interface

- [x] **UI-01**: Sign in, register and forgot-password screens follow the wireframes, including the confirm-password field on registration
- [x] **UI-02**: The main screen has a top menu (Public Rooms, Private Rooms, Contacts, Sessions, Profile, Sign out), the rooms and contacts list on the left, messages in the centre, the message input at the bottom and the room members panel on the right
- [x] **UI-03**: After the user enters a room, the room list compacts accordion-style
- [x] **UI-04**: The right panel shows the room's visibility, owner, admins and members with their presence
- [x] **UI-05**: The chat scrolls to a new message only when the user is already at the bottom, and never moves while the user reads older messages
- [x] **UI-06**: The message input supports multiline text, an emoji picker, attaching files and a "replying to" chip that can be cancelled
- [x] **UI-07**: Admin actions are reached from menus and performed in modal dialogs, with a "Manage room" dialog holding the tabs Members, Admins, Banned users, Invitations and Settings
- [x] **UI-08**: The application looks like a classic web chat, not a social network or collaboration suite

### Capacity and Reliability

- [x] **PERF-01**: The server supports 300 simultaneously connected users
- [x] **PERF-02**: A single room works with up to 1000 participants
- [x] **PERF-03**: A user can belong to any number of rooms; the system is sized for about 20 rooms and 50 contacts per user
- [x] **PERF-04**: Messages remain stored and available across restarts, for years
- [x] **PERF-05**: Membership, room bans, file access rights, message history and owner/admin rights stay consistent when actions happen at the same time

### Delivery

- [x] **DEPL-01**: `docker compose up` in the repository root builds and starts the whole application from a fresh clone with no other setup
- [x] **DEPL-02**: The project is published in a public GitHub repository
- [x] **DEPL-03**: Password reset mail arrives in a mail catcher inbox that a reviewer opens in the browser; real SMTP is used instead when its environment variables are set
- [x] **DEPL-04**: The README gives the run steps, the ports and the credentials a reviewer needs
- [x] **DEPL-05**: A documented command or environment flag creates demo data: demo users, a public room with 10,000 or more messages and a pending friend request; nothing is created by default

### Jabber (XMPP)

- [x] **XMPP-01**: User can log in from a Jabber client with their web username and password
- [x] **XMPP-02**: Jabber users on the same server can exchange one-to-one messages and see each other's presence
- [x] **XMPP-03**: Public rooms can be joined from a Jabber client as multi-user chats
- [x] **XMPP-04**: Personal messages sent from Jabber clients on a.chat.test obey the same friends-only and ban rules as the web application; senders on the federated peer domain b.chat.test are exempt (Phase 10 D-05)
- [x] **XMPP-05**: Two servers started by docker compose federate: a user on server A and a user on server B can exchange messages in both directions
- [x] **XMPP-06**: A load test, started by one documented command, connects 50 or more clients to server A and 50 or more to server B, sends messages A to B and back, and reports how many were delivered and how fast
- [x] **XMPP-07**: A site admin account is created at first start from environment variables, with documented default credentials
- [x] **XMPP-08**: The site admin can open a connection dashboard that lists the connected Jabber clients and the server-to-server links
- [x] **XMPP-09**: The site admin can view federation traffic statistics taken from real measurements
- [x] **XMPP-10**: The Jabber server is ejabberd running as a container, and the load test and bridge code use the slixmpp Python library
- [x] **XMPP-11**: A message sent from the web interface reaches the recipient's Jabber client, and a message sent from a Jabber client appears in the web interface (time-boxed attempt; if it is dropped, the README states the supported level)

## v2 Requirements

Deferred. Tracked but not in the current roadmap.

### Notifications

- **NOTF-05**: User receives desktop notifications for messages in chats that are not in focus

### Messaging

- **MSG-12**: User can search messages within a chat
- **MSG-13**: User can mention another user and see mentions highlighted
- **MSG-14**: User can jump to the first unread message of a chat

### Attachments

- **ATT-10**: Images are shown as thumbnails with a full-size viewer

### Jabber (XMPP)

- **XMPP-12**: Web user can add a user of another server as a contact
- **XMPP-13**: Users of another server can join rooms across federation
- **XMPP-14**: Jabber clients get message archive, offline storage, message carbons, stream resumption and typing states

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Email verification at registration | The source document says it is not required |
| Forced periodic password change | The source document says it is not required |
| Automatic logout on inactivity | The source document says it is not required |
| Recovery of deleted messages | The source document says it is not required |
| Changing a username | The source document makes the username immutable |
| Reactions, threads, polls, pinned messages, stickers | The application must resemble a classic web chat, not a social network or collaboration suite |
| Voice or video calls, screen sharing | Not in the source document |
| End-to-end encryption | Conflicts with server-side history, offline delivery and admin deletion |
| OAuth, social login, single sign-on | Reviewers must not need outside accounts |
| Cloud or object storage for files | The source document requires the local file system |
| Rich text or markdown messages, link previews | Not in the source document; adds sanitising risk |
| Redis, a message broker or several backend workers | One process covers 300 users; extra services are extra ways to fail on a reviewer's machine |
| User profiles with avatars, bios or status text | Not in the source document |
| Room roles beyond owner, admin and member | The source document defines exactly three |
| An XMPP server written in Python | Research found no usable library; ejabberd is used instead |
| Jabber features beyond this list (OMEMO, HTTP file upload, PubSub, Jingle) | Not required by the source document |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| AUTH-01 | Phase 1 | Complete |
| AUTH-02 | Phase 1 | Complete |
| AUTH-03 | Phase 1 | Complete |
| AUTH-04 | Phase 1 | Complete |
| AUTH-05 | Phase 1 | Complete |
| AUTH-06 | Phase 1 | Complete |
| AUTH-07 | Phase 1 | Complete |
| AUTH-08 | Phase 1 | Complete |
| AUTH-09 | Phase 1 | Complete |
| AUTH-10 | Phase 8 | Complete |
| AUTH-11 | Phase 8 | Complete |
| AUTH-12 | Phase 1 | Complete |
| SESS-01 | Phase 1 | Complete |
| SESS-02 | Phase 2 | Complete |
| SESS-03 | Phase 1 | Complete |
| SESS-04 | Phase 1 | Complete |
| PRES-01 | Phase 4, Phase 7 | Complete |
| PRES-02 | Phase 4 | Complete |
| PRES-03 | Phase 4 | Complete |
| PRES-04 | Phase 4 | Complete |
| PRES-05 | Phase 4 | Complete |
| FRND-01 | Phase 7 | Complete |
| FRND-02 | Phase 7 | Complete |
| FRND-03 | Phase 7 | Complete |
| FRND-04 | Phase 7 | Complete |
| FRND-05 | Phase 7 | Complete |
| FRND-06 | Phase 7 | Complete |
| FRND-07 | Phase 7 | Complete |
| FRND-08 | Phase 7 | Complete |
| FRND-09 | Phase 7 | Complete |
| ROOM-01 | Phase 2 | Complete |
| ROOM-02 | Phase 2 | Complete |
| ROOM-03 | Phase 2 | Complete |
| ROOM-04 | Phase 2 | Complete |
| ROOM-05 | Phase 6 | Complete |
| ROOM-06 | Phase 6 | Complete |
| ROOM-07 | Phase 2 | Complete |
| ROOM-08 | Phase 6 | Complete |
| ROOM-09 | Phase 6 | Complete |
| MOD-01 | Phase 6 | Complete |
| MOD-02 | Phase 6 | Complete |
| MOD-03 | Phase 6 | Complete |
| MOD-04 | Phase 6 | Complete |
| MOD-05 | Phase 6 | Complete |
| MOD-06 | Phase 6 | Complete |
| MOD-07 | Phase 6 | Complete |
| MOD-08 | Phase 6 | Complete |
| MOD-09 | Phase 6 | Complete |
| MSG-01 | Phase 2 | Complete |
| MSG-02 | Phase 7 | Complete |
| MSG-03 | Phase 3 | Complete |
| MSG-04 | Phase 3 | Complete |
| MSG-05 | Phase 3 | Complete |
| MSG-06 | Phase 2 | Complete |
| MSG-07 | Phase 3 | Complete |
| MSG-08 | Phase 2 | Complete |
| MSG-09 | Phase 2 | Complete |
| MSG-10 | Phase 2 | Complete |
| MSG-11 | Phase 3 | Complete |
| ATT-01 | Phase 5 | Complete |
| ATT-02 | Phase 5 | Complete |
| ATT-03 | Phase 5 | Complete |
| ATT-04 | Phase 5 | Complete |
| ATT-05 | Phase 5 | Complete |
| ATT-06 | Phase 5 | Complete |
| ATT-07 | Phase 5 | Complete |
| ATT-08 | Phase 5 | Complete |
| ATT-09 | Phase 5 | Complete |
| NOTF-01 | Phase 4 | Complete |
| NOTF-02 | Phase 7 | Complete |
| NOTF-03 | Phase 4 | Complete |
| NOTF-04 | Phase 4 | Complete |
| UI-01 | Phase 1 | Complete |
| UI-02 | Phase 2 | Complete |
| UI-03 | Phase 2 | Complete |
| UI-04 | Phase 4 | Complete |
| UI-05 | Phase 3 | Complete |
| UI-06 | Phase 5 | Complete |
| UI-07 | Phase 6 | Complete |
| UI-08 | Phase 2 | Complete |
| PERF-01 | Phase 8 | Complete |
| PERF-02 | Phase 8 | Complete |
| PERF-03 | Phase 8 | Complete |
| PERF-04 | Phase 2 | Complete |
| PERF-05 | Phase 8 | Complete |
| DEPL-01 | Phase 1 | Complete |
| DEPL-02 | Phase 8 | Complete |
| DEPL-03 | Phase 1 | Complete |
| DEPL-04 | Phase 8 | Complete |
| DEPL-05 | Phase 8 | Complete |
| XMPP-01 | Phase 9 | Complete |
| XMPP-02 | Phase 9 | Complete |
| XMPP-03 | Phase 9 | Complete |
| XMPP-04 | Phase 9 | Complete |
| XMPP-05 | Phase 10 | Complete |
| XMPP-06 | Phase 10 | Complete |
| XMPP-07 | Phase 10 | Complete |
| XMPP-08 | Phase 10 | Complete |
| XMPP-09 | Phase 10 | Complete |
| XMPP-10 | Phase 9 | Complete |
| XMPP-11 | Phase 10 | Complete |

PRES-01 is split across two phases: Phase 4 delivers presence for every room member, and Phase 7 delivers presence for every contact together with FRND-01.

**Coverage:**
- v1 requirements: 101 total
- Mapped to phases: 101
- Unmapped: 0

---
*Requirements defined: 2026-11-27*
*Last updated: 2026-11-28 after Phase 4 planning (PRES-01 split)*
