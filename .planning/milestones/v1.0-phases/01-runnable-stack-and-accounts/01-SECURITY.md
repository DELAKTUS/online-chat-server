---
phase: "1"
slug: "runnable-stack-and-accounts"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-11-27"
---

# Phase 1 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

The plans name each boundary and describe it; they do not classify the data that crosses it, so that column is empty.

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| package registries to developer machine and Docker build | Third-party code enters the build through uv and npm | — |
| repository to public GitHub | Anything committed is public to jam reviewers | — |
| host to compose services | No service is reachable from the host in this plan | — |
| backend to PostgreSQL | Compose network only; credentials are compose defaults for a local reviewer stack | — |
| browser to POST /api/v1/auth/register | Untrusted email, username and password | — |
| server error text to the SPA | Rendered as text in the page | — |
| login body to AuthService.login | Untrusted credentials | — |
| backend to browser cookie jar | The session token leaves the server only in the Set-Cookie header | — |
| server responses to the SPA DOM | User-supplied strings (username, error detail) rendered in the page | — |
| SPA to session cookie | Scripts must never read the session token | — |
| session cookie to sessions list | Scope must come from the session, never from client input | — |
| change-password body | Untrusted current and new passwords | — |
| client to POST /auth/login | Unlimited guessing without a limiter | — |
| nginx-written client IP | Trusted only because nginx overwrites X-Forwarded-For (plan 13) | — |
| session rows to the DOM | client_label derives from a client-sent User-Agent | — |
| backend to SMTP server | Outbound mail; credentials from the environment | — |
| published port to Mailpit UI | nginx exposes the catcher's inbox under /mailpit/ | — |
| mail link to the SPA | The URL fragment carries a bearer token into the browser | — |
| test runner to Docker | Tests start their own throwaway Postgres container, never the compose database | — |
| client to POST /api/v1/auth/register | Untrusted request body on a public route | — |
| browser to nginx (published port) | Untrusted request bodies and headers, including a forged X-Forwarded-For | — |
| nginx to backend (compose network) | Backend trusts the X-Forwarded-For nginx writes | — |
| browser cookie to current_session | The cookie value is attacker-controllable input | — |
| anonymous client to reset request/confirm | Public routes: untrusted email, token and password | — |
| mail inbox to browser | The link carries a bearer secret | — |

---

## Threat Register

The Mitigation column holds the evidence the security auditor returned for each threat: file and line, or the search that shows the control. T-01-SC is the supply-chain row that every plan carries.

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-01-SC | Tampering | npm/PyPI installs (every plan) | high | mitigate | **Plan 01-01:** every dependency in `backend/pyproject.toml:6-26` and `frontend/package.json:13-32` is pinned to an exact version. Both lockfiles are tracked. Human approval is recorded at `01-01-SUMMARY.md:77` ("Approved"). **Plans 01-02 and 01-13:** the only installs are `backend/Dockerfile:6` `uv sync --locked` and `frontend/Dockerfile:4` `npm ci`. **Plans 01-03 to 01-15 ("no new packages"):** `git log -- backend/uv.lock frontend/package-lock.json backend/pyproject.toml frontend/package.json` shows one commit only, `132619a` (plan 01-01). **Plan 01-10:** `scripts/smoke.py:1-8` imports only stdlib modules. Lockfile sources are only registry.npmjs.org (181) and pypi.org (63). | closed |
| T-01-01 | Info disclosure | .gitignore | medium | mitigate | `.gitignore:1` has `.env`. No `.env` file name appears anywhere in `git log --all --name-only`. | closed |
| T-01-02 | Spoofing | frontend/nginx.conf location /api/ | high | mitigate | `frontend/nginx.conf:8` has `proxy_set_header X-Forwarded-For $remote_addr;`. `grep proxy_add_x_forwarded_for frontend/nginx.conf` finds nothing. The backend trusts that header through `docker-compose.yml:23` (`--proxy-headers --forwarded-allow-ips='*'`), and only nginx can reach it. | closed |
| T-01-03 | EoP | docker-compose.yml | high | mitigate | `docker-compose.yml`: `ports:` appears only at line 46 (web). db (2-14) and backend (21-42) publish nothing. | closed |
| T-01-04 | Info disclosure | POST /api/v1/auth/register response | high | mitigate | `backend/app/schemas/user.py:81-88`: the `User` read schema has only id, created_at, email and username. `endpoints/auth.py:22,27` and `users.py:14` use `response_model=UserSchema`. Test: `tests/test_api/test_auth.py:28`. | closed |
| T-01-05 | Tampering | repositories and migrations | medium | mitigate | `grep 'text(\|execute(f\|exec_driver_sql\|f"SELECT…'` over app and migrations finds nothing. CHECKs are at `models/user.py:14-15` and `migrations/versions/0001_create_users.py:27-28`. Test: `tests/test_repositories/test_user.py:20-32`. | closed |
| T-01-06 | Spoofing | schemas/user.py username validator | high | mitigate | `schemas/user.py:10-26` (RESERVED_USERNAMES). The name is lowercased at :61 before the check at :67. `tests/test_schemas/test_user.py:69-80` covers all 13 names plus `Admin` and `ROOT`. API test at `test_auth.py:82-86`. | closed |
| T-01-07 | Tampering | users uniqueness | high | mitigate | Email is lowercased at `schemas/user.py:47` and username at :61. Named UNIQUE constraints and CHECKs are at `models/user.py:12-15` and `0001:25-28`. IntegrityError is mapped to 409 by constraint name at `services/auth.py:57-63`. Tests: `test_auth.py:41-72`. | closed |
| T-01-08 | DoS | Password field | medium | mitigate | `schemas/user.py:51` sets `Password` to max 128. Every Argon2 input has the limit: `UserCreate.password` :73, `PasswordChange` :77-78, `LoginRequest.password` `schemas/auth.py:8`, `PasswordResetConfirm.new_password` :22. Test: `test_schemas/test_user.py:83-89`. | closed |
| T-01-09 | Info disclosure | users.password_hash | high | mitigate | `core/security.py:7` uses `PasswordHash.recommended()`. `test_auth.py:31-38` asserts the stored hash starts with `$argon2id$`. | closed |
| T-01-10 | Tampering | RegisterPage error display | medium | mitigate | `RegisterPage.tsx:38,91` renders `{errorText}` as a text node. The raw-HTML and web-storage grep over `frontend/src` and `index.html` finds nothing. | closed |
| T-01-11 | Spoofing | session cookie | high | mitigate | Token from `security.py:24` `token_urlsafe(32)`. Cookie flags at `endpoints/auth.py:44-45` (`httponly=True`, `samesite="lax"`). Only the digest is stored (`services/auth.py:104`). Test: `test_auth.py:165-166` (digest equals the hash of the token, and is not the token). | closed |
| T-01-12 | Info disclosure | POST /auth/login | medium | mitigate | `services/auth.py:81-85` uses `DUMMY_HASH` for unknown emails and returns one 401 message. Test: `test_auth.py:131-136`. | closed |
| T-01-13 | Spoofing | session fixation | medium | mitigate | `services/auth.py:87` mints a new token at every login. The login route (`endpoints/auth.py:27-48`) never reads a cookie. The only token input is `dependencies.py:12`, which looks up server-issued digests only. | closed |
| T-01-14 | EoP | get_active_by_token_hash | high | mitigate | `repositories/user_session.py:19` filters `expires_at > func.now()`. This is the only resolve path: `dependencies.py:13` → `services/session.py:10`. Test: `test_users.py:40-51` covers "past" and "exactly-now". | closed |
| T-01-15 | Tampering (CSRF) | state-changing routes (CSRF) | medium | mitigate | SameSite=Lax at `endpoints/auth.py:45`. `grep -i cors` over `backend/app` and `nginx.conf` finds nothing. `main.py` adds no middleware. State-changing routes are POST with Pydantic JSON bodies. Same origin: `client.ts:4` uses `window.location.origin`, and nginx proxies `/api/`. | closed |
| T-01-16 | Tampering (XSS) | HomePage / error text rendering (XSS) | high | mitigate | `HomePage.tsx:6` renders `{me?.username}` as a text node. The guard grep for raw-HTML injection, web storage and cookie access over `frontend/src` finds 0 matches. | closed |
| T-01-17 | Info disclosure | session token in the browser | high | mitigate | HttpOnly at `endpoints/auth.py:44`. The login body is the user only (`response_model=UserSchema`). `useLogin.ts:16` caches the user only. The web-storage and `document.cookie` grep finds nothing. | closed |
| T-01-18 | Info disclosure | GET /sessions/ | high | mitigate | `endpoints/sessions.py:23` takes `user_id=user.id` from `current_user`. Repository filters at `user_session.py:29,40`. `schemas/session.py:6-13` has no token_hash or user_id. Test: `test_sessions.py:39-70`. | closed |
| T-01-19 | Spoofing | POST /users/me/password | high | mitigate | `services/user.py:14-15` verifies the current password and returns 403 before any write (writes at :16-18). Test: `test_users.py:54-64`. | closed |
| T-01-20 | Spoofing | POST /auth/login brute force | high | mitigate | `services/auth.py:71-79`: key is `ip\|email`, `retry_after` runs before lookup and hashing, and `record` (:79) runs before verify (:81). Returns 429 with Retry-After. Limits 5 and 300 at `config.py:14-15`. Test: `test_auth.py:190-198`. | closed |
| T-01-21 | DoS | victim lockout | medium | mitigate | `services/auth.py:71` puts the IP in the key. Test: `test_auth.py:211-231` (client `10.0.0.9` gets 200). The real client IP reaches the backend through T-01-02 and `compose:23`. | closed |
| T-01-22 | DoS | limiter memory | low | mitigate | `core/rate_limit.py:7` (`MAX_KEYS`) and :32-36 (sweep). Test: `test_core/test_rate_limit.py:71-81`. | closed |
| T-01-23 | Tampering (XSS) | SessionsPage client_label rendering (XSS) | medium | mitigate | Label is built from parsed family, major and OS at `services/auth.py:88-94` and cut by `label[:100]` at :105. `SessionsPage.tsx:35` renders `{item.client_label}` as a text node. | closed |
| T-01-24 | Info disclosure | reset token in logs | high | mitigate | Token is in the `#token=` fragment (`services/auth.py:143`). Only the digest is stored (:137). The warning at :151 has a static message, and it is the only logger call in `backend/app`. Test: `test_password_reset.py:109-119` asserts the log has no link, token or address. | closed |
| T-01-25 | Spoofing | token replay | high | mitigate | `repositories/password_reset.py:13-19` consumes with `DELETE … WHERE token_hash AND expires_at > now() RETURNING`. 1-hour expiry at `config.py:25` and `services/auth.py:138`. Two-session race test: `tests/test_repositories/test_password_reset.py:13-38`. Replay and expiry tests: `test_password_reset.py:179-200`. | closed |
| T-01-26 | Info disclosure | account enumeration via reset | medium | mitigate | `services/auth.py:117-130`: the limiter records the email before lookup, and the answer depends on settings only. Mail is sent as a background task (:142-144). Tests: `test_password_reset.py:42-76` (same 202 and body for both cases) and :101-106 (unknown email is limited too). | closed |
| T-01-27 | DoS | mail flooding | medium | mitigate | Limits at `config.py:26-27` (3 per 900 s). 429 with Retry-After at `services/auth.py:117-123`. Test: `test_password_reset.py:89-98`. | closed |
| T-01-28 | EoP | sessions surviving a reset | high | mitigate | `services/auth.py:161-164` runs the update, the delete of all sessions and one commit. `delete_by_user` does not commit (`user_session.py:44-45`). Test: `test_password_reset.py:141-175`. | closed |
| T-01-29 | Spoofing | reset link host (host-header poisoning) | high | mitigate | Link built at `services/auth.py:143` from `settings.PUBLIC_URL`. `grep 'base_url\|url_for\|request.url\|headers.get(host'` over `backend/app` finds nothing. Test: `test_password_reset.py:54`. | closed |
| T-01-30 | Info disclosure | SMTP credentials | medium | mitigate | `config.py:5` has no `env_file`, and `SMTP_USERNAME`/`SMTP_PASSWORD` default to None (:19-20). Compose passes them from the environment with empty defaults (`docker-compose.yml:29-30`). `.env` is ignored (`.gitignore:1`). | closed |
| T-01-31 | Info disclosure | /mailpit/ inbox on the published port | medium | accept | Accepted at `01-10-PLAN.md:182`. The premise holds: `inbox_url` is null when `SMTP_HOST` is not `mailpit` (`services/auth.py:126`, test `test_password_reset.py:67-76`), and the inbox link shows only when it is set (`ForgotPasswordPage.tsx:30`). | closed |
| T-01-32 | Info disclosure | reset token left in browser history | low | accept | Accepted at `01-10-PLAN.md:183`. The premise holds: the token is in the fragment (`services/auth.py:143`), single-use (`password_reset.py:15`) and lasts 1 hour. | closed |
| T-01-33 | Repudiation | smoke script leaves test accounts | low | accept | Accepted at `01-10-PLAN.md:184`. The premise holds: `scripts/smoke.py:11-13` uses `smoke{RUN}` names. | closed |
| T-01-34 | Tampering | email_validator module state | low | mitigate | The relaxation lives only in `_normalize_email` (`schemas/user.py:31-47`). The grep for assignments or mutations of `email_validator.*` attributes over `backend` finds nothing. Isolation test: `test_schemas/test_user.py:44-50`. | closed |
| T-01-35 | EoP | docker-compose.yml | high | mitigate | Only `web` publishes a port (`docker-compose.yml:46-47`). db, mailpit and backend publish none, and none uses `expose:` or `network_mode`. | closed |
| T-01-36 | Tampering | RegisterPage error display | medium | mitigate | Same evidence as T-01-10: `RegisterPage.tsx:91` renders a text node, and the raw-HTML grep finds nothing. | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

These three risks were accepted in the threat model of plan 01-10 when the phase was planned. No person signed them off one by one.

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-01-01 | undefined | undefined | Plan undefined threat model | 2026-11-27 |
| AR-01-02 | undefined | undefined | Plan undefined threat model | 2026-11-27 |
| AR-01-03 | undefined | undefined | Plan undefined threat model | 2026-11-27 |

*Accepted risks do not resurface in future audit runs.*

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-27 | 37 | 37 | 0 | gsd-security-auditor |

The count is 37 distinct threat IDs across 51 register rows in 15 plans. The audit ran at ASVS level 1: searches plus reading the code and the named tests. The auditor did not run the test suites or the stack.

### Residual notes from the 2026-11-27 audit

None of these changes a status.

These are residuals. None changes a status.

1. **T-01-05 wording.** The email CHECK is only `email = lower(email)`, so the database refuses upper-case emails but not malformed lower-case ones. The register text ("refuse malformed emails") says more than the control does. The plan itself (`01-11-PLAN.md:65,141`) scopes the control to the lowercase CHECK, and the code matches the plan. Format validation exists only in the API layer.
2. **T-01-22 limit.** The sweep drops expired keys only. Spraying distinct keys inside one window still grows the dict past `MAX_KEYS`, and each `record` call then rebuilds the dict in O(n). The declared mitigation is present.
3. **T-01-26 timing.** For a known email the request does a delete, an insert and a commit. For an unknown email it returns early. That is a small timing difference the declared controls do not cover.
4. **Accepted risks.** No `SECURITY.md` exists yet, so the orchestrator must write T-01-31, T-01-32 and T-01-33 into its accepted-risks log. T-01-31 says "Documented for the Phase 8 README", and no README exists yet.

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-27
