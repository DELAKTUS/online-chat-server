---
phase: 09-jabber-client-access
plan: 03
subsystem: infra
tags: [xmpp, slixmpp, starttls, docker-compose, smoke]
requires:
  - phase: 09-jabber-client-access
    provides: "ejabberd for a.chat.test with extauth against the web password and a per-install certificate on ejabberd-data (plans 01, 02)"
provides:
  - "xmpp/client package chat-xmpp-client pinning slixmpp 1.17.0 with its own committed uv.lock and image"
  - "chat_xmpp.client shared module: env settings, AuthRefused, Session (raw stanza capture, wait, close), connect_session with pinned TLS"
  - "chat_xmpp.smoke criterion 1 checks and the expect/require/Browser helpers later plans extend"
  - "xmpp-smoke compose service under the tools profile, run with docker compose run --rm xmpp-smoke"
affects: [09-04, 09-05, 09-06, 09-07, 09-08, 09-10]
actuals:
  tokens: 5960
  tasks: 3
  commits: 2
plan_head_before: 64b1bc39a1ab2d585fb6762a66ffce4ee43bc059
plan_head_after: a9752844412d0d632f5a30a9cae590f44be77a72
tech-stack:
  added: [slixmpp 1.17.0 (with aiodns, pyasn1, pyasn1-modules and their dependencies, all from the lock)]
  patterns:
    - "own pyproject and uv.lock per image, uv sync --locked at build"
    - "TLS pinned to the per-install server.crt read from a read-only volume, hostname checks on"
    - "every stanza captured by raw Callback handlers so negative checks cannot false-pass"
key-files:
  created:
    - xmpp/client/pyproject.toml
    - xmpp/client/uv.lock
    - xmpp/client/Dockerfile
    - xmpp/client/chat_xmpp/__init__.py
    - xmpp/client/chat_xmpp/client.py
    - xmpp/client/chat_xmpp/smoke.py
  modified:
    - docker-compose.yml
key-decisions:
  - "Mechanisms are read from client.plugin[\"feature_mechanisms\"].mech_list, which exists in 1.17.0 and holds the set from the post-STARTTLS stream features; no raw handler needed"
  - "A refused login closes the session through Session.close() after failed_auth, then raises AuthRefused"
requirements-completed: [XMPP-01, XMPP-10]
duration: 3min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "docker compose run --rm xmpp-smoke builds a locked slixmpp 1.17.0 image and runs the smoke against the running stack; it is not started by docker compose up"
    requirement: XMPP-10
    verification:
      - kind: integration
        ref: "docker compose build xmpp-smoke; python -c importlib.metadata.version('slixmpp') == '1.17.0'; docker compose ps --services --status running omits xmpp-smoke"
        status: pass
    human_judgment: false
  - id: D2
    description: "Over STARTTLS with the certificate pinned and hostname checked, a wrong password and an unknown username are refused and the web password starts a session"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: wrong password refused, unknown username refused, web password accepted over STARTTLS"
        status: pass
    human_judgment: false
  - id: D3
    description: "The SASL mechanisms advertised after STARTTLS are exactly PLAIN"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: only PLAIN is offered after STARTTLS"
        status: pass
    human_judgment: false
  - id: D4
    description: "After a web password change the old password is refused and the new one accepted on the next Jabber login"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "docker compose run --rm xmpp-smoke: old password refused after the web change, new password accepted after the web change"
        status: pass
    human_judgment: false
  - id: D5
    description: "The smoke never disables certificate verification"
    verification:
      - kind: other
        ref: "grep -Ec 'CERT_NONE|check_hostname *= *False' xmpp/client/chat_xmpp/client.py returns 0"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 03: slixmpp smoke client Summary

**A locked slixmpp 1.17.0 image whose smoke check logs in to ejabberd over pinned STARTTLS with a web-registered user, sees wrong and unknown logins refused, only PLAIN offered, and the old password die the moment the web password changes.**

## Performance

- **Duration:** 3 min (after the Task 1 approval, given by the user in the orchestrator session)
- **Completed:** 2026-11-29T11:54:09Z
- **Tasks:** 3 (1 human checkpoint, 2 auto)
- **Files modified:** 7

## Accomplishments

- `xmpp/client/` is its own package with a committed `uv.lock`; the image builds with `uv sync --locked` from `python:3.13-slim-trixie` and the installed slixmpp is 1.17.0.
- `connect_session` trusts only `/xmpp-data/tls/server.crt` (volume mounted read-only), keeps hostname checking on and forbids direct TLS and plaintext.
- The smoke prints one `ok` line per check, exits non-zero at the first `FAIL`, and passes against the running stack.
- `xmpp-smoke` is behind the `tools` profile; `docker compose up -d --wait` leaves it out (running services: backend, db, ejabberd, mailpit, web).

## Package legitimacy checkpoint (Task 1)

RESEARCH flagged slixmpp 1.17.0 as SUS. The orchestrator presented the facts to the user, read from the PyPI JSON API: slixmpp 1.17.0, uploaded 2026-07-08, license MIT, authors Florent Le Coz, Mathieu Pasquet, Emmanuel Gil Peyrot and Maxime Buquet (the poezio maintainers), not yanked, wheels for cp313 on manylinux and musllinux for x86_64 and aarch64, no source link in the PyPI metadata, runtime requirements aiodns, pyasn1 and pyasn1-modules. The user answered "approved" on 2026-11-29T11:51:05Z in the orchestrator session. `uv lock` ran only after that. The lock resolved 8 packages: slixmpp, aiodns, pyasn1, pyasn1-modules, pycares, cffi, pycparser and the project itself.

## Task Commits

1. **Task 1: Confirm the slixmpp 1.17.0 package** - no commit (human checkpoint, approved)
2. **Task 2: slixmpp package, locked image and shared connect module** - `24f0ecf` (feat)
3. **Task 3: criterion 1 smoke** - `a975284` (feat)

**Plan metadata:** recorded in the docs commits that follow this summary.

## K020 proof

Each mutation was applied to `xmpp/ejabberd/ejabberd.yml`, the ejabberd image rebuilt with `docker compose up -d --build --wait ejabberd`, the smoke run, then the file restored with `git checkout -- xmpp/ejabberd/ejabberd.yml` and the image rebuilt.

| Mutation | Result |
|----------|--------|
| `disable_sasl_mechanisms` line removed | `FAIL only PLAIN is offered after STARTTLS: ['PLAIN', 'X-OAUTH2']`, exit 1 |
| `auth_use_cache: true` instead of false | `FAIL old password refused after the web change: login accepted`, exit 1 |
| restored | all 10 ok lines, `XMPP SMOKE OK`, exit 0 |

## Files Created/Modified

- `xmpp/client/pyproject.toml` - chat-xmpp-client, `slixmpp==1.17.0`, Python 3.13
- `xmpp/client/uv.lock` - locked resolution of slixmpp and its dependencies
- `xmpp/client/Dockerfile` - backend/Dockerfile pattern, CMD runs `chat_xmpp.smoke`
- `xmpp/client/chat_xmpp/client.py` - settings, AuthRefused, Session, connect_session (reused by the Phase 10 load test)
- `xmpp/client/chat_xmpp/smoke.py` - criterion 1 checks
- `docker-compose.yml` - `xmpp-smoke` service, profile `tools`, `ejabberd-data:/xmpp-data:ro`

## Decisions Made

- Mechanisms come from `client.plugin["feature_mechanisms"].mech_list`: the attribute exists in slixmpp 1.17.0 and is set from the stream features after STARTTLS, so the raw-handler fallback was not needed.
- Plan-level checks use `ruff check` and `ruff format --check` from the backend toolchain; both pass on `xmpp/client`.

## Deviations from Plan

### Auto-fixed Issues

**1. [K010 - duplicated helpers, planned] Browser, expect and require copied from scripts/smoke.py**
- **Found during:** Task 3
- **Issue:** the smoke runs in its own image and cannot import `scripts/smoke.py`.
- **Fix:** copied the three helpers; `Browser.call` drops the unused per-request headers argument. Two small async helpers (`refused`, `accepted`) wrap `connect_session` for the four repeated login checks.
- **Files modified:** xmpp/client/chat_xmpp/smoke.py
- **Committed in:** a975284

**2. [Acceptance criterion mismatch] `grep -c 'name = "slixmpp"' xmpp/client/uv.lock` returns 3, plan expects 1**
- **Found during:** Task 2
- **Issue:** the pattern also matches the dependency reference under `chat-xmpp-client` and the `requires-dist` line. The lock holds exactly one package entry: `grep -c '^name = "slixmpp"$'` returns 1.
- **Fix:** none needed in the code; the intent (one locked slixmpp, version 1.17.0) is met.

**3. [Plan-mandated unused name] `NEGATIVE_WAIT_SECONDS` has no user in this plan**
- **Issue:** the plan and its acceptance criteria require the constant for plans 04 to 07.
- **Fix:** kept as specified.

---

**Total deviations:** 3 (1 K010 duplication, 2 notes on the plan text). **Impact:** none on behavior.

## Issues Encountered

- slixmpp prints `No appropriate login method.` to stderr on each refused login and two `Task was destroyed but it is pending` warnings at interpreter exit; neither changes the exit code or the check results. A second `disconnect()` and a wait on `client.disconnected` after `failed_auth` were tried and did not remove the warnings, so the simpler `Session.close()` stays.
- The sign-up limiter holds 20 registrations per 900 s; this plan ran the smoke 7 times (three while building it, two mutation runs, restore, final), one registration each.

## Authentication Gates

None. The package checkpoint is a human-verify gate, resolved by the orchestrator before this agent resumed.

## Known Stubs

None.

## Threat Flags

None. The smoke container publishes no port and mounts only the certificate volume, read-only.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plans 04 to 07 can import `chat_xmpp.client` and add checks to `chat_xmpp.smoke`; `docker compose run --rm xmpp-smoke` rebuilds the image from the committed lock.

## Self-Check: PASSED

- FOUND: xmpp/client/pyproject.toml, uv.lock, Dockerfile, chat_xmpp/__init__.py, client.py, smoke.py; docker-compose.yml service xmpp-smoke
- FOUND commits: 24f0ecf, a975284 (ancestors of HEAD)
- Smoke exit 0 on the restored stack; ruff check and ruff format --check clean
