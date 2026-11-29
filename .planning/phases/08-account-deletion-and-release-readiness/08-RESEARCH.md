# Phase 8: Account Deletion and Release Readiness - Research

**Researched:** 2026-11-27
**Domain:** Cross-cutting account purge in PostgreSQL + in-process hub, demo seed, asyncio WebSocket capacity check, PostgreSQL race tests, reviewer README, GitHub publication and CI
**Confidence:** MEDIUM-HIGH. The Phase 8 mechanics (lock order, FK behaviour, race harness, seed SQL, websockets client API, container limits) were verified by probes this session. Everything that Phases 2 to 7 build is not in the code yet; those names are taken from their CONTEXT files and logged as assumptions.

## Summary

Phase 8 adds very little new machinery. Account deletion is one service method in the existing `UserService` (it already holds the current-password re-check that answers 403), built on the two-part write-step/after-commit shape that Phases 2 and 6 fix. Its correctness rests on three things that this research verified against a real PostgreSQL 18 container: (1) the deletion must take `SELECT ... FOR UPDATE` on the `users` row **before** it collects owned rooms, otherwise a room the user creates in between makes the final `DELETE FROM users` fail with `ForeignKeyViolation rooms_owner_id_fkey`, and that lock alone deadlocks with the owner's own send or invitation, which lock the chat row before the user row (Pitfall 1); (2) a concurrent join into a room being deleted waits on the FK lock and then fails with `ForeignKeyViolation`, which must map to 404, never 500; (3) the D-11 `usernames` registry makes a register-vs-delete race fail instantly with `UniqueViolation usernames_pkey` with no lock wait at all.

The release work is mostly text and configuration: a seed module run with `docker compose exec backend python -m app.seed`, one bulk `INSERT ... SELECT generate_series` for 10,500 messages (format verified: `to_char(g, 'FM99,999')` gives "Message 1,000 of 10,500"), a README with fixed sections, a GitHub Actions workflow pinned to `actions/checkout` v7.0.1, and a `gh` flow gated by user confirmations. The capacity check needs no new dependency: `websockets` 17.4 and `uvloop` 0.23.0 are already in the backend image through `uvicorn[standard]`. The script must live under `backend/` (the backend image is built from `./backend`, so the root `scripts/` directory is not in it), and its blocking `urllib` calls must run in a thread pool, or they stall the event loop that timestamps deliveries.

PERF-05 race tests follow a pattern this research ran end to end: actor A runs its write step on its own `AsyncSession` without committing; actor B runs the full service call in an `asyncio` task; a third connection polls `pg_stat_activity.wait_event_type = 'Lock'` for B's backend pid; then A commits and the invariant is queried. With the room-row lock the probe gave "B waited=True join=403 banned members=0"; with the lock removed it gave "B waited=False join=201 banned members=1". So the same test proves the lock (K020) by failing when the lock is gone.

**Primary recommendation:** Build `user_service.delete_account` as: verify password, lock the user row, collect targets and owned rooms in `chat_id` order, run the Phase 6 room-deletion write step per room, delete the user row, commit once, then run the collected after-commit work. Build every other deliverable on code that already exists: the user-creation part of `AuthService.register` below the limiter, the session-issuing part of `AuthService.login`, the throwaway Postgres in `tests/conftest.py`, `scripts/smoke.py` for CI, and the compose file under a second project name.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Delete account confirmation and exit
- **D-01:** The `/profile` page gets a "Delete account" section below the change-password form, with a [Delete account] button. This is the only entry point. [AUTH-10] [S-45]
- **D-02:** The button opens the destructive confirmation dialog of the S-21 convention. Title "Delete your account?". It has a "Current password" field, an action button [Delete account] and [Cancel], with first focus on Cancel. The server re-checks the password the way change password does. A wrong password answers 403 "Current password is incorrect" and the dialog stays open with that error. It never answers 401, because `frontend/src/api/client.ts` sends a 401 to `/login?session=ended`. [AUTH-10] [S-45]
- **D-03:** The dialog lists every room the user owns as "#name — N members", or shows "You own no rooms." It states that these rooms are deleted with all their messages, files and images, that the user leaves every other room, and that their messages there and in personal dialogs stay and show as "deleted user". Names and member counts come in one response from one grouped query (K029, K032). The count is the same figure as "Members (N)". [AUTH-10, AUTH-11] [S-45]
- **D-04:** After commit every session of the user is gone and every socket of the user is closed with 4401. The deleting tab does a full page load of `/login?account=deleted`, and the login page shows "Your account has been deleted." The deleting tab sets a flag when it submits. Until its own navigation to `/login?account=deleted`, the flag suppresses both its 4401 handler and the 401 redirect in `frontend/src/api/client.ts`, so it never shows the session-ended notice instead. The user's other tabs and devices follow the session-ended path to `/login?session=ended`. [AUTH-10] [S-45]

### Deleted user's leftover records
- **D-05:** Room bans the deleted user issued in rooms that survive stay in force. `room_bans.banned_by` is nullable with ON DELETE SET NULL, and the Banned users list shows "deleted user" as the banner. A remaining admin can still unban. Ban rows where the deleted user is the banned one go with the user. [AUTH-10, MOD-07] [S-45] — **Reversibility:** costly — the migration that creates `room_bans` declares `banned_by` nullable with ON DELETE SET NULL and `user_id` with ON DELETE CASCADE. Phase 2's migrations create the table (`02-CONTEXT.md` D-47). Changing it later is a migration, and lifting bans cannot be undone.
- **D-06:** Pending room invitations the deleted user sent are cancelled: `room_invitations.inviter_id` is NOT NULL with ON DELETE CASCADE. Invitations addressed to the deleted user go too. An invitee who tries to accept a cancelled invitation gets the same 404 handling as an invitation to a deleted room. [AUTH-10, ROOM-06] [S-45] — **Reversibility:** costly — Phase 6 builds this FK clause in its first `room_invitations` migration.
- **D-07:** Friendships, pending friend requests in both directions and user-to-user bans in both directions are deleted with the account (ON DELETE CASCADE). [AUTH-10, FRND-01, FRND-06] [S-45] — **Reversibility:** costly — Phase 7 builds these FK clauses in its first migrations.
- **D-08:** Dialogs survive the deletion of a participant. The dialog chat, its messages (author NULL) and its files stay. Only the deleted user's `chat_members` row and the dialog's `dm_pairs` row go. Phase 7 builds `dm_pairs.user_low` and `dm_pairs.user_high` with ON DELETE CASCADE: the pair row goes, while the `chats` row, its messages and the other participant's `chat_members` row stay. Dialog listing reads `chat_members`, not `dm_pairs`. The remaining participant cannot post, because no friendship is left (S-40). When the second participant is deleted too, the dialog still stays: source 2.1.5 deletes only owned rooms. [AUTH-10, AUTH-11] [S-45]
- **D-09:** Files the deleted user uploaded to chats they did not own stay stored and reachable by current members. `attachments.uploader_id` is nullable with ON DELETE SET NULL. [AUTH-10, ATT-08] [S-45] — **Reversibility:** costly — Phase 5 builds this FK clause in its first `attachments` migration; a CASCADE would destroy files in other people's rooms.
- **D-10:** Wherever a deleted user appears as an actor (banned by, uploader, message author), the UI shows the same label "deleted user". The API keeps the id field and the resolved object side by side (K032), and both are null. The UI renders null through the one label code that message rows use. [AUTH-11] [S-45]

### Username and email after deletion
- **D-11:** A deleted username is never registered again. A one-column `usernames` registry table (username as primary key, no other data) gets a row for every username, backfilled from `users` by migration. `users.username` references it. The shared user-creation path, used by registration, the demo seed and the capacity setup, inserts the registry row in the same transaction as the user row, and account deletion never deletes it. A taken or retired name hits the primary key, which maps to the existing 409 "Username already taken". So a register racing the deletion of the same name is refused by the database, not by a code check. Fallback if the user rejects this reading: no registry table, and the name is free again at once, like the email (D-12). The README states this in one line. (advisor's reading; confirm if wrong: the source is silent on username reuse, a reviewer who deletes "bob" and registers "bob" again is refused, and the opposite choice cannot be undone once a Jabber address is reused on a federated server.) [AUTH-10, AUTH-03, XMPP-01] [S-45] — **Reversibility:** one-way — once a freed name is reused, remote rosters, MAM archives and old mentions point at a new person; Phase 9 plans on names never being reused.
- **D-12:** The deleted account's email is free again at once. Nothing keeps it. [AUTH-10] [S-45]

### What other users see
- **D-13:** Leaving the user's other rooms goes through the common lost-access path, so co-members get `member.left` and their member panels drop the user live. Each owned room is deleted through the Phase 6 room-deletion service (K010): its write step runs inside the deletion transaction and its after-commit work runs after commit (`06-CONTEXT.md` D-36). So its members get the room-deleted behaviour and notice of S-36 and S-59. [AUTH-10] [S-45]
- **D-14:** One new event, `user.deleted`, shaped in the Phase 2 envelope as `{"type": "user.deleted", "user": {"id": <id>}}`. It goes after commit to every `chat:{id}` the user belonged to (rooms and dialogs) and to the `user:{id}` topic of every user who had a friendship, a pending friend request or a user ban, in either direction, with them. The target ids are collected inside the transaction before the delete. On receipt a client relabels cached messages of that author as "deleted user", drops the user from member lists, the Contacts page lists, pending requests and ban lists, and sends no extra request. It also sets that user's dialog partner to null and `can_post` to false in its cached chat list. The dialog row then moves from CONTACTS to PAST DIALOGS as "deleted user (read-only)", and the dialog header and right panel relabel as `07-CONTEXT.md` D-16, D-19 and D-20 set. A tab with that dialog open applies the live freeze of `07-CONTEXT.md` D-26 and shows the D-24 notice. No `friendship.deleted` is sent. The payload holds only the id, as the removal-event rule of `02-CONTEXT.md` D-03 and D-48 sets: a deleted user has no object left and clients only relabel by id. The handler is idempotent, because a client may get several copies. [AUTH-10, AUTH-11] [S-45]
- **D-36:** Invitees of the cancelled invitations of D-06 learn of it live. Inside the deletion transaction, before the delete, the service collects the `(invitee_id, chat_id)` pairs of pending invitations the user sent to rooms they did not own. After commit it sends Phase 6's `invitation.deleted` with the `chat_id` to each invitee's `user:{id}` topic (`06-CONTEXT.md` D-21), as a user ban does (`07-CONTEXT.md` D-28). Invitations into the user's owned rooms are announced by the Phase 6 room-deletion service. [AUTH-10, ROOM-06] [S-45]
- **D-38:** Account deletion is one service function with the two-part shape of the room services (`02-CONTEXT.md` D-51, `06-CONTEXT.md` D-36). In one transaction it collects the event targets of D-14 and D-36, runs the room-deletion write step for each owned room and deletes the `users` row. It commits once, then runs all after-commit work: the socket closes of D-04, the collected room-deletion work, `user.deleted` and `invitation.deleted`. Phase 9 adds its Jabber kick and ejabberd cleanup to this work (`09-CONTEXT.md` D-14, D-15). A failure in after-commit work logs a warning and never fails the deletion. [AUTH-10, XMPP-01] [S-45]

### Demo data
- **D-15:** Demo data is created by one documented command with the stack running: `docker compose exec backend python -m app.seed`. There is no environment flag. A plain `docker compose up` creates no demo users, rooms or requests. [DEPL-05] [S-47]
- **D-16:** The seed writes everything in one transaction. Demo data counts as present when a room `general` exists whose owner is `carol` with email `carol@chat.test`. Then the seed prints "Demo data already present" and the logins, writes nothing and exits 0. Otherwise, any user, retired name or room that already holds a demo username, a demo email or the name `general` is a conflict: the seed rolls back, names it and exits non-zero. The README Demo data section says that `docker compose down -v` resets the stack so the seed can run again, for example after a demo user was deleted. [DEPL-05] [S-47]
- **D-17:** The demo logins are `alice`, `bob`, `carol`, `dave` and `eve`, with emails `<name>@chat.test` and one shared password `demo-pass`. They are created one at a time through the same user-creation code as registration, below the HTTP rate limiter, so they are Jabber logins at once with no sync step (`09-CONTEXT.md` D-01, D-05). One pending friend request goes from bob to alice: alice sees it as incoming and bob as outgoing. [DEPL-05, FRND-04] [S-47]
- **D-18:** The seed creates the required minimum only: the five users, one public room `general` owned by carol with all five users as members, and the pending request. No private rooms, dialogs, attachments or bans are seeded. carol owns the room, so a reviewer who tries account deletion on alice or bob keeps the 10,000-message room. [DEPL-05] [S-47]
- **D-19:** `#general` holds 10,500 messages with the text "Message N of 10,500", authored in rotation by the five demo users. Timestamps spread evenly over the 12 months before the seed runs, rising with `seq` from 1 to 10,500. The messages are bulk-inserted, the one bulk path S-47 allows. In the same transaction `chats.last_seq` becomes 10,500 and every member's `last_read_seq` becomes 10,500, so the next live message does not collide and nobody starts with 10,500 unread. [DEPL-05, MSG-07] [S-47]
- **D-37:** The seed creates `general` and its memberships with the write steps of the Phase 2 room create and join services (`02-CONTEXT.md` D-51), inside its one transaction (D-16). After commit it runs the room-create after-commit step for `general`, where Phase 9 creates the room's MUC (`09-CONTEXT.md` D-23). If ejabberd is not reachable then, the Phase 9 reconcile creates the MUC within 5 minutes (`09-CONTEXT.md` D-22), and the seed still exits 0. Hub events from the seed process reach no socket; the seed is meant to run before anyone signs in. [DEPL-05, XMPP-03] [S-47]

### Capacity check
- **D-20:** The capacity check is a committed asyncio script, run by one documented command and executed inside the backend image. It uses `websockets`, locked through `uvicorn[standard]`, and stdlib HTTP for REST calls, as `scripts/smoke.py` does. `httpx` is a dev dependency and is not in the image. It adds no dependency. Its results, with the hardware that produced them, go into the phase verification report, and the README gives a short summary. [PERF-01, PERF-02, PERF-03]
- **D-21:** The check runs in a separate throwaway compose project and ends with `down -v`. It starts only the `web` service and its dependencies (`docker compose -p chat-capacity up -d web`, its own volume, an overridden `WEB_PORT`). No service depends on ejabberd (`09-CONTEXT.md` D-10), so neither Jabber server starts, and the host ports 5222 and 5223 of Phases 9 and 10 are never bound twice. It never touches the reviewer's database. Its traffic goes through nginx on the `web` service. [PERF-01]
- **D-22:** Users, rooms, memberships, friendships and dialogs are created through the service functions the HTTP routes call, below the HTTP limiter: the shared user-creation code (D-17), the Phase 2 room create and join services, and the Phase 7 friend request and accept services, which create each dialog. Nothing is bulk-inserted. Sessions are issued through the same session-issuing step as login, extracted from `AuthService.login` so both share it. Each simulated tab opens the real `/ws` handshake with the session cookie and a matching Origin. Rate limiter and hashing settings stay at their defaults. [PERF-01]
- **D-23:** Data shape: 1000 users, 300 of them connected, one public room with all 1000 as members, and every connected user in about 20 rooms with 50 friends and a dialog with each. Each connected client loads its bootstrap and the 1000-member room's member list once, as the SPA does. Load: 300 sockets sending the Phase 4 activity message at its real rate, a steady REST send rate across rooms and dialogs, and bursts in the 1000-member room. Send and receive times are measured on one process clock. [PERF-01, PERF-02, PERF-03]
- **D-24:** Pass means all four: every bootstrap and member-list load succeeds, every message reaches every connected recipient, the maximum delivery latency is under 3 s, and no socket is closed with 1013. The report also gives the p50, the p99 and the message and socket counts, and the p50 and maximum times of the bootstrap and member-list loads. [PERF-01, PERF-02, PERF-03]

### Concurrency consistency proof
- **D-25:** PERF-05 is proven by deterministic pytest race tests on the throwaway Postgres container. Each actor uses its own connection and commits for real. Actor A takes its lock and holds it. The test waits until `pg_stat_activity` shows actor B waiting on a lock (`wait_event_type = 'Lock'`), then commits A. An invariant query checks the end state, and the losing action answers 403, 404 or 409, never 500. These tests use a committing fixture with TRUNCATE cleanup instead of the savepoint-joined `db` fixture; this is a recorded K001 deviation for race tests only. Each test is shown to fail when its lock or constraint is removed (K020). [PERF-05]
- **D-26:** The race pairs: (1) join vs ban and (2) invitation accept vs ban, then no banned user is a member; (3) concurrent admin demotion, removal or ban touching the owner, then every room keeps its one owner, who is a member and an admin; (4) upload or send-with-attachment vs room delete or ban, then no attachment row remains in a deleted chat and the removed user's download is refused; (5) account deletion vs a join or invitation into a room the user owns, then the room is gone and the loser gets 404; (6) concurrent sends in one chat, then `seq` stays unique and gapless (reuse the Phase 2 test if it exists); (7) registration vs account deletion of the same username, then the name is refused with 409 (D-11). [PERF-05]
- **D-27:** The race tests rely on the per-request policy check of S-32 (Phase 5). They expect every new download request from the removed or banned user, including Range requests, to be refused after the commit. A download already streaming may finish; Phase 8 adds no abort. [PERF-05, ATT-06]

### Reviewer README
- **D-28:** One root `README.md` with fixed sections in this order: what it is; Quick start (clone, `docker compose up`, open http://localhost:8080); Ports; Credentials; Demo data; Capacity check; Jabber; Interpretations and known limits. The Jabber section is left out until Phase 9 fills it; no TODO placeholder is written. Phase 9 adds port 5222 to Ports and client setup and the self-signed certificate note to Jabber. Phase 10 adds the site admin to Credentials, server B's port 5223 with `XMPP_B_C2S_PORT` to Ports, and the load-test command, the server B account command and the supported Jabber level to Jabber, and the federation exemption (`10-CONTEXT.md` D-05) and the incidental Jabber archive (`10-CONTEXT.md` D-16) to Interpretations and known limits. [DEPL-04] [S-46]
- **D-29:** The Ports table lists only host-published ports, each with the environment variable that overrides it. Today it has one row: web, 8080, `WEB_PORT`, with the app at `/` and the Mailpit inbox at `/mailpit/`. One line under the table says every other service is reachable only inside the compose network. [DEPL-04] [S-46]
- **D-30:** One Credentials table holds every login a reviewer types: the demo logins, marked as available after the demo data command; the site admin row that Phase 10 adds with its environment variables; and "Mailpit: no login". The environment-variable column is filled only where a variable exists. Demo passwords get no variable. [DEPL-04, XMPP-07] [S-46]
- **D-31:** "Interpretations and known limits" lists, one line each with the source section it reads, every deliberate reading of ambiguous source text. It includes at least the message-queue reading, "deleted user", retired usernames, the Mailpit inbox on the published port and the Docker Desktop gateway IP on the Sessions screen. The README has no click-through tour. [DEPL-04] [S-46]
- **D-35:** "Interpretations and known limits" also states the attachment limits in bytes: "20 MB" is 20,971,520 bytes per file and "3 MB" is 3,145,728 bytes per image, both inclusive, so 1 MB here is 1,048,576 bytes (source §3.4; `05-CONTEXT.md` D-03). [DEPL-04, ATT-05] [S-46]

### Public repository
- **D-32:** The full git history is published, including `.planning/`, `AGENTS.md` and `.claude/`. Before the first push a scrub greps tracked files for secrets and absolute local paths, and decides what happens to untracked review iteration files. No commit or PR carries a Co-Authored-By or AI-attribution line (K026). (advisor's reading; confirm if wrong: publishing cannot be undone, every commit carries the author's email, and only the user can say whether that email and the planning files may go public.) [DEPL-02] — **Reversibility:** one-way — a public push cannot be recalled.
- **D-33:** At the end of Phase 8, after the user confirms the repository name and account, the agent creates the repository with `gh` as private and pushes `main` as the default branch. Phase work is not on `main` yet (Phase 1 stays on `gsd/phase-01-runnable-stack-and-accounts`, STATE.md). Before the push the agent merges each phase branch into `main`, only after the user confirms it. After the amd64 CI run is green and the user confirms again, the agent switches it to public. (advisor's reading; confirm if wrong: only the user knows the jam deadline; if it is close, the private repository should be created earlier.) Open for the user before this step is planned: the repository name, the owning account, the publish scope of D-32 and the jam deadline. The answers go into D-32 and D-33. [DEPL-02] — **Reversibility:** one-way — the switch to public cannot be undone.
- **D-34:** Release needs both gates. First, a GitHub Actions workflow on `ubuntu-24.04` (amd64), run on every push to `main`, clones the repository, runs `docker compose up -d --build`, waits for health and runs `scripts/smoke.py` against http://localhost:8080; it must be green before the switch to public. Second, before the switch, a manual fresh clone of the private repository (authenticated) with no build cache follows the README and clicks through the app. [DEPL-02, DEPL-04]

### Carried forward (locked before this discussion)
- Delete account removes the account. Only rooms the user owns are deleted, with all their messages, files and images. Membership in other rooms is removed (`.planning/REQUIREMENTS.md` AUTH-10; `.planning/reference/requirements-v4.txt` §2.1.5).
- S-44: messages in rooms the user did not own and in dialogs stay with `author_id` NULL (ON DELETE SET NULL) and render as "deleted user" (AUTH-11; `.planning/PROJECT.md` Key Decision; `.planning/research/ARCHITECTURE.md` Data Model Sketch).
- Account deletion is a hard delete of the `users` row; no tombstone row exists, because S-44 fixes the author as NULL (S-44).
- Owned rooms are deleted through the room-deletion service: one transaction, blobs unlinked after commit, startup reconcile of orphan blobs, hub unsubscribe and a revocation event after commit (S-35, Phase 6; K010).
- Sessions and password-reset tokens cascade with the user (`backend/app/models/user_session.py`, `backend/app/models/password_reset.py`). Sockets close after commit through `hub.close_session` (S-03).
- Files persist after upload unless their room is deleted, even when the uploader loses access (S-32; requirements-v4 §5 Notes).
- Room invitations addressed to the deleted user are removed (S-38).
- The deleted user's XMPP account is removed in Phase 9 (`.claude/CLAUDE.md` Auth bridge).
- Demo users are created through the same user-creation code as registration, below the HTTP rate limiter; only messages are bulk-inserted (S-47; K035).
- Demo data exists only after the documented command; the XMPP-07 site admin is not demo data and is created at first start in Phase 10 (DEPL-05; `.planning/PROJECT.md` Key Decision; S-54).
- No per-user cap on room membership exists; about 20 rooms is a sizing figure only (PERF-03; requirements-v4 §3.1 "A user may belong to an unlimited number of rooms").
- PERF-05 adds tests only; the constraints are built by the phases that introduce them (S-07).
- One uvicorn worker with an in-process hub, no broker; the capacity check measures that deployment (`.planning/PROJECT.md` Key Decision).
- The reviewer path: clone, `docker compose up` in the root, no `.env` needed; only `web` is published, on `WEB_PORT` (default 8080), with Mailpit under `/mailpit/` (`.planning/PROJECT.md` Constraints; `docker-compose.yml`).
- `admin` and the other reserved usernames stay closed to registration and to demo users (`01-CONTEXT.md` D-10; `backend/app/schemas/user.py`).
- Tests run on a throwaway PostgreSQL container, never the compose database (`.claude/rules/fastapi-service-architecture.md` Tests).
- No Co-Authored-By or AI-attribution lines in commits or PR bodies (`~/.claude/CLAUDE.md` K026).

### Aligned with phases discussed in parallel
- Phase 2 decided: every WebSocket frame is one JSON object with a `type` field, with dotted past-tense names (`message.created`, `member.joined`, `member.left`, `membership.revoked`) and the payload under a named key; the events are one Pydantic discriminated union that reaches `schema.d.ts` through `npm run gen:api`; client-to-server messages are a second union with bare names, to which Phase 3 adds `typing` and Phase 4 adds `activity` and `read`; a removal event carries only the ids of what is gone, nested under its resource key; close code 1013 means reconnect and resync, and 4401 means the session is gone [S-04] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-01 to D-05, D-07, D-48, D-49). This phase builds on it: `user.deleted` follows this shape and joins the union, with the id-only removal payload of D-14.
- Phase 2 decided: each socket has one bounded outbound queue of 256 frames, drained by one writer task; a full queue closes that socket with 1013, the client reconnects and resyncs by `after_seq`, and no event is dropped silently [S-05] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-06). This phase builds on it: the capacity check counts 1013 closes and passes only with zero (D-24).
- Phase 2 decided: `rooms.owner_id` NOT NULL is the only ownership record; `chat_members.role` is admin or member, and the owner's row is admin; a composite FK keeps the owner a member; no ownership transfer is built, and the owner's leave answers 403 "The owner cannot leave the room" [S-09] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-08, D-37). Phase 6 pins the owner's role to admin by a constraint (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-35). This phase builds on it: owned rooms are found by `rooms.owner_id`, and race pair (3) asserts one owner who is a member and an admin.
- Phase 2 decided: room names are 3 to 32 characters from a-z, 0-9, '.', '_' and '-', lowercased and unique, and display with a "#" prefix; the description is optional, single line, at most 200 characters [S-11] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-09, D-10). This phase builds on it: `general` is a valid name and shows as "#general".
- Phase 2 decided: the top menu reads "ChatLogo | Public Rooms | Private Rooms | Contacts | Sessions | Profile ▼ | Sign out"; "Profile ▼" is a Radix DropdownMenu whose "Change password" item leads to the routed `/profile` page with the change-password form, and Phase 8 may add "Delete account" there; a site-admin "Admin" item goes before Sign out [S-16] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-20, D-21, D-22). This phase builds on it: D-01 adds the "Delete account" section to `/profile`.
- Phase 2 decided: one members endpoint returns every member of a room (`user_id`, `username`, `role`, `joined_at`) from one query scoped by `chat_id`; it is unpaginated, bounded at about 1000 rows, EXPLAIN-checked on a 1000-member seed, rendered virtualised and patched from `member.joined` and `member.left` [S-18] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-29, D-30, D-31). This phase builds on it: each connected client in the capacity run loads this list once for the 1000-member room (D-23).
- Phase 2 decided: a row reads "[HH:MM] Name: text" in 24-hour local time, own rows say "You", rows are not grouped, a day separator such as "— 27 Nov 2026 —" sits between days, and a null author renders as "deleted user" [S-20] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-35). This phase builds on it: D-10 reuses the null-author label for every deleted actor.
- Phase 2 decided: actions that delete data or cut access confirm in a Radix AlertDialog whose title names the action and object, with a named action button and [Cancel], first focus on Cancel, and the error shown in the open dialog on failure; session logout and sign out do not confirm [S-21] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-36, D-37). This phase builds on it: the delete-account dialog of D-02.
- Phase 2 decided: each Sessions row except the current one has a [Log out] button with no confirmation; after commit the ended session's sockets close with 4401, every tab of that browser stops reconnecting and loads `/login?session=ended` with "Your session has ended. Sign in again."; every path that ends a session closes its sockets after commit [S-23] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-07, D-39, D-40, D-41). This phase builds on it: account deletion ends every session the same way, and D-04 only changes where the deleting tab lands.
- Phase 4 decided: unread is the count of messages with `seq` above `chat_members.last_read_seq` that the viewer did not write, null-author messages included; it is capped at 100, shown as "general (3)" or "(99+)", and returned with the chat list from one grouped query; a chat is read only while it is open in a visible tab; join and rejoin start the cursor at the latest message; the tab title is "(N) Chat", the sum over all chats [S-31] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-15 to D-25). This phase builds on it: the seed sets every member's `last_read_seq` to 10,500 (D-19), and the capacity run measures the chat-list bootstrap at about 20 rooms and 50 contacts.
- Phase 5 decided: images are detected by magic bytes; PNG, JPEG, GIF and WebP show inline, while BMP, TIFF, ICO, HEIC, AVIF and SVG count as images for the limit but show as cards; the limits are inclusive and binary, 20,971,520 bytes per file ("20 MB") and 3,145,728 bytes per image ("3 MB"); a message has at most one attachment, with an optional comment of at most 3,072 bytes [S-33] (`.planning/phases/05-attachments/05-CONTEXT.md`, D-01 to D-03, D-05 to D-09). This phase builds on it: the README states these limits in bytes (D-35).
- Phase 5 decided: deleting a message keeps the attachment row and its blob until the chat is deleted, and the download of a deleted message's file answers 404; "manage" means edit and delete of the message that holds the file; download needs `can_read_chat` on every request, and a user who left or was removed gets 403 [S-34] (`.planning/phases/05-attachments/05-CONTEXT.md`, D-25, D-26, D-27). This phase builds on it: race pair (4) and D-27 assert that the removed or banned user's download is refused after commit.
- Phase 2 decided: on lost access the server commits, sends `membership.revoked` to `user:{id}`, unsubscribes the user's sockets from `chat:{id}` and publishes `member.left`; in every tab the room drops from the sidebar and its cache; a tab that had it open lands on the Public Rooms catalog with a notice, which reads "You no longer have access to this room" when the cause is unknown [S-36] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-38). This phase builds on it: leaving the other rooms (D-13) uses this path, and members of the deleted owned rooms land the same way.
- Phase 6 decided: "Private Rooms" opens `/private-rooms` with a "Pending invitations" section ([Accept] [Decline]) and a "Your private rooms" section; the menu reads "Private Rooms (N)" while invitations are pending; invitations arrive live through `invitation.created` and `invitation.deleted` on `user:{id}` and never expire; [Invite user] shows only on private rooms [S-39] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-18 to D-24). This phase builds on it: D-36 sends `invitation.deleted` for invitations that account deletion cancels, and the accept of a vanished invitation answers 404 (D-06).
- Phase 7 decided: a dialog is read-only whenever the pair are not friends, either has banned the other, or the partner was deleted; nobody can send, edit, delete, upload or type there, while history and attachment downloads stay readable; the composer is replaced by "This conversation is read-only. You can no longer send messages here.", and the server answers 403 "This conversation is read-only" [S-41] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-23 to D-26). This phase builds on it: the remaining participant of a dialog with a deleted partner cannot post (D-08), and D-14 applies the live freeze.
- Phase 7 decided: a dialog with a deleted partner is listed in the sidebar group "PAST DIALOGS" as "deleted user (read-only)", after the named rows; its header reads "deleted user (read-only)", and its right panel shows "Members (2)" with a "deleted user" row that the client adds from the null partner in the chat list; the chat list returns the partner as null, and the members endpoint returns only the remaining user's row [S-43] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-13 to D-20, D-22). This phase builds on it: D-08 keeps the dialog and the remaining member row, and D-14 moves the row live.
- Phase 9 decided: ejabberd starts with the plain `docker compose up`, and only one-shot tools such as `xmpp-smoke` and the load test sit behind profiles; the host port is `${XMPP_PORT:-5222}:5222`, while 5269 and the admin API stay internal; nothing depends on ejabberd, so a Jabber failure never blocks the web app and shows as unhealthy in `docker compose ps` [S-50] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-06 to D-10). This phase builds on it: the Quick start stays one `docker compose up`, Phase 9 adds the 5222 row to Ports, and the capacity project starts only `web` and its dependencies (D-21).
- Phase 4 decided: the server decides idleness with a per-connection last-activity time and a 1 s sweep, and a connection is idle after more than 60 s; each tab sends an `activity` message carrying `idle_ms` at most once per 5 s, plus one right after the socket opens; the server clamps `idle_ms` to 0 to 61000; the worst case is about 60 messages per second from 300 users [S-58] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-01 to D-04). This phase builds on it: the capacity run sends this message at this rate from 300 sockets (D-23).
- Phase 6 decided: `membership.revoked` gains a `cause` of `left`, `removed`, `banned` or `deleted`; a tab with the room open lands on the catalog with an inline notice such as "#engineering-room was deleted by its owner."; the owner's own tabs read "You deleted #engineering-room."; other tabs drop the sidebar entry silently [S-59] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-28, D-29, D-30). This phase builds on it: members of a room deleted by account deletion get the `deleted` cause and its notice through the Phase 6 room-deletion service (D-13).
- Phase 7 decided: "Contacts" opens the routed page `/contacts` with the add-friend form, "Friends", "Incoming requests", "Outgoing requests" and "Banned users", all unpaged and updated live; the menu reads "Contacts (N)" while incoming requests are pending [S-63] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-07 to D-12). This phase builds on it: the seeded bob-to-alice request shows as incoming for alice, with "Contacts (1)", and as outgoing for bob (D-17).
- Phase 2 decided: Phase 2's migrations create `room_bans((chat_id, user_id) PK, banned_by, created_at)` with `user_id` ON DELETE CASCADE and `banned_by` nullable ON DELETE SET NULL; room create and join each split into a write step that never commits and after-commit work, and the seed runs the write steps in its own transaction [S-10, S-45, S-47] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-47, D-51). This phase builds on it: D-05 needs no further migration, and D-37 and D-38 reuse the two-part shape.
- Phase 6 decided: the room-deletion service has a write step that runs in the caller's transaction and returns after-commit work (blob keys, members to revoke with cause `deleted`, pending invitees for `invitation.deleted`); account deletion runs the step for each owned room in its one transaction and the collected work after commit [S-35] (`.planning/phases/06-private-rooms-and-moderation/06-CONTEXT.md`, D-36). This phase builds on it: D-13 and D-38.
- Phase 9 decided: ejabberd uses external auth against `users.password_hash`, so creation, password changes and deletion reach Jabber with no sync code; every server-A Jabber account is a web user made through the shared user-creation service; after an account deletion commits, Phase 9 ends the user's Jabber connections and removes their ejabberd data, and `removeuser` answers true only when no web user has that name [S-49, S-51] (`.planning/phases/09-jabber-client-access/09-CONTEXT.md`, D-01, D-02, D-05, D-14, D-15). This phase builds on it: demo users need no Jabber step (D-17), and D-38 hosts the Jabber work.
- Phase 10 decided: the site admin is created at each start only if no user named `admin` exists, through the shared user-creation function, and a refused retired name logs a warning and skips; the `loadtest-accounts` service creates `loadtest-a-001` to `loadtest-a-050` through the same function; server B's c2s port is `${XMPP_B_C2S_PORT:-5223}` [S-54, S-55] (`.planning/phases/10-federation-load-test-admin-screens-and-bridge/10-CONTEXT.md`, D-03, D-12, D-22, D-23). This phase builds on it: the D-11 registry covers these accounts, D-28 lists Phase 10's README rows, and the capacity project of D-21 never binds 5223.

### Claude's Discretion
- The delete endpoint's path and body shape, and the body text of the confirmation dialog beyond the labels in D-02 and D-03.
- Module and file names for the capacity script and the race-test fixture; the exact command line for the capacity check.
- The description text of `#general`.
- Send rates, burst sizes, ramp-up and run duration of the capacity check, as long as the duration is fixed for recorded runs.
- How the CI workflow waits for readiness (healthchecks with `--wait` or a port poll).
- The scrub's grep patterns.
- Check which `Cache-Control` header the Phase 5 file route sends; the header is Phase 5's choice (S-32), not a Phase 8 decision.
- Which history and member queries get the EXPLAIN plan check on the seeded data. The check itself is required before merge (K029), using the skill's procedure.

### Deferred Ideas (OUT OF SCOPE)
- Room ownership transfer before account deletion. No source asks for it, and S-09 leaves it unbuilt.
- A grace period, restore or soft delete after account deletion. The source says the account is removed.
- A data export before deletion. Not in the source.
- A cooldown after which a retired username becomes free again.
- A seed showcase: a dialog with history, a private room with a pending invitation, an admin and a banned user, sample attachments.
- A click-through tour in the README, screenshots or a demo video.
- An arm64 CI runner next to amd64, free once the repository is public.
- A randomized soak test against the compose stack with an invariant-audit query.
- Aborting downloads already in progress when access ends.
- A sign-in throughput load test.
- Presence propagation and 10,000-message history probes in the capacity script; PRES-05 belongs to Phase 4 and MSG-07 to Phase 3.
- Continuous performance monitoring or metrics for the core; the Jabber dashboards are Phase 10.
</user_constraints>

### Decisions awaiting user confirmation

These locked decisions carry the "(advisor's reading; confirm if wrong: ...)" mark. The planner must put a `checkpoint:decision` (or confirmation step) before the first task that makes each one irreversible.

| Decision | What needs confirming | Irreversible at |
|----------|----------------------|-----------------|
| D-11 | Deleted usernames are retired forever through a `usernames` registry table (fallback: no table, name free at once). | The migration that adds the registry and the FK from `users.username`; once a freed name is reused it cannot be undone. |
| D-32 | Publish the full git history including `.planning/`, `AGENTS.md`, `.claude/`; scrub before first push; every commit shows the author email. | The first push to a public repository. |
| D-33 | Create the repository private first, merge phase branches into `main` only after confirmation, switch to public only after green CI and a second confirmation. Still open: repository name, owning account, publish scope, jam deadline. | `gh repo create`, each merge into `main`, and `gh repo edit --visibility public`. |

Also user-gated by the Phase 10 context, but touching this phase's README: `10-CONTEXT.md` D-05 (federation exemption) and D-16 (incidental Jabber archive) are listed in "Interpretations and known limits" only after the user confirms them in Phase 10.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| AUTH-10 | User can delete their account: removed, owned rooms deleted with messages/files/images, membership elsewhere removed | Pattern 1 (deletion service, lock order verified), Pattern 2 (registry), Pitfalls 1-6, race pair (5) and (7) |
| AUTH-11 | Deleted user's messages in other rooms and dialogs remain as "deleted user" | `messages.author_id` ON DELETE SET NULL (Phase 2 S-01), `user.deleted` event (D-14), Pitfall 4 (FK indexes), frontend Pattern 7 |
| DEPL-02 | Public GitHub repository | Pattern 9 (`gh` flow, verified flags), scrub findings, CI workflow (Pattern 8) |
| DEPL-04 | README with run steps, ports, credentials | README skeleton (Pattern 10), in-repo port and credential facts quoted |
| DEPL-05 | Documented command creates demo data; nothing by default | Pattern 4 (seed), seed SQL verified, compose `exec` path verified from Dockerfile |
| PERF-01 | 300 simultaneously connected users | Pattern 6 (capacity script), container limits probed (nofile 1048576, nginx `worker_connections 1024`) |
| PERF-02 | A room with 1000 participants | Pattern 6 data shape, Pitfall 9 (fan-out through bounded queues), EXPLAIN on the members query |
| PERF-03 | ~20 rooms and 50 contacts per user | Pattern 6 circulant data shape (7,500 friendships, 100 rooms of ~57) |
| PERF-05 | Membership, bans, file access, history, owner/admin rights consistent under concurrency | Pattern 5 (race harness, probe-verified), race-pair table, Locked Decision contradiction for pair (7) |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

Directives from `AGENTS.md`, `.claude/CLAUDE.md`, `.claude/rules/fastapi-service-architecture.md`, the `building-fastapi-services` skill and the global rules. The planner must verify compliance:

- **Layers:** endpoint (no DB, no commit) -> service (rules, policy, commit, HTTPException, publish after commit) -> repository (all queries, row locks, flush; no commit) -> model. `select()`/`db.execute()` never in a service. Row locks (`FOR UPDATE`) belong in repository methods.
- **Policy:** every access decision is a function in `app/policy.py`; inline checks are bugs. The password re-check is not an access policy (it already lives in `UserService.change_password`).
- **Errors:** 401 only from `current_user`; 403 policy; 404 missing; 409 duplicate/illegal transition; a unique constraint is the race-safe duplicate check (catch `IntegrityError`, roll back, 409). After-commit failures log a warning and never fail the request. No bare `except Exception` that returns success.
- **ORM:** async API only; no lazy loads; after `rollback()` every loaded object is expired (read ids first); `text()` only for bulk ops with bound params; one statement = one snapshot (K023), so ordered writes go in separate statements.
- **Query cost (K029):** list/count/aggregate on `messages`, `attachments`, `chat_members` scoped from the table with the scope column, one query per page, EXPLAIN (ANALYZE, BUFFERS) on the compose DB after loading demo data before merge.
- **Response shape (K032):** keep the id and add the resolved object beside it; for a deleted actor both are null (D-10).
- **Config:** every env var a typed `Settings` field with a default; no `os.getenv` elsewhere; timeouts are settings.
- **Tests:** throwaway Postgres container, never the compose DB; `tests/` mirrors `app/`; every test dir has `__init__.py`; patch outbound SMTP/HTTP; a test must fail when its behaviour breaks (K020). D-25 records the committing race fixture as a K001 deviation.
- **Migrations:** read every autogenerated file; one-line title docstring only.
- **Logging:** `logging`, never `print` (applies to the seed and capacity script output).
- **Code style:** no unnecessary comments or docstrings (K016); no single-use helpers (K008); no lazy imports (K012, enforced by `.claude/hooks/no-lazy-imports.py`); no `# noqa` (K025); typed code; no dead code (K015).
- **Git:** no `Co-Authored-By` or AI-attribution lines in commits or PR bodies (K026, user memory). Commit/push only when the user asks; confirm before each irreversible step.
- **Scope:** smallest change that fits existing patterns (K001, K006); reuse existing creation, session and test code (K009, K010); a replaced path is removed, not kept beside (K010, K011).
- **Communication:** caveman skill for replies (K005) — not for persisted text (README, commits).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Password re-check, deletion transaction, event-target collection | API / Backend (`services/user.py`) | Database (FK cascades, row lock) | Business rule plus one transaction; the DB enforces CASCADE/SET NULL clauses. |
| Owned-room deletion | API / Backend (Phase 6 room-deletion write step) | Database (chat cascades) | K010: reuse the one room-deletion path. |
| Blob unlink of owned rooms' files | API / Backend after commit | Phase 5 startup sweep | Files deleted only after commit; orphans reconciled. |
| Closing sockets (4401), `member.left`, `user.deleted`, `invitation.deleted` | API / Backend (`app/realtime/` hub, after commit) | Browser (idempotent handlers) | Hub lives in process memory; publish only after commit. |
| "deleted user" label | Browser (one label for null author/actor) | API returns null id + null object | Rendering concern; the API stays honest (K032). |
| Delete dialog, owned-rooms list, redirect flag | Browser (`/profile` page, `api/client.ts`) | API (owned-rooms summary endpoint) | UI flow; counts come from one grouped query. |
| Username retirement | Database (`usernames` PK + FK) | API (409 mapping) | Race-safe only as a constraint (D-11). |
| Demo data | Backend CLI module in the backend image | Database (one transaction, bulk messages) | Runs beside the server via `docker compose exec`. |
| Capacity check | Backend image as a client process | nginx `web` -> backend, throwaway compose project | Traffic must cross nginx like a browser's. |
| Race proofs | Test tier (pytest + throwaway Postgres) | Database locks | Deterministic via `pg_stat_activity`. |
| README, CI, publication | Repository / GitHub | — | Documentation and delivery. |

## Standard Stack

No new dependency is added in this phase (D-20). Everything below is already locked or in the image.

### Core (already present)
| Library / tool | Version | Purpose | Evidence |
|---------|---------|---------|--------------|
| SQLAlchemy (async) + psycopg | 2.1.9 / 3.3.9 | Deletion transaction, race-test actors, seed | `backend/pyproject.toml` lines 8-9 [VERIFIED: backend/pyproject.toml:8-9] |
| websockets | 17.4 | Capacity-check WebSocket client | Locked via `uvicorn[standard]`: `name = "websockets"` / `version = "17.4"` [VERIFIED: backend/uv.lock:1006-1007]; importable in the running backend image, `websockets.__version__` printed `17.4` [VERIFIED: docker exec probe] |
| uvloop | 0.23.0 | Optional faster event loop for the capacity client | `import uvloop` printed `uvloop 0.23.0` in the backend image [VERIFIED: docker exec probe] |
| pwdlib[argon2] | 0.4.2 | Hashing in the shared creation path | ~67 ms per hash in the backend container (10 hashes timed) [VERIFIED: docker exec probe on this Mac, arm64] |
| Alembic | 1.20.1 | Registry migration with backfill | `compare_metadata` detects an `ondelete` difference (remove_fk/add_fk) [VERIFIED: probe in throwaway container] |
| pytest / pytest-asyncio / testcontainers | 9.2.0 / 1.5.0 / 4.15.0 | Race tests on the existing throwaway Postgres | `backend/pyproject.toml` dev group [VERIFIED: backend/pyproject.toml:21-23] |
| radix-ui AlertDialog | per Phase 2 | Delete confirmation (S-21 convention) | Not installed yet; Phase 2 adds it [ASSUMED: 02-CONTEXT D-36] |
| actions/checkout | v7.0.1 (commit `3d3c42e5aac5ba805825da76410c181273ba90b1`) | CI checkout | `gh api repos/actions/checkout/releases/latest` -> `v7.0.1 2026-07-20` [VERIFIED: GitHub API] |
| gh CLI | 2.96.0 (authenticated on this machine) | Repo create, visibility switch | `gh repo create --private --source --remote --push` and `gh repo edit --visibility ... --accept-visibility-change-consequences` exist [VERIFIED: gh --help] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `websockets` client (in image) | `aiohttp`, `httpx-ws`, locust | New dependency; D-20 forbids. |
| stdlib `urllib` in a thread pool | `httpx` async | `httpx` is dev-only and not in the image (`uv sync --locked --no-dev`, Dockerfile line 6). |
| `INSERT ... SELECT generate_series` | ORM `insert(Message)` executemany | Both fast at 10,500 rows; the SQL form keeps timestamps DB-side (rule: timestamps never set in Python) and formats N in one place. |
| `pg_stat_activity` polling | `pg_blocking_pids(pid)` | Equivalent; `wait_event_type = 'Lock'` is what D-25 names and was verified. |
| Port poll in CI | `docker compose up --wait` | `--wait` also waits on ejabberd (Phases 9/10) and one-shot services; a poll of `http://localhost:8080/login` tests exactly the reviewer path. |

**Installation:** none.

## Package Legitimacy Audit

This phase installs no package from npm, PyPI or crates. The only external artefact is the GitHub Action `actions/checkout`, which is not a registry package; its release and commit SHA were read from the GitHub API.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| (none) | — | — | — | — | — | — |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
ACCOUNT DELETION
Browser /profile ──GET owned-rooms summary──► users endpoint ──► user_service ──► room repo (one grouped query)
     │ [Delete account] + current password (flag set: suppress 4401 + 401 redirect)
     ▼
users endpoint ──► user_service.delete_account
                     1 verify_password ── wrong ──► 403 "Current password is incorrect" (dialog stays open, flag cleared)
                     2 SELECT users ... FOR UPDATE            (blocks concurrent room create / send / FK inserts)
                     3 collect: owned chat_ids (ORDER BY chat_id), member chat_ids, related user ids,
                        pending invitations sent to non-owned rooms, session ids
                     4 for each owned room: Phase 6 delete write step ──► returns after-commit work
                     5 DELETE users row ──► DB: sessions/resets/memberships/bans(as banned)/friend rows/
                        invitations/dm_pairs CASCADE; messages.author_id, attachments.uploader_id,
                        room_bans.banned_by SET NULL; usernames row stays
                     6 COMMIT
                     7 after commit (each step logs on failure, never fails the request):
                        close user's sockets 4401 ─► unsubscribe/member.left per non-owned room
                        ─► room-deletion work (blob unlink, membership.revoked cause=deleted, invitation.deleted)
                        ─► user.deleted to chat:{id} + user:{id} targets ─► invitation.deleted (D-36)
                        ─► Phase 9 Jabber kick + ejabberd cleanup
     ◄── 204 + cookie cleared ── tab: window.location.assign("/login?account=deleted")
Other tabs/devices of the user: 4401 ─► /login?session=ended

DEMO SEED  (docker compose exec backend python -m app.seed)
check marker (room general owned by carol, carol@chat.test) ─yes─► log "Demo data already present" + logins, exit 0
       │ no
conflict check (registry names, emails, room "general") ─conflict─► rollback, name it, exit non-zero
       │ none
one transaction: create_user x5 ─► room create write step (carol) ─► join write steps ─► friend request bob→alice
 ─► bulk INSERT 10,500 messages ─► chats.last_seq = 10500 ─► last_read_seq = 10500 ─► COMMIT ─► room-create after-commit (MUC)

CAPACITY CHECK  (throwaway compose project chat-capacity, only web + deps)
capacity client (backend image, one process)
  setup via services (no HTTP): 1000 users, rooms, joins, friendships(+dialogs), 300 sessions
  ──► 300 x WS  ws://web/ws (Cookie + Origin) ──► nginx ──► uvicorn /ws ──► hub (256-frame queue/socket)
  ──► REST via thread pool: bootstrap, members(1000), sends ──► nginx ──► backend ──► commit ──► publish
  receive timestamps on the same loop clock ──► report p50/p99/max, counts, 1013 closes ──► down -v

RACE TESTS  (pytest, throwaway Postgres)
actor A: write step, no commit (holds lock) ── actor B task: full service call ── poller: pg_stat_activity Lock?
  └► A commits ──► B finishes (403/404/409 or success) ──► invariant query ──► TRUNCATE cleanup
```

### Recommended Project Structure (new and changed files only)

```
backend/
├── app/
│   ├── models/username.py            # usernames registry (one column, PK)
│   ├── models/user.py                # username FK to usernames.username
│   ├── services/user.py              # create_user (shared, flush-only), delete_account
│   ├── services/auth.py              # register/login call the shared parts; issue_session extracted
│   ├── repositories/user.py          # lock_for_update, deletion-target queries, seed name/email conflict query
│   ├── repositories/{message,chat,chat_member,room}.py (Phase 2)  # + seed bulk insert, last_seq, last_read_seq, marker query
│   ├── api/v1/endpoints/users.py     # GET owned-rooms summary, DELETE me
│   ├── schemas/user.py               # AccountDelete body, OwnedRoom summary schema
│   ├── realtime/events (Phase 2)     # + user.deleted in the server-event union
│   ├── seed.py                       # python -m app.seed
│   └── capacity.py                   # python -m app.capacity (must be under backend/, see Pitfall 7)
├── migrations/versions/00NN_usernames_registry.py
└── tests/
    ├── test_services/test_account_deletion.py
    ├── test_api/test_users.py        # + delete + owned rooms
    ├── test_services/test_races/__init__.py, conftest.py (committing fixture), test_races.py
    └── test_seed.py (or test_services/test_seed.py)
frontend/src/
├── pages/ProfilePage.tsx (Phase 2)   # + Delete account section and AlertDialog
├── pages/LoginPage.tsx               # + account=deleted notice
├── api/client.ts                     # + deletion flag gating the 401 redirect
└── (Phase 2 WS client)               # + 4401 gated by the flag, user.deleted handler
README.md
.github/workflows/ci.yml
```

### Pattern 1: Account deletion service (two-part, lock first)

**What:** one method on the existing `UserService`, which already owns the password re-check. It locks the user row, collects everything that needs an event, runs the Phase 6 room-deletion write step for each owned room, deletes the user row and commits once; then runs all after-commit work.

**Why lock first (verified):** without the user-row lock, a room committed between "collect owned rooms" and "delete user" broke the deletion with `IntegrityError ForeignKeyViolation constraint=rooms_owner_id_fkey`. With `SELECT ... FOR UPDATE` first, the deletion waited for the concurrent room insert (FK check holds `FOR KEY SHARE`) and then saw both rooms: "create_room_vs_delete: B (FOR UPDATE) waited: True owned rooms seen after wait: [1, 2]". [VERIFIED: race_probe.py against postgres:18-alpine]

**But the user-row lock alone deadlocks (verified):** a send locks the chat row for `seq` (02-CONTEXT S-02) and its `author_id` FK check then needs `FOR KEY SHARE` on the users row; the deletion holds the users row and then needs the chat row. Probe: T1 `SELECT ... FROM chats WHERE id=10 FOR UPDATE; INSERT INTO messages(..., author_id=1)`, T2 `SELECT ... FROM users WHERE id=1 FOR UPDATE; DELETE FROM chats WHERE id=10` gave T2 `ERROR:  deadlock detected ... while deleting tuple (0,1) in relation "chats"` [VERIFIED: deadlock probe on postgres:18-alpine, review session]. The owner's invitation into the owned room takes the same two locks in the same order [ASSUMED: Phase 6 invite locks the room row, `inviter_id` references `users`]. Fix and lock order: Pitfall 1.

**Example (shape; names of Phase 2/6/7 parts are assumptions):**
```python
class UserService:
    async def delete_account(self, db: AsyncSession, *, user: User, obj_in: AccountDelete) -> None:
        if not await verify_password(obj_in.current_password, user.password_hash):
            raise HTTPException(status_code=403, detail="Current password is incorrect")
        user_id = user.id
        await user_repository.lock(db, user_id=user_id)  # SELECT ... FOR UPDATE
        owned = await room_repository.owned_chat_ids(db, owner_id=user_id)  # ORDER BY chat_id
        targets = await user_repository.deletion_targets(db, user_id=user_id)
        room_work = [await room_service.delete_step(db, chat_id=chat_id) for chat_id in owned]
        await user_repository.remove(db, id=user_id)
        await db.commit()
        await hub.close_user(user_id, code=4401)  # or close_session per collected session id
        for work in room_work:
            await work.run()
        ...  # member.left + unsubscribe per targets.member_chat_ids, user.deleted, invitation.deleted, Jabber
```
- `verify_password`, `HTTPException(status_code=403, detail="Current password is incorrect")` are the existing pattern [VERIFIED: backend/app/services/user.py:14-15].
- Every after-commit call is wrapped so a failure logs a warning and the next step still runs (rule file Errors; D-38).
- Read `user.id` into a local before any write; a later rollback would expire `user` (rule file ORM).

**Target collection (one query each, all scoped by user id, run before the DELETE):**
- member chat ids of non-owned rooms and dialogs (`chat_members WHERE user_id = :id`; needs an index whose leading column is `user_id`, because the PK `(chat_id, user_id)` does not serve it [ASSUMED: Phase 2 builds that index for the /ws handshake]);
- related user ids: friendships, pending friend requests and user bans in either direction (one `UNION` of three small user-scoped selects is fine here: these are not large tables and not a scope subquery, so K029 rule 1 does not apply) [ASSUMED: Phase 7 table names];
- pending invitations the user sent into rooms they do not own: `(invitee_id, chat_id)` pairs (D-36);
- session ids of the user (sessions cascade, so collect first if the hub closes per session).

### Pattern 2: Shared user creation + username registry (D-11, D-17, Phase 10 D-22)

**What:** extract the part of `AuthService.register` below `enforce_limit` into one function taking a plain username, email and password, flushing only. It inserts the `usernames` row first, then the `users` row. Registration, the seed, the capacity setup, the Phase 10 admin seed and the load-test account command call it.

Current code it is cut from [VERIFIED: backend/app/services/auth.py:63-84]:
```python
        enforce_limit(self.anonymous_limiter, f"register|{ip}", "Too many sign-up attempts")
        hashed = await hash_password(obj_in.password)
        ...
                if exc.orig.diag.constraint_name == "uq_users_email":
                    raise HTTPException(status_code=409, detail="Email already registered") from exc
                if exc.orig.diag.constraint_name == "uq_users_username":
                    raise HTTPException(status_code=409, detail="Username already taken") from exc
            raise
```

- The 409 mapping is by constraint name. The registry PK must be added to the "Username already taken" branch, or a retired name falls through to `raise` and answers 500. Name the PK explicitly in the model and migration (e.g. `pk_usernames`); the probe showed Postgres' default name `usernames_pkey` when unnamed [VERIFIED: race_probe.py output "constraint=usernames_pkey"].
- Insert order matters: `users.username` references the registry, so the registry row must be flushed first; inserting the user first fails with `ForeignKeyViolation` instead of the 409.
- The model check constraints stay: `UniqueConstraint("username", name="uq_users_username")` and `CheckConstraint("username ~ '^[a-z0-9._-]{3,32}$'", name="ck_users_username_format")` [VERIFIED: backend/app/models/user.py:13-15]. Keep `uq_users_username`: an FK needs no uniqueness on the referencing side, and the unique index still serves `users.username` lookups.
- The reserved-name check stays in `UserCreate` only (public route), so `admin` can be passed by the Phase 10 seed [VERIFIED: backend/app/schemas/user.py:63-74 raises `"username_reserved"` inside the `UserCreate` validator].
- Where the IntegrityError mapping lives: the shared function catches `IntegrityError` on its own flush, rolls back and raises the 409 `HTTPException`. Every caller treats a conflict as fatal for its transaction (register, seed D-16, admin seed skip, capacity setup), so the whole-transaction rollback is correct for all of them. The seed catches the `HTTPException` and turns it into its named conflict and non-zero exit.
- Migration: create `usernames`, `INSERT INTO usernames (username) SELECT username FROM users`, then add the FK. Use the default NO ACTION on the FK; registry rows are never deleted. `tests/test_migrations.py` runs `command.check` plus a check-constraint comparison, so model and migration must match exactly [VERIFIED: backend/tests/test_migrations.py].
- `tests/conftest.py` builds the test schema with `Base.metadata.create_all`, not migrations [VERIFIED: backend/tests/conftest.py:53-54], and its `user` fixture creates a user through `user_repository.create` directly [VERIFIED: backend/tests/conftest.py:89-96]. With the FK in place that fixture fails unless it inserts the registry row first or calls the shared function. Every Phase 2 to 7 fixture that creates users has the same problem; plan one task to switch them all to the shared function.

### Pattern 3: Session issuing extracted from login (D-22)

Current inline code [VERIFIED: backend/app/services/auth.py:106-131]: `token, digest = new_token()`, user-agent label from `ua_parser`, `lifetime` from `SESSION_REMEMBER_DAYS`/`SESSION_SHORT_HOURS`, `user_session_repository.delete_expired_by_user`, `user_session_repository.create(...)`, `await db.commit()`, `return user, token`. Extract everything from `token, digest = new_token()` to the `create` call into one method (e.g. `issue_session(db, *, user_id, user_agent, ip, keep_signed_in) -> str`) that flushes; `login` keeps its limiter and password logic and commits. The capacity setup calls it 300 times and commits. The cookie name is `SESSION_COOKIE_NAME: str = "session"` [VERIFIED: backend/app/core/config.py:12].

### Pattern 4: Demo seed (D-15 to D-19, D-37)

- Run path: `docker compose exec backend python -m app.seed`. The backend image has `WORKDIR /app`, `COPY . .` and `ENV PATH="/app/.venv/bin:$PATH"` [VERIFIED: backend/Dockerfile:4-8], and `.dockerignore` excludes only `.venv`, `tests` and caches [VERIFIED: backend/.dockerignore:1-6], so `app/seed.py` is importable as `app.seed`.
- Structure: `async def seed(db: AsyncSession) -> None` holding the flow, plus `main()` that opens `SessionLocal()`, configures `logging.basicConfig(level=logging.INFO, format="%(message)s")` and maps the conflict to `SystemExit(1)`. Tests call `seed(db)` with the test session.
- Bulk messages, verified on postgres:18-alpine (bound params; one statement):
```sql
INSERT INTO messages (chat_id, seq, author_id, text, created_at)
SELECT :chat_id, g,
       (ARRAY[:alice, :bob, :carol, :dave, :eve])[1 + (g - 1) % 5],
       'Message ' || to_char(g, 'FM99,999') || ' of 10,500',
       now() - (10500 - g) * ((now() - (now() - interval '12 months')) / 10500)
FROM generate_series(1, 10500) AS g
```
  Probe output: `['Message 1 of 10,500', 'Message 999 of 10,500', 'Message 1,000 of 10,500', 'Message 10,500 of 10,500']`; timestamps span from ~365 days ago to exactly `now()` [VERIFIED: race_probe.py / race_probe2.py]. Do not use `interval '12 months' / 10500`: Postgres divides months as 30-day units, so that variant ended 5 days before now (probe: max `2026-11-22` on 2026-11-27).
  Column names (`text`, `created_at`, `author_id`, `seq`) follow the Phase 2 sketch "messages((chat_id,seq) unique, author_id nullable ON DELETE SET NULL, text, created_at, edited_at)" [ASSUMED: 02-CONTEXT carried-forward S-01]; `client_msg_id` stays NULL (02-CONTEXT D-46).
- Then two separate statements (K023): `UPDATE chats SET last_seq = 10500 WHERE id = :chat_id` and `UPDATE chat_members SET last_read_seq = 10500 WHERE chat_id = :chat_id`.
- Marker check before anything: a room `general` whose owner's username is `carol` and email `carol@chat.test`. Conflict check: any of the five names in `usernames`, any of the five emails in `users`, or room name `general`; name each conflict in the log. The DB constraints stay the backstop.
- After commit: room-create after-commit work only (Phase 9 MUC). Join after-commit work publishes to a hub with no sockets in this process; skip or run it, both harmless.
- Every statement in this pattern lives in a repository method; `seed()` only calls repositories and services (rule file Layers: "Every DB query" in `app/repositories/`). Names are illustrative: the bulk INSERT in the message repository (e.g. `insert_demo_series`), `last_seq` in the chat repository, `last_read_seq` in the chat-member repository, the marker and room-name check in the room repository, the name and email conflict check in the user repository.
- The seed is not run on startup and no env flag exists; the compose `command` stays `alembic upgrade head && exec uvicorn ...` [VERIFIED: docker-compose.yml:23].

### Pattern 5: Deterministic race tests (D-25, D-26) — verified harness

```python
async def wait_for_lock(engine: AsyncEngine, pid: int, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    async with engine.connect() as conn:
        while time.monotonic() < deadline:
            state = await conn.scalar(
                text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"), {"pid": pid}
            )
            await conn.rollback()
            if state == "Lock":
                return True
            await asyncio.sleep(0.02)
    return False


async def test_join_vs_ban(race_engine):
    a, b = AsyncSession(race_engine), AsyncSession(race_engine)
    ...                                    # A: ban write step, NOT committed (holds the room lock)
    pid = await b.scalar(text("SELECT pg_backend_pid()"))
    task = asyncio.create_task(room_service.join(b, chat_id=room_id, user=target))
    assert await wait_for_lock(race_engine, pid)
    await a.commit()
    with pytest.raises(HTTPException) as exc:
        await task
    assert exc.value.status_code == 403
    assert await banned_members(race_engine) == 0
```
Probe with and without the room-row lock [VERIFIED: race_probe2.py]:
```
lock=True: B waited=True join=403 banned members=0
lock=False: B waited=False join=201 banned members=1
```
- Assert `wait_for_lock(...)` is True, so a removed lock fails the test at that line (K020 proof: delete the `FOR UPDATE` and watch it fail).
- Committing fixture: a session-scoped engine on the existing `database_url` container, and after each test `TRUNCATE ... RESTART IDENTITY CASCADE` of all tables in one statement, with `SET lock_timeout = '5s'` on that connection. Close both actor sessions before TRUNCATE (Pitfall 8).
- Do not use the `db` fixture in race tests: it patches `auth_module.SessionLocal` and binds everything to one connection [VERIFIED: backend/tests/conftest.py:59-84], so two actors cannot hold separate locks.
- Run both orders where the outcome differs (A=ban/B=join and A=join/B=ban). For pair (5) the D-26 expectation "loser gets 404" holds when deletion holds the lock first; with join first, the join wins (201), and the deletion then removes the room with its new member.
- The losing action must answer 403/404/409. Probe "delete_vs_join" shows a join that does not lock the room row fails with `IntegrityError ForeignKeyViolation constraint=chat_members_chat_id_fkey` after the deletion commits [VERIFIED: race_probe.py]; unless the join locks and re-reads the room, that error must map to 404.

| # | Pair (D-26) | Lock that serializes it | Invariant query |
|---|------|------|------|
| 1 | join vs ban | room row `FOR UPDATE` in both (Phase 2/6) | no row in `chat_members JOIN room_bans USING (chat_id, user_id)` |
| 2 | invitation accept vs ban | room row `FOR UPDATE` | same |
| 3 | concurrent demote/remove/ban of owner | room row lock + Phase 6 D-35 constraint | every room: exactly one owner, owner row exists with role admin |
| 4 | upload/send-with-attachment vs room delete or ban | chat row (FK `FOR KEY SHARE`) / room row lock | no attachment row whose chat is gone; removed user's download 403 |
| 5 | account deletion vs join/invite into owned room; also the owner's own send or invitation there | user row `FOR UPDATE` + chat FK, one user/chat lock order (Pitfall 1) | room gone, loser 404, never 500 (no `40P01`) |
| 6 | concurrent sends in one chat | chat row lock for `seq` (Phase 2 S-02) | `seq` unique and gapless |
| 7 | registration vs deletion of the same name | none: registry PK conflict is immediate | register 409 "Username already taken"; see Locked Decisions Contradicted by Evidence |

### Pattern 6: Capacity check (D-20 to D-24)

Commands (README "Capacity check"):
```bash
export WEB_PORT=18080
docker compose -p chat-capacity up -d --build web
docker compose -p chat-capacity run --rm --no-deps backend python -m app.capacity
docker compose -p chat-capacity down -v
```
- `run backend` gives a container on the `chat-capacity_default` network with the backend's environment, so `settings.DATABASE_URL` points at that project's `db` and `http://web` reaches nginx. It never touches the reviewer's `chat` project volume. `WEB_PORT` only avoids a host-port clash: `"${WEB_PORT:-8080}:80"` [VERIFIED: docker-compose.yml:46-47].
- Origin: send `origin=settings.PUBLIC_URL`. In the run container `PUBLIC_URL` resolves from the same compose line `PUBLIC_URL: ${PUBLIC_URL:-http://localhost:${WEB_PORT:-8080}}` [VERIFIED: docker-compose.yml:25] as in the server, because `WEB_PORT` is exported once for all commands; with `WEB_PORT` set on `up` only, the run container resolves `http://localhost:8080` and the server `http://localhost:18080`, and every handshake is refused [ASSUMED: Phase 2 compares Origin with PUBLIC_URL].
- WebSocket client (signature read from the image, websockets 17.4): `connect(uri, *, origin=None, ..., additional_headers=None, proxy=True, open_timeout=10, ping_interval=20, ping_timeout=20, ..., max_size=1048576, max_queue=16, ...)` [VERIFIED: inspect.signature in backend image]. Use `connect("ws://web/ws", origin=settings.PUBLIC_URL, additional_headers={"Cookie": f"{settings.SESSION_COOKIE_NAME}={token}"}, proxy=None)`. Keep one reader task per socket that loops `async for frame in ws` and does no slow work, because `max_queue=16` pushes back to the server and a server queue at 256 closes with 1013. Catch `websockets.ConnectionClosed` and count `exc.rcvd.code == 1013`.
- REST: `urllib` blocks. Run each call through `loop.run_in_executor(pool, ...)` with a dedicated `ThreadPoolExecutor(max_workers=64)`; the default executor has `min(32, cpu + 4)` workers and would queue the 300 bootstrap loads [ASSUMED: CPython default executor sizing]. A blocking call on the loop would delay every receive timestamp.
- Data shape (meets D-23, keeps setup to ~25k service calls): 1000 users; 300 connected (C0..C299); room `big` with all 1000; 100 rooms R0..R99, connected user i joins `R[(i + 5k) % 100]` for k = 0..18 (19 rooms + `big` = 20; ~57 members per room); friendships as a circulant graph over the 300 connected users with offsets 1..25 (every connected user has exactly 50 friends, 7,500 friendships, 7,500 dialogs through the Phase 7 request+accept services).
- Setup cost: 1000 hashes at ~67 ms (probe) with `PASSWORD_HASH_CONCURRENCY: int = 4` and `PASSWORD_HASH_QUEUE_LIMIT: int = 64` [VERIFIED: backend/app/core/config.py:33-34] ≈ 17-20 s. Never gather more than 64 creations at once: the 65th gets `HTTPException(status_code=503, detail="Server is busy. Try again shortly.")` [VERIFIED: backend/app/core/security.py run_in_slot]. Create with a semaphore of 4.
- Load: 300 sockets send `activity` every 5 s (60/s, Phase 4 D-02); steady sends ~10 msg/s across rooms and dialogs; every 30 s a burst of 20 messages in 1 s to `big` (6,000 frames/s fan-out to 300 sockets). Fixed duration, e.g. 300 s. A message counts as delivered when every other connected member's socket received its `message.created`; wait a 10 s drain at the end before declaring losses.
- Measurement: `t0 = loop.time()` before scheduling the POST; `t1 = loop.time()` when the reader parses the frame; match by `client_msg_id` (REST send schema requires it, 02-CONTEXT D-46). Report p50, p99, max, sent, expected deliveries, delivered, 1013 count, and p50/max of bootstrap and member-list loads. Pass = all four D-24 conditions. Use `uvloop.run(main())` to keep the client from becoming the bottleneck.
- Limits checked: backend container `ulimit -n` = 1048576; web container `worker_processes auto;` and `worker_connections 1024;` with 10 CPUs on this Docker VM [VERIFIED: docker exec probes]. 300 proxied sockets use ~600 nginx connections, inside one worker's 1024.

### Pattern 7: Frontend deletion flow (D-01 to D-04, D-10, D-14)

Current redirect code [VERIFIED: frontend/src/api/client.ts:6-15]:
```ts
client.use({
  onResponse({ request, response }) {
    const isIdentityCall =
      request.url.endsWith("/api/v1/auth/login") || request.url.endsWith("/api/v1/users/me");
    if (response.status === 401 && !isIdentityCall) {
      window.location.assign("/login?session=ended");
    }
    return response;
  },
});
```
- Add one exported mutable flag in `client.ts` (e.g. `export const accountDeletion = { pending: false }`); the 401 branch and the Phase 2 socket 4401 handler skip their redirect while it is true. Set it in the mutation's `mutationFn` before the request; clear it in `onError` (a 403 must leave the tab fully working); on success call `window.location.assign("/login?account=deleted")`.
- Note: `isIdentityCall` uses `endsWith("/api/v1/users/me")`. If the delete endpoint is `DELETE /api/v1/users/me`, a 401 on it is already exempt from the redirect; the flag is still needed for the socket 4401 and for other in-flight requests.
- LoginPage pattern to copy [VERIFIED: frontend/src/pages/LoginPage.tsx:21-23]: `{params.get("session") === "ended" && (<p className="mb-3">Your session has ended. Sign in again.</p>)}` -> add `params.get("account") === "deleted"` with "Your account has been deleted."
- `openapi-fetch` 0.17.0 types `DELETE: ClientMethod<Paths, "delete", Media>` [VERIFIED: frontend/node_modules/openapi-fetch/dist/index.d.ts:225-226], so a declared request body on DELETE is typed. Endpoint shape is Claude's discretion; recommended: `GET /api/v1/users/me/owned-rooms` (list of `{chat_id, name, member_count}`) and `DELETE /api/v1/users/me` with body `{"current_password": "..."}`, answering 204 and clearing the cookie like logout does [VERIFIED: backend/app/api/v1/endpoints/auth.py:62-69 `response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=settings.COOKIE_SECURE)`].
- `user.deleted` handler: idempotent cache patches only (messages author -> null, drop from members/contacts/requests/bans, dialog partner -> null and `can_post` false). No refetch.

### Pattern 8: CI workflow (D-34)

```yaml
name: ci
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  compose-smoke:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - run: docker compose up -d --build
      - run: timeout 300 bash -c 'until curl -fsS http://localhost:8080/login > /dev/null; do sleep 2; done'
      - run: python3 scripts/smoke.py http://localhost:8080
      - if: failure()
        run: docker compose ps && docker compose logs --no-color
```
- `up -d` starts `web` only after `backend` and `mailpit` are healthy (compose `depends_on: condition: service_healthy`, docker-compose.yml lines 48-52), so a 200 from `/login` means the reviewer path is up.
- `scripts/smoke.py` is stdlib-only and takes the base URL as `sys.argv[1]` [VERIFIED: scripts/smoke.py:10]. Each run uses a time-based username, so it is safe on a fresh CI stack.
- The runner-images README for Ubuntu 24.04 lists "Docker Compose 2.38.2" [CITED: github.com/actions/runner-images Ubuntu2404-Readme.md]; this machine has Compose v5.6.0. The compose file uses only long-stable keys.

### Pattern 9: Publication (D-32, D-33)

```bash
gh repo create <owner>/<name> --private --source=. --remote=origin   # after user confirms name + owner
git push -u origin main                                                # after phase branches merged (each confirmed)
gh repo edit <owner>/<name> --visibility public --accept-visibility-change-consequences   # after green CI + 2nd yes
```
Flags exist in gh 2.96.0 [VERIFIED: gh repo create --help, gh repo edit --help]. `main` today is 69 commits behind the Phase 1 branch, and no remote is configured [VERIFIED: git log main..HEAD, git remote -v].

Scrub findings this session:
- One tracked file contains an absolute local home path: `.planning/phases/01-runnable-stack-and-accounts/01-RESEARCH.md` [VERIFIED: git grep for absolute home-directory paths].
- No tracked file matched a long secret-looking assignment (pattern `(api_key|secret|token|password) = "<16+ chars>"`, lockfiles excluded) [VERIFIED: git grep]. The compose file holds only the fixed local DB password `chat` (POSTGRES_PASSWORD), which is a demo default, not a secret.
- Untracked now: `01-REVIEW.iter2/iter3` and `01-REVIEW-FIX.iter2/iter3` files plus the phase 2-10 planning directories (git status at session start). The scrub must decide each.
- Every commit carries one distinct author email (1 unique `%ae`) — the user decides if it may go public (D-32).
- This RESEARCH.md itself contains no absolute local paths.

### Pattern 10: README skeleton (D-28 to D-31, D-35)

Section order fixed by D-28: what it is; Quick start; Ports; Credentials; Demo data; Capacity check; (Jabber, added by Phase 9); Interpretations and known limits.

| Ports row (today) | Value |
|-----|-----|
| Service | web (app at `/`, Mailpit inbox at `/mailpit/`) |
| Host port | 8080 |
| Variable | `WEB_PORT` |
Source: `"${WEB_PORT:-8080}:80"` [VERIFIED: docker-compose.yml:47]; Mailpit path `MAIL_INBOX_URL: str = "/mailpit/"` [VERIFIED: backend/app/core/config.py:20]; nginx `location /mailpit/` [VERIFIED: frontend/nginx.conf:12].

Credentials table rows: `alice`, `bob`, `carol`, `dave`, `eve` at `@chat.test`, password `demo-pass`, available after the demo command (D-17); "Mailpit: no login"; Phase 10 adds the site admin row.

Interpretations lines required by D-31/D-35: message queues = bounded per-socket queue (02-CONTEXT D-06); "deleted user"; retired usernames (D-11); Mailpit on the published port; Docker Desktop gateway IP on Sessions; attachment limits 20,971,520 and 3,145,728 bytes, inclusive, 1 MB = 1,048,576 bytes.

### Anti-Patterns to Avoid
- **Collecting owned rooms before locking the user row:** proven to fail with `rooms_owner_id_fkey` under a concurrent room create.
- **Deleting blobs inside the transaction:** a rollback then leaves rows pointing at deleted files (Pitfall 10 in research).
- **A second "delete room" path for account deletion:** K010; use the Phase 6 write step.
- **Seeding through the HTTP register route:** hits `ANONYMOUS_WRITE_LIMIT: int = 20` per 900 s [VERIFIED: backend/app/core/config.py:31-32]; use the shared function below the limiter.
- **`asyncio.gather` over 1000 user creations:** exceeds the 64-slot hash queue -> 503.
- **Blocking `urllib` on the event loop in the capacity script:** corrupts every latency sample.
- **Race tests on the savepoint `db` fixture:** one connection cannot show a lock wait.
- **Asserting only the end state in race tests:** without asserting that B waited, a test passes when the race never happened.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Owned-room purge | A new delete loop over messages/files | Phase 6 room-deletion write step (06-CONTEXT D-36) | One path for blobs, events, invitations, MUC destroy. |
| Removing a user's rows everywhere | Explicit DELETEs per table | FK ON DELETE CASCADE / SET NULL clauses (D-05 to D-09) + one `DELETE FROM users` | DB applies them atomically; new tables cannot be forgotten. |
| Username retirement | A "deleted names" check in code | `usernames` PK (D-11) | Only a constraint is race-safe (probe: instant `UniqueViolation`). |
| User creation in seed/capacity | Direct `users` inserts | Shared creation function | Registry row, hash, Jabber login all stay consistent. |
| Sessions for 300 clients | 300 HTTP logins | Extracted `issue_session` | Login limit is `LOGIN_IP_LIMIT: int = 100` per 900 s per IP [VERIFIED: backend/app/core/config.py:35]. |
| WebSocket client, event loop | Raw sockets / own framing | `websockets` 17.4, `uvloop` (already in image) | Ping/pong, close codes, deflate handled. |
| Lock-wait detection | `sleep()` and hope | `pg_stat_activity.wait_event_type` poll | Deterministic; verified. |
| Readiness wait in CI | Custom wait script | `timeout 300 bash -c 'until curl ...'` | Two lines, tests the real entry point. |

**Key insight:** every consistency guarantee in this phase is already a database constraint or lock from an earlier phase; Phase 8 adds the deletion's own lock order, the registry PK, and the tests that prove the rest.

## Runtime State Inventory

Phase 8 is not a rename, but account deletion and the registry migration touch state outside the tables they edit.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | Existing `users` rows in any live DB (the running dev stack has users) need `usernames` rows. | Data migration: backfill `INSERT INTO usernames SELECT username FROM users` before adding the FK. |
| Live service config | ejabberd (Phase 9) stores roster, offline queue, MUC affiliations per username, outside Postgres. | Code: Phase 9 adds cleanup to the deletion's after-commit work (09-CONTEXT D-14, D-15); Phase 8 provides the hook. |
| OS-registered state | None — verified: no cron, systemd or launchd usage in the repo; the stack is compose only. | None. |
| Secrets/env vars | None renamed. The seed password `demo-pass` is a literal by decision (D-30: no variable). | None. |
| Build artifacts / process memory | In-process hub holds the deleted user's sockets and subscriptions; in-memory rate limiters hold keys with the email (harmless, expire by window); attachment blobs of owned rooms on the uploads volume. | Code: close sockets after commit; unlink blobs after commit; Phase 5 startup sweep removes orphans. |

## Common Pitfalls

### Pitfall 1: Deletion races with the user's own concurrent writes
**What goes wrong:** a room create, message send or invitation by the user commits between collection and delete; the delete fails (`rooms_owner_id_fkey`) or, after the lock, the concurrent write fails with `ForeignKeyViolation` on `*_author_id`/`*_user_id`.
**How to avoid:** lock the user row first (verified). Map `ForeignKeyViolation` on inserts that reference `users` or `chats` to 404 in the services that do such inserts (join, accept, send, upload), or have them lock-and-reread their parent row first.
**Deadlock with send/invite (verified, Pattern 1):** the user-row lock and the chat-then-user order of the owner's send or invitation deadlock; Postgres aborts either side with `DeadlockDetected` (SQLSTATE `40P01`), which nothing maps, so it answers 500 against D-25. Use one lock order. Either (a) the deletion locks the owned chat rows (`ORDER BY chat_id`, `FOR UPDATE`) before the users row and re-collects owned rooms after the user lock; a room committed in between can still deadlock, and Postgres may abort the send instead of the deletion, so both deletion and send/invite then need a `40P01` handling (retry once or map); or (b) send and invite take `FOR KEY SHARE` on the acting user's row before the chat row lock, so every path locks user before chat and no retry is needed. The planner picks one; (b) touches Phase 2/6 code. Add a race test of the owner's send and of the owner's invitation against the deletion that asserts no 500.
**Warning signs:** 500 in race pair (4) or (5); "IntegrityError" or "deadlock detected" in backend logs during deletion tests.

### Pitfall 2: Registry PK not mapped to 409
**What goes wrong:** register with a retired or taken name answers 500.
**How to avoid:** name the PK and add it to the constraint-name mapping beside `uq_users_username`; keep the smoke step "duplicate username, other case" green [VERIFIED: scripts/smoke.py:77-86 expects 409 `"Username already taken"`].

### Pitfall 3: Deleted user's sockets keep receiving
**What goes wrong:** events published before the close reach the deleted user's tab, or the deleting tab shows "session ended".
**How to avoid:** first after-commit step closes the user's sockets with 4401; the frontend flag covers the deleting tab (D-04).

### Pitfall 4: ON DELETE SET NULL / CASCADE without an index on the referencing column
**What goes wrong:** `DELETE FROM users` makes Postgres find referencing rows in `messages.author_id`, `attachments.uploader_id`, `room_bans.banned_by`, `room_invitations.inviter_id/invitee_id`, friend tables, `dm_pairs`; without an index each is a sequential scan of a large table, inside the transaction that holds the user lock.
**How to avoid:** the rule file already requires `index=True` on every FK; verify those indexes exist before Phase 8 merges. Check with `EXPLAIN (ANALYZE, BUFFERS) DELETE FROM users WHERE id = <demo user>` inside a rolled-back transaction on the seeded compose DB; the per-constraint "Trigger for constraint ..." times should be small [ASSUMED: EXPLAIN ANALYZE prints FK trigger timings].

### Pitfall 5: FK clauses drift from D-05 to D-09
**What goes wrong:** one table gets CASCADE instead of SET NULL (e.g. `attachments.uploader_id`) and deletion destroys other people's files.
**How to avoid:** `test_migrations` catches model-vs-migration drift (Alembic 1.20.1 compares `ondelete`, verified), but not a wrong clause in both. Add one test that reads `pg_constraint.confdeltype` for each FK named in D-05 to D-09 and asserts `'c'` (cascade) or `'n'` (set null).

### Pitfall 6: Dialog chat with no members left
**What goes wrong:** after both participants are deleted, the dialog chat has zero members; code that assumes two members, or a "partner" join, breaks.
**How to avoid:** D-08 keeps it on purpose. Nothing lists it (listing reads `chat_members`). Test that deleting the second participant succeeds.

### Pitfall 7: Capacity script outside the image
**What goes wrong:** the script is put in the root `scripts/` like `smoke.py`; the backend image is built from `./backend` [VERIFIED: docker-compose.yml:22 `build: ./backend`], so `python -m` cannot find it and it cannot import the services D-22 requires.
**How to avoid:** put it at `backend/app/capacity.py` (or any non-ignored path under `backend/`); it ships in the image, which is acceptable for a verification tool and needs no compose change.

### Pitfall 8: TRUNCATE in race-test cleanup hangs
**What goes wrong:** an actor session left open (failed test) still holds locks; `TRUNCATE` needs ACCESS EXCLUSIVE and waits forever; later runs hang (user memory: killed test runs leave locking backends).
**How to avoid:** close actor sessions in `finally`; `SET lock_timeout = '5s'` on the cleanup connection; cancel the B task if A's commit fails.

### Pitfall 9: The capacity client measures itself
**What goes wrong:** one Python process parses ~6,000 frames/s in bursts; if the loop lags, receive times inflate.
**How to avoid:** reader tasks only parse and stamp; `uvloop`; REST off-loop; record max loop lag (a 100 ms ticker) and report it beside latency. A failing max with high loop lag is a client problem, not a server one.

### Pitfall 10: Seed counted as "present" after partial manual data
**What goes wrong:** a reviewer registered `alice` by hand; the seed half-runs.
**How to avoid:** D-16 conflict check before any write, and one transaction; the registry makes a deleted demo name a conflict too, so the README tells the reviewer to run `docker compose down -v` to reset.

### Pitfall 11: Pending (unsent) uploads by the deleted user in other rooms
**What goes wrong:** `attachments.uploader_id` becomes NULL on unsent uploads; nobody can delete them.
**How to avoid:** the Phase 5 startup sweep removes never-sent uploads older than 24 h (05-CONTEXT D-11). No Phase 8 code needed; mention in tests that such rows survive with `uploader_id IS NULL`.

### Pitfall 12: Event order for members of the deleted user's other rooms
**What goes wrong:** `user.deleted` arrives before `member.left` or twice; handlers that are not idempotent duplicate work.
**How to avoid:** both handlers are id-based cache patches; D-14 requires idempotence. Test the handler applied twice.

## Code Examples

### Lock-first deletion vs concurrent room create (probe, raw SQL)
```python
# Source: race_probe.py (this session), postgres:18-alpine
await b.execute(text("SELECT id FROM users WHERE id = 1 FOR UPDATE"))
owned = (await b.execute(text("SELECT chat_id FROM rooms WHERE owner_id = 1 ORDER BY chat_id"))).scalars().all()
await b.execute(text("DELETE FROM chats WHERE id = ANY(:ids)"), {"ids": list(owned)})
await b.execute(text("DELETE FROM users WHERE id = 1"))
await b.commit()
# output: "B (FOR UPDATE) waited: True owned rooms seen after wait: [1, 2]"
```
In the app, `FOR UPDATE` is a repository method using `select(User).where(User.id == user_id).with_for_update()`; raw SQL above is the probe only.

### Registry conflict is immediate
```
register_vs_delete (registry first): IntegrityError UniqueViolation constraint=usernames_pkey after 0.002s (no wait)
register after delete committed: IntegrityError constraint=usernames_pkey
```

### Existing limits quoted verbatim [VERIFIED: backend/app/core/config.py:31-35]
```python
    ANONYMOUS_WRITE_LIMIT: int = 20
    ANONYMOUS_WRITE_WINDOW_SECONDS: int = 900
    PASSWORD_HASH_CONCURRENCY: int = 4
    PASSWORD_HASH_QUEUE_LIMIT: int = 64
    LOGIN_IP_LIMIT: int = 100
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `websockets.client.connect` (legacy) | `websockets.asyncio.client.connect` | websockets 14 (new asyncio implementation default) [ASSUMED: version] | Import from `websockets.asyncio.client`; signature above is from 17.4. |
| `extra_headers=` | `additional_headers=` | same | Use `additional_headers` for the Cookie. |
| `actions/checkout@v4` | v7.0.1 | 2026-07-20 | Pin by SHA. |

## Locked Decisions Contradicted by Evidence

**D-25 protocol vs race pair (7) of D-26.** D-25 says each race test waits until `pg_stat_activity` shows actor B waiting on a lock, then commits A. For pair (7), registration vs account deletion of the same username, D-11's design means the registry row is never deleted, so a registration racing a deletion conflicts with an already committed row and fails at once, with no lock wait. Evidence from the probe (deletion uncommitted, then registry insert):
```
register_vs_delete (registry first): IntegrityError UniqueViolation constraint=usernames_pkey after 0.002s (no wait)
```
So the "wait for lock, then commit A" step can never pass for pair (7) as written. The decision is not changed here. The planner should keep pair (7) in the suite but assert the immediate 409 (and that the name stays refused after A commits), and record that this pair has no lock wait by design. If the shared function inserted the `users` row before the registry row, B would wait on `uq_users_username`, but then fail with `ForeignKeyViolation` instead, which is the wrong order (Pattern 2).

No other locked decision was contradicted. Two placements are forced by evidence but stay within discretion: the capacity script must live under `backend/` (Pitfall 7), and its `urllib` calls must run off the event loop (Pattern 6).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 2 builds tables `chats(id, kind, last_seq)`, `rooms(chat_id, name, owner_id, ...)`, `chat_members(chat_id, user_id, role, joined_at, last_read_seq)`, `messages(chat_id, seq, author_id, text, created_at, client_msg_id, ...)` with these names (02-CONTEXT S-01, D-08, D-46) | Patterns 1, 4, 5 | Seed SQL and invariant queries need renaming. |
| A2 | Phase 2 room create/join expose a write step returning after-commit work (02-CONTEXT D-51); Phase 6 room deletion the same (06-CONTEXT D-36) | Pattern 1, 4 | Deletion and seed must wait for or adapt to those APIs. |
| A3 | The hub is usable from a non-server process (seed, capacity setup) with zero sockets, i.e. a module-level object or an after-commit callable that tolerates no hub (02-CONTEXT does not say where the hub lives) | Patterns 4, 6 | Seed/capacity would need to skip after-commit work or construct a hub. |
| A4 | The hub exposes a way to close all sockets of a user (or per session id) with 4401 (08-CONTEXT names `hub.close_session`, `hub.unsubscribe_user`) | Pattern 1 | Collect session ids before the delete and close per session. |
| A5 | Phase 2/6 join, accept and ban lock the room row `FOR UPDATE` (Pitfall 9 in project research; 06-CONTEXT leaves locking to discretion) | Pattern 5 table | Race pairs (1)-(3) have no wait to detect; tests correctly fail and the fix belongs in Phase 6 code. |
| A6 | The `/ws` Origin check compares with `PUBLIC_URL` (02-CONTEXT says only "Origin check before accept") | Pattern 6 | Capacity client needs a different Origin value. |
| A7 | Phase 2/4/7 expose a chat-list bootstrap endpoint and the members endpoint at stable paths | Pattern 6 | Capacity script paths change. |
| A8 | Phase 7 table names `friendships`, `friend_requests`, `user_bans(banner_id, banned_id)`, `dm_pairs(user_low, user_high, chat_id)` (07-CONTEXT carried forward) | Pattern 1 | Target-collection queries change. |
| A9 | `chat_members` has an index led by `user_id` | Pattern 1, Pitfall 4 | Deletion and /ws handshake scan memberships. |
| A10 | EXPLAIN ANALYZE on a DELETE prints per-FK "Trigger for constraint" timings | Pitfall 4 | Use `pg_stat_user_tables.seq_scan` deltas instead. |
| A11 | CPython default executor size is `min(32, os.cpu_count() + 4)` | Pattern 6 | Only affects the recommended pool size. |
| A12 | websockets switched the default to the new asyncio implementation in version 14 | State of the Art | Cosmetic; the 17.4 signature was read directly. |
| A13 | radix-ui AlertDialog is installed by Phase 2 | Standard Stack | Phase 8 would add it. |

## Open Questions (RESOLVED)

1. **Repository name, owner account, publish scope, jam deadline (D-33).**
   - What we know: `gh` is authenticated on this machine; no remote exists; `main` lacks all phase work.
   - Unclear: everything D-33 lists as open.
   - Recommendation: plan a `checkpoint:decision` as the first task of the publication plan; keep publication in its own last plan.
   - RESOLVED: plan 08-11 Task 1 is that `checkpoint:decision`. It asks for the repository name, the owning account, the publish scope, the leftover untracked files, the finished phase branches and the jam deadline before any remote exists, and the answers go into 08-11-SUMMARY.md. Publication stays in the last two plans: 08-11 creates the private repository, 08-12 makes it public after a second yes.
2. **Whether the capacity run fits a reviewer-class laptop.** The probe hardware is a 10-CPU arm64 Docker VM with ~3.8 GiB memory (`docker info`: `10 cpus 4106346496 mem`). Argon2 at 64 MiB per hash x 4 parallel adds ~256 MiB during setup. Recommendation: record hardware in the verification report as D-20 requires; do not tune limits.
   - RESOLVED: plan 08-07 Task 3 runs the check on the developer machine and records the full report and the hardware line in 08-07-SUMMARY.md (D-20). The README quotes that recorded run. Limiter, hashing and queue settings stay at their defaults (D-22); a failing run is read from its report, never fixed by tuning.
3. **Where after-commit work runs for 4401 closes when the user has many sockets across tabs.** Depends on hub API (A4). Recommendation: one hub call per user, idempotent.
   - RESOLVED: plan 08-01 adopts one call, `hub.close_user(user_id, 4401)`, as the first after-commit step in its own `run_after_commit`. It closes every socket of the user in every tab; a user with no open socket makes it a no-op. The session rows went with the users row in the same commit, so a reconnecting tab gets 401.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker Engine | compose stack, capacity project, testcontainers | ✓ | 29.8.2 linux/arm64 | — |
| Docker Compose | capacity project, CI | ✓ | v5.6.0 (local); 2.38.2 on ubuntu-24.04 runner (README) | — |
| gh CLI (authenticated) | DEPL-02 | ✓ | 2.96.0 | Web UI |
| postgres:18-alpine image | race tests (testcontainers) | ✓ (pulled; used by probes) | 18 | — |
| Backend image with websockets/uvloop | capacity check | ✓ | websockets 17.4, uvloop 0.23.0 | — |
| GitHub Actions ubuntu-24.04 runner | CI gate | not testable until repo exists | — | Manual clean-clone run (D-34 second gate) |

**Missing dependencies with no fallback:** none.
**Missing dependencies with fallback:** none.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (throwaway `postgres:18-alpine`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom. Stack: `scripts/smoke.py`; capacity: `python -m app.capacity` |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]`; `frontend/vite.config.ts` |
| Quick run command | `uv --directory backend run pytest -x -q` ; `npm --prefix frontend test` |
| Full suite command | `uv --directory backend run pytest -q && uv --directory backend run ruff check . && uv --directory backend run mypy app && npm --prefix frontend test && npm --prefix frontend run lint && npm --prefix frontend run build` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| AUTH-10 | wrong password 403, dialog data; owned rooms deleted with messages/attachments rows; memberships gone; blob keys returned for unlink; sessions gone | service + API | `uv --directory backend run pytest tests/test_services/test_account_deletion.py tests/test_api/test_users.py -x -q` | ❌ Wave 0 |
| AUTH-10 | owned-rooms summary: names + counts from one query, "You own no rooms." case | API | same file | ❌ Wave 0 |
| AUTH-10 | FK clauses D-05..D-09 (`confdeltype`) | DB/model | `uv --directory backend run pytest tests/test_models -x -q` | ❌ Wave 0 |
| AUTH-10 / D-11 | retired name refused 409; email freed; registry backfill migration | API + migration | `uv --directory backend run pytest tests/test_api/test_auth.py tests/test_migrations.py -x -q` | ✅ files exist, cases ❌ |
| AUTH-11 | messages in other rooms/dialogs keep, author null; dialog stays with remaining member; ban `banned_by` null | service | test_account_deletion.py | ❌ Wave 0 |
| AUTH-10/11 UI | dialog labels, Cancel first focus, 403 stays open, flag suppresses redirect, login notice | component | `npm --prefix frontend test -- ProfilePage LoginPage` | ❌ Wave 0 |
| AUTH-11 UI | `user.deleted` handler idempotent cache patches | unit | `npm --prefix frontend test -- events` | ❌ Wave 0 |
| DEPL-05 | seed creates exact data; second run "already present" exit 0; conflict exit non-zero; plain startup creates none | service | `uv --directory backend run pytest tests/test_seed.py -x -q` | ❌ Wave 0 |
| DEPL-05 | seeded history and members queries pass EXPLAIN (no Seq Scan on large tables) | manual-only (compose DB with demo data, skill procedure) | `docker compose exec backend python -m app.seed` then the skill's EXPLAIN snippet | n/a |
| DEPL-04 | README sections in D-28 order, ports and credentials rows | static | `grep -n '^## ' README.md` | ❌ Wave 0 |
| DEPL-02 | CI green on main; clean clone works | CI + manual | GitHub Actions run; manual clean clone | ❌ Wave 0 (`.github/workflows/ci.yml`) |
| PERF-01/02/03 | 300 sockets, 1000-member room, 20 rooms/50 friends, max latency < 3 s, zero 1013 | capacity run (minutes, manual trigger, results in VERIFICATION) | Pattern 6 commands | ❌ Wave 0 |
| PERF-05 | race pairs (1)-(7) with lock-wait assertion and invariant query | integration (real commits) | `uv --directory backend run pytest tests/test_services/test_races -x -q` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** the task's own pytest/vitest file plus ruff and mypy for backend tasks.
- **Per wave merge:** `uv --directory backend run pytest -q` and `npm --prefix frontend test`.
- **Phase gate:** full suite green, `scripts/smoke.py` against the compose stack prints `SMOKE OK`, the capacity report passes D-24, the CI run is green, then `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/test_services/test_races/__init__.py` + `conftest.py` — committing engine fixture, TRUNCATE cleanup with `lock_timeout`, `wait_for_lock` helper (used by all seven pairs, so a shared fixture is justified)
- [ ] `backend/tests/test_services/test_account_deletion.py`
- [ ] `backend/tests/test_seed.py` (or under `test_services/`)
- [ ] FK-clause test (`pg_constraint.confdeltype`)
- [ ] update `tests/conftest.py` `user` fixture (and later-phase fixtures) to create the registry row via the shared function
- [ ] frontend tests for the Profile delete section and LoginPage notice
- [ ] K020 proofs: for each race pair, record the mutation (lock or constraint removed) and the failing assertion in the plan summary

## Security Domain

`security_enforcement` is true, ASVS level 1 (`.planning/config.json`).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Re-verify current password before deletion with the existing `verify_password` (argon2, hash slot queue); 403 not 401 |
| V3 Session Management | yes | All sessions cascade with the user; sockets closed 4401 after commit; cookie cleared on the 204 |
| V4 Access Control | yes | Deletion acts only on `current_user`; no user id from the client; file access after deletion via `policy.can_read_chat` per request (race pair 4) |
| V5 Input Validation | yes | Pydantic body `current_password: str = Field(max_length=128)` like `PasswordChange` [VERIFIED: backend/app/schemas/user.py:78] |
| V6 Cryptography | no new | Existing argon2 via pwdlib |
| V8 Data Protection | yes | Hard delete of the account row; owned-room blobs unlinked after commit; README states what survives ("deleted user") |
| V14 Configuration | yes | Public repo scrub for secrets and local paths; CI `permissions: contents: read`; action pinned by SHA |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| CSRF-triggered account deletion | Tampering | SameSite=Lax cookie blocks cross-site non-GET requests [VERIFIED: backend/app/api/v1/endpoints/auth.py:50 `samesite="lax"`]; plus current-password requirement |
| Stolen session deletes the account | Elevation | Current password required; wrong password 403; password checks share the hash slot queue |
| Password guessing through the delete endpoint | Spoofing | Same per-hash cost; consider reusing the login failure limiter keyed by user id [ASSUMED: not decided; planner may skip, the endpoint requires a valid session] |
| Name takeover after deletion (impersonation in remote rosters/MAM) | Spoofing | Registry PK (D-11) |
| Retained access to files after ban/removal | Information disclosure | Per-request policy, race pair (4) |
| Secrets or local paths published | Information disclosure | Scrub before first push (D-32) |
| Supply chain via CI action tag move | Tampering | Pin `actions/checkout` to commit SHA |

## Sources

### Primary (HIGH confidence)
- Repository files read this session: `backend/app/services/auth.py`, `services/user.py`, `services/session.py`, `core/config.py`, `core/security.py`, `core/rate_limit.py`, `models/*.py`, `schemas/user.py`, `api/dependencies.py`, `api/v1/endpoints/{auth,users}.py`, `repositories/{base,user,user_session}.py`, `tests/conftest.py`, `tests/test_migrations.py`, `migrations/*`, `Dockerfile`, `.dockerignore`, `pyproject.toml`, `uv.lock`, `docker-compose.yml`, `scripts/smoke.py`, `frontend/src/{api/client.ts,pages/LoginPage.tsx,App.tsx,components/AppLayout.tsx}`, `frontend/nginx.conf`, `frontend/package.json`
- Phase contexts 02, 04, 05, 06, 07, 09, 10 (decisions quoted by id), 08-CONTEXT, REQUIREMENTS, STATE, requirements-v4 §2.1.5, §3.1-3.6, §7, rule file, skill and templates
- Probes (throwaway containers `research-p08-*`, removed): race_probe.py, race_probe2.py (PostgreSQL 18 lock/FK behaviour, seed SQL), fk_probe.py (Alembic 1.20.1 ondelete comparison), docker exec read-only probes (websockets signature, uvloop, ulimit, nginx workers, argon2 timing); review-session deadlock probe on postgres:18-alpine (send's chat-then-user lock order vs deletion's user-then-chat)
- GitHub API: `actions/checkout` latest release v7.0.1 and tag SHA; `gh` 2.96.0 help output

### Secondary (MEDIUM confidence)
- github.com/actions/runner-images Ubuntu2404-Readme.md (Docker Compose version on the runner)
- .planning/research/PITFALLS.md Pitfalls 9, 10, 26

### Tertiary (LOW confidence)
- Training knowledge flagged in the Assumptions Log (A10-A12)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — nothing new; versions read from the lockfile and the running image.
- Architecture: MEDIUM — Phase 8's own mechanics verified; the APIs of Phases 2-7 are assumptions (A1-A9).
- Pitfalls: HIGH for lock order, FK and registry behaviour (probed); MEDIUM for capacity-client effects (reasoned, not run, because Phase 2's /ws does not exist yet).

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (stable stack); revisit Assumptions A1-A9 after Phases 2-7 are built.
