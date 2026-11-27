# Architecture Research

**Domain:** Classic web chat server (rooms, DMs, friends, presence, attachments, moderation) on FastAPI + WebSocket + PostgreSQL + React/TS SPA, delivered by `docker compose`, with later Jabber (XMPP) client access and server-to-server federation
**Researched:** 2026-11-27
**Confidence:** Web core MEDIUM. It rests on well-established patterns, with no per-claim provider sourcing, so the classifier gives no higher tier. XMPP/Jabber is LOW to MEDIUM. Search and fetch results are tiered by `classify-confidence`: `websearch` = LOW (MEDIUM when cross-verified), `webfetch` = LOW. Level 2 of the XMPP design is explicitly unresolved.

## Standard Architecture

### System Overview

Everything below runs from one `docker compose up`. The browser sees a single origin (nginx), so there is no CORS and the session cookie also covers the WebSocket handshake.

```
                         Browser (React + TS SPA, 1..N tabs, 1 WebSocket per tab)
                                   |  HTTP  :8080 (single origin)
                                   v
 +-----------------------------------------------------------------------------+
 | frontend (nginx)  static SPA build, proxies /api and /ws to backend         |
 |                   client_max_body_size ~21m, WS upgrade headers, long read  |
 +---------------------------------------+-------------------------------------+
                                         |
                                         v
 +-----------------------------------------------------------------------------+
 | backend (FastAPI, ONE uvicorn worker)                                       |
 |                                                                             |
 |  HTTP routers (REST commands + queries)      WS endpoint /ws (events out)   |
 |        |                                           |                        |
 |        +----------------+   +----------------------+                        |
 |                         v   v                                               |
 |   Services: auth, sessions, chats, rooms, members/moderation, messages,     |
 |             friends/bans, attachments, presence, admin                      |
 |        |            |                         |                             |
 |        |            v                         v                             |
 |        |   Policy (single authority      ConnectionHub + PresenceTracker    |
 |        |   for "may user X do Y")        (in-process, per-socket bounded    |
 |        |                                  outbound queues)                  |
 |        v                                                                    |
 |   Repositories (SQLAlchemy 2.0 async + asyncpg, Alembic migrations)         |
 |        |                                      |                             |
 |        |                              /data/uploads (volume, blobs)        |
 +--------+--------------------------------------+-----------------------------+
          |                                      ^
          v                                      | internal-only HTTP
 +-------------------+     +----------+          |  (extauth callback, admin proxy)
 | db (PostgreSQL)   |     | mailpit  | <-- SMTP from backend (reset mail)
 | volume: pgdata    |     | UI :8025 |          |
 +-------------------+     +----------+          |
                                                 |
  ---- Jabber, built last (Level 1 needs no bridge) -------------------------
                                                 |
 +----------------------+   s2s :5269   +----------------------+
 | xmpp-a (ejabberd)    |<------------->| xmpp-b (ejabberd)    |
 | c2s :5222            |   federation  | c2s :5222 (other     |
 | extauth -> backend   |               |  host port)          |
 | REST api (internal)  |               +----------------------+
 +----------+-----------+                          ^
            ^                                      |
            | admin dashboard proxy       +--------+---------+
            |                             | loadtest (slixmpp |
   backend /api/admin/xmpp/*              | asyncio, 50+50)   |
                                          +-------------------+
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| `frontend` (nginx) | Serve SPA, reverse-proxy `/api` and `/ws`, enforce upload body cap, forward WS upgrade | nginx image, multi-stage build (Vite build -> nginx) |
| `backend` routers | Validate input (Pydantic), resolve the session cookie to a user, call services, map errors to status codes | FastAPI `APIRouter` per feature, dependencies for `current_user` |
| Services | Business rules and transactions. Own the "commit, then publish" sequence | Plain async functions or small classes taking a DB session and the hub |
| Policy | The only place that decides "can user X read/post/moderate chat Y". Used by REST, WS subscription, file download, and any XMPP gateway | Pure functions over membership/ban/friendship rows |
| ConnectionHub | Registry of live sockets, topic subscriptions, fan-out, per-socket bounded outbound queue, forced unsubscribe/close | In-process singleton created in app lifespan |
| PresenceTracker | Aggregates per-tab activity into one user status; emits status-change events | In-process dict keyed by user and connection |
| Repositories | SQL access, keyset queries, locking | SQLAlchemy 2.0 async sessions on asyncpg |
| Attachment store | Write blobs to disk, stream authorized downloads, delete blobs after commit | `/data/uploads/<uuid>` on a named volume, DB row holds original name, size, MIME |
| Mail | Password reset mail | `aiosmtplib` to the `mailpit` container by default; real SMTP when env vars are set |
| `db` | Source of truth for users, sessions, chats, messages, memberships, bans | PostgreSQL, named volume |
| `xmpp-a` / `xmpp-b` | XMPP c2s, s2s, roster, presence for Jabber clients | Off-the-shelf XMPP server (ejabberd recommended), see XMPP section |
| `loadtest` | Federation load test: 50+ clients on A, 50+ on B | slixmpp asyncio script behind a compose profile |

### Recommended Project Structure

```
/
├── docker-compose.yml          # core services; jabber and loadtest as profiles or an override file
├── .env.example                # every host-specific value (domains, ports, SMTP, admin) comes from env
├── backend/
│   ├── Dockerfile
│   ├── alembic/                # migrations, run by the entrypoint before uvicorn
│   └── app/
│       ├── main.py             # app factory + lifespan (hub, presence, DB engine)
│       ├── config.py           # pydantic-settings; the only reader of env
│       ├── db.py               # engine, session dependency
│       ├── models/             # SQLAlchemy models (users, sessions, chats, messages, ...)
│       ├── schemas/            # Pydantic request/response models
│       ├── api/                # routers: auth, sessions, rooms, chats, messages, friends, files, admin
│       ├── services/           # business logic, one module per feature
│       ├── policy.py           # permission decisions
│       ├── realtime/
│       │   ├── hub.py          # ConnectionHub
│       │   ├── presence.py     # PresenceTracker
│       │   └── ws.py           # /ws endpoint, auth, inbound message dispatch
│       ├── storage.py          # blob write/stream/delete
│       └── xmpp/               # Jabber glue: extauth callback, admin proxy (and gateway if Level 2)
├── frontend/
│   ├── Dockerfile, nginx.conf
│   └── src/
│       ├── api/                # typed REST client (types generated from FastAPI's OpenAPI)
│       ├── ws/                 # socket client: reconnect, resubscribe, resync, event router
│       ├── features/           # auth, chats, rooms, friends, presence, attachments, sessions, admin
│       ├── components/         # layout shell, modals, message list, composer
│       └── state/              # query client setup + small store for ephemeral UI state
├── xmpp/
│   ├── a/ejabberd.yml          # per-server config, extauth script
│   └── b/ejabberd.yml
└── loadtest/                   # slixmpp harness
```

### Structure Rationale

- **`policy.py` separate from services:** every entry point (REST, WS, file download, XMPP) must ask the same question the same way. Duplicated permission checks are the main source of the consistency bugs the spec calls out (section 3.6).
- **`realtime/` separate from `api/`:** the hub has no knowledge of HTTP. Services call `hub.publish(...)`, and the WS endpoint only authenticates, pumps queues and handles a few inbound message types.
- **All env in `config.py`, all host values from env:** the Jabber phase may need a second instance of the stack (different domain, ports, volumes). Anything hardcoded in Phase 1 becomes a rewrite later.
- **`xmpp/` kept out of the core services:** Jabber is built last and must never be able to break the core `docker compose up`. It sits behind a compose profile or override file.

## Architectural Patterns

### Pattern 1: REST for commands, WebSocket for events

**What:** Mutations (send, edit, delete message, join/leave, moderate, upload) are HTTP requests. The WebSocket carries server -> client events plus a few tiny client -> server messages (presence activity, "I have read up to seq N"). Clients send a `client_msg_id`. The server echoes it in the event, so the sender reconciles its optimistic message.
**When to use:** Always here. HTTP gives status codes, validation, idempotency and the same auth dependency everywhere. At 300 users the extra hop is irrelevant against a 3 s budget.
**Trade-offs:** Slightly more latency than WS-only sends. The WS never has to handle permission errors. Stage 1's "one chat via WebSockets" is satisfied because delivery is over WS.

```python
@router.post("/chats/{chat_id}/messages", status_code=201)
async def send_message(chat_id: int, body: MessageIn, user: User = Depends(current_user),
                       db: AsyncSession = Depends(get_db), hub: Hub = Depends(get_hub)):
    chat = await chats.get_for_post(db, chat_id, user)       # raises 403/404 via policy
    msg = await messages.create(db, chat, user, body)         # allocates chat.seq under row lock
    await db.commit()
    hub.publish(f"chat:{chat.id}", {"t": "message.created", "m": MessageOut.model_validate(msg).model_dump()})
    return msg
```

### Pattern 2: Commit, then publish (in-process)

**What:** Fan-out happens only after the DB commit succeeds. Because there is exactly one backend process, `hub.publish` is a direct in-memory call. No outbox, broker or Redis is needed.
**When to use:** Single process, moderate scale (this project).
**Trade-offs:** If the process dies between commit and publish, live clients miss one event. Reconnect resync (Key Data Flow 2) heals that. The DB, not the hub, is the durable queue.

### Pattern 3: ConnectionHub with a bounded outbound queue per socket

**What:** Each socket has an `asyncio.Queue(maxsize=N)` and a writer task. Publishing is `put_nowait`. A full queue means a slow or dead consumer, so close that socket and let the client reconnect and resync. This is the most plausible reading of Stage 1's "message queues on server" (the requirement text does not define it).
**When to use:** Always. It stops one stuck browser from stalling fan-out or growing memory.
**Trade-offs:** A dropped slow client resyncs via REST. Acceptable.

```python
class Connection:
    def __init__(self, ws: WebSocket, user_id: int, session_id: int):
        self.ws, self.user_id, self.session_id = ws, user_id, session_id
        self.out: asyncio.Queue[dict] = asyncio.Queue(maxsize=256)

class Hub:
    def __init__(self):
        self.by_user: dict[int, set[Connection]] = defaultdict(set)
        self.topics: dict[str, set[Connection]] = defaultdict(set)

    def publish(self, topic: str, event: dict) -> None:
        for c in list(self.topics.get(topic, ())):
            try:
                c.out.put_nowait(event)
            except asyncio.QueueFull:
                asyncio.create_task(self.close(c, code=1013))

    def unsubscribe_user(self, user_id: int, topic: str) -> None:   # ban / removal / leave
        for c in self.by_user.get(user_id, ()):
            self.topics[topic].discard(c)
```

### Pattern 4: Server-driven subscriptions

**What:** On connect the server subscribes the socket to `user:{id}` and `chat:{id}` for every chat the user belongs to. The client never chooses topics. Membership changes (join, leave, invite accepted, ban, removal, room delete) call the hub to add or drop subscriptions at once.
**When to use:** Always. This is how "a user who loses access stops receiving the room" holds for live sockets, not only for new HTTP requests.
**Trade-offs:** The hub caches `user -> chats`, so membership writes must update it. Keep one function that does DB change plus hub update.

### Pattern 5: Per-chat `seq`, not the global id, as the sync cursor

**What:** Each chat has a monotonically increasing `seq`, assigned in the insert transaction with `UPDATE chats SET last_seq = last_seq + 1 ... RETURNING last_seq`. The row lock serialises sends per chat. History pagination, reconnect resync (`seq > last_seen`) and unread counts all use `seq`.
**When to use:** Always for message cursors. A global identity/sequence id is allocated at insert, not at commit, so a concurrent transaction can commit a lower id later. A client syncing "everything after id N" would then silently miss that message.
**Trade-offs:** One row lock per chat per send. Irrelevant at 300 users.

```python
async def create(db, chat_id, author_id, body):
    seq = (await db.execute(
        update(Chat).where(Chat.id == chat_id).values(last_seq=Chat.last_seq + 1).returning(Chat.last_seq)
    )).scalar_one()
    msg = Message(chat_id=chat_id, seq=seq, author_id=author_id, text=body.text, reply_to_seq=body.reply_to_seq)
    db.add(msg)
    return msg

# history page (keyset, never OFFSET); unique index on (chat_id, seq)
select(Message).where(Message.chat_id == cid, Message.seq < before).order_by(Message.seq.desc()).limit(50)
```

### Pattern 6: One table family for rooms and personal dialogs

**What:** `chats(id, kind 'room'|'dm', last_seq, ...)`. Room-only attributes (`name`, `description`, `visibility`, `owner_id`) live in a `rooms` table keyed by `chat_id`. A DM has two `chat_members` rows and a unique `dm_pairs(user_low, user_high)` constraint. Messages, attachments, unread cursors and history paging work identically for both (requirement 2.5.1). Policy differs only in the moderation branch.
**When to use:** Always.
**Trade-offs:** A few nullable concepts at the boundary. Far less duplicated code than separate message tables.

### Pattern 7: Server-side sessions, cookie auth for HTTP and WebSocket

**What:** A `sessions` table (`id`, `user_id`, `token_hash`, `user_agent`, `ip`, `created_at`, `last_seen_at`, `expires_at`). The browser holds an opaque random token in an HttpOnly, SameSite=Lax cookie. REST resolves it per request. The WS handshake sends the same cookie, and the server validates it and the `Origin` header before `accept()`. Revoking a session (sessions screen, sign out) calls `hub.close_session(session_id)`.
**When to use:** Always. The spec needs per-session listing, browser/IP details and selective revocation, which stateless JWTs make awkward. Also avoids tokens in `localStorage`.
**Trade-offs:** One indexed DB lookup per request. Fine.
**Notes:** Hash passwords with argon2id. Argon2 is CPU-bound, so call it via `asyncio.to_thread` / `run_in_threadpool` or it stalls every WebSocket on the single event loop. Password reset tokens are random, stored hashed, single-use, expiring.

### Pattern 8: Presence as an aggregate of per-tab connections

**What:** Each tab opens its own WebSocket. The client reports `active` or `idle` on transitions only (idle after 60 s without input events; a hidden tab has no input). The server holds `{user_id: {conn_id: state}}` and derives the status:

```python
def status(self, user_id: int) -> str:
    conns = self.state.get(user_id)
    if not conns:
        return "offline"
    return "online" if "active" in conns.values() else "afk"
```

Emit an event only when the derived status changes. Offline is debounced by about 1 s, so a page reload does not flap, which stays inside the 2 s propagation budget. A socket that drops (browser discarded the tab, network loss) is removed on disconnect, which gives "offline only when all tabs are gone". Use WebSocket protocol pings for liveness, not JS timers, because background-tab timers are throttled.
**Audience:** for user U, the recipients are the union of live connections subscribed to any chat U belongs to. Accepting a friend request creates the DM chat (Pattern 6), so friends fall under the same mechanism. No separate presence subscription system is needed.
**Trade-offs:** In-memory only, so it resets on restart (clients reconnect and re-report) and cannot span multiple workers (see Anti-Pattern 1).

### Pattern 9: Authorised attachment streaming, blobs deleted after commit

**What:** Upload creates an `attachments` row (`chat_id`, `uploader_id`, `storage_key` uuid, `original_name`, `size`, `mime`, `message_id` NULL until the message is sent). Download is `GET /api/files/{id}`: look up the row, ask `policy.can_read_chat(user, attachment.chat_id)` on every request, then stream with `FileResponse`/`StreamingResponse`. It is never a static mount. Enforce size while streaming the body to disk (20 MB general, 3 MB for images), not after buffering. Use `Content-Disposition` with the original name, `X-Content-Type-Options: nosniff`, and `attachment` disposition for anything that is not a validated raster image (serving user SVG/HTML inline is stored XSS).
**Deletion:** room delete cascades attachment rows in the DB transaction; unlink blobs after commit. A startup reconciliation pass removes blobs with no row (a crash between the two steps leaves an orphan, never a dangling row). Unattached uploads older than a threshold are swept the same way.
**Trade-offs:** The backend proxies bytes. At 300 users and 20 MB caps this is fine. If it ever hurts, nginx `X-Accel-Redirect` keeps the auth check in the backend and moves the bytes to nginx.

## Data Model Sketch

| Table | Key columns / constraints |
|-------|---------------------------|
| `users` | `id`, `email` (unique, lowercased), `username` (unique, case-insensitive, immutable, restricted charset, see Cross-cutting decisions), `password_hash`, `is_admin`, `created_at` |
| `sessions`, `password_resets` | as in Pattern 7 |
| `chats` | `id`, `kind`, `last_seq`, `created_at` |
| `rooms` | `chat_id` PK/FK, `name` unique, `description`, `visibility`, `owner_id` |
| `chat_members` | `(chat_id, user_id)` PK, `role` (owner/admin/member), `joined_at`, `last_read_seq` |
| `room_bans` | `(chat_id, user_id)` PK, `banned_by`, `created_at` |
| `room_invitations` | `chat_id`, `invitee_id`, `inviter_id`, `created_at` |
| `friendships`, `friend_requests` | normalised pair ordering, optional request text, status |
| `user_bans` | `(banner_id, banned_id)` PK |
| `dm_pairs` | `(user_low, user_high)` unique -> `chat_id` |
| `messages` | `(chat_id, seq)` unique index, `author_id` (nullable, `ON DELETE SET NULL`), `text` (max 3 KB, enforced in schema and a CHECK), `reply_to_seq`, `created_at`, `edited_at` |
| `attachments` | as in Pattern 9, `ON DELETE CASCADE` from the chat |

Unread count = `COUNT(*) WHERE chat_id = :c AND seq > last_read_seq AND author_id <> :me`, capped (`LIMIT 100` in a subquery), served from the `(chat_id, seq)` index. Marking a chat read sets `last_read_seq` and sends a `read` event so the user's other tabs clear the badge too.

## Data Flow

### Request flow (typical write)

```
Browser action
   |  POST /api/chats/{id}/messages   (cookie)
   v
nginx -> router -> current_user dep -> policy.can_post -> service (txn: seq++, insert, bind attachments)
                                                              |
                                                          COMMIT
                                                              v
                                              hub.publish("chat:{id}", message.created)
                                                              v
                                     every subscribed socket's bounded queue -> writer task -> browser
```

### Key Data Flows

1. **Send message to online and offline recipients:** the row is always persisted. Online recipients get `message.created` over WS. An offline recipient needs no queue: at next login the client loads the chat list with unread counts from `last_read_seq`, and history is fetched by REST when a chat is opened. The sender's own other tabs get the same event.
2. **Reconnect:** the client reconnects with jittered backoff and the server re-subscribes the socket from DB membership. The client then calls `GET /chats/{id}/messages?after_seq=<last_seen>` for open chats and refreshes the chat list. There is no per-client server-side replay buffer.
3. **Infinite scroll up:** `GET /messages?before_seq=...&limit=50` (keyset). The UI prepends and preserves the scroll anchor. Only loaded pages are in the DOM.
4. **Presence:** tab idle/active -> WS -> `PresenceTracker` -> status changed? -> publish to the union of audiences -> sidebar and member list update. On connect the client also fetches a presence snapshot for its contacts and the open room (REST), because events only carry changes.
5. **Moderation (ban/remove/room delete):** one transaction updates membership and ban rows, then `hub.unsubscribe_user(...)`, then a `membership.revoked` event to that user's sockets so the UI drops the room. File access follows for free because every download re-checks policy.
6. **Friend/user ban:** ban row written, friendship removed, DM chat set read-only by policy (`can_post` requires friendship and no ban in either direction, `can_read` stays true).
7. **Session revoke:** `sessions` row deleted, `hub.close_session(id)` closes that session's sockets, so "log out selected sessions" takes effect now.
8. **Password reset:** request -> token row -> `aiosmtplib` -> `mailpit` (reviewer reads it at `:8025`) or real SMTP when env is set -> reset page -> token consumed.

### Frontend state management

```
REST (TanStack Query cache: chat list, members, history pages via useInfiniteQuery)
        ^                                      ^
        |  setQueryData on events              |  initial load / resync after reconnect
WS client singleton ---- event router -----> small store (presence map, unread badges, open chat, idle state)
        ^
        |  activity hook: mousemove/keydown/pointerdown/scroll/visibilitychange -> idle after 60 s
```

Message list: use a virtualised list with reverse infinite scroll and "follow output only when at bottom" (react-virtuoso covers both). This is the exact rule in section 4.2 and is easy to get wrong by hand.

## Jabber (XMPP) Architecture

### Decision: stock XMPP server in a container, slixmpp for tooling, tiered scope

ejabberd is an XMPP server, not a library. The jam text says "use jabber library available for your tech stack" and "choose the support level you can afford". No mature pure-Python XMPP server was identified (not exhaustively verified). slixmpp is a client/component library, so it cannot be the server. Recommendation: run ejabberd as the protocol edge (c2s, TLS, SASL, roster, presence, s2s) and use slixmpp in the load-test harness and, if it survives the Level 2 spike, a gateway component. **Whether reviewers accept "server container + slixmpp tooling" as satisfying the library requirement is an open question to settle in the Jabber phase discussion.** Prosody is the fallback server if ejabberd configuration proves heavy; it was not researched in depth.

### Level 1 (build first, needs no bridge)

| Need | Mechanism | Confidence |
|------|-----------|------------|
| Same accounts as the web app | ejabberd `auth_method: [external]` with a small script speaking the extauth stdin/stdout protocol (2-byte big-endian length prefix, then `auth:user:server:password` / `isuser` / `setpass`; the plaintext password is delivered to the script). The script calls an internal-only backend endpoint that verifies against the argon2 hash. `auth_method: sql` cannot read app-owned argon2 hashes. Disable auth caching if passwords can change. | MEDIUM (search-verified plus docs fetch; the script protocol lives in the Developer Guide, not fully read) |
| Consequence of external auth | SCRAM is not available. Clients authenticate with SASL PLAIN, so c2s TLS is mandatory in practice, and self-signed certificates will produce client warnings that must be documented for reviewers. | MEDIUM |
| Federation | Two ejabberd servers with different XMPP domains on one compose network. Docker DNS names must resolve the domains (network aliases or ejabberd's s2s address mapping). Self-signed certificates are rejected by s2s peers unless trust is configured, a known failure on exactly this setup. Plan either a private CA both servers trust or relaxed s2s TLS for the test. Exact option names were not verified, so confirm them in the Jabber phase. | LOW |
| Connection dashboard | Backend proxies ejabberd's REST API (`mod_http_api`, internal network, `api_permissions` limited by caller IP). `connected_users_info` lists established sessions. Frontend admin screen reads `/api/admin/xmpp/*`, gated by `users.is_admin`. | MEDIUM |
| Federation stats | `incoming_s2s_number` / `outgoing_s2s_number` give connection counts, confirmed. **Message-traffic counters between servers are an unconfirmed gap.** Candidates: a Prometheus/metrics module (not confirmed in the open-source modules list), counting `mod_mam` SQL archive rows by peer domain, or counters kept by the load-test harness. Decide in a spike. | LOW |
| Load test | `loadtest` container (compose profile) runs a slixmpp asyncio script: 50+ clients per server, A->B and B->A, records delivery count and latency, exits non-zero on loss. Tsung exists as an XMPP load tool, but a short slixmpp script fits the stack and the "use the stack's library" rule. | MEDIUM |

Level 1 delivers "connect with a Jabber client", "federation between two servers", "load test" and both admin screens. Native client-to-client messages route inside ejabberd and across s2s and never touch the web app. The web app contributes only auth, the admin flag and the dashboard proxy.

### Level 2 (optional, only after Level 1 works): web <-> XMPP message bridge

The unresolved problem: a message from a Jabber client to a web user addressed to a bare JID is routed by ejabberd to that user's XMPP sessions. A XEP-0114 component only receives stanzas addressed to its own subdomain, so it never sees that message. Findings so far:

| Candidate | Status |
|-----------|--------|
| XEP-0356 privileged entity (`mod_privilege`) | **Does not solve it.** The spec text shows message permission is `outgoing` only (send on behalf of users). It defines no way to receive copies of messages to local users. It may still help with roster and presence. |
| Gateway component on its own subdomain (e.g. `gw.<domain>`), web users appear to XMPP clients as `user@gw.<domain>` contacts | Best candidate. Messages to those JIDs route to the component, so no ingest hook is needed, and the app stays the authority (friend/ban checks enforced in policy). Cost: JIDs differ from the login JID. Roster entries could be injected with the REST `add_rosteritem` command. Needs a spike. |
| Tail the `mod_mam` SQL archive into app tables | Plausible, entirely stock config. Unverified. Would mirror each message twice (one archive row per local participant) and needs dedupe. |
| Per-user shadow XMPP sessions held by the backend | Works in principle, heavy and awkward for offline queues. Not recommended. |
| Custom ejabberd/Prosody hook module posting to the backend | No such module was found in ejabberd's core module list. Would be custom Erlang/Lua. Avoid. |

Treat Level 2 as a time-boxed spike with a go/no-go. If it does not resolve in the box, ship Level 1 and state the support level explicitly in the README.

### Topology: two servers

"Two servers" most plausibly means two instances. Two designs:

- **B-lite:** `xmpp-b` is an ejabberd with its own accounts and no web app. Small, enough for the load test. The admin dashboard shows A's view.
- **Two full stacks** in one compose file (separate DB, backend, uploads, XMPP domain, host ports), possibly via a second compose file or project name.

Do not decide here. Constrain Phase 1 instead: all domains, ports, volume paths and URLs come from env, so a second instance is configuration, not a refactor. Account provisioning for the 100+ load-test users also needs a plan (seed script via the backend API for A; `ejabberdctl register` or seeded accounts for B-lite).

## Anti-Patterns

### Anti-Pattern 1: In-memory hub with several workers

**What people do:** Run `uvicorn --workers 4` or scale `backend` replicas.
**Why it's wrong:** Each process has its own sockets, topics and presence. Messages reach only the sockets on the process that handled the POST, and presence shows half the truth.
**Do this instead:** One worker. 300 users is far inside one asyncio process. If scale-out is ever required, put a pub/sub layer (Postgres `LISTEN/NOTIFY` or Redis) behind `hub.publish` and keep the `Hub` interface unchanged. Do not build that now.

### Anti-Pattern 2: Global auto-increment id as sync cursor
See Pattern 5. Silent message loss on reconnect under concurrency.

### Anti-Pattern 3: OFFSET pagination for history
**Why it's wrong:** Cost grows with depth, and inserts shift pages while scrolling. 10,000+ messages exposes it.
**Do this instead:** Keyset on `(chat_id, seq)`.

### Anti-Pattern 4: Permission checks in routers and the UI only
**Why it's wrong:** The WS subscription path, file download and the XMPP gateway bypass them. A banned user keeps receiving live messages.
**Do this instead:** `policy.py` as the single authority, plus hub unsubscribe on every membership change.

### Anti-Pattern 5: Static mount for uploads
**Why it's wrong:** Anyone with a URL downloads the file, and access loss does not revoke it (violates 2.6.4).
**Do this instead:** Pattern 9.

### Anti-Pattern 6: Publish before commit
**Why it's wrong:** Clients see a message that then rolls back, or fetch it and get a 404.
**Do this instead:** Pattern 2.

### Anti-Pattern 7: Presence from a single socket per user
**Why it's wrong:** Closing one of two tabs marks the user offline. Violates 2.2.3.
**Do this instead:** Pattern 8.

### Anti-Pattern 8: Blocking work in the event loop
**Why it's wrong:** argon2, file writes, synchronous SMTP or a sync DB driver freeze every WebSocket.
**Do this instead:** Thread-pool argon2, async DB driver, `aiosmtplib`, streamed file I/O.

### Anti-Pattern 9: Redis, Celery or RabbitMQ "for the message queue"
**Why it's wrong:** Adds containers and failure modes for a single-process app at 300 users.
**Do this instead:** Bounded per-socket queues plus Postgres as the durable store.

### Anti-Pattern 10: Embedding an XMPP server in the FastAPI process
**Why it's wrong:** XMPP's stream handling, TLS, SASL and s2s dialback are a large surface. It collides with the "few days" budget.
**Do this instead:** Stock server container; the app integrates at its edges.

## Scaling Considerations

| Concern | 300 users (target) | A few thousand | Beyond |
|---------|-------------------|----------------|--------|
| WebSocket fan-out | In-process, a 1000-member room is about 300 queue puts | Same | Pub/sub behind `Hub.publish`, multiple workers |
| Presence | In-memory dict | Same | Shared store with TTL |
| History | Keyset index `(chat_id, seq)`, 10k+ messages is trivial | Same | Partitioning only at far larger volumes |
| Unread counts | Capped count on index | Denormalised counters | Same |
| Files | Local volume, backend streams | `X-Accel-Redirect` | Object storage (out of scope per spec) |
| DB connections | Small async pool | Same | PgBouncer |

**First bottleneck:** event-loop blocking (argon2, slow handlers), not Postgres. **Second:** fan-out of presence changes for users in many large rooms, mitigated by emitting only on derived-status change.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| `mailpit` | SMTP from backend, UI on `:8025` | Default so reviewers need no mail account. Real SMTP via env. |
| ejabberd | extauth script -> internal backend endpoint; backend -> ejabberd REST (admin dashboard) | Internal network only. Shared secret on the internal auth endpoint. |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Router <-> service | Direct call | Routers hold no business rules |
| Service <-> hub | Direct in-process call after commit | Services depend on a small `publish`/`unsubscribe` interface |
| Service <-> policy | Direct call | Policy has no I/O beyond reading membership/ban rows |
| Backend <-> XMPP server | Internal HTTP (extauth callback, REST admin) | Jabber failure must not take down the web app |
| Frontend <-> backend | REST + one WS per tab | Types generated from FastAPI OpenAPI |

### Cross-cutting decisions that affect Phase 1

- **Username charset:** usernames become XMPP JID localparts (`user@domain`). Restrict characters at registration now (lowercase letters, digits, a few safe symbols). The username is immutable, so fixing this later is a migration.
- **Site admin concept:** the spec asks for "admin" Jabber screens, but the core has only room admins. Add `users.is_admin` (seeded from env) in the first schema.
- **Everything configurable by env:** see Structure Rationale.
- **Open product points that change the model:** whether deleting an account deletes its DMs (2.1.5 only mentions owned rooms) and what "Keep me signed in" does (2.1.3 requires persistence always). Recommendation: messages by the deleted user in surviving rooms stay with `author_id` NULL; the checkbox sets cookie lifetime.

## Suggested Build Order

Each step ends with `docker compose up` green. Dependencies run downward.

```
0 Foundation (compose, config/env, DB+Alembic, nginx, mailpit)
   v
1 Auth + sessions (users, argon2, cookie, reset, sessions API)
   v
2 Realtime spine (WS auth, Hub, bounded queues, PresenceTracker, idle hook)  <- real chats model, not a throwaway global chat
   v
3 Chat core (chats/messages, seq, history, reply/edit/delete, unread, message list UI)
   v                \
4 Rooms + policy +     5 Friends + user bans + DMs     (4 and 5 are independent; 4 first, larger)
  moderation
   \                  /
    v                v
6 Attachments (needs membership policy + messages; room-delete cascade)
   v
7 Account deletion, cascade cleanup, UI polish, 10k-message and 300-socket checks
   v
8 Jabber Level 1 (ejabberd x2, extauth, admin dashboard, federation, load test)
   v
9 Jabber Level 2 spike (web <-> XMPP gateway), optional
```

| Step | Why here | Research flag |
|------|----------|---------------|
| 0 Foundation | Everything depends on compose, env and migrations. Keeps reviewer experience intact. | Standard patterns |
| 1 Auth + sessions | Every later endpoint needs `current_user`. Session table design (browser/IP, revoke) is fixed here. | Standard patterns |
| 2 Realtime spine | Stage 1 prototypes (auth, WS chat, presence, queues). Presence must be per-connection from the start. | Light: browser idle and background-tab timer behaviour |
| 3 Chat core | `seq` cursor, keyset paging, unread pointer. Hardest UI piece (scroll rules). | Standard, but scroll behaviour deserves a focused plan |
| 4 Rooms + policy | Introduces roles, bans, invitations. Policy module and hub unsubscribe are born here and reused by everything after. | Standard |
| 5 Friends/DMs | Needs chats and user-ban rules in policy. Friend acceptance creates the DM chat. | Standard |
| 6 Attachments | Needs membership policy and messages. Blob cleanup ties into room deletion. | Light: streaming upload limits, content-type safety |
| 7 Deletion/polish | Account deletion needs rooms and attachments. Performance checks need real data volume. | Standard |
| 8 Jabber L1 | Isolated behind a profile, so it cannot destabilise the core. | **Deeper research needed:** extauth script protocol/version, s2s TLS and DNS in compose, traffic-statistics source, topology, library-requirement interpretation |
| 9 Jabber L2 | Bridge mechanism unresolved. | **Deeper research needed:** time-boxed spike with go/no-go |

## Sources

- ejabberd authentication docs (`auth_method` values incl. `external`, `jwt`, `sql`; SCRAM notes; no built-in `http` value listed): https://docs.ejabberd.im/admin/configuration/authentication/ . Tier LOW (webfetch), details cross-checked by search (MEDIUM).
- ejabberd extauth protocol (length-prefixed, `auth`/`isuser`/`setpass`, plaintext to script), via search of the developer guide and community scripts: https://docs.ejabberd.im/developer/guide/ , https://github.com/kongo2002/ejabberd-python-extauth . MEDIUM, protocol not fully read.
- ejabberd API reference (`connected_users_info`, `incoming_s2s_number`, `outgoing_s2s_number`, `add_rosteritem`, `send_message`, `send_stanza`, `stats` listed; only the first and `add_rosteritem` descriptions read): https://docs.ejabberd.im/developer/ejabberd-api/admin-api/ . LOW.
- ejabberd listener docs (`ejabberd_service` with `hosts` and per-host `password`; `api_permissions` pattern): https://docs.ejabberd.im/admin/configuration/listen/ . LOW.
- ejabberd modules list (`mod_mam` SQL, `mod_http_api`; no HTTP-post message module found; `mod_privilege`, `mod_s2s_dialback`, `mod_metrics` sections not readable): https://docs.ejabberd.im/admin/configuration/modules/ . LOW. "No HTTP-post module" is a not-found result, not a verified negative.
- XEP-0356 (message permission is `outgoing` only): https://xmpp.org/extensions/xep-0356.html . Primary spec read via webfetch (LOW per classifier).
- XEP-0114 component protocol: https://xmpp.org/extensions/xep-0114.html ; slixmpp `ComponentXMPP`: https://slixmpp.readthedocs.io/en/latest/api/componentxmpp.html . LOW.
- Tsung XMPP load tool: https://github.com/processone/tsung . LOW.
- Web core patterns (hub/queues, seq cursors, session cookies, keyset pagination, attachment auth): established practice, no provider-sourced citation in this session. MEDIUM at best.
- Not available this session: Context7, Exa, Brave, Firecrawl, Tavily (disabled in `.planning/config.json`).

---
*Architecture research for: classic web chat server with Jabber federation*
*Researched: 2026-11-27*
