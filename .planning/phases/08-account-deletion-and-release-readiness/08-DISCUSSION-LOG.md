# Phase 8: Account Deletion and Release Readiness - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 8-Account Deletion and Release Readiness
**Areas discussed:** Delete account confirmation and exit, Deleted user's leftover records, Username and email after deletion, What other users see, Demo data trigger, logins and contents, Capacity check at 300 users, Concurrency consistency proof, Reviewer README structure, Public repository publication
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---


## Delete account confirmation and exit


### How does the user confirm "Delete account"?

| Option | Description | Selected |
|--------|-------------|----------|
| Current password in the confirmation dialog | Re-checked server-side like change password, 403 on mismatch | ✓ |
| Type own username | Client-side attention check only |  |
| Single confirm button | Same as Leave room |  |
| Password plus typed username | Both checks |  |

**Advisor's choice:** Current password in the confirmation dialog, 403 "Current password is incorrect" on mismatch.
**Notes:** Source §2.1.5 names only the action. The S-21 dialog convention (`02-CONTEXT.md` D-36) and the change-password 403 path (`backend/app/services/user.py`) already exist. OWASP Authentication Cheat Sheet: re-authenticate before sensitive account changes. Must be 403, not 401, because `frontend/src/api/client.ts` sends a 401 to the login page.

### What does the confirmation say about owned rooms?

| Option | Description | Selected |
|--------|-------------|----------|
| List each owned room with its member count | "#name — N members", or "You own no rooms." | ✓ |
| Number of owned rooms only | One count |  |
| Generic warning text | Static text |  |
| List plus acknowledgement checkbox | Extra friction when others are affected |  |

**Advisor's choice:** List each owned room with its member count.
**Notes:** Judgment: only the list shows what §2.1.5 deletes, including rooms other people use. Data comes from `rooms.owner_id` and the grouped member count already used by the catalog (`02-CONTEXT.md` D-14, D-15), in one response (K029, K032). The password already adds friction, so no checkbox.

### Where do the deleting tab and other tabs land?

| Option | Description | Selected |
|--------|-------------|----------|
| All sessions end; deleting tab to /login with an account-deleted notice; other tabs follow the session-ended path | Reuses 4401 and /login?session=ended | ✓ |
| Deleting tab to Register | No confirmation that deletion happened |  |
| Standalone goodbye page | New public route |  |

**Advisor's choice:** All sessions end, sockets close with 4401, the deleting tab loads `/login?account=deleted` with "Your account has been deleted.", other tabs go to `/login?session=ended`.
**Notes:** Prior decision: sessions cascade (`backend/app/models/user_session.py`); `02-CONTEXT.md` D-40 and D-41 fix 4401 and the session-ended landing. The advisor flagged the race: the deleting tab must ignore its own 4401 while its request is pending. The notice text and query parameter were fixed here. Revised after review: a flag set at submit suppresses both the 4401 handler and the `client.ts` 401 redirect until the tab's own navigation, because a REST 401 after commit also lands on the session-ended notice (CONTEXT D-04).

---

## Deleted user's leftover records


### Room bans the deleted user issued: keep or lift?

| Option | Description | Selected |
|--------|-------------|----------|
| Keep, banned_by SET NULL, shown as "deleted user" | One FK clause, reuses the S-44 label | ✓ |
| Lift them (CASCADE on banned_by) | Banned users get back in silently |  |
| Keep plus a username text snapshot | Derived copy |  |

**Advisor's choice:** Keep the ban with `banned_by` ON DELETE SET NULL.
**Notes:** Requirement: §2.4.8 keeps a banned user out until removed from the ban list; §2.4.7 shows who banned. A snapshot is a derived copy without a verified need (K035). Revised in cross-phase reconcile: D-05 no longer says Phase 6 builds the FK clause. Phase 2 reads `room_bans` for its join check and may create the table, so whichever migration creates `room_bans` declares `banned_by` ON DELETE SET NULL and `user_id` ON DELETE CASCADE. Revised in cross-phase reconcile: Phase 2 creates `room_bans` with these FK clauses (`02-CONTEXT.md` D-47), so the D-05 reversibility note names Phase 2's migration only.

### Pending room invitations the deleted user sent: keep or cancel?

| Option | Description | Selected |
|--------|-------------|----------|
| Cancel (inviter_id NOT NULL, CASCADE) | No nullable column, no null branch on the invitee screen | ✓ |
| Keep with inviter_id NULL | Invitation acts as a grant by the room |  |

**Advisor's choice:** Cancel them.
**Notes:** Judgment: the source (§2.4.9, ROOM-06) allows either. An invitation is one member's offer, unlike a ban, which §2.4.8 says must persist. The 404 handling on accept already exists for invitations to a deleted room.

### Friendships, pending requests and user bans of the deleted user?

| Option | Description | Selected |
|--------|-------------|----------|
| Cascade-delete all of them; the dialog stays read-only | FK clauses only, keeps S-40 keys | ✓ |
| Keep user-ban rows with a NULL side | Audit trace |  |

**Advisor's choice:** Cascade-delete friendships, pending requests and user bans in both directions.
**Notes:** Prior decision S-40: canonical pairs and `user_bans(banner_id, banned_id)` as keys; primary key columns cannot be NULL in PostgreSQL. Read-only follows from the derived rule (no friendship, no posting). No screen would read kept rows (K035).

### Dialog whose both participants are deleted?

| Option | Description | Selected |
|--------|-------------|----------|
| Keep it | Source deletes only owned rooms | ✓ |
| Purge it with messages and files | No reader left |  |

**Advisor's choice:** Keep it.
**Notes:** Requirement: §2.1.5 "only chat rooms owned by that user are deleted"; AUTH-11 keeps dialog messages. Added from the analysis: Phase 7 must build `dm_pairs` so a user delete never removes the dialog chat (CONTEXT D-08). Revised after review: D-08 now names the clause, `dm_pairs.user_low`/`user_high` ON DELETE CASCADE, which removes only the pair row; the chat, its messages and the other member stay. The old sentence "only the chat_members row goes" was wrong for `dm_pairs`.

---

## Username and email after deletion


### Can the deleted username be registered again?

| Option | Description | Selected |
|--------|-------------|----------|
| Never: retire it in a one-column retired_usernames table | No Jabber address reuse | ✓ |
| Yes, at once | Hard delete frees it |  |
| Yes, after a cooldown | Delays the same risk |  |

**Advisor's choice:** Never. The name goes into `retired_usernames` in the same transaction as the delete, and the shared creation path refuses it with 409 "Username already taken". Flagged for user confirmation.
**Notes:** Best practice: Prosody ships mod_tombstones (0.12.0) to block re-registration of deleted usernames, because rosters and group chats may still trust the old address. AUTH-03 makes the username the Jabber localpart, and federated server B keeps rosters our server cannot clean. The table holds no personal data and no FK, so the hard delete of S-44 stands. Confirmation needed: the source is silent, and a reviewer re-registering a deleted name is refused. Revised after review: a `retired_usernames` row written at delete time is only a code check, and a register racing the delete could reuse the name. D-11 now uses a `usernames` registry row written at creation and never deleted, referenced by `users.username`, so the primary key refuses reuse (rule file ORM: invariants are DB constraints). Race pair (7) added to D-26. The fallback if the user rejects the reading is named in D-11: names free again at once.

### Can the deleted email be registered again?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, at once | Nothing keeps it | ✓ |
| No, block it with the username | Keeps personal data |  |

**Advisor's choice:** Yes, at once.
**Notes:** Judgment: §2.1 only requires uniqueness. The email is never shown or used as a Jabber address, so reuse misleads nobody, and keeping it would retain personal data after deletion.

---

## What other users see


### Do other users' open screens update at the moment of deletion?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes: existing access events plus one user.deleted event | Relabels messages and drops contacts live | ✓ |
| Existing access events only | Labels update on reload |  |
| Cause field on member.left | Rooms only, dialogs stay stale |  |

**Advisor's choice:** Yes. Membership changes use the lost-access path and room deletion; one `user.deleted` event goes to every shared chat topic and to the user topics of friends and request counterparties.
**Notes:** Judgment: the core value is a reviewer clicking through with two browsers. Reconnect resync fetches only newer messages (`02-CONTEXT.md` D-19), so labels would stay stale. Payload shaped per `02-CONTEXT.md` D-01 as `{"type": "user.deleted", "user": {"id": ...}}` instead of the advisor's flat `{user_id}`. Targets widened from "contacts" to friends plus pending-request counterparties, whose request lists also change. Revised after review: user-ban counterparties in both directions are added to the targets and ban lists to the client updates, because D-07 deletes those bans. The id-only payload is recorded as an intended exception to `02-CONTEXT.md` D-03. Revised in cross-phase reconcile: Phase 7 owns the listing of a dialog with a deleted partner (`07-CONTEXT.md` D-15, D-16, D-19, D-20, D-26). D-14 now has the `user.deleted` handler null the partner and `can_post` in the cached chat list, so the row moves to PAST DIALOGS and an open dialog freezes live. `user.deleted` is the only event that reaches the partner. Revised in cross-phase reconcile: D-13 cites the two-part room-deletion service of `06-CONTEXT.md` D-36; D-14 now follows the removal-event rule of `02-CONTEXT.md` D-03 and D-48 instead of calling the id-only payload an exception.

### How is a deleted actor shown outside message rows?

| Option | Description | Selected |
|--------|-------------|----------|
| "deleted user" everywhere, actor FKs SET NULL | One label, one renderer | ✓ |
| Omit or blank the field | Empty "Banned by" cell |  |

**Advisor's choice:** "deleted user" everywhere an actor is shown; id and object both null.
**Notes:** Prior decision: AUTH-11 and `02-CONTEXT.md` D-35 fix the label; the wireframe Banned users tab has a "Banned by" column. Override in part: the advisor listed `inviter_id` among the SET NULL actor FKs, which contradicts the Q5 pick. `inviter_id` cascades (CONTEXT D-06), so SET NULL covers `banned_by` and `uploader_id` only.

---

## Demo data trigger, logins and contents


### How is demo data created?

| Option | Description | Selected |
|--------|-------------|----------|
| One-shot command: docker compose exec backend python -m app.seed | Works in every shell, no config change | ✓ |
| Env flag SEED_DEMO=true | Fails in PowerShell, delays health check |  |
| Both | Two paths to document |  |

**Advisor's choice:** `docker compose exec backend python -m app.seed` with the stack running.
**Notes:** Requirement DEPL-05 accepts either. The command needs no Settings or compose change, keeps a plain `up` clean with no code, and gives Phase 10 a reusable module.

### What happens on a second run?

| Option | Description | Selected |
|--------|-------------|----------|
| All-or-nothing transaction plus presence check, exit 0 | Never destroys data | ✓ |
| Per-object idempotent | Repairs partial state, more branches |  |
| Refuse with non-zero exit | Looks like a failure |  |
| Delete and recreate | Destroys reviewer data |  |

**Advisor's choice:** One transaction; if demo data exists, print "Demo data already present" and the logins, exit 0.
**Notes:** Judgment: reviewers repeat commands. The rule file makes the unique constraint the race-safe duplicate check, so a conflicting name rolls back and is named. Retired names (CONTEXT D-11) count as conflicts. Revised after review: "any demo user exists" swallowed both a reviewer's own `alice` or `#general` and a deleted demo user. Presence now means room `general` owned by `carol` with `carol@chat.test`; any other holder of a demo name, email or `general` is a conflict. The README says `docker compose down -v` resets the stack for a new seed run.

### Which demo logins exist, and who shows the pending request?

| Option | Description | Selected |
|--------|-------------|----------|
| alice, bob, carol, dave, eve at @chat.test, one password, bob sends alice a request | One request shows both directions | ✓ |
| Same plus a second request alice to carol | Redundant |  |
| Two users only | Thin demo |  |

**Advisor's choice:** Five users at `<name>@chat.test`, password `demo-pass`, request from bob to alice.
**Notes:** Prior decision: `01-CONTEXT.md` D-08 to D-10 (8-character minimum, special-use domains accepted, reserved names avoided). Sign-in is by email, so the README lists emails. Revised in cross-phase reconcile: Phase 9 chose external auth with no account sync (`09-CONTEXT.md` D-01, D-05), so D-17 no longer names a Phase 9 account-sync hook.

### What else does the seed create?

| Option | Description | Selected |
|--------|-------------|----------|
| Minimum only: users, one public room with all users as members, one request | Fewest writers to keep in sync | ✓ |
| Showcase without attachments | Calls Phase 6 and 7 services |  |
| Full showcase with attachments | Blob writes and bundled files |  |

**Advisor's choice:** Minimum only, with carol as owner of `#general` instead of bob.
**Notes:** Requirement DEPL-05; K035 (every extra object is another writer Phase 9 must hook). Override in part: the advisor named bob as owner. bob is half of the demo friend request, so a reviewer testing account deletion on him would delete the 10,000-message room. carol owns it instead. Room name `general` fits `02-CONTEXT.md` D-09.

### What does the 10,000+ message room look like?

| Option | Description | Selected |
|--------|-------------|----------|
| About 10,500 numbered lines over 12 months, one bulk insert | Easy to verify, shows dates | ✓ |
| Realistic lines with replies and edits | More code, Phase 3 columns |  |
| Exactly 10,000, all recent | No margin, no dates |  |

**Advisor's choice:** 10,500 messages "Message N of 10,500", rotating authors, timestamps over 12 months; `chats.last_seq` and every member's `last_read_seq` set to 10,500 in the same transaction.
**Notes:** Requirement §3.2 (at least 10,000 messages). Prior decision: `02-CONTEXT.md` D-17 sets `last_read_seq` on join; unique `(chat_id, seq)` needs `last_seq` updated, as separate statements (K023).

---

## Capacity check at 300 users


### What form does the check take, and who runs it?

| Option | Description | Selected |
|--------|-------------|----------|
| Committed asyncio script, one documented command, in the backend image | Reproducible evidence on the real path | ✓ |
| Developer-only slow pytest test | Skips nginx and the deployed stack |  |
| One-off manual run | Cannot be checked |  |

**Advisor's choice:** A committed script run by one command; results in the phase verification and summarised in the README.
**Notes:** Requirement: SC4 needs recorded evidence (PITFALLS 31). `scripts/smoke.py` is the precedent. Revised after review: the image installs with `--no-dev` and `httpx` is a dev dependency, so it is not in the image. The script uses `websockets` (through `uvicorn[standard]`) and stdlib HTTP, so it still adds no dependency.

### How do the test users get data and sessions?

| Option | Description | Selected |
|--------|-------------|----------|
| Seed service code plus sessions issued through the step shared with login | Default limits, real /ws handshake | ✓ |
| Real login API with limits raised by env | Measured config differs from shipped |  |
| Real login under default limits, ramped | Over 30 minutes of setup |  |

**Advisor's choice:** Seed code for data; sessions through the issuing step extracted from `AuthService.login`.
**Notes:** Prior decision S-47 (work below the HTTP limiter). `backend/app/core/config.py`: 100 logins per 900 s per IP and a hash queue of 64 would block 300 logins. Sharing the step keeps one session path (K010). Revised after review: the seed (D-18) creates no friendships or dialogs, so D-22 now names the path: the shared user-creation code, the Phase 2 room create and join services and the Phase 7 friend request and accept services, below the HTTP limiter. Nothing is bulk-inserted.

### Which database does the check run against?

| Option | Description | Selected |
|--------|-------------|----------|
| Separate throwaway compose project with its own volume | Reviewer data stays clean | ✓ |
| Normal database with a cleanup command | Pollutes the catalog until cleanup |  |

**Advisor's choice:** `docker compose -p chat-capacity` with an overridden `WEB_PORT`, ended with `down -v`.
**Notes:** Judgment: DEPL-05 keeps the reviewer stack free of generated data. Docker docs: a project name isolates environments. No cleanup code needed. Revised in cross-phase reconcile: Phase 9 publishes 5222 and Phase 10 publishes 5223 from a plain `docker compose up` (`09-CONTEXT.md` D-06, D-07; `10-CONTEXT.md` D-03), so a full second project would fail to bind them while the reviewer stack runs. D-21 now starts only `web` and its dependencies; nothing depends on ejabberd (`09-CONTEXT.md` D-10).

### What load and what pass bar?

| Option | Description | Selected |
|--------|-------------|----------|
| Full data shape and load; pass = all delivered, max under 3 s, zero 1013 closes | Matches the source sentence | ✓ |
| Same load, p99 under 3 s | Lets 1 % break the rule |  |
| Same plus presence and history probes | Other phases' requirements |  |

**Advisor's choice:** Pass = every message delivered, maximum latency under 3 s, no 1013 close.
**Notes:** Requirement §3.2 "delivered to recipients within 3 seconds" is per message; §3.1 sets 300 users, 1000 participants, 20 rooms and 50 contacts. `02-CONTEXT.md` D-06 closes full queues with 1013. Sends over REST per S-03. Revised after review: PERF-02 says the 1000-member room "works", and the assumptions relied on the capacity run loading the member list and the bootstrap. D-23 now loads both once per client and D-24 adds their success to the pass bar and their times to the report.

---

## Concurrency consistency proof


### What kind of test proves the invariants?

| Option | Description | Selected |
|--------|-------------|----------|
| Deterministic pytest race tests on real Postgres, one committing connection per actor | Reproducible, falsifiable | ✓ |
| Randomized soak against compose | Not reproducible, touches reviewer DB |  |
| Both | Double upkeep |  |

**Advisor's choice:** Deterministic race tests with forced interleaving confirmed through `pg_stat_activity`.
**Notes:** Prior decision S-07: invariants are DB constraints and row locks. The savepoint `db` fixture is one connection and cannot race itself (`backend/tests/conftest.py`), so a committing fixture is recorded as a K001 deviation for race tests only. K020: each test must fail when its lock is removed.

### Which concurrent action pairs are in scope?

| Option | Description | Selected |
|--------|-------------|----------|
| Only the three SC5 pairs | Misses invite accept and account deletion |  |
| Invariant-driven set of six pairs | Every membership writer raced against its blocker | ✓ |
| Full matrix | Duplicate tests on the same lock |  |

**Advisor's choice:** Join vs ban, invite accept vs ban, admin changes touching the owner, upload vs room delete or ban, account deletion vs join or invite, concurrent sends.
**Notes:** Requirement PERF-05 and §3.6 list five items: membership, bans, file access, history, owner and admin rights. "Two owner changes" cannot happen, because ownership transfer is not built (`02-CONTEXT.md` D-08). Revised after review: pair (7), registration vs account deletion of the same username, added for D-11.

### Must a download in progress be cut off at ban or removal?

| Option | Description | Selected |
|--------|-------------|----------|
| No: checked per request, a running stream may finish | No new code | ✓ |
| Yes: abort open downloads | New registry across phases |  |

**Advisor's choice:** No. Every new request, including Range and resume, is refused.
**Notes:** Requirement §2.6.4 "current members", checked when a request is authorized (ARCHITECTURE Pattern 9). The advisor also proposed `Cache-Control: private, no-store` on file responses; that header belongs to the Phase 5 route, so it went to Claude's Discretion as a check rather than a decision here. Revised after review: the per-request check and its scope are S-32, settled by Phase 5. D-27 is now a test bar that relies on S-32, and the Cache-Control bullet only checks what Phase 5 shipped.

---

## Reviewer README structure


### What layout does the README use?

| Option | Description | Selected |
|--------|-------------|----------|
| One root README with fixed sections | Every later phase has a slot | ✓ |
| Short README plus docs/ folder | Reviewers must follow links |  |

**Advisor's choice:** One `README.md`: what it is; Quick start; Ports; Credentials; Demo data; Capacity check; Jabber (left out until Phase 9); Interpretations and known limits.
**Notes:** Requirement DEPL-04. Prior decisions route text into the README: `02-CONTEXT.md` D-06 (queue reading), the Phase 10 supported Jabber level, the Mailpit note. K006 favours one file. Revised in cross-phase reconcile: D-28 adds the rows Phase 10 writes: server B port 5223 with `XMPP_B_C2S_PORT` in Ports and the server B account command in Jabber (`10-CONTEXT.md` D-02, D-03). Revised in cross-phase reconcile: D-28 also names the Phase 10 lines in Interpretations and known limits, the federation exemption and the incidental archive (`10-CONTEXT.md` D-05, D-16).

### What does the ports table list?

| Option | Description | Selected |
|--------|-------------|----------|
| Host-published ports only, with override variable | What a reviewer can open | ✓ |
| All service ports, published and internal | Invites failed connections |  |

**Advisor's choice:** Published ports only: web 8080 (`WEB_PORT`) with `/` and `/mailpit/`; Phase 9 adds 5222.
**Notes:** Requirement DEPL-04 "the ports a reviewer needs"; `docker-compose.yml` publishes only `web`.

### What does the credentials table hold?

| Option | Description | Selected |
|--------|-------------|----------|
| Demo logins, site admin row (Phase 10), Mailpit no login | Every login in one place | ✓ |
| Demo logins only | Site admin in the Jabber section |  |

**Advisor's choice:** One table: demo logins marked "after the demo data command", the Phase 10 site admin row, "Mailpit: no login".
**Notes:** Requirement DEPL-04 and XMPP-07 (documented default admin credentials); S-54 keeps the admin out of demo data. No variables for demo passwords (K006).

### Does the README give more guidance?

| Option | Description | Selected |
|--------|-------------|----------|
| Click-through tour plus interpretations | Drifts as the UI changes |  |
| Interpretations list only, merged with known limits | Honours earlier README promises | ✓ |
| Neither | Breaks earlier promises |  |

**Advisor's choice:** Interpretations and known limits, one line each with its source section.
**Notes:** Prior decisions: `02-CONTEXT.md` D-06 promises the queue reading; Phase 10 promises the Jabber level; PROJECT.md Key Decisions list readings. A tour mostly restates the source the reviewers already hold.

---

## Public repository publication


### What is published?

| Option | Description | Selected |
|--------|-------------|----------|
| Full history including .planning/, AGENTS.md and .claude/, after a scrub | Evidence for an AI-agent jam, no rewrite | ✓ |
| Code history only via history rewrite | Rewrites every commit, ongoing sync |  |
| One squashed release commit | Loses history, repeated export |  |

**Advisor's choice:** Full history after a pre-push scrub for secrets and absolute local paths. Flagged for user confirmation.
**Notes:** Judgment: §7 says only "public github repository". The jam is about driving AI agents, and keeping history avoids a rewrite while Phases 9 and 10 still push. Confirmation needed: every commit carries the author email, and only the user can decide whether that email and the planning files may be public.

### When is the repository created, and by whom?

| Option | Description | Selected |
|--------|-------------|----------|
| Agent creates it with gh after confirmation, at the end of Phase 8 | One verified command |  |
| User creates and pushes | Manual, not verifiable by the agent |  |
| Private now, public at the end of Phase 8 | CI from Phase 2 on |  |
| Public now | Unfinished work public |  |
| Agent creates it private at the end of Phase 8, switches to public after green CI and a second yes | Combines the advisor pick with the CI gate | ✓ |

**Advisor's choice:** At the end of Phase 8 the agent creates the repository with `gh` as private, pushes `main`, and switches it to public after the amd64 run is green and the user confirms again. Flagged for user confirmation.
**Notes:** Override of the advisor pick (public at creation). The Q30 pick requires a green GitHub Actions run before release, which cannot happen before the repository exists. Creating it private first makes the two picks coherent. User memory: confirm before each deploy. Confirmation needed: only the user knows the jam deadline, the repository name and the account. Revised after review: phase work is not on `main` (Phase 1 stays on its own branch, STATE.md), so D-33 adds a merge of each phase branch into `main` after the user confirms. D-33 also lists the four answers the user gives before this step is planned: name, account, publish scope and deadline.

### Which clean-clone gate must pass before release?

| Option | Description | Selected |
|--------|-------------|----------|
| GitHub Actions on ubuntu-24.04 amd64 with smoke.py | Reviewer architecture, empty machine |  |
| Manual fresh clone on the dev Mac | arm64 only, warm caches |  |
| Both | Each catches what the other misses | ✓ |

**Advisor's choice:** Both: green amd64 Actions run (`docker compose up -d --build`, health wait, `scripts/smoke.py`), then a manual fresh clone from the public URL that follows the README.
**Notes:** Best practice: PITFALLS 1 names clean-clone failure on another architecture as the top risk; GitHub `ubuntu-24.04` runners are x64 with Docker preinstalled; `scripts/smoke.py` takes a base URL. The manual clone covers the README and the UI. Revised after review: the public URL exists only after the switch, so the manual clone now runs against the private repository, authenticated, before the switch.

---

## Added in cross-phase reconcile

### Does the README state the byte value of "20 MB" and "3 MB"? (D-35, S-46)

| Option | Description | Selected |
|--------|-------------|----------|
| One line in "Interpretations and known limits" with both byte values | 20,971,520 and 3,145,728 bytes, inclusive, 1 MB = 1,048,576 bytes | ✓ |
| Leave it to the planner | D-31 lists only a minimum |  |
| State only "20 MB" and "3 MB" | Same text as the source |  |

**Advisor's choice:** One line with both byte values, inclusive.
**Notes:** Phase 5 reads the limits as binary and hands the README statement to this phase (`05-CONTEXT.md` D-03). Source §3.4 says only "20 MB" and "3 MB", so the reading is a deliberate interpretation, which D-31 says the README lists.

### Do invitees learn live that a deleted user's invitation is gone? (D-36, S-45)

| Option | Description | Selected |
|--------|-------------|----------|
| Send Phase 6's `invitation.deleted` to each invitee after commit | Pairs collected inside the transaction | ✓ |
| Rely on the next refetch | Accept answers 404 anyway |  |
| Widen `user.deleted` to invitees | Second meaning for one event |  |

**Advisor's choice:** Send `invitation.deleted` to each invitee after commit.
**Notes:** Phase 6 patches the invitations page and the "Private Rooms (N)" count only from `invitation.deleted` (`06-CONTEXT.md` D-21). An invitee is not a room member and has no friendship or ban with the deleted user, so `user.deleted` does not reach them. Phase 7 already sends `invitation.deleted` for invitations a ban removes (`07-CONTEXT.md` D-28); reusing it adds no event (K010). Owned-room invitations go through the room-deletion service, which already sends it.

### Does the seed create `general` through the room services, so the MUC appears? (D-37, S-47)

| Option | Description | Selected |
|--------|-------------|----------|
| Write steps of the room create and join services in the one transaction, then the room-create after-commit step | MUC appears at once; reconcile is the fallback | ✓ |
| Call the full services, each committing | Breaks the one-transaction rule of D-16 |  |
| Bulk-insert the room and rely on the 5-minute reconcile | A reviewer may see no `#general` MUC for up to 5 minutes |  |

**Advisor's choice:** Room create and join write steps inside the seed transaction, then the room-create after-commit step.
**Notes:** Phase 9 creates a public room's MUC in an after-commit hook of the room services and reconciles every 5 minutes (`09-CONTEXT.md` D-22, D-23). K035: every writer of rooms must reach the same hook. D-16 keeps one transaction so a failed seed leaves nothing. Hub events from the seed process reach no socket, which is harmless because the seed runs before reviewers sign in. Revised in cross-phase reconcile: D-37 cites the two-part create and join services of `02-CONTEXT.md` D-51, which name this seed path.

### Where does Phase 9's Jabber cleanup run on account deletion? (D-38, S-45)

| Option | Description | Selected |
|--------|-------------|----------|
| One deletion service: one transaction, then after-commit work that Phase 9 extends | Same two-part shape as the room services | ✓ |
| A separate Phase 9 listener on user deletion | Second path beside the service |  |
| Inside the deletion transaction | ejabberd calls would hold the transaction open and could fail it |  |

**Advisor's choice:** One service function with one transaction and after-commit work; Phase 9 adds its kick and cleanup there.
**Notes:** Phase 9 places its Jabber kick and ejabberd cleanup in "the deletion service's after-commit step" (`09-CONTEXT.md` D-14, D-15) and needs that hook point stated. Phase 2 D-51 and Phase 6 D-36 already use the write step plus after-commit work shape, and Phase 6 D-36 has account deletion run the room-deletion step in its one transaction (K010). The rule file says hub updates follow commit; a failed after-commit step only logs, as in both owners.

---

## Claude's Discretion

- Delete endpoint path and body shape; dialog body text beyond the fixed labels.
- Names of the capacity script and the race-test fixture; the capacity command line. Revised after review: the seed module is fixed by the D-15 command `python -m app.seed`.
- Description text of `#general`.
- Capacity send rates, bursts, ramp-up and fixed run duration.
- CI readiness wait mechanism.
- Scrub grep patterns.
- Check which `Cache-Control` header the Phase 5 file route sends (Phase 5's choice).
- Which queries get the EXPLAIN plan check on the seeded data. Revised after review: the check itself is required before merge (K029); only the choice of queries is discretionary.

## Deferred Ideas

- Ownership transfer before account deletion.
- Grace period, restore or soft delete of accounts.
- Data export before deletion.
- Cooldown release of retired usernames.
- Seed showcase with dialogs, private rooms, invitations, bans and attachments.
- README click-through tour, screenshots or video.
- arm64 CI runner.
- Randomized soak test with an audit query.
- Aborting in-progress downloads on access loss.
- Sign-in throughput load test.
- Presence and history probes in the capacity script (Phases 4 and 3).
- Continuous performance monitoring for the core.
