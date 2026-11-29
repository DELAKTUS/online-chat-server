---
phase: "9"
slug: "jabber-client-access"
# status lifecycle: draft (seeded by plan-phase) → validated (set by validate-phase §6)
# audit-milestone §5.5 distinguishes NOT-VALIDATED (draft) from PARTIAL (validated + nyquist_compliant: false) (#2117)
status: draft
nyquist_compliant: true
wave_0_complete: true
created: "2026-11-29"
---

# Phase 9 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (backend, real postgres:18-alpine); slixmpp 1.17.0 smoke (`xmpp/client/chat_xmpp/smoke.py`) against the running compose stack |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`); `xmpp/client/pyproject.toml` (smoke image); `docker-compose.yml` (`xmpp-smoke` under profile `tools`) |
| **Quick run command** | `uv --directory backend run pytest -x -q <touched test files> && uv --directory backend run ruff check . && uv --directory backend run mypy app` |
| **Full suite command** | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app`, then `docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` |
| **Estimated runtime** | quick runs ~5-20 s (one Postgres container per session); backend full suite ~1-2 min; compose build plus smoke several minutes on first build, ~1 min after |

---

## Sampling Rate

- **After every task commit:** the task's own automated command (backend quick run plus ruff and mypy; ejabberd and smoke tasks rebuild the stack and run `docker compose run --rm xmpp-smoke`)
- **After every plan wave:** the backend full suite and the smoke
- **Before `/gsd-verify-work`:** plan 10's phase gate green and its human check done
- **Max feedback latency:** ~20 s for a backend quick run; compose tasks are bounded by the image build
- **Smoke reruns:** each run registers two users; the sign-up limiter allows 20 per 900 s per IP and lives in backend memory, so after many reruns restart the backend (`docker compose restart backend`)

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 9-01-01 | 01 | 1 | XMPP-01 | T-09-01, T-09-03, T-09-05 | secret required before any lookup; unknown user hashes DUMMY_HASH; route outside /api and the public schema | API | `uv --directory backend run pytest -x -q tests/test_api/test_xmpp_auth.py tests/test_openapi.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_xmpp_auth.py created in this task | ⬜ pending |
| 9-01-02 | 01 | 1 | XMPP-01 | T-09-02, T-09-06 | per-username Jabber limit; 503 refunded; setpass/tryregister 422 | API | `uv --directory backend run pytest -x -q tests/test_api/test_xmpp_auth.py tests/test_api/test_auth.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 9-02-01 | 02 | 2 | XMPP-01, XMPP-10 | T-09-08, T-09-10 | ejabberd checks the web password through extauth; STARTTLS cert per install; every D-30 module, listener and option absent (comment-filtered gate) | compose e2e | `docker compose up -d --build --wait && U="xt$(date +%s)" && curl -fsS -o /dev/null -X POST -H 'Content-Type: application/json' -d "{\"email\":\"$U@chat.local\",\"username\":\"$U\",\"password\":\"tracer-pass-1\"}" "http://localhost:${WEB_PORT:-8080}/api/v1/auth/register" && docker compose exec -T ejabberd ejabberdctl check_password "$U" a.chat.test tracer-pass-1 && ! docker comp … (see plan)` | ❌ xmpp/ejabberd/* created in this task | ⬜ pending |
| 9-02-02 | 02 | 2 | XMPP-10 | T-09-07, T-09-09, T-09-11, T-09-12 | only 5222 published; admin API refuses register (403); cert persists; web runs without ejabberd; s2s_access none and no s2s listener (config gates) | compose probe | `docker compose up -d --wait && test -n "$(docker compose port ejabberd 5222)" && test -z "$(docker compose port ejabberd 5281 2>/dev/null)" && test -z "$(docker compose port ejabberd 5269 2>/dev/null)" && before="$(docker compose exec -T ejabberd openssl x509 -in /opt/ejabberd/database/tls/server.crt -noout -fingerprint -sha256)" && docker compose up -d --force-recreate --wait  … (see plan)` | ✅ | ⬜ pending |
| 9-03-01 | 03 | 3 | XMPP-10 | T-09-SC | slixmpp identity confirmed by the user before install | checkpoint | `checkpoint: user answers "approved"` | n/a (checkpoint) | ⬜ pending |
| 9-03-02 | 03 | 3 | XMPP-10 | T-09-14, T-09-15 | pinned server.crt, hostname checks on, volume read-only | image build | `docker compose build xmpp-smoke && docker compose run --rm --no-deps xmpp-smoke python -c "import importlib.metadata, chat_xmpp.client as c; assert importlib.metadata.version('slixmpp') == '1.17.0'; assert c.XMPP_CA_FILE == '/xmpp-data/tls/server.crt'" && uv --directory backend run ruff check ../xmpp/client` | ❌ xmpp/client/* created in this task | ⬜ pending |
| 9-03-03 | 03 | 3 | XMPP-01 | T-09-14, T-09-34 | wrong and unknown logins refused; PLAIN only after STARTTLS; old password refused and new one accepted after a web password change (no credential cache) | smoke | `docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke && uv --directory backend run ruff check ../xmpp/client` | ❌ smoke.py created in this task | ⬜ pending |
| 9-04-01 | 04 | 4 | XMPP-04, XMPP-10 | T-09-17, T-09-18 | module compiles with warnings_as_errors and loads | compose + smoke | `docker compose up -d --build --wait && docker compose exec -T ejabberd test -f /opt/ejabberd-26.09/lib/ejabberd-26.9.0/ebin/mod_local_friends_only.beam && docker compose run --rm --build xmpp-smoke` | ❌ module created in this task | ⬜ pending |
| 9-04-02 | 04 | 4 | XMPP-04 | T-09-17..T-09-21 | no stranger stanza of any kind reaches a local user, online or offline; a client roster set is refused with not-allowed (D-11); switch off makes the smoke fail (K020) | smoke | `docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke && uv --directory backend run ruff check ../xmpp/client` | ✅ | ⬜ pending |
| 9-05-01 | 05 | 5 | XMPP-02 | T-09-SC | httpx identity confirmed by the user before promotion | checkpoint | `checkpoint: user answers "approved"` | n/a (checkpoint) | ⬜ pending |
| 9-05-02 | 05 | 5 | XMPP-02, XMPP-04 | T-09-24, T-09-25 | request shapes; non-200 and transport errors raise XmppUnavailable; no test reaches ejabberd; XMPP_API_ENABLED=false sends nothing, default true, absent from compose | unit (patched HTTP) | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_client.py tests/test_services/test_mail_client.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && uv --directory backend lock --check` | ❌ test_xmpp_client.py created in this task | ⬜ pending |
| 9-05-03 | 05 | 5 | XMPP-02 | T-09-23, T-09-24 | roster pair only after a committed accept; friends chat, see presence, offline delivery; unsubscribe cannot unpick; roster write for never-logged-in users probed once (SUMMARY, D-11) | service + smoke | `uv --directory backend run pytest -x -q tests/test_services/test_friend_request.py tests/test_api/test_friend_requests.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` | ✅ | ⬜ pending |
| 9-06-01 | 06 | 6 | XMPP-04 | T-09-26 | unfriend deletes both roster items after commit | service | `uv --directory backend run pytest -x -q tests/test_services/test_friendship.py tests/test_api/test_friends.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 9-06-02 | 06 | 6 | XMPP-04 | T-09-26..T-09-28 | ban deletes both items on every ban; nothing passes either way; forged errors dropped | service + smoke | `uv --directory backend run pytest -x -q tests/test_services/test_user_ban.py tests/test_api/test_user_bans.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` | ✅ | ⬜ pending |
| 9-07-01 | 07 | 7 | XMPP-03 | T-09-30..T-09-32 | MUC only for public rooms; real JIDs; clients cannot create rooms; MUC join adds no web member | service + smoke | `uv --directory backend run pytest -x -q tests/test_services/test_room.py tests/test_api/test_rooms.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` | ✅ | ⬜ pending |
| 9-07-02 | 07 | 7 | XMPP-03 | T-09-29, T-09-30 | rename/description/visibility/delete keep the MUC in step; outcasts restored on private-to-public | service + smoke | `uv --directory backend run pytest -x -q tests/test_services/test_room.py tests/test_api/test_room_settings.py tests/test_api/test_room_delete.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` | ✅ | ⬜ pending |
| 9-07-03 | 07 | 7 | XMPP-03 | T-09-29, T-09-33 | room ban makes an outcast; rejoin refused; mediated invitations refused | service + smoke | `uv --directory backend run pytest -x -q tests/test_services/test_room_moderation.py tests/test_api/test_room_moderation.py tests/test_api/test_room_bans.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && docker compose run --rm --build xmpp-smoke` | ❌ test_services/test_room_moderation.py created in this task | ⬜ pending |
| 9-08-01 | 08 | 6 | XMPP-01 | T-09-34 | reset kicks Jabber sessions; change, sign out, session logout do not | API | `uv --directory backend run pytest -x -q tests/test_api/test_xmpp_sessions.py tests/test_api/test_password_reset.py tests/test_api/test_sessions.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_xmpp_sessions.py created in this task | ⬜ pending |
| 9-08-02 | 08 | 6 | XMPP-01 | T-09-35, T-09-36 | deletion unregisters and removes reverse roster items; unregister only from deletion | API | `uv --directory backend run pytest -x -q tests/test_api/test_xmpp_sessions.py tests/test_services/test_account_deletion.py tests/test_api/test_users.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && test "$(grep -rl 'xmpp_client.unregister' backend/app \| wc -l \| tr -d ' ')" = 1` | ✅ (Phase 8 test_account_deletion.py) | ⬜ pending |
| 9-09-01 | 09 | 8 | XMPP-04 | T-09-38, T-09-39 | rosters reconciled to policy pairs; other domains untouched | service (real DB) | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_sync.py tests/test_policy.py tests/test_repositories/test_friendship.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ❌ test_xmpp_sync.py created in this task | ⬜ pending |
| 9-09-02 | 09 | 8 | XMPP-03 | T-09-38, T-09-39 | MUCs, titles and outcasts reconciled; non-room-<digits> rooms untouched; room answers in the tests built from the probed live JSON | service | `uv --directory backend run pytest -x -q tests/test_services/test_xmpp_sync.py && uv --directory backend run ruff check . && uv --directory backend run mypy app` | ✅ | ⬜ pending |
| 9-09-03 | 09 | 8 | XMPP-03, XMPP-04 | T-09-38, T-09-40 | reconcile task never blocks startup, retries, repairs a deleted item after restart; the accept wrote the item for users who never logged in over XMPP (D-11) | lifespan + live | `uv --directory backend run pytest -x -q tests/test_core/test_lifespan.py tests/test_services/test_xmpp_sync.py && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && T="r$(date +%s)" && B="http://localhost:${WEB_PORT:-8080}/api/v1" && J='Content-Type: application/json' && D="$(mktemp -d)" && for s in a b; do c … (see plan)` | ✅ | ⬜ pending |
| 9-10-01 | 10 | 9 | XMPP-01..04, XMPP-10 | T-09-43 | README documents lockout and which events end Jabber sessions; each label checked inside its own section; capacity run command carries -e XMPP_API_ENABLED=false | doc grep | `for c in 'ports\|XMPP_PORT' 'jabber\|@a.chat.test' 'jabber\|conference.a.chat.test' 'jabber\|127.0.0.1 a.chat.test conference.a.chat.test' 'jabber\|Gajim' 'jabber\|Profanity' 'jabber\|demo-pass' 'jabber\|docker compose ps' 'jabber\|docker compose run --rm xmpp-smoke' 'capacity check\|-e XMPP_API_ENABLED=false' 'interpretations a … (see plan)` | ❌ README Jabber section added in this task | ⬜ pending |
| 9-10-02 | 10 | 9 | XMPP-01..04, XMPP-10 | — | phase gate: full backend suite, healthy ejabberd, smoke; one capacity run with CAPACITY PASS and no Post-commit step failed line (SUMMARY) | suite + compose | `uv --directory backend run pytest -x -q && uv --directory backend run ruff check . && uv --directory backend run mypy app && docker compose up -d --build --wait && test "$(docker compose ps --format '{{.Health}}' ejabberd)" = healthy && docker compose run --rm --build xmpp-smoke` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers the backend (pytest, testcontainers, conftest fixtures). Every new test file and the smoke package are created by the task that first needs them, listed in the File Exists column:

- [x] `backend/tests/test_api/test_xmpp_auth.py` — plan 01 task 1 (XMPP-01)
- [x] `xmpp/client/` package, `uv.lock`, image and `xmpp-smoke` service — plan 03 task 2 (XMPP-10), after the slixmpp checkpoint
- [x] `xmpp/client/chat_xmpp/smoke.py` — plan 03 task 3 (XMPP-01), extended by plans 04 to 07
- [x] `backend/tests/test_services/test_xmpp_client.py` and the autouse `xmpp_calls` fixture — plan 05 task 2, after the httpx checkpoint
- [x] `backend/tests/test_services/test_room_moderation.py` — plan 07 task 3 (XMPP-03)
- [x] `backend/tests/test_api/test_xmpp_sessions.py` — plan 08 task 1 (XMPP-01)
- [x] `backend/tests/test_services/test_xmpp_sync.py` — plan 09 task 1 (XMPP-03, XMPP-04)
- [x] conftest: `fresh_login_limiter` resets `xmpp_limiter` (plan 01 task 2); `test_lifespan.py` stubs the reconcile (plan 09 task 3)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| A real desktop Jabber client logs in with web credentials, is refused with a wrong password, chats with a friend and joins a public room | XMPP-01, XMPP-02, XMPP-03 | D-34 keeps one manual login with a real client as UAT; client certificate prompts differ per client (RESEARCH A11) | Plan 10 task 2 human-check steps 1-4, following the README Jabber section in Gajim or Profanity |
| The user confirms that XMPP-03 is met by joining the mirrored MUC without web history inside it | XMPP-03 | D-25 is a reading the user confirms at phase verification | Plan 10 task 2 human-check step 5 |
| The six Jabber lines under Interpretations and known limits state the decided meaning, polarity included (D-04, D-12, D-13, D-14, D-16, D-17, D-25, D-30, D-31) | XMPP-01, XMPP-02, XMPP-03, XMPP-04 | A label grep cannot tell a reversed statement; a person reads each line | Plan 10 task 2 human-check step 6 |
| Package identity of slixmpp 1.17.0 and httpx 0.29.0 | XMPP-10, XMPP-02 | Package legitimacy gate: SUS verdicts need a human (RESEARCH audit) | Plan 03 task 1 and plan 05 task 1 checkpoints |

---

## Validation Sign-Off

- [x] All tasks have automated verify or Wave 0 dependencies (the two package checkpoints carry the MISSING sentinel by design)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 20 s for backend quick runs
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
