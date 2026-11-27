# Stack Research

**Domain:** Classic web chat server (rooms, DMs, friends, presence, attachments, moderation) with Jabber (XMPP) client access and server-to-server federation
**Researched:** 2026-11-27
**Confidence:** HIGH for the web stack and versions, MEDIUM for the XMPP server choice, LOW for two XMPP integration details (auth bridge, federation traffic stats). See "Research Flags".

**Fixed by PROJECT.md (not re-litigated):** Python + FastAPI + WebSockets, PostgreSQL, React + TypeScript SPA, `docker compose up`, local-FS uploads, 300 concurrent users, mail catcher by default.

**Evidence note.** No Context7 / Exa / Brave / Tavily provider is configured in this project (all flags false in config.json), so the research-plan seam was not usable. Versions below come straight from the PyPI, npm, Docker Hub / ghcr.io and GitHub release APIs on 2026-11-27 (primary registry data, current). Behavioural claims come from official docs via WebFetch/WebSearch; the classify-confidence seam rates those providers LOW (WebSearch rises to MEDIUM only when cross-checked), so any claim resting on a single doc fetch is tagged LOW or MEDIUM below and is not presented as authoritative.

## Headline Decisions

1. **One backend process, no broker.** A single uvicorn worker with an in-process connection hub covers 300 users and 1000-member rooms with large headroom. Postgres is the only stateful service the web app needs. **Constraint that comes with this:** in-process presence and fan-out break with more than one worker. Never run `--workers N` or gunicorn multi-worker; the scale-out path (Postgres LISTEN/NOTIFY) is documented but not built. (HIGH)
2. **Server-side session rows, not JWT.** The Sessions screen (list with browser/IP, log out selected sessions, sign-out of this browser only) requires revocable per-session state. Opaque random token in an HttpOnly cookie, SHA-256 of it stored in a `sessions` table. (HIGH, follows directly from requirements 2.1.3 / 2.2.4)
3. **XMPP = ejabberd 26.09.1 as a separate container, slixmpp 1.17.0 as the Python library.** There is no production-grade Python XMPP *server* library. Federation (s2s, dialback, TLS, DNS) is not something to write in a few days. ejabberd does c2s + s2s + MUC + MAM; Python code only authenticates against it, queries its API, and (stretch) bridges it. (MEDIUM, see interpretation risk below)
4. **TypeScript pinned to 5.9.3, not 7.0.2.** `openapi-typescript@7.13.0` declares peer `typescript ^5.x`; npm would hit ERESOLVE against 7.x. TS 7 buys nothing for this app size. (HIGH, from registry peer metadata)

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.13 (image `python:3.13-slim-trixie`, 3.13.13) | Backend runtime | Every pinned dependency supports 3.11+. slixmpp 1.17.0 ships wheels for cp311 to cp314 only, so do NOT go to 3.15 (3.15.x images exist). Debian slim, not Alpine, to avoid musl wheel gaps. |
| FastAPI | 0.165.0 | REST + WebSocket API, OpenAPI | Decided. Native `WebSocket` from Starlette is enough; no Socket.IO. Pydantic v2 models double as the OpenAPI source for the generated TS types. |
| Starlette | 1.10.0 (transitive via FastAPI, do not pin) | ASGI toolkit | Starlette is now 1.x. Use `lifespan`, not removed `on_startup` hooks. |
| uvicorn[standard] | 0.54.0 | ASGI server | Single worker. Run with `--proxy-headers --forwarded-allow-ips='*'` behind nginx so session IP capture sees the real client address. |
| PostgreSQL | 18 (image `postgres:18-alpine`, 18.7) | Persistent store | Decided. Prefer 18.x over 19.x (19 is brand new, no benefit here). **18+ image changed PGDATA to a versioned subdirectory; mount the named volume at `/var/lib/postgresql`, not `/var/lib/postgresql/data`** (MEDIUM: verify on first `compose up`). |
| SQLAlchemy | 2.1.9, install as `sqlalchemy[asyncio]` | ORM / query layer | 2.1 no longer pulls greenlet by default: the `[asyncio]` extra is mandatory. Requires Python 3.11+. Autoflush now fires on Core/`text()` executions too; keep explicit session boundaries. |
| psycopg | 3.3.9 (`psycopg[binary,pool]`) | PostgreSQL driver | SQLAlchemy 2.1 made psycopg 3 the default PG driver. One driver serves async app code and sync Alembic (`postgresql+psycopg://` URL, name the driver explicitly). Beats asyncpg 0.32.0 here by avoiding a second driver for migrations; the speed gap is irrelevant at 300 users. |
| Alembic | 1.20.1 | Migrations | Run `alembic upgrade head` in the api container entrypoint so `docker compose up` needs zero manual steps. |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.3 | Schemas, env config | Env-var config for SMTP, domain names, upload dir, XMPP secrets. |
| React | 19.3.1 (+ react-dom 19.3.1) | UI | Decided. react-router 8 needs React >= 19.2.7, satisfied. |
| TypeScript | **5.9.3 (pinned)** | Types | See headline decision 4. Latest tag is 7.0.2; do not use `latest`. |
| Vite | 8.4.0 | Dev server + build | Needs Node ^20.19 or >=22.12. Use with `@vitejs/plugin-react@6.3.0` (peer vite ^8). |
| Node (build stage only) | 24 LTS (`node:24-alpine`, 24.22.3) | Frontend build | react-router 8 needs Node >= 22.22; vitest 5 needs 22.12/24/26. Node 24 satisfies all. |
| nginx | 1.30-alpine (stable, 1.30.8) | Serves the built SPA, reverse-proxies `/api` and `/ws` | Single origin: no CORS, cookies and WebSocket handshake just work. Needs `Upgrade`/`Connection` headers and a long `proxy_read_timeout` for `/ws`, and `client_max_body_size 21m`. |
| ejabberd | 26.09.1 (`ghcr.io/processone/ejabberd:26.09.1`, multi-arch amd64+arm64 verified) | XMPP server: c2s, s2s federation, MUC, MAM | Maintained official image; includes the 26.07 security fix (crafted SASL PLAIN could authenticate as one user and open a session as another). Built-in external auth, REST admin API, XEP-0114 component listener, SQL storage for MAM. Mac/ARM reviewers get a native image. |
| slixmpp | 1.17.0 | Python XMPP library: load-test clients, optional bridge | Asyncio, MIT, Python 3.11+, binary wheels for cp311-cp314 on manylinux and musllinux, x86_64 and aarch64 (no Rust toolchain needed at install). Provides `ClientXMPP`, `ComponentXMPP` (XEP-0114), MUC (XEP-0045) and MAM (XEP-0313) plugins. |
| Mailpit | v1.34.0 (`axllent/mailpit:v1.34.0`) | Mail catcher for password reset | Actively released (v1.34.0 on 2026-11-17). SMTP on 1025, web UI on 8025. Real SMTP takes over when the env vars are set. |

### Supporting Libraries (backend)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pwdlib[argon2] | 0.4.2 (argon2-cffi 25.1.0) | Password hashing | Always. Argon2id. FastAPI's own docs moved here from passlib. |
| aiosmtplib | 5.1.3 | Async SMTP | Password reset mail; one code path for Mailpit and real SMTP. |
| python-multipart | 0.0.34 | Multipart parsing | Required by FastAPI for `UploadFile`. Enforce 20 MB / 3 MB while streaming to disk, plus nginx `client_max_body_size` as the outer cap. |
| ua-parser | 1.0.2 | Browser/OS string for the Sessions screen | Parse `User-Agent` once at login, store the parsed label. `user-agents` (last release 2020) is stale. |
| email-validator | 2.4.0 | Email validation | Pydantic `EmailStr` dependency. |
| slixmpp | 1.17.0 | See core table | In the load-test script and (if built) the bridge. |
| httpx | 0.29.0 | Internal HTTP client | Calls to the ejabberd `mod_http_api` from the admin/Jabber endpoints, and ASGI test client. |

### Supporting Libraries (frontend)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| react-router | 8.5.3 | Routes (/login, /register, /reset, /chat/...) | Declarative mode, import from `react-router`. Needs Node >= 22.22. |
| @tanstack/react-query | 5.108.4 | REST cache, `useInfiniteQuery` for history | Server state. WebSocket events patch the cache with `setQueryData`. |
| zustand | 5.1.0 | Presence map, unread counters, live-connection status | High-frequency WS-driven state with selector subscriptions (a 1000-member list must not re-render on every presence change). |
| react-virtuoso | 4.18.24 | Message list and member list | `followOutput`, `firstItemIndex` (prepend older history without scroll jump), `atBottomStateChange`, `startReached` map one-to-one onto requirement 4.2 (autoscroll only when at bottom, infinite scroll up). Much less hand-rolled scroll math than TanStack Virtual 3.14.28. (HIGH on capability, verify prop names against docs at implementation) |
| tailwindcss + @tailwindcss/vite | 4.3.5 | Styling | Fast to a plain "classic web chat" look; no component-kit visual opinion. |
| radix-ui | 1.8.1 | Dialog, Tabs, DropdownMenu, Accordion primitives | Requirements demand modals, a tabbed Manage Room dialog, menus and an accordion sidebar. Radix gives accessible behaviour with zero styling. |
| emoji-picker-react | 5.1.4 | Emoji picker | Lazy-load it. Native Unicode emoji in a plain `<textarea>` already satisfies "emoji in messages". |
| openapi-typescript + openapi-fetch | 7.13.0 + 0.17.0 | Typed REST client generated from FastAPI's `/openapi.json` | Types only, tiny runtime. Requires TS ^5.x (hence the pin). For WS message types, expose the Pydantic discriminated union through one dummy route's `responses` so it lands in the generated types (MEDIUM, trick is simple but untested here). |

### Development Tools

| Tool | Version | Purpose | Notes |
|------|---------|---------|-------|
| uv | 0.13.10 | Python deps + lockfile | `COPY --from=ghcr.io/astral-sh/uv:0.13.10` in the Dockerfile; commit `uv.lock`. |
| ruff | 0.17.6 | Python lint + format | One tool. |
| mypy | 2.4.1 | Python types | Needed because the repo rules require typed code. |
| pytest + pytest-asyncio | 9.2.0 + 1.5.0 | Backend tests | Use httpx `ASGITransport` for REST and Starlette `TestClient.websocket_connect` for WS. |
| testcontainers | 4.15.0 | Real Postgres in tests | Permission and ban logic must be tested against real SQL, not mocks. |
| Biome | 2.6.9 | TS/React lint + format | One tool and no coupling to the TypeScript version (avoids typescript-eslint vs TS 5/7 issues). |
| vitest + @testing-library/react | 5.1.2 + 16.3.3 | Component tests | vitest 5 needs Node 22.12 / 24. Add `jsdom` as the environment. |
| @playwright/test | 1.65.1 | E2E click-through against the compose stack | Mirrors how reviewers will verify; also the multi-tab presence test (two pages, one context). |

## Jabber (XMPP) Stack: the part the roadmap depends on

### Interpretation risk (state this to the user)

The source says "use a jabber library available for your tech stack". This research satisfies it with **slixmpp** (the Python library) while the XMPP **server** is ejabberd (Erlang), a separate compose service. A strict reading ("the server itself is Python and built on the library") cannot be met: slixmpp is a client/component library, it has no server mode, and the only pure-Python server found (below) is too thin. Confirm this reading with the user before the Jabber phase. If rejected, the fallback is a much smaller Python-only server with no real federation.

### Prescribed support level (smallest that fits the requirement)

| Level | Scope | Status |
|-------|-------|--------|
| J1 | Jabber client logs in with the **same username and password as the web app** (username is immutable, so localpart = username is stable); 1:1 chat and presence between Jabber users; MAM archive. | Must ship |
| J2 | Two federated sites in compose (`a.chat.test`, `b.chat.test`), messages A to B and back. | Must ship |
| J3 | Load test: 50+ slixmpp clients per side, A to B and B to A, latency measured. Admin dashboard: connections and federation stats. | Must ship |
| J4 | Bridge web chat to XMPP (rooms to MUC, DMs to chat) via a slixmpp `ComponentXMPP` or bot. | **Stretch, not prescribed.** Largest scope risk. Without it, Jabber and the web UI share accounts only; the roadmap must say so explicitly. |

### Federation topology in compose

- Two ejabberd containers, vhosts `a.chat.test` and `b.chat.test` (use the reserved `.test` TLD; avoid `.local`, which collides with mDNS). Give each container a network alias equal to its vhost so Docker DNS resolves it; ejabberd falls back from SRV to A record on port 5269 (MEDIUM, validate in the J2 phase).
- `s2s_use_starttls: optional` (default is `false`, i.e. no TLS between servers) so the stack works with auto-generated self-signed certs; servers authenticate each other by dialback. Do not set `required_trusted`: no CA is available to reviewers.
- Site B can be a full second stack (api + db + ejabberd, a compose project or profile with overridden env) or a bare ejabberd with its own auth. Decide in architecture; the cheaper valid option is the bare node plus pre-registered load-test accounts. (Open, flagged for the roadmap.)
- Expose 5222 (c2s) on the host for a real Jabber client; keep 5269 inside the compose network.

### Auth bridge (LOW, research flag)

ejabberd's documented top-level methods are internal, external (`extauth_program`), sql, ldap, jwt, pam, anonymous. **There is no HTTP auth method.** Plan: `auth_method: [external]`, `auth_use_cache: false`, `extauth_pool_size: 3`, with a short Python stdlib script (length-prefixed stdin protocol: `auth`, `isuser` commands) that POSTs to an internal api endpoint which verifies the Argon2 hash.

- Nothing fetched confirms Python in the official Alpine image. The container docs show `apk add` works as root, so build a derived image (`FROM ghcr.io/processone/ejabberd:26.09.1`, `USER root`, `apk add python3`, copy script, `USER ejabberd`). MEDIUM confidence, 1 spike to confirm.
- Extauth means only the SASL PLAIN mechanism (password reaches the script), which is acceptable inside the compose network; SCRAM cannot be used.
- **Fallback if extauth is painful:** `auth_method: internal`; the api registers/changes/deletes the XMPP account via ejabberd `mod_http_api` commands (`register`, `change_password`, `unregister`) whenever the web user does (including reset and delete-account flows). Costs a sync point but removes the script.
- **Rejected:** `jwt` method (user would paste a token into the Jabber client as a password), `sql` (couples the app to ejabberd's schema and SCRAM storage format).
- Delete-account must also remove the XMPP account (`unregister`) in either variant.

### Dashboard data (connection dashboard, federation stats)

| Need | Source | Confidence |
|------|--------|------------|
| Connected users and sessions (JID, connection type, IP, uptime) | ejabberd API `connected_users_info`, `connected_users_number` (argument and return shapes verified in the 26.09 API reference) | MEDIUM |
| Open s2s connection counts | `incoming_s2s_number`, `outgoing_s2s_number` (names present in the 26.09 reference; they return connection counts, **not traffic**) | MEDIUM on names, LOW on exact shapes |
| Federation **traffic** (messages per remote domain, in/out) | Not available from a verified counter. Most promising: `mod_mam` on the SQL backend (Postgres) and aggregate the archive by the remote JID's domain; second option: count in the slixmpp load-test and bridge. | **LOW, research flag.** `mod_prometheus` could not be confirmed (source 404, absent from the modules page), do not plan around it. |
| API access from the api container | `mod_http_api` under an `ejabberd_http` listener (`/api: mod_http_api`, port 5280), restricted by `api_permissions` to the compose network | MEDIUM |

## Web Stack Patterns (stack-level, affect library choice)

- **Presence across tabs without BroadcastChannel/SharedWorker:** each tab opens its own WebSocket and sends throttled `activity` events from `mousemove/keydown/visibilitychange`. Server hub keeps `user_id -> {conn_id: last_active}`; status is online if any connection was active within 60 s, AFK if connections exist but none active, offline if none. A 1 s asyncio sweep emits transitions only. Meets "AFK only when all tabs idle > 1 min" and the 2 s propagation bound. (HIGH)
- **"Message queues on server" (source Stage 1, left unexplained):** read as a bounded per-connection `asyncio.Queue` with a writer task (back-pressure, drop/close slow consumers), not RabbitMQ/Celery. Flag to the user as an interpretation.
- **WebSocket auth:** same-origin cookie sent on the handshake via nginx; **validate the `Origin` header on accept** (cross-site WebSocket hijacking), never put the session token in the URL.
- **Uploads:** stored under a named volume as random UUID filenames, original name in the DB; downloads go through an authorised api route that re-checks current membership (FileResponse). Serve non-image types with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff` so an uploaded HTML file cannot run as same-origin script. Skip `python-magic` (last release 2022); trust nothing from the client MIME, store the sniffed/declared type and force download for non-images.
- **Message body:** `text` column plus `CHECK (octet_length(body) <= 3072)` enforces the 3 KB UTF-8 limit at the database; keyset pagination on a bigint identity id for history (10,000+ message rooms).
- **Rendering:** plain text only. No markdown library, never `dangerouslySetInnerHTML`; React escaping is the XSS control.
- **WS reconnect:** ~40 lines of own hook (exponential backoff, resync via REST "messages since id" on reconnect). `reconnecting-websocket` 4.4.0 is unmaintained.

## Installation

```bash
# Backend (uv, Python 3.13)
uv add "fastapi==0.165.0" "uvicorn[standard]==0.54.0" "sqlalchemy[asyncio]==2.1.9" \
  "psycopg[binary,pool]==3.3.9" "alembic==1.20.1" "pydantic-settings==2.16.3" \
  "pwdlib[argon2]==0.4.2" "aiosmtplib==5.1.3" "python-multipart==0.0.34" \
  "ua-parser==1.0.2" "email-validator==2.4.0" "httpx==0.29.0" "slixmpp==1.17.0"
uv add --dev "pytest==9.2.0" "pytest-asyncio==1.5.0" "testcontainers==4.15.0" \
  "ruff==0.17.6" "mypy==2.4.1"

# Frontend (Node 24)
npm install react@19.3.1 react-dom@19.3.1 react-router@8.5.3 \
  @tanstack/react-query@5.108.4 zustand@5.1.0 react-virtuoso@4.18.24 \
  radix-ui@1.8.1 emoji-picker-react@5.1.4 openapi-fetch@0.17.0
npm install -D vite@8.4.0 @vitejs/plugin-react@6.3.0 typescript@5.9.3 \
  tailwindcss@4.3.5 @tailwindcss/vite@4.3.5 openapi-typescript@7.13.0 \
  @biomejs/biome@2.6.9 vitest@5.1.2 @testing-library/react@16.3.3 jsdom \
  @playwright/test@1.65.1 @types/react @types/react-dom
```

Compose services: `web` (nginx 1.30-alpine + built SPA), `api` (FastAPI, runs migrations on start), `db` (postgres:18-alpine, healthcheck, volume at `/var/lib/postgresql`), `mailpit`, `ejabberd-a` (derived image), `ejabberd-b` (federation profile). Use `depends_on: condition: service_healthy` so a cold `docker compose up` converges without retries by the reviewer.

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| ejabberd 26.09.1 | Prosody 13.0.8 (Lua) | If the Erlang image or extauth proves unworkable. Lighter config, good docs, simple s2s (`s2s_insecure_domains` for test peers). Against it: official Docker Hub image is not published (build tooling via `prosody/prosody-docker` only), HTTP auth is the community module `mod_auth_http` (Alpha, `plain_test` only, GET `check_password`/`user_exists`), stats via `mod_http_openmetrics` need parsing, per-peer federation detail is shell-only. Keep as the documented plan B. |
| ejabberd + slixmpp | pyjabber 0.4.5 (pure-Python XMPP server) | Only if the user insists on an all-Python server and accepts no real federation. 8 GitHub stars, README lists SASL PLAIN, roster, presence "local bound", no MUC or MAM; s2s port exists but maturity is unproven; PyPI classifiers stop at Python 3.12. |
| slixmpp 1.17.0 | aioxmpp 0.13.3 | None. Last release 2023-02. |
| psycopg 3 | asyncpg 0.32.0 | If profiling shows the driver as the bottleneck (it will not at this scale). |
| Server-side sessions | JWT / fastapi-users 15.0.5 | Never for this project: the Sessions screen needs revocable per-session rows. fastapi-users is in maintenance mode and its README does not mention listing or revoking sessions. |
| In-process hub, 1 worker | Redis pub/sub or Postgres LISTEN/NOTIFY | If the process ever needs >1 worker or >~2000 sockets. Not built. |
| react-virtuoso | @tanstack/react-virtual 3.14.28 | If a fully custom list is needed; chat scroll behaviours must then be hand-built. |
| Tailwind + Radix | MUI / antd / Chakra | Never: heavy and visually "modern suite", against the classic-chat requirement. |
| TS 5.9.3 + openapi-typescript | TS 7.0.2 + @hey-api/openapi-ts 0.99.0 (peer `>=5.5.3`) | If TS 7 is wanted; the generator is pre-1.0 and emits client code. Do not mix with openapi-typescript. |
| Mailpit | MailHog | Never: MailHog is unmaintained. |
| nginx | Caddy | If automatic HTTPS were needed; not for a localhost compose demo. |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| Socket.IO / python-socketio | Extra protocol and client lib for a need native WebSocket already meets | Starlette `WebSocket` + JSON envelope with a `type` field |
| Redis, RabbitMQ, Celery | Added service and failure modes for 300 users; reviewers must run it | In-process hub, bounded queues, `asyncio` tasks |
| gunicorn multi-worker / `--workers N` | Splits the in-memory presence and fan-out state | One uvicorn worker |
| passlib | Unmaintained; FastAPI docs moved away (MEDIUM) | pwdlib[argon2] |
| JWT in localStorage | XSS-readable and not revocable per session | HttpOnly SameSite=Lax opaque session cookie |
| fastapi-users | Maintenance mode; hides the session model the Sessions screen needs | ~150 lines of own auth routes |
| `user-agents` 2.2.0, `python-magic` 0.4.27 | Last releases 2020 and 2022 | `ua-parser` 1.0.2; forced-download policy for non-images |
| sleekxmpp, xmpppy, Spade | Dead or agent-framework scope | slixmpp |
| Openfire / Smack | JVM stack, wrong ecosystem | ejabberd |
| Create React App, Next.js, Redux Toolkit | Dead / not an SPA / overkill | Vite SPA, TanStack Query + Zustand |
| Markdown renderers, `dangerouslySetInnerHTML` | Not required; adds XSS surface | Plain text rendering |
| `@emoji-mart/react` 1.1.1 | Weaker maintenance signal than emoji-picker-react | emoji-picker-react 5.1.4 |
| Python 3.15, Postgres 19 | slixmpp has no cp315 wheel; PG 19 offers nothing needed | Python 3.13, Postgres 18 |
| TypeScript `latest` | Resolves to 7.0.2, conflicts with openapi-typescript peer | `typescript@5.9.3` |

## Stack Patterns by Variant

**If the user accepts Jabber as a parallel plane (J1-J3 only):**
- No bridge code; Python only does auth, admin API calls and the slixmpp load test.
- Because the source frames Jabber as "rather integration than coding" and the core must ship first.

**If the user requires web <-> Jabber message interop (J4):**
- Add a slixmpp `ComponentXMPP` in the api process (ejabberd `ejabberd_service` listener, shared secret) or a bot client joining ejabberd MUC; inject web-originated stanzas with the ejabberd `send_stanza_c2s` / `send_message` API.
- Because XMPP cannot impersonate arbitrary users inside a MUC from a plain bot, so attribution and ID mapping need design time. Treat as its own phase with research.

**If mail must go to real SMTP:**
- Same `aiosmtplib` path; set `SMTP_HOST/PORT/USER/PASSWORD/FROM` env vars, default points at `mailpit:1025`.

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| sqlalchemy 2.1.9 | psycopg 3.3.9, Python >= 3.11 | Needs `[asyncio]` extra; set driver explicitly in the URL. |
| slixmpp 1.17.0 | Python 3.11-3.14 | Wheels cp311-cp314; none for 3.15. |
| react-router 8.5.3 | React >= 19.2.7, Node >= 22.22 | Use Node 24. |
| vite 8.4.0 | @vitejs/plugin-react 6.3.0, @tailwindcss/vite 4.3.5, Node ^20.19 or >=22.12 | plugin-react 6 requires vite ^8. |
| vitest 5.1.2 | vite ^6.4 / ^7 / ^8, Node 22.12 / 24 / 26 | Add jsdom. |
| openapi-typescript 7.13.0 | typescript ^5.x only | Pins TS to 5.9.3. |
| @testing-library/react 16.3.3 | React 18/19, @testing-library/dom ^10 | Install `@testing-library/dom` too. |
| ejabberd 26.09.1 | mod_http_api, extauth, ejabberd_service | Use >= 26.07 for the PLAIN auth fix; image runs as UID 9000 (volume permissions). |
| postgres 18 image | named volume at `/var/lib/postgresql` | Not `.../data`. |

## Research Flags (hand to roadmap)

| Phase | Flag | Why |
|-------|------|-----|
| Jabber: auth | **Deeper research / spike** | Extauth in a derived ejabberd image, behaviour under 100 clients logging in at once (pool size, cache off), fallback via `register` API. |
| Jabber: federation | **Spike early** | Docker DNS aliases and dialback between two ejabberd containers, self-signed certs. |
| Jabber: dashboard | **Deeper research** | No verified source for federation traffic counters; MAM-aggregation or load-test-side counting needs a decision. |
| Jabber: bridge (J4) | **Deeper research** | Identity mapping and impersonation limits in MUC. |
| Presence, auth/sessions, rooms/permissions, attachments, UI | Standard patterns | Unlikely to need research beyond verifying react-virtuoso props. |

## Sources

- PyPI JSON API, npm registry API, Docker Hub tags API, GHCR tags list, GitHub releases API: versions, release dates, Python/Node engines, peer dependencies, wheel lists (fetched 2026-11-27). HIGH for existence and currency.
- https://docs.ejabberd.im/admin/configuration/authentication/ : auth methods (no HTTP method; external, jwt, sql), SCRAM variants. MEDIUM.
- https://docs.ejabberd.im/admin/configuration/toplevel/ and /listen/ : `s2s_use_starttls` default false, `ejabberd_service` XEP-0114 listener. MEDIUM.
- https://docs.ejabberd.im/developer/ejabberd-api/admin-api/ : `connected_users_info`, `connected_users_number`, s2s count command names. MEDIUM.
- https://ejabberd.hexdocs.pm/changelog.html : 26.09 latest, 26.07 PLAIN auth security fix. MEDIUM.
- https://raw.githubusercontent.com/processone/ejabberd/master/CONTAINER.md : image name, config path, ports, UID 9000, `apk add` as root. MEDIUM.
- https://modules.prosody.im/mod_auth_http.html, https://prosody.im/download/start, https://prosody.im/doc/modules/mod_http_openmetrics : Prosody 13.0.8, alpha HTTP auth. MEDIUM.
- https://pypi.org/project/pyjabber/ and its GitHub README : feature gaps. MEDIUM.
- https://docs.sqlalchemy.org/en/21/changelog/migration_21.html : 2.1 breaking changes (asyncio extra, psycopg default). MEDIUM.
- https://github.com/fastapi-users/fastapi-users : maintenance mode. MEDIUM.
- https://slixmpp.readthedocs.io/en/latest/ : Python 3.11+, plugin list. MEDIUM (ComponentXMPP details not covered by the fetched page; confirm in J4).
- Training-knowledge, not re-verified this session: Postgres 18 volume path change, passlib status, react-virtuoso prop names. LOW to MEDIUM, each flagged inline.

---
*Stack research for: classic web chat server + XMPP federation on FastAPI / PostgreSQL / React*
*Researched: 2026-11-27*
