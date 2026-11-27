# Phase 1: Runnable Stack and Accounts - Research

**Researched:** 2026-11-27
**Domain:** Docker Compose delivery stack, cookie-session authentication on FastAPI + PostgreSQL, React SPA auth screens
**Confidence:** HIGH on the stack, compose, nginx, email and session-table findings (each probed this session); MEDIUM on rate-limit thresholds and UI flow (discretion areas, recommended not locked)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Login lifetime
- **D-01:** With "Keep me signed in" checked, a login lasts 30 days from sign-in. The lifetime is fixed: use does not extend it, so no session is ever ended for inactivity (SESS-03).
- **D-02:** With the box unchecked, the browser gets a cookie that ends when the browser closes, and the server-side session ends 24 hours after sign-in, also fixed.
- **D-03:** Known limit, accepted: a browser set to restore the previous session (Chrome "Continue where you left off") also restores that cookie, so an unchecked login can survive a restart there. No workaround is built. Check the unchecked case in a browser without session restore.
- **D-04:** A password reset link is valid for 1 hour and works once (AUTH-07).
- **D-05:** Each row on the Sessions screen shows the browser and OS label, the IP address at sign-in, the sign-in time, the expiry time and a mark on the current session. There is no "last active" time, so a request never writes to the session row.
- **D-06:** Sessions stay server-side rows behind an opaque cookie. The user asked why JWT is not used. The reason given: the Sessions screen must list sessions and end one of them at once (SESS-01, SESS-02, SESS-04), which a stateless token cannot do without a server-side table. The user then answered the session questions on that basis, so the Key Decision in `.planning/PROJECT.md` stands.

### What sign-up accepts
- **D-07:** The username field lowercases the input while the user types ("Alice" becomes "alice" in the field), and the server lowercases the value again before it validates and stores it. "ALICE" is refused as taken when "alice" exists.
- **D-08:** A password must be at least 8 characters. There are no composition rules. The rule applies at registration, password change and password reset; the server enforces it and the forms mirror it.
- **D-09:** The email check accepts any `name@domain` shape, including special-use domains: `a@b.test` and `me@chat.local` must register. No verification mail is sent (AUTH-01), and reset mail reaches Mailpit whatever the domain. Research must confirm how the pinned `email-validator` behind Pydantic `EmailStr` treats such domains, because the project research reports that it refuses them.
- **D-10:** A short list of usernames is closed to self-registration: `admin`, `administrator`, `root`, `system`, `support`, `postmaster` and similar. `admin` must be on the list, so the name stays free for the site admin that Phase 10 creates from environment variables (XMPP-07).

### Carried forward (locked before this discussion)
- Server-side session rows behind an opaque HttpOnly SameSite=Lax cookie, in one backend process (`.planning/PROJECT.md` Key Decisions).
- "Keep me signed in" is checked by default (AUTH-05).
- Sign out ends only the current session (AUTH-06). A password reset logs out every session; a password change keeps the other sessions and asks for the current password (SESS-04, AUTH-08).
- A username is 3 to 32 characters from `a-z`, `0-9`, `.`, `_`, `-`, cannot be changed, and is unique regardless of letter case; so is the email (AUTH-02, AUTH-03).
- Reset mail goes to Mailpit by default and to real SMTP when its environment variables are set (DEPL-03).
- Backend code follows `.claude/rules/fastapi-service-architecture.md` and the `building-fastapi-services` skill. Where `.planning/research/` differs, the rule file wins.

### Claude's Discretion
- **Refusals and rate limits** (offered, not selected for discussion): whether forgot-password reveals that an email exists, the thresholds and windows for failed sign-ins and reset requests (AUTH-12), and what a blocked user sees. `.planning/research/PITFALLS.md` Pitfalls 21 and 29 give the research recommendation.
- **First screens and the reviewer path** (offered, not selected for discussion): where a user lands after registering, signing in and resetting a password while no chat screen exists; whether registration also signs the user in; where the Sessions list and Change password live before the Phase 2 top menu; which host port serves the application; how a reviewer finds the Mailpit inbox.
- The exact reserved-name list beyond the names in D-10, and the refusal message for a reserved name.
- The maximum password length, the wording of validation and error messages, and what the user sees when a login expires while the application is open.

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| DEPL-01 | `docker compose up` builds and starts everything from a fresh clone | Compose topology, nginx config, Dockerfiles, Postgres 18 volume path, no-`.env` defaults, healthcheck-gated start order (Architecture Patterns 1-2, Pitfalls 1-5) |
| DEPL-03 | Reset mail lands in a browser-readable catcher; real SMTP by env vars | Mailpit v1.34.0 behind nginx at `/mailpit/` (probed), aiosmtplib one code path, `SMTP_*` Settings (Pattern 7) |
| AUTH-01 | Register with email, password, username; no verification | Register endpoint, email type that accepts `.test`/`.local` (Pattern 5) |
| AUTH-02 | Taken email/username refused in any letter case | Lowercase-on-write plus DB CHECK + unique index; `IntegrityError` constraint-name to 409 (Pattern 3) |
| AUTH-03 | Username 3-32 of `a-z0-9._-`, immutable | Schema validator + DB CHECK regex; no update schema field (Pattern 3) |
| AUTH-04 | Sign in with email and password | Login service, dummy-hash timing equalisation, `asyncio.to_thread` (Pattern 4) |
| AUTH-05 | Keep-me-signed-in: persistent vs browser-session cookie | `Max-Age` present vs absent; fixed 30 d / 24 h server expiry (Pattern 4) |
| AUTH-06 | Sign out ends only the current session | Delete the one row + clear cookie (Pattern 4) |
| AUTH-07 | Reset by emailed link, single use, expires | Hashed token, `DELETE ... RETURNING` consume, 1 h expiry (Pattern 6) |
| AUTH-08 | Change password after entering current one | `POST /users/me/password`, keeps other sessions (Pattern 6) |
| AUTH-09 | Passwords stored hashed only | pwdlib Argon2id (verified working on the pinned stack) |
| AUTH-12 | Rate limit failed sign-ins and reset requests | In-process sliding-window limiter, thresholds recommended (Pattern 8) |
| SESS-01 | Sessions list with browser/IP, current marked | `sessions` table columns, ua-parser label, `is_current` in response (Pattern 4) |
| SESS-03 | No inactivity logout | Fixed `expires_at`, no `last_active` column, no write per request (D-01, D-05) |
| SESS-04 | Reset logs out all sessions; change keeps others | Both flows specified in Pattern 6 |
| UI-01 | Sign in / register / forgot-password follow wireframes | Appendix B wireframe copied below; exact labels from CONTEXT specifics |
</phase_requirements>

## Summary

Greenfield phase: the repository holds only rules and planning files, so this phase creates the compose stack (db, backend, web/nginx, mailpit), the backend skeleton the whole project reuses (`current_user`, `Settings`, `BaseRepository`, Alembic, test fixtures), and a small React SPA (sign in, register, forgot/reset password, a home placeholder, Sessions, Change password). The pinned versions in `.claude/CLAUDE.md` all resolve and install together on Python 3.13 and build under Vite 8 / React 19 / Tailwind 4 / TS 5.9.3; I installed and exercised them in scratch venvs this session.

Four findings change what the plan must say. (1) Pydantic `EmailStr` refuses `a@b.test` and `me@chat.local` (probed on email-validator 2.4.0 / pydantic 2.14.4); D-09 needs the app's own email type, which validates through `email_validator` with a same-length stand-in for a special-use last label; verified to accept both while every other `EmailStr` and `validate_email` call in the process keeps refusing them (a module-level patch also works but changes validation process-wide, so it is not used). (2) uvicorn with `--forwarded-allow-ips='*'` trusts the LEFTMOST `X-Forwarded-For` entry, so nginx must OVERWRITE the header with `$remote_addr`; I verified the overwrite in a real nginx container. (3) Mailpit can be served under `/mailpit/` on the same origin through nginx (WebSocket 101 verified), so the reviewer finds the inbox on the one published port with no second host port to document. (4) On Docker Desktop the backend sees the Docker gateway address (`172.19.0.1` in my run), not the reviewer's address, so the Sessions screen shows that address there; this is a known limit to state, not a bug to chase.

No signing secret is needed anywhere: sessions are opaque random tokens stored as SHA-256 in a table, reset tokens likewise, so a fresh clone needs no generated key.

**Primary recommendation:** Build the stack as four compose services behind one published port (`${WEB_PORT:-8080}`), gate start order on healthchecks, run `alembic upgrade head` in the backend `command`, implement auth as DB-backed opaque-token sessions with fixed expiry, hand-roll a ~30-line in-process failure limiter, and verify the whole reviewer path with one HTTP smoke script against the running stack.

## Project Constraints (from CLAUDE.md)

Source: `/Users/razmik.zakharyan/Desktop/Chat/AGENTS.md`, `.claude/CLAUDE.md`, `~/.claude/CLAUDE.md`, `.claude/rules/fastapi-service-architecture.md` (all read this session). Treated as locked.

- **K001/K002:** read GSD artifacts and the closest CLAUDE.md before editing; smallest change that fits patterns.
- **K006/K007/K008:** shortest working diff; no speculative features; no single-use helpers; no trivial wrappers. (Drives: no Radix/zustand/virtuoso in this phase, no registration-auto-login endpoint, no expired-session worker.)
- **K009/K010:** reuse FastAPI, Pydantic, framework behaviour; no duplicate paths.
- **K012:** no function-level imports. A PostToolUse hook (`.claude/hooks/no-lazy-imports.py`) checks this on every Write/Edit; put all imports at module top.
- **K013:** no defensive `getattr`/`hasattr` on typed fields.
- **K014/K015/K016/K025:** typed code, no dead code, near-zero comments (one or two lines, "why" only, never rule codes or phase names), no lint suppressions (including `# noqa`; the model hub's F401 exemption goes in `pyproject.toml` per-file-ignores as the skill templates show).
- **K017:** do not guess business behaviour; the discretion items below are labelled as recommendations.
- **K018/K020:** no completion claim without verification; a test must fail when the behaviour it names breaks.
- **K021:** trace values end to end (cookie attributes to `expires_at` to the Sessions row).
- **K023:** one SQL statement sees one snapshot; reset-confirm uses separate ordered statements in one transaction.
- **K026:** no `Co-Authored-By` or AI-attribution line in commits or PR bodies.
- **K027 and rule file:** layers endpoint -> service -> repository -> model; `BaseRepository[Model, Create, Update]` flush-only; service commits once; `PaginatedResponse[T]` for offset lists; every route declares `response_model`; every route depends on `current_user` except register, sign in, password reset and `/health`; every env var is a typed `Settings` field whose default works with no `.env`; timestamps DB-side; invariants are DB constraints; hashing via `asyncio.to_thread`; outbound clients in `services/<target>_client.py` raising a domain exception; tests on a throwaway PostgreSQL container with the savepoint-joined `db` fixture; every package and test dir has `__init__.py`.
- **K029:** no large tables yet (users, sessions, password_resets are small), but index every FK and filtered column.
- **K032:** the Sessions response carries `is_current` itself; no second request to resolve anything.
- **K035:** source of truth for the browser label is the sign-in User-Agent; the raw UA is not stored, only the parsed label (a history snapshot taken once; nothing re-derives it).
- **K005:** agent replies use the caveman skill; persisted files (this one, code, commits) stay in plain prose.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Credential check, password hashing | API / Backend | — | Server is the only trusted place; Argon2id off the event loop |
| Session lifetime, expiry, revocation | API / Backend + Database | — | Session rows are the source of truth; cookie is an opaque pointer |
| Cookie issuance (HttpOnly, SameSite=Lax, Max-Age or none) | API / Backend | Browser | Backend sets attributes; browser owns the session-vs-persistent behaviour |
| Same-origin routing, SPA fallback, `/api` proxy, `/mailpit/` proxy | CDN / Static (nginx) | — | One origin removes CORS and makes cookies just work |
| Client IP for the Sessions row and rate-limit key | CDN / Static (nginx sets header) | API / Backend (reads it) | nginx must overwrite `X-Forwarded-For`; backend trusts only that |
| Field validation (length, charset, confirm-password, 8 chars) | API / Backend (authoritative) | Browser (mirrors for UX) | D-07/D-08: the server enforces, the forms mirror |
| Lowercasing the username while typing | Browser | API / Backend (lowercases again) | D-07 |
| Rate limiting of sign-in and reset requests | API / Backend (in process) | — | One worker, so in-memory state is correct |
| Reset mail delivery | API / Backend (outbound client) | Mailpit / real SMTP | Background task after commit; failure is logged, never fails the request |
| Route guarding, 401-to-sign-in redirect | Browser (SPA) | — | Server returns 401; SPA decides where to send the user |
| Persistence of users, sessions, reset tokens | Database | — | Constraints enforce uniqueness, case, charset |

## Standard Stack

Versions come from `.claude/CLAUDE.md` (Technology Stack table) and were re-confirmed this session by installing the pinned set into a Python 3.13.14 venv with `uv` (all 43 packages resolved, no conflicts) and by `npm view` plus a real `tsc -b && vite build` of a React 19.3.1 / Router 8.5.3 / Tailwind 4.3.5 / TS 5.9.3 scaffold. Only the Phase 1 subset is listed; Radix, zustand, react-virtuoso, emoji-picker, slixmpp and ejabberd belong to later phases.

### Core (backend)
| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| Python image | `python:3.13-slim-trixie` | Runtime | Multi-arch (amd64, arm64 manifest checked) |
| fastapi | 0.165.0 | API | with Starlette 1.10.0 transitive, do not pin |
| uvicorn[standard] | 0.54.0 | ASGI server | single worker, `--proxy-headers --forwarded-allow-ips='*'` |
| sqlalchemy[asyncio] | 2.1.9 | ORM | `[asyncio]` extra needed |
| psycopg[binary,pool] | 3.3.9 | Driver | `postgresql+psycopg://` serves async app and sync Alembic |
| alembic | 1.20.1 | Migrations | run in the backend `command` |
| pydantic / pydantic-settings | 2.14.4 / 2.16.3 | Schemas / env | `env_ignore_empty=True` verified |
| email-validator | 2.4.0 | `EmailStr` backend | used through the app's scoped `Email` type (Pattern 5) |
| pwdlib[argon2] | 0.4.2 | Hashing | `PasswordHash.recommended()` = argon2id m=65536,t=3,p=4; ~25 ms per hash on this machine |
| aiosmtplib | 5.1.3 | Async SMTP | one path for Mailpit and real SMTP |
| ua-parser | 1.0.2 | Browser/OS label | `parse(ua).user_agent` and `.os` are `None` for unknown UAs |
| python-multipart | 0.0.34 | Multipart parsing | not needed in Phase 1 (JSON only); Phase 5 uploads add it |

### Core (frontend)
| Library | Version | Notes |
|---------|---------|-------|
| node image (build stage) | `node:24-alpine` | Router 8 needs Node >= 22.22; multi-arch checked |
| react / react-dom | 19.3.1 | |
| react-router | 8.5.3 | declarative mode; `BrowserRouter, Routes, Route, Navigate, useNavigate, useLocation` import from `react-router` and build (verified) |
| vite + @vitejs/plugin-react | 8.4.0 + 6.3.0 | build verified |
| typescript | 5.9.3 | pinned; `latest` is 7.x and breaks openapi-typescript's peer |
| tailwindcss + @tailwindcss/vite | 4.3.5 | `@import "tailwindcss";` in CSS, plugin in `vite.config.ts` (build verified) |
| @tanstack/react-query | 5.108.4 | `me` query and the sessions list |
| openapi-typescript + openapi-fetch | 7.13.0 + 0.17.0 | generated `schema.d.ts` from FastAPI OpenAPI (generation verified) |
| @types/react, @types/react-dom | 19.x | peer of react-router 8 |
| nginx image | `nginx:1.30-alpine` | 1.30.8 verified running |

### Supporting / dev
| Tool | Version | Purpose |
|------|---------|---------|
| uv | 0.13.10 (image `ghcr.io/astral-sh/uv:0.13.10`, manifest checked) | lockfile + install in Dockerfile; local machine has 0.11.21, fine for `uv sync` |
| pytest, pytest-asyncio, testcontainers, ruff, mypy | 9.2.0, 1.5.0, 4.15.0, 0.17.6, 2.4.1 | installed together OK; `testcontainers.community.postgres` import path verified (the `testcontainers.postgres` path is deprecated) |
| httpx | 0.29.0 | ASGI test client |
| vitest + @testing-library/react + @testing-library/dom + jsdom | 5.1.2 + 16.3.3 + 10.4.2 + 31.0.1 | only for form-validation tests |
| @biomejs/biome | 2.6.9 | lint/format |
| mailpit image | `axllent/mailpit:v1.34.0` | arm64+amd64+386; built-in `/mailpit readyz` healthcheck (image inspect) |
| postgres image | `postgres:18-alpine` | 18.7 verified; `citext` and `pg_trgm` available (not needed) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Hand-rolled failure limiter | slowapi / `limits` [ASSUMED] | They count requests per route; sign-in needs failures-only counting with reset on success and a (IP, email) key, which is more glue than the 30 lines it replaces |
| Mailpit on its own host port 8025 | publish `8025:8025` | One more port for the reviewer to find; works without nginx WebSocket config. Proxy under `/mailpit/` recommended |
| Generated TS types | hand-written types for ~8 endpoints | Shorter now; the stack decision keeps generation for the WebSocket union later |
| Reset token in query string | token in URL fragment | Fragment never reaches nginx logs or Referer; recommended |

**Installation (backend, from `backend/`):**
```bash
uv init --no-workspace  # then edit pyproject.toml; commit uv.lock
uv add "fastapi==0.165.0" "uvicorn[standard]==0.54.0" "sqlalchemy[asyncio]==2.1.9" "psycopg[binary,pool]==3.3.9" "alembic==1.20.1" "pydantic-settings==2.16.3" "email-validator==2.4.0" "pwdlib[argon2]==0.4.2" "aiosmtplib==5.1.3" "ua-parser==1.0.2"
uv add --dev "pytest==9.2.0" "pytest-asyncio==1.5.0" "testcontainers==4.15.0" "httpx==0.29.0" "ruff==0.17.6" "mypy==2.4.1"
```
**Installation (frontend, from `frontend/`):** `npm install --save-exact` the table above; commit `package-lock.json`; Dockerfile uses `npm ci`.

## Package Legitimacy Audit

Ran `gsd-tools query package-legitimacy check` for 18 PyPI and 17 npm packages, plus `npm view` postinstall scan (none have a postinstall script; none deprecated).

| Package | Registry | Latest release | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|----------------|-----------|-------------|---------|-------------|
| react, react-dom, typescript, openapi-typescript, openapi-fetch, @testing-library/react, @testing-library/dom | npm | 2026-02 to 2026-10 | 17M-430M/wk | yes | OK | Approved |
| react-router, vite, @vitejs/plugin-react, tailwindcss, @tailwindcss/vite, @tanstack/react-query, vitest, jsdom, @biomejs/biome, @playwright/test | npm | 2026-11 releases | 28M-275M/wk | yes | SUS (reason `too-new`: latest release under ~30 days old) | Flagged |
| fastapi, sqlalchemy, psycopg, pydantic, pydantic-settings, pwdlib, email-validator, httpx, pytest-asyncio, ruff, mypy | PyPI | 2026-10 to 2026-11 releases | unknown (seam has no PyPI download data) | yes | SUS (`too-new`, `unknown-downloads`) | Flagged |
| uvicorn, alembic, pytest, testcontainers | PyPI | 2026-07 to 2026-10 | unknown | yes | SUS (`unknown-downloads`) | Flagged |
| aiosmtplib, ua-parser | PyPI | 2026-09, 2026-04 | unknown | none listed on PyPI metadata | SUS (`unknown-downloads`, `no-repository`) | Flagged |

**Packages removed due to [SLOP] verdict:** none.
**Packages flagged [SUS]:** every PyPI package and ten npm packages above. The reasons are release recency and missing PyPI download data, not name-squatting signals: all are long-established projects named in the project stack file, all installed and ran this session, none has a postinstall script. Per protocol the planner adds a `checkpoint:human-verify` before the first `uv lock` and `npm install`. One consolidated checkpoint reviewing the two lockfiles is enough; per-package checkpoints add nothing. `aiosmtplib` and `ua-parser` have no repository link in the seam's metadata, so the reviewer should confirm those two names by hand (PyPI project pages).

Package names above came from `.claude/CLAUDE.md` (project research), not from Context7 or official docs, so under the provenance rule they carry `[ASSUMED]` for the name even though the registry resolved them and the seam did not rate any SLOP.

## Architecture Patterns

### System Architecture Diagram

```
Reviewer browser (one origin: http://localhost:${WEB_PORT:-8080})
   |
   |  GET /, /login, /register ...      -> static SPA (try_files -> /index.html)
   |  /api/v1/*  (JSON, cookie "session") ->-----------------+
   |  /mailpit/* (inbox UI + WebSocket)  ->----------+       |
   v                                                  |       |
+---------------- web: nginx 1.30 ---------------+   |       |
| overwrites X-Forwarded-For with $remote_addr   |   |       |
+------------------------------------------------+   |       |
                                                     v       v
                                          mailpit:8025   backend:8000 (uvicorn, 1 worker, --proxy-headers)
                                          (MP_WEBROOT=/mailpit/)      |
                                                     ^                |
                          SMTP :1025 (default)       |                |  endpoint -> service -> repository
   backend --BackgroundTask: aiosmtplib------------- +                |  current_user: cookie -> sha256 -> sessions row
   (real SMTP when SMTP_* env set)                                    v
                                                          db: postgres:18-alpine
                                                          users | sessions | password_resets
Sign-in:  POST /auth/login -> rate-limit check -> verify (thread) -> INSERT sessions -> Set-Cookie
Reset:    POST /auth/password-reset/request -> (limiter) -> token row + background mail with PUBLIC_URL link
          POST /auth/password-reset/confirm -> DELETE token RETURNING -> set hash -> DELETE all user sessions -> commit
Start order: db healthy -> backend (alembic upgrade head, then uvicorn) healthy -> web (nginx resolves backend, mailpit at start)
```

### Recommended Project Structure
```
docker-compose.yml          four services, one published port
.gitattributes              * text=auto eol=lf   (no shell scripts exist, but protects Dockerfile/conf)
.gitignore  .dockerignore (per build context: backend/, frontend/)
backend/
  Dockerfile  pyproject.toml  uv.lock  alembic.ini  migrations/{env.py,versions/}
  app/{main.py, api/{dependencies.py, v1/{__init__.py, api.py, endpoints/{auth.py,users.py,sessions.py}}},
       services/{auth.py, session.py, mail_client.py}, repositories/{base.py,user.py,user_session.py,password_reset.py},
       models/{user.py,user_session.py,password_reset.py,models.py}, schemas/{user.py,session.py,auth.py,pagination.py},
       core/{config.py,lifespan.py,security.py,rate_limit.py}, db/base.py, policy.py (empty of decisions until Phase 2)}
  tests/{conftest.py, test_api/, test_services/, test_repositories/, test_schemas/}
frontend/
  Dockerfile  nginx.conf  package.json  package-lock.json  vite.config.ts  tsconfig.json  index.html
  src/{main.tsx, App.tsx, api/{client.ts,schema.d.ts}, auth/, pages/, components/}
scripts/smoke.py            stdlib-only HTTP check of the whole reviewer path against the running stack
```
Folder names follow the rule file and `templates.md` "Directory layout"; the rule file wins over `.planning/research/ARCHITECTURE.md`. `policy.py` has no decision in Phase 1 (every access check is "the row belongs to `current_user`"); create it empty only if the skeleton needs the module to exist, otherwise leave it for Phase 2 (K006).

### Pattern 1: Compose topology with no `.env` [VERIFIED: probes this session]
- Services: `db`, `mailpit`, `backend`, `web`. Only `web` publishes a port: `"${WEB_PORT:-8080}:80"`. Nested defaults work: `PUBLIC_URL: ${PUBLIC_URL:-http://localhost:${WEB_PORT:-8080}}` rendered `http://localhost:8080` by default and `http://localhost:9090` with `WEB_PORT=9090` (`docker compose config`, Compose v5.6.0).
- `db`: `postgres:18-alpine`, `POSTGRES_USER/PASSWORD/DB = chat` (matches the template `DATABASE_URL` default `postgresql+psycopg://chat:chat@db:5432/chat`, templates.md:189), named volume mounted at `/var/lib/postgresql` (verified: `PGDATA=/var/lib/postgresql/18/docker`, version 18.7, `pg_isready` accepting). Healthcheck `pg_isready -U chat -d chat`, short interval. Not published to the host.
- `mailpit`: `axllent/mailpit:v1.34.0`, env `MP_WEBROOT=/mailpit/`, no published port; the image carries its own healthcheck (`/mailpit readyz`).
- `backend`: build `./backend`, `command: sh -c "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"` (no entrypoint script, so no CRLF failure on Windows checkouts), `depends_on: db: condition: service_healthy`, Python-based healthcheck against `/health` (slim image has no curl): `python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"`. Not published.
- `web`: build `./frontend` (multi-stage: `node:24-alpine` `npm ci && npm run build` -> `nginx:1.30-alpine` with `dist` and `nginx.conf` as `/etc/nginx/conf.d/default.conf`), `depends_on` backend `service_healthy` and mailpit `service_healthy`. nginx resolves `backend` and `mailpit` when it starts, so the dependency gate is required, not optional.
- Pass through only the variables that matter, each with an inline default: `PUBLIC_URL, COOKIE_SECURE, SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM, SMTP_USE_TLS, SMTP_START_TLS`. Compose does not forward host variables on its own. A variable passed as `${VAR:-}` arrives as an empty string; `SettingsConfigDict(env_ignore_empty=True)` makes that fall back to the field default (verified with an `int`, a `str | None` and a `bool` field).
- No `restart` policies needed. Use `docker compose up` (not `--build`) in docs: first run builds because images are absent.

### Pattern 2: nginx (SPA + API + Mailpit) [VERIFIED: ran nginx 1.30.8 against echo backend and Mailpit v1.34.0]
```nginx
server {
    listen 80;
    root /usr/share/nginx/html;

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /mailpit/ {
        proxy_pass http://mailpit:8025;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    location / {
        try_files $uri /index.html;
    }
}
```
Observed: `GET /` and `GET /login` both 200 `text/html`; a request carrying `X-Forwarded-For: 6.6.6.6` reached the backend as `172.19.0.1` (spoof dropped); `GET /mailpit/` 200; `/mailpit/api/events` upgraded with `101 Switching Protocols`. Without `X-Forwarded-For $remote_addr` (for example `$proxy_add_x_forwarded_for`) the client controls the leftmost entry, and uvicorn picked the leftmost: with `--forwarded-allow-ips='*'` a request sent `X-Forwarded-For: 9.9.9.9, 1.2.3.4` gave `request.client.host == "9.9.9.9"` (probed). The `/ws` location and `client_max_body_size` belong to Phases 2 and 5; do not add them now.

### Pattern 3: Data model [VERIFIED: prototype ran on postgres:18-alpine with SQLAlchemy 2.1.9 / psycopg 3.3.9]
- `users`: `id`, `email String(254)`, `username String(32)`, `password_hash String(255)`, `created_at` server default. Constraints (the invariant lives in the DB, per rule file): `CheckConstraint("email = lower(email)", name="ck_users_email_lower")`, `CheckConstraint("username ~ '^[a-z0-9._-]{3,32}$'", name="ck_users_username_format")`, unique indexes `uq_users_email` and `uq_users_username`. The service stores lowercased values, so a plain unique index is case-insensitive; the CHECKs make a missed lowercase a loud error instead of a silent duplicate. Probed outcomes: `A@b.test` -> `ck_users_email_lower`; `ALICE` -> `ck_users_username_format`; duplicate email -> `uq_users_email`; duplicate username -> `uq_users_username`, all read from `IntegrityError.orig.diag.constraint_name`.
- Duplicates: map the two unique-constraint names to 409 with `detail` "Email already registered" / "Username already taken" (rule file: constraint is the race-safe check; catch `IntegrityError`, roll back, raise 409). The frontend shows `detail` verbatim, so no string matching.
- `sessions` (model class `UserSession` to avoid clashing with SQLAlchemy `Session`): `id`, `user_id` FK `ondelete="CASCADE"` `index=True`, `token_hash String(64)` unique (SHA-256 hex of the cookie token), `client_label String(100)` (for example "Chrome 130 on Mac OS X"), `ip String(45)` nullable (`request.client` can be `None`), `created_at` `server_default=func.now()`, `expires_at` set as `func.now() + timedelta(days=30)` (or `hours=24`). Verified: SQLAlchemy accepts the SQL expression as the attribute value, `refresh` then loads `expires_at - created_at == 30 days, 0:00:00`. That keeps timestamps DB-side as the rule requires. No `last_active` column (D-05).
- `password_resets`: `id`, `user_id` FK CASCADE index, `token_hash String(64)` unique, `created_at`, `expires_at` (`func.now() + timedelta(hours=1)`). No `used_at`: consuming deletes the row (Pattern 6).
- Deferred on purpose (K006): `users.is_admin` and `users.xmpp_home_domain` suggested by project research are added by the Phase 10 and Phase 9 migrations that need them. Alembic makes that a one-line column add.
- Username immutability: the `UserUpdate` schema has no `username` or `email` field, and no endpoint writes either column (AUTH-03).

### Pattern 4: Session auth (sign in, `current_user`, sign out, Sessions list)
- Token: `secrets.token_urlsafe(32)`; DB stores `hashlib.sha256(token.encode()).hexdigest()`. High-entropy token, so a fast hash is correct and needs no pepper. No application secret exists in this phase.
- Cookie (`Response.set_cookie` signature verified on Starlette 1.10.0: `key, value, max_age, expires, path='/', domain, secure=False, httponly=False, samesite='lax'`): `httponly=True, samesite="lax", secure=settings.COOKIE_SECURE` (default `False`: `Secure` over plain `http://localhost` silently drops the login, Pitfall 1 in project research). Checked: `max_age=30*24*3600`. Unchecked: `max_age=None`, which omits `Max-Age`/`Expires` so it is a browser-session cookie (D-02). Sign-out: `response.delete_cookie(name, path="/")`.
- Lifetimes are settings: `SESSION_REMEMBER_DAYS=30`, `SESSION_SHORT_HOURS=24`, `PASSWORD_RESET_HOURS=1`. The cookie `Max-Age` and the row `expires_at` must come from the same setting (K021).
- Dependencies (`app/api/dependencies.py`): `current_session` resolves cookie -> hash -> row with `joinedload(UserSession.user)` filtered `expires_at > now()` and returns it or raises 401; `current_user` returns `session.user`. Every protected route still depends on `current_user` (rule), and the Sessions endpoint additionally depends on `current_session` to compute `is_current`. Eager-load the user: reading an unloaded relationship on an async session raises `MissingGreenlet`.
- Login flow: (1) read client IP from `request.client.host`; (2) limiter key check, 429 if blocked, before any hash work (Pattern 8); (3) lowercase the email, fetch user; (4) `await asyncio.to_thread(password_hash.verify, ...)`; for an unknown email verify against a module-level `DUMMY_HASH` so timing does not reveal existence; (5) on failure record a failure and raise 401 "Invalid email or password"; (6) on success clear the key, insert the session row, commit, set cookie, return the user. Login accepts the email as a plain bounded `str` (lowercased), not `EmailStr`: a format check at login adds nothing and the special-use relaxation is then needed only at registration.
- Sign out: delete the current row, commit, clear cookie, 204.
- Sessions list: `GET /api/v1/sessions` returns `PaginatedResponse[SessionSchema]` (rule: offset lists use the envelope; the cost is one count query) filtered `user_id == current_user.id AND expires_at > now()`, ordered `created_at desc`. Row fields: `id`, `client_label`, `ip`, `created_at`, `expires_at`, `is_current` (D-05: browser and OS label, IP at sign-in, sign-in time, expiry, current mark). SESS-02 (revoke selected) is Phase 2; leave no half-built endpoint.
- `ua-parser` label: `result = parse(user_agent)`; `result.user_agent` and `result.os` are `None` for an empty or unknown UA (verified for `python-httpx/0.29.0` and an empty string) so build the label with explicit `None` handling and fall back to "Unknown browser". Chrome on macOS parses as family `Chrome` major `130` on `Mac OS X`; Firefox/Windows and Safari/iOS also parse. Do not spend plan time on OS-version formatting.
- Expired rows are never read (filtered by `expires_at`). Do not add a cleanup worker (K006); if wanted, delete the user's expired rows inside the sign-in transaction.

### Pattern 5: Email and username types (D-07, D-09, D-10) [VERIFIED: probed email-validator 2.4.0 + pydantic 2.14.4]
Finding: Pydantic `EmailStr` rejects special-use domains. Probe results with defaults: `a@b.test` REJECT, `me@chat.local` REJECT, `a@b.invalid` REJECT, `x@localhost` REJECT; `a@example.com`, `a@b.example`, `a@b.internal` accepted. `validate_email(test_environment=True)` lets `.test` through but still rejects `.local`, and `globally_deliverable=False` alone does not lift the special-use check (it only drops the "needs a period" rule). The special-use list is a module-level list (`email_validator.SPECIAL_USE_DOMAIN_NAMES` = `['arpa', 'invalid', 'local', 'localhost', 'onion', 'test']`) read at call time, and `GLOBALLY_DELIVERABLE` is a module default read at call time, so setting both once at import changes `EmailStr` as well. Setting both module values at import makes the probe pass, but it changes every `EmailStr` and `validate_email` call in the process, so it is not used. Scoped route [VERIFIED: source of email-validator 2.4.0 `syntax.validate_email_domain_name` read, and probe re-run 2026-11-27 on email-validator 2.4.0 / pydantic 2.14.4]: the special-use check compares only the last domain label (`ascii_domain == d or ascii_domain.endswith("." + d)`, and every list entry is one label) after the syntax and length checks, and no per-call argument skips it for `.local` (`test_environment=True` lifts only `test`). So the app's own type swaps a special-use last label for a same-length stand-in of `x` characters, calls `validate_email(candidate, check_deliverability=False, globally_deliverable=False)`, puts the label back into the `normalized` result and lowercases the whole address (the library lowercases only the domain). Probe result: accepted `a@b.test`, `me@chat.local`, `x@localhost`, `a@b.invalid`, `a@b.onion`, `a@b.arpa`, `a@sub.chat.local`, `a@b`, `A@Chat.LOCAL` (returned `a@chat.local`), `"  a@x.com "` (returned `a@x.com`), `Ab@MÜNCHEN.de` (returned `ab@münchen.de`); rejected `a b@x.com`, `a@@x.com`, `@x.com`, `a@`, `plain`, `a@-x.com`, the empty string, `a@.local`, `a@b..local`, `a,b@x.com`, `a@b.local.`, `Name <a@x.com>` and a 65-character label before `.local`. With the type imported, `email_validator.validate_email("a@b.test", check_deliverability=False)` and `TypeAdapter(EmailStr)` still refuse `a@b.test` and `me@chat.local`, and the module list is unchanged. That is the D-09 behaviour ("any name@domain shape") for this app's email field only. The type is `Annotated[str, AfterValidator(...)]`, so its OpenAPI schema is a plain string without `format: email`; the generated TypeScript type is `string` either way.
- Username: `field_validator("username", mode="before")` lowercases a `str`, then `pattern=r"^[a-z0-9._-]{3,32}$"` on the field, then a reserved-name check against a module `frozenset` (422 "This username is reserved"). Recommended list (CONTEXT leaves the tail to discretion; `admin` is mandatory): `admin, administrator, root, system, support, postmaster, abuse, webmaster, hostmaster, noreply, no-reply, mailer-daemon, xmpp` [ASSUMED: sensible tail; confirm if the user cares].
- Password: `min_length=8` (D-08), `max_length=128` recommended as a hashing-cost bound [ASSUMED: any bound that stops multi-megabyte bodies]. The same `Field` is reused by register, change and reset schemas (one definition).

### Pattern 6: Password reset and change (AUTH-07, AUTH-08, SESS-04)
- Request (`POST /auth/password-reset/request`, no auth, 202): apply the reset limiter keyed by the lowercased email string (Pattern 8) so a known and an unknown address behave identically; if the user exists, delete that user's outstanding tokens, insert a new row (`expires_at = now() + 1 h`), commit, then queue the mail with `BackgroundTasks`. Always return the same body ("If an account with that email exists, a reset link has been sent."). Mail failure after commit is logged as a warning and never changes the response (rule file); this also removes the "SMTP down only fails for existing users" side channel. Recommendation for the discretion item: do not reveal existence here; note registration already reveals email existence by design (AUTH-02), so this is hygiene, not secrecy.
- Link: `${PUBLIC_URL}/reset-password#token=<token>`. The fragment is not sent to nginx or in `Referer`, so the plaintext token never lands in access logs; the SPA reads `useLocation().hash`. [ASSUMED: design choice; query string also meets AUTH-07.] Email body: plain text plus an HTML alternative with a real `<a>`.
- Confirm (`POST /auth/password-reset/confirm`, no auth, 204): in one transaction and as separate ordered statements (K023): (a) `DELETE FROM password_resets WHERE token_hash = :h AND expires_at > now() RETURNING user_id` (SQLAlchemy `delete().where(...).returning(...)`); no row means 404 "Reset link is invalid or has expired" (rule table: repository returned `None` -> 404; the SPA shows a "request a new link" message). Two concurrent confirms: the second blocks on the row lock and then matches nothing, so single use holds without `used_at`. [ASSUMED: standard Postgres behaviour, not run in this session; the plan should include a concurrent-confirm test.] (b) update `password_hash` (hashed in a thread before the transaction starts); (c) delete every row in `sessions` for that user (SESS-04, AUTH-07); (d) delete any other token rows for the user; (e) commit once. No auto sign-in; the SPA redirects to `/login` with a notice.
- Change (`POST /users/me/password`, `current_user`, 204): verify `current_password` in a thread; wrong password raises 403 "Current password is incorrect" (not 401, see Pitfall 3); update hash; do not touch other sessions (AUTH-08, SESS-04); commit. Reusing the same `new_password` field definition enforces D-08.
- Sessions are not extended or rotated on change (K006).

### Pattern 7: Mail client and settings (DEPL-03)
- `services/mail_client.py`: class `MailClient` holding host, port, credentials, timeout from `settings`; one `async send_reset(to, link)` using `aiosmtplib.send(message, hostname=..., port=..., username=..., password=..., use_tls=..., start_tls=..., timeout=...)` (signature verified: `start_tls: bool | None = None`, `use_tls: bool = False`, `timeout: float | None = 60`); raises `MailUnavailable` on `aiosmtplib.SMTPException`/`OSError`. Rule: callers map it to 503, but here the caller is a background task, so it logs a warning.
- Settings (all with defaults that work with no `.env`; `templates.md:189-191` quotes `DATABASE_URL: str = "postgresql+psycopg://chat:chat@db:5432/chat"`, `SESSION_COOKIE_NAME: str = "session"`, `SMTP_HOST: str = "mailpit"`): `PUBLIC_URL="http://localhost:8080"`, `COOKIE_SECURE=False`, `SMTP_PORT=1025`, `SMTP_USERNAME: str | None=None`, `SMTP_PASSWORD: str | None=None`, `SMTP_FROM="Chat <noreply@chat.local>"`, `SMTP_USE_TLS=False`, `SMTP_START_TLS: bool | None=None` (None means opportunistic STARTTLS), `SMTP_TIMEOUT_SECONDS=5`, session and reset lifetimes, limiter thresholds. "Real SMTP when its environment variables are set" = the same `SMTP_*` variables overriding the Mailpit defaults; no separate switch.
- Mailpit behaviour verified: `aiosmtplib.send` to `127.0.0.1:1025` with no auth and recipient `me@chat.local` returned `'2.0.0 Ok: queued as ...'` and the message appeared in `GET /api/v1/messages` with `To.Address = me@chat.local`. With `MP_WEBROOT=/mailpit/` the UI is at `/mailpit/` (200), the root `/` is 404, and `/mailpit/api/v1/messages` is 200.

### Pattern 8: In-process rate limiting (AUTH-12) [recommendation; thresholds are discretion]
One small class in `core/rate_limit.py` (about 30 lines): `dict[str, deque[float]]` of `time.monotonic()` stamps, methods `retry_after(key) -> int` (0 when allowed), `record(key)`, `clear(key)`; prune stamps older than the window on access; sweep stale keys when the dict passes a size cap (a one-line "why" comment is allowed). Two instances:
| Limiter | Key | Counts | Default (settings) | Result |
|---------|-----|--------|--------------------|--------|
| Sign-in | (client IP, email) pair (email lowercased, whether or not it exists) | failures only; cleared on success | 5 failures per 300 s | 429 + `Retry-After` + "Too many attempts. Try again in N minutes." |
| Reset request | lowercased email | every request | 3 per 900 s | 429 + `Retry-After` |
The check runs before the hash, so a correct password during a block is also refused (no oracle). Keying on (IP, email) stops an attacker locking a victim out from other IPs; on Docker Desktop all browsers share the gateway address, so IP-only limits would throttle every reviewer together. Short windows are deliberate: a reviewer testing "repeated wrong passwords" must be able to see a successful sign-in again within minutes. State lives in process memory; tests need a fixture that swaps in fresh limiter instances (module singletons leak between tests).

### Pattern 9: Frontend flow and screens (UI-01)
Wireframe source: `.planning/reference/requirements-v4.txt` Appendix B (line 317 onward), quoted:
```
| LOGO                                                     [Sign in] [Register]    |
SIGN IN: Email / Password / [ ] Keep me signed in / ( Sign in ) / Forgot password?
REGISTER: Email / Username / Password / Confirm password / ( Create account )
Forgot password: Enter your email to reset password / ( Send reset link )
```
Exact labels (CONTEXT specifics): "Sign in", "Register", "Email", "Username", "Password", "Confirm password", "Keep me signed in", "Forgot password?", "Create account", "Enter your email to reset password", "Send reset link". The checkbox is `checked` by default (AUTH-05). Grep the rendered output for each label in verification (user wording is a requirement).
- Routes: `/login`, `/register`, `/forgot-password`, `/reset-password` (the "set new password" screen is not in the wireframes; give it new-password and confirm fields), `/` (home), `/sessions`, `/change-password`. Guests on `/` redirect to `/login`; signed-in users on guest routes redirect to `/`.
- Discretion recommendations (CONTEXT leaves these open): after register the SPA calls login with `keep_signed_in: true` and lands on `/` (backend register stays a pure create, cookie logic lives only in login); after sign-in land on `/`; after reset confirm go to `/login` with a "Password changed. Sign in with your new password." notice. Home is a placeholder ("Signed in as <username>") plus a header with "Sessions", "Change password" and "Sign out", matching the wireframe's order; Phase 2 replaces the header with the full top menu. No Radix in this phase.
- Reviewer finds the inbox: the forgot-password confirmation text includes a link to `/mailpit/` (relative, so it follows any host port). Wart: it shows even when real SMTP is configured. If that matters, have the backend add a `mail_catcher_url` field to the 202 body (null when `SMTP_HOST` is not the default); otherwise accept the wart [ASSUMED tradeoff; raise as Open Question 1]. Resolved: the 202 answer carries `inbox_url` (Open Question 1).
- API client: `openapi-fetch` with `baseUrl: ""` because the generated paths already start with `/api/v1` (generation verified: `"/api/v1/users/me"` keys). Same-origin cookies are sent by default. A middleware turns a 401 from any non-`/auth/login` request into "clear query cache, go to `/login` with 'Your session has ended. Sign in again.'" (CONTEXT discretion: login expired while open).
- Types: commit `schema.d.ts` generated from a dump of `app.openapi()` (the Docker frontend build cannot reach the backend); regenerate with an npm script.
- Username input: `onChange` sets `value.toLowerCase()` (D-07). A controlled input that changes its value moves the caret to the end when the user edits the middle of the text; acceptable.
- Mirror server rules in the forms (8-char minimum, username pattern, confirm equals password) but treat the server as authoritative; show server `detail` text on 409/403/404/429. Pydantic 422 bodies are a `detail` list; render the first `msg`.

### Anti-Patterns to Avoid
- Setting `Secure` on the cookie by default (silent login failure over `http`).
- `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for` in nginx (spoofable IP, verified above).
- Returning 401 for a wrong current password or an invalid reset token (the SPA's global 401 handler would sign the user out).
- A `last_active`/`last_seen` column or any write on a normal request (D-05, SESS-03).
- Inline `select()` in a service, `commit` in a repository, checking uniqueness only before insert, a lazy `import` inside a function (hook blocks it).
- Shell entrypoint scripts (CRLF risk) when a compose `command` does the job.
- Storing the raw token, raw User-Agent, or logging either.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Password hashing | Own KDF or salt scheme | `pwdlib[argon2]` `PasswordHash.recommended()` | Argon2id with encoded params; verified hash and verify on the pinned stack |
| Email syntax | Regex | `email_validator.validate_email` inside the app's `Email` type (stand-in TLD, Pattern 5) | Handles IDNA, quoting, length; only the special-use policy changes, and only for this type |
| Token generation | `uuid4`, `random` | `secrets.token_urlsafe(32)` + `hashlib.sha256` | Stdlib CSPRNG; no signing secret needed |
| User-Agent parsing | Own regexes | `ua-parser` | Maintained rule set |
| Migrations, settings, ASGI proxy-header handling | Custom | Alembic, pydantic-settings, uvicorn `--proxy-headers` | Framework behaviour (K009) |
| Mail catcher | Dev SMTP sink, mail viewer | Mailpit | Maintained; UI + REST API for the smoke test |
| Rate limiter | (hand-roll is the exception) | ~30 lines, Pattern 8 | Failures-only counting with reset on success and a composite key is not what the packaged limiters count |

**Key insight:** every security-sensitive primitive here is stdlib or one maintained library; the code you write is the glue and the policy (lifetimes, keys, status codes).

## Common Pitfalls

### Pitfall 1: nginx trusts or appends client `X-Forwarded-For`
**What goes wrong:** the Sessions IP and the limiter key become attacker-controlled. **Why:** uvicorn with `--forwarded-allow-ips='*'` takes the leftmost entry (verified: `9.9.9.9, 1.2.3.4` -> `9.9.9.9`). **Avoid:** nginx sets `X-Forwarded-For $remote_addr` (overwrite); never publish the backend port. **Detect:** a smoke request with a forged header must not change the recorded IP.

### Pitfall 2: Sessions screen shows the Docker gateway address on Docker Desktop
**What goes wrong:** reviewer on macOS/Windows sees `172.19.0.1` (observed here: nginx logged `172.19.0.1` for a request from the host) instead of `127.0.0.1`. **Why:** Docker Desktop NATs host connections through the network gateway. **Avoid:** do not try to fix it; do not key limits on IP alone; note it for the Phase 8 README [ASSUMED for Windows; observed on macOS Docker Desktop].

### Pitfall 3: 401 reused for non-session failures
**What goes wrong:** wrong current password or bad reset token returns 401 and the SPA redirects to sign-in. **Avoid:** 401 only from `current_user` and login failure; wrong current password 403; bad/expired/used token 404; limiter 429. The SPA's 401 middleware exempts `/auth/login`.

### Pitfall 4: `EmailStr` refuses reviewer addresses
**What goes wrong:** registering `a@b.test` or `me@chat.local` returns 422. **Avoid:** the scoped `Email` type of Pattern 5, a schema test for `a@b.test`, `me@chat.local`, `A@Chat.LOCAL` that fails if the stand-in swap is removed, and an isolation test proving a plain `validate_email` and `EmailStr` still refuse `.test` and `.local`.

### Pitfall 5: Empty compose variables break typed settings
**What goes wrong:** `SMTP_PORT: ${SMTP_PORT:-}` passes `""` and `int` parsing fails at boot. **Avoid:** `env_ignore_empty=True` (verified), or default inside compose.

### Pitfall 6: Postgres 18 volume path
**What goes wrong:** mounting `/var/lib/postgresql/data` (old convention) misplaces data. **Avoid:** mount `/var/lib/postgresql` (verified: data directory `/var/lib/postgresql/18/docker`).

### Pitfall 7: nginx starts before its upstreams exist
**What goes wrong:** `host not found in upstream "backend"`, container exits, reviewer sees a dead port. **Avoid:** `depends_on` with `service_healthy` for backend and mailpit.

### Pitfall 8: Test clock frozen by the savepoint fixture
**What goes wrong:** `now()` is the transaction start time, and every test is one transaction (templates.md "Test db fixture"). Expiry tests that "wait" never see time pass. **Avoid:** insert rows with an already-past `expires_at` (`func.now() - interval`) to test expiry; test the fixed 30-day/24-hour lengths by asserting `expires_at - created_at`.

### Pitfall 9: `MissingGreenlet` on `session.user` and after rollback
**Avoid:** `joinedload` the user in the resolver; after a 409 rollback re-read needed values from locals first (rule file).

### Pitfall 10: Limiter state leaks across tests and across the compose smoke run
**Avoid:** a fixture replacing the module limiter instances per test; the smoke script uses unique emails/usernames per run and waits out or avoids tripping its own limits except in the one deliberate rate-limit step.

### Pitfall 11: Browser session restore keeps the "unchecked" cookie (D-03)
Accepted limit. Verify the unchecked case in a browser without session restore, and assert the API-level fact instead: the `Set-Cookie` for unchecked has no `Max-Age` or `Expires`.

### Pitfall 12: Hash work blocks the event loop or runs in the DB transaction
**Avoid:** `asyncio.to_thread` for `hash` and `verify`; compute the new hash before opening the write sequence. Default Argon2 uses 64 MiB per hash; a burst of simultaneous registrations (Phase 8 demo seeding) multiplies that, so seed sequentially.

### Pitfall 13: Reset link points at an unreachable host
**Avoid:** `PUBLIC_URL` setting (default follows `WEB_PORT`), never `request.base_url` or `backend:8000`.

## Code Examples

### Scoped Email type (verified: probe re-run 2026-11-27 on email-validator 2.4.0 / pydantic 2.14.4)
```python
from typing import Annotated

import email_validator
from email_validator import EmailNotValidError
from pydantic import AfterValidator
from pydantic_core import PydanticCustomError


# email-validator cannot relax special-use TLDs (.test, .local) per call.
def _normalize_email(value: str) -> str:
    local, at, domain = value.strip().rpartition("@")
    head, dot, tld = domain.rpartition(".")
    stand_in = (
        "x" * len(tld)
        if tld.lower() in email_validator.SPECIAL_USE_DOMAIN_NAMES
        else ""
    )
    try:
        normalized = email_validator.validate_email(
            f"{local}{at}{head}{dot}{stand_in or tld}",
            check_deliverability=False,
            globally_deliverable=False,
        ).normalized
    except EmailNotValidError as exc:
        raise PydanticCustomError(
            "value_error",
            "value is not a valid email address: {reason}",
            {"reason": str(exc)},
        ) from exc
    return (normalized.removesuffix(stand_in) + tld if stand_in else normalized).lower()


Email = Annotated[str, AfterValidator(_normalize_email)]
```
No `email_validator` module attribute is assigned, so every other `EmailStr` or `validate_email` call in the process keeps the library defaults.

### Session row with DB-side expiry (verified: prototype)
```python
expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
# at create time, in the service/repository payload:
{"user_id": user.id, "token_hash": digest, "client_label": label, "ip": ip,
 "expires_at": func.now() + timedelta(days=settings.SESSION_REMEMBER_DAYS)}
```

### Duplicate to 409 by constraint name (verified: prototype)
```python
except IntegrityError as exc:
    await db.rollback()
    name = exc.orig.diag.constraint_name
    detail = "Email already registered" if name == "uq_users_email" else "Username already taken"
    raise HTTPException(status_code=409, detail=detail) from exc
```
(If `name` is a CHECK constraint the service has a bug; do not map it to 409. Let it surface as 500 and fix the lowercasing.)

### Cookie attributes (signature verified)
```python
response.set_cookie(
    settings.SESSION_COOKIE_NAME, token,
    max_age=remember_seconds if keep_signed_in else None,
    httponly=True, samesite="lax", secure=settings.COOKIE_SECURE,
)
```

### Single-use reset token consume (pattern; not run in this session)
```python
stmt = (
    delete(PasswordReset)
    .where(PasswordReset.token_hash == digest, PasswordReset.expires_at > func.now())
    .returning(PasswordReset.user_id)
)
user_id = (await db.execute(stmt)).scalar_one_or_none()
```

### Smoke script outline (stdlib `urllib` + `http.cookiejar`)
Register (unique suffix) -> duplicate email in other case = 409 -> duplicate username in other case = 409 -> login keep=true and assert `Set-Cookie` has `Max-Age=2592000; HttpOnly; SameSite=lax` -> login keep=false and assert no `Max-Age` -> `GET /sessions` shows two rows with exactly one `is_current` -> forged `X-Forwarded-For` ignored -> change password keeps the other jar signed in -> forgot password -> poll `/mailpit/api/v1/messages` for the recipient -> extract the token from the body -> confirm -> second confirm = 404 -> both jars now 401 -> login with new password -> six wrong passwords = 429 with `Retry-After` -> reset request four times = 429. Mailpit's single-message endpoint path for reading the body is [ASSUMED] (only the list endpoint was probed); confirm it when writing the script.

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| passlib | pwdlib (Argon2id) | FastAPI docs moved; `PasswordHash.recommended()` |
| Postgres `.../data` mount | `/var/lib/postgresql` mount, versioned PGDATA | verified on 18.7 |
| SQLAlchemy 1.x/2.0 implicit greenlet | `sqlalchemy[asyncio]` extra, psycopg 3 default | one driver for app and Alembic |
| `on_startup` hooks | `lifespan` | Starlette 1.x |
| MailHog | Mailpit | maintained; REST API usable in the smoke test |
| `testcontainers.postgres` | `testcontainers.community.postgres` | the old path emits a DeprecationWarning (verified) |

**Deprecated/outdated:** TypeScript `latest` (7.x) with openapi-typescript 7.13.0; Python 3.15 and Postgres 19 per the stack file.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Package names (all libraries in Standard Stack) are legitimate because project research named them; seam rated them SUS for recency/unknown downloads, not SLOP | Standard Stack, Audit | A malicious look-alike would enter the lockfile; the planned human-verify checkpoint covers it |
| A2 | Reserved-name tail beyond D-10 (`abuse, webmaster, hostmaster, noreply, no-reply, mailer-daemon, xmpp`) | Pattern 5 | A real user wants one of these names; trivial to edit the set |
| A3 | Password maximum 128 characters | Pattern 5 | Users with longer passwords are refused; raise the bound |
| A4 | Rate-limit thresholds (5 failures/300 s sign-in; 3 requests/900 s reset) and (IP, email) / email keys | Pattern 8 | Too strict annoys reviewers, too loose fails "rate limited" check; both are settings |
| A5 | Reset token in the URL fragment | Pattern 6 | None functionally; a query-string link also passes AUTH-07 |
| A6 | Concurrent reset confirms: second `DELETE ... RETURNING` matches no row | Pattern 6 | Single-use could be violated; a concurrency test in the plan settles it |
| A7 | Mailpit single-message endpoint path for the smoke script | Code Examples | Smoke script needs a different path; list endpoint is verified |
| A8 | Docker Desktop on Windows also shows the gateway address | Pitfall 2 | README wording only; observed on macOS |
| A9 | Forgot-password gives a generic 202 for known and unknown email | Pattern 6 | Product choice left to discretion by CONTEXT |
| A10 | Absent `is_admin`/`xmpp_home_domain` columns in Phase 1 are fine because Phases 9/10 add them by migration | Pattern 3 | Departs from project-research advice to add them now; cost is one later migration |
| A11 | Frontend tests limited to form-validation logic | Validation | A UI regression escapes unit tests; smoke script and the manual click-through cover it |

## Open Questions (RESOLVED)

1. **Show a Mailpit link in the app?** RESOLVED
   - Known: `/mailpit/` works through nginx on the single port.
   - Resolution: plan 01-15 adds `inbox_url` to the 202 reset answer: `/mailpit/` while `SMTP_HOST` keeps its default `mailpit`, `null` when a real SMTP server is configured. Plan 01-10 links the inbox only when `inbox_url` is a string, so a deployment with real SMTP never points users at an empty catcher.
2. **OpenAPI type generation workflow.** RESOLVED
   - Resolution: plan 01-01 adds the `gen:api` npm script. It dumps `app.openapi()` through `uv --directory ../backend run python -c ...` into the gitignored `frontend/openapi.json`, then `openapi-typescript` writes `frontend/src/api/schema.d.ts`, which is committed because the Docker frontend build cannot reach the backend. Plans 01-13, 01-05, 01-08 and 01-10 regenerate it when routes change.
3. **Cold build time of `docker compose up` on a clean machine.** RESOLVED (accepted risk)
   - Resolution: plan 01-10 Task 2 records the tested commit and the wall-clock seconds of `docker compose up -d --wait` on a fresh clone with no `.env`. That run shares the Docker layer cache with the working tree, so a reviewer's first run on an empty cache is slower and stays unmeasured. Accepted: no requirement bounds start-up time, and the clean-clone smoke run proves the stack starts with no manual step.
4. **Session count per user.** RESOLVED (accepted risk)
   - Resolution: unbounded in Phase 1 by design (each sign-in adds a row; expired rows are filtered out by `expires_at > now()`). Fine at 300 users. The control is Phase 2's per-session logout (SESS-02); no cap or cleanup worker is built now (K006).


## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker Engine + Compose | DEPL-01, all verification | yes | Docker 29.8.2, Compose v5.6.0, daemon running | none (project requirement) |
| Node | frontend dev/typecheck outside Docker | yes | 26.12.0 locally (image uses 24) | build only in Docker |
| npm | same | yes | 11.20.0 | — |
| Python 3.13 | backend tests outside Docker | via uv | 3.13.14 fetched by `uv venv --python 3.13`; system python is 3.14.3 | `uv` manages it |
| uv | backend deps | yes | 0.11.21 (Docker image pins 0.13.10) | pip |
| git | commits | yes | 2.54.0 | — |
| Images pulled and run this session | compose | yes | `postgres:18-alpine` 18.7, `nginx:1.30-alpine` 1.30.8, `axllent/mailpit:v1.34.0`, `python:3.13-slim-trixie`; `node:24-alpine` and uv image manifests checked (amd64+arm64) | — |

**Missing dependencies:** none. Note: the daemon was also running unrelated containers from another project during research; compose project names must not collide (compose derives the project name from the directory, so `Chat` is fine). All containers, networks and volumes I created (names starting `gsd-`) were removed.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Backend | pytest 9.2.0 + pytest-asyncio 1.5.0 (`asyncio_mode="auto"`, session loop scope, per templates.md tool config) + testcontainers 4.15.0 on `postgres:18-alpine` |
| Frontend | vitest 5.1.2 + @testing-library/react 16.3.3 + jsdom (form validation only) |
| Config | `backend/pyproject.toml`, `frontend/vite.config.ts` (Wave 0) |
| Quick run | `cd backend && uv run pytest -x -q` (needs Docker) ; `cd frontend && npx vitest run` |
| Static | `uv run ruff check . && uv run mypy app` ; `npx tsc -b && npx biome check .` |
| Phase gate | `docker compose down -v && docker compose up --build -d` then `python3 scripts/smoke.py` plus the manual browser checks below |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DEPL-01 | clean clone, no `.env`, stack healthy, sign-in page served | smoke | `docker compose up -d --wait` then `curl -fs localhost:8080/login` | Wave 0 |
| DEPL-03 | reset mail arrives in Mailpit; SMTP env switch | smoke + unit (patch client) | `python3 scripts/smoke.py` ; `pytest tests/test_services/test_mail_client.py` | Wave 0 |
| AUTH-01/02/03 | register; case-insensitive duplicates; username charset/length; reserved names; `.test`/`.local` emails | schema + api + repository | `pytest tests/test_schemas/test_user.py tests/test_api/test_auth.py -x` | Wave 0 |
| AUTH-03 immutability | no endpoint/schema field changes username | api | `pytest tests/test_api/test_users.py -x` | Wave 0 |
| AUTH-04 | sign in; unknown email and wrong password give the same 401 | api | `pytest tests/test_api/test_auth.py::test_login -x` | Wave 0 |
| AUTH-05 | `Set-Cookie` has `Max-Age` for keep=true, none for false; row `expires_at` 30 d / 24 h | api | `pytest tests/test_api/test_auth.py -k cookie -x` | Wave 0 |
| AUTH-06 | sign out removes only the current row | api | `pytest tests/test_api/test_auth.py -k logout -x` | Wave 0 |
| AUTH-07 | single use, 1 h expiry, expired/used = 404, concurrent confirm | service + api | `pytest tests/test_services/test_auth.py -k reset -x` | Wave 0 |
| AUTH-08 | change needs current password; other sessions survive | service + api | `pytest tests/test_api/test_users.py -k password -x` | Wave 0 |
| AUTH-09 | stored value is `$argon2id$...`, never the password | repository/service | `pytest tests/test_services/test_auth.py -k hash -x` | Wave 0 |
| AUTH-12 | 6th failure = 429 + `Retry-After`; success clears; reset request limit; limiter unit with patched `time.monotonic` | unit + api | `pytest tests/test_core/test_rate_limit.py tests/test_api/test_auth.py -k limit -x` | Wave 0 |
| SESS-01 | list only own, active rows; exactly one `is_current`; label + IP | api | `pytest tests/test_api/test_sessions.py -x` | Wave 0 |
| SESS-03 | no write on a plain request; fixed expiry; expired row = 401 | service/api | `pytest tests/test_services/test_session.py -x` | Wave 0 |
| SESS-04 | reset deletes all user sessions; change keeps them | service | `pytest tests/test_services/test_auth.py -k sessions -x` | Wave 0 |
| UI-01 | labels and fields per wireframe; confirm-password mismatch blocked; username lowercased while typing | component | `npx vitest run` | Wave 0 |

Per K020, each test must fail when its behaviour breaks: mutate (for example drop the stand-in swap in the `Email` type, remove `max_age`, remove the `DELETE` of sessions in reset) and see it go red before trusting it.

### Sampling Rate
- Per task commit: the task's own test file plus `ruff` and `mypy` / `tsc`.
- Per wave merge: full backend and frontend suites.
- Phase gate: clean-clone compose run, smoke script green, manual browser checks, then `/gsd-verify-work`.

### Manual checks (browser, cannot be automated cheaply)
1. Keep-me-signed-in checked: close and reopen the browser, still signed in. Unchecked: closed browser ends it (use a browser without session restore, D-03).
2. Reset link opened from `/mailpit/` works once; opening it a second time shows the invalid/expired message.
3. Two browsers signed in; sign out in one leaves the other; the Sessions screen marks the right row current.
4. Grep rendered pages for every label in the Pattern 9 list.

### Wave 0 Gaps
- [ ] `backend/pyproject.toml`, `uv.lock`, `tests/conftest.py` (savepoint `db` fixture, `client`, `user` fixtures, limiter reset), `__init__.py` in every package and test dir
- [ ] `frontend/package.json` + lockfile, vitest config, `src/test-setup.ts`
- [ ] `scripts/smoke.py`
- [ ] Framework install: `uv sync`, `npm ci`

## Security Domain

ASVS level 1, enforcement on (`.planning/config.json`: `security_enforcement: true`, `security_asvs_level: 1`, `security_block_on: "high"`).

### Applicable ASVS Categories
| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Argon2id via pwdlib; min 8 chars, max 128; generic failure message; dummy-hash timing equalisation; failure rate limit; reset by single-use hashed expiring token |
| V3 Session Management | yes | Opaque 256-bit random token, SHA-256 at rest, HttpOnly + SameSite=Lax, fresh token every sign-in, server-side revocation, fixed expiry, all sessions dropped on reset |
| V4 Access Control | yes | Every route behind `current_user` except register/login/reset/health; Sessions list filtered by the session's own `user_id` (no id from the client) |
| V5 Input Validation | yes | Pydantic schemas on every body; DB CHECK and unique constraints as backstop |
| V6 Cryptography | yes | `secrets`, `hashlib.sha256`, Argon2id; never hand-rolled |
| V7 Error handling and logging | yes | Never log passwords, tokens or reset links; the reset link travels in the fragment so nginx logs never hold it |
| V13 API | yes | JSON-only bodies and SameSite=Lax cookie; no CORS middleware, one origin |

### Known Threat Patterns
| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Credential stuffing / brute force | Spoofing | (IP, email) failure limiter, Argon2 cost |
| Account enumeration via login or reset | Information disclosure | generic messages, dummy hash, background mail, limiter keyed on the string not on existence; registration necessarily discloses email existence (AUTH-02) |
| Forged `X-Forwarded-For` | Spoofing / Repudiation | nginx overwrite, backend not published |
| Session fixation / theft | Spoofing | new token per sign-in, HttpOnly, hashed at rest |
| CSRF on state-changing routes | Tampering | SameSite=Lax; JSON bodies; no cross-origin CORS [ASSUMED: FastAPI rejects non-JSON content types for JSON bodies] |
| Reset-token leak or replay | Information disclosure | fragment link, SHA-256 at rest, single-use `DELETE ... RETURNING`, 1 h expiry, sessions dropped |
| Username spoofing of privileged names | Spoofing | reserved-name list |
| SQL injection | Tampering | SQLAlchemy bound parameters; no f-string SQL |
| Oversized password body | DoS | `max_length=128` before hashing |

## Sources

### Primary (HIGH confidence, executed or opened this session)
- Probes: `email-validator 2.4.0` / `pydantic 2.14.4` special-use behaviour, the module patch (works, rejected as process-wide) and the scoped stand-in type (re-run 2026-11-27); `pwdlib`, `ua-parser`, `aiosmtplib`, `Starlette set_cookie` signatures and behaviour; `pydantic-settings env_ignore_empty`; uvicorn `--proxy-headers` XFF handling; SQLAlchemy 2.1.9 + psycopg 3.3.9 prototype on `postgres:18-alpine` (DB-side expiry, CHECK/unique constraint names); Mailpit v1.34.0 SMTP + API + `MP_WEBROOT`; nginx 1.30.8 proxy/SPA/WebSocket; Postgres 18 volume path; Docker Compose nested-default interpolation; Vite 8 / React 19 / Router 8 / Tailwind 4 / TS 5.9.3 build; openapi-typescript generation.
- Registries: `uv pip install` of the pinned backend set (43 packages), `npm view` for 17 frontend packages (engines and peers), `docker manifest inspect` for six images, `gsd-tools query package-legitimacy check` for 35 packages.
- Repo files read in full: `01-CONTEXT.md`, `REQUIREMENTS.md`, `STATE.md`, `ROADMAP.md` (Phase 1), `PROJECT.md` Key Decisions, `AGENTS.md`, `.claude/CLAUDE.md`, `.claude/rules/fastapi-service-architecture.md`, `.claude/skills/building-fastapi-services/SKILL.md` and `templates.md`, `.planning/reference/requirements-v4.txt` (§2.1, §2.2.4, Appendix B), project research `PITFALLS.md` (1, 15, 20, 21, 29), `ARCHITECTURE.md` (Pattern 7, cross-cutting decisions), `FEATURES.md` (A, H), `SUMMARY.md` (Phase 1).
### Secondary (MEDIUM)
- Project research documents where unchanged by probes (cited, not re-verified).
### Tertiary (LOW)
- None relied on. Context7 and web providers are disabled in `.planning/config.json` and were not used.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH, installed and built this session; package names ASSUMED per provenance rule, seam verdicts SUS for recency
- Architecture: HIGH for compose, nginx, session table, email handling (probed); MEDIUM for frontend flow (discretion)
- Pitfalls: HIGH for the five probed ones, MEDIUM for the rest

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (pins are weeks old; re-run `uv lock`/`npm install` resolution if the plan slips)
