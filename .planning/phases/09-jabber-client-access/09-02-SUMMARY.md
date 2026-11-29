---
phase: 09-jabber-client-access
plan: 02
subsystem: infra
tags: [xmpp, ejabberd, extauth, docker-compose, starttls]
requires:
  - phase: 09-jabber-client-access
    provides: "POST /internal/xmpp/auth extauth route and XMPP_AUTH_SECRET setting (plan 01)"
provides:
  - "ejabberd 26.09.1 container for a.chat.test in the default compose stack, healthy on plain docker compose up"
  - "extauth script that checks every Jabber login against the web password store"
  - "first-start per-install self-signed certificate on the ejabberd-data volume (server.pem, server.crt)"
  - "admin API on 5281 reachable only inside the compose network, limited to an explicit command allow-list"
affects: [09-03, 09-04, 09-05, 09-06, 09-08, 09-10]
actuals:
  tokens: 1500
  tasks: 2
  commits: 1
plan_head_before: 0be7cfbae8a4876e31b94460bb5f6877269a84c6
plan_head_after: 6d96c988d11f0ae90cfb31e497f2c65e9ae7dddb
tech-stack:
  added: [ejabberd 26.09.1 image, python3 and openssl in the derived image]
  patterns:
    - "env-driven ejabberd config through EJABBERD_MACRO_* overrides of define_macro"
    - "config kept outside /opt/ejabberd so the image's anonymous volume cannot hide a rebuilt file"
key-files:
  created:
    - xmpp/ejabberd/Dockerfile
    - xmpp/ejabberd/ejabberd.yml
    - xmpp/ejabberd/extauth.py
    - xmpp/ejabberd/entrypoint.sh
  modified:
    - docker-compose.yml
key-decisions:
  - "Admin API port 5281 with /api handler, restricted by api_permissions to private ranges and a command list without register"
  - "Healthcheck is ejabberdctl status every 5 s with a 10 s start period; node name stays the image default ejabberd@localhost"
  - "Conference host is its own macro MUC_HOST so the certificate SAN and mod_muc read one value"
  - "s2s refused by s2s_access: none with no s2s listener module; 5269 is not published"
requirements-completed: [XMPP-01, XMPP-10]
duration: 3min
completed: 2026-11-29
status: complete
coverage:
  - id: D1
    description: "A plain docker compose up runs ejabberd for a.chat.test and it reports healthy"
    requirement: XMPP-10
    verification:
      - kind: integration
        ref: "docker compose up -d --build --wait; docker compose ps ejabberd"
        status: pass
    human_judgment: false
  - id: D2
    description: "ejabberd accepts a web user's password and refuses a wrong one through extauth"
    requirement: XMPP-01
    verification:
      - kind: integration
        ref: "ejabberdctl check_password right password exit 0, wrong password exit 1"
        status: pass
    human_judgment: false
  - id: D3
    description: "Only 5222 is published; admin API answers status 200 and register 403 from the backend container"
    verification:
      - kind: integration
        ref: "docker compose port probes and urllib probe from the backend container"
        status: pass
    human_judgment: false
  - id: D4
    description: "Certificate is generated at first start, covers both hosts and keeps its fingerprint across a recreate"
    verification:
      - kind: integration
        ref: "openssl x509 fingerprint before and after docker compose up --force-recreate ejabberd"
        status: pass
    human_judgment: false
  - id: D5
    description: "The web app serves /login while ejabberd is stopped"
    verification:
      - kind: integration
        ref: "docker compose stop ejabberd; curl /login"
        status: pass
    human_judgment: false
---

# Phase 9 Plan 02: ejabberd in compose with web-password extauth Summary

**ejabberd 26.09.1 for a.chat.test runs in the default compose stack and checks every login against the web password hash through a stdlib extauth script, with STARTTLS-only c2s, a per-install certificate and an admin API that never leaves the compose network.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-11-29T11:46:30Z
- **Completed:** 2026-11-29T11:49:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Build context `xmpp/ejabberd/` (Dockerfile, ejabberd.yml, extauth.py, entrypoint.sh) and the `ejabberd` compose service with volume `ejabberd-data`, alias `a.chat.test`, `XMPP_PORT` and a shared `XMPP_AUTH_SECRET` default literal on both services.
- Tracer proven end to end: a user registered through the web REST API passes `ejabberdctl check_password` with the web password (exit 0) and fails with a wrong one (exit 1).
- D-30 module set enforced in config (no in-band registration, upload, PubSub, MAM, anonymous login, BOSH, web admin, stock unix ctl listener); `disable_sasl_mechanisms: ["X-OAUTH2"]` leaves PLAIN only; the `mod_local_friends_only` module is left to plan 04.
- Boundary probes (Task 2), all passing on the first run:
  - published ports: only `0.0.0.0:5222`; `docker compose port ejabberd 5281` and `5269` report no port
  - certificate SHA-256 fingerprint before and after `docker compose up -d --force-recreate ejabberd`, identical: `88:32:A7:62:EE:EE:61:05:72:92:BA:82:1E:A6:3A:A4:8D:50:29:07:72:25:E7:61:B9:AC:34:CD:F7:B0:A1:96`
  - with ejabberd stopped, `/login` answers 200
  - from the backend container the admin API answers `status` with 200 and `register` with 403
- Recorded facts: node name stays the image default `ejabberd@localhost`; healthcheck `ejabberdctl status` every 5 s (10 s start period, 30 retries); s2s is refused by `s2s_access: none` with no s2s listener module, and a live refusal probe needs a second server, which Phase 10 adds.

## Task Commits

1. **Task 1: Tracer part 2, ejabberd in compose checks a web user's password through extauth** - `6d96c98` (feat)
2. **Task 2: Admin API, s2s and certificate boundaries** - no commit: every probe passed against the Task 1 files, so nothing needed fixing

**Plan metadata:** committed with this SUMMARY (docs: complete plan)

## Files Created/Modified

- `xmpp/ejabberd/Dockerfile` - ejabberd 26.09.1 plus python3 and openssl, config and scripts under /opt/xmpp, runs as ejabberd
- `xmpp/ejabberd/ejabberd.yml` - macros HOST, MUC_HOST, AUTH_METHOD; external auth without cache, pool 4; STARTTLS-only c2s; admin API allow-list; D-30 module set
- `xmpp/ejabberd/extauth.py` - stdlib extauth: 2-byte framing, answers auth, isuser and removeuser only, logs to stderr
- `xmpp/ejabberd/entrypoint.sh` - first-start RSA 2048 certificate with SAN for both hosts, then ejabberdctl
- `docker-compose.yml` - ejabberd service, ejabberd-data volume, XMPP_AUTH_SECRET passed to the backend

## Decisions Made

See key-decisions above. The RESEARCH lab config was copied with the planned changes: `mod_local_friends_only` and its `LOCAL_FRIENDS_ONLY` macro dropped (plan 04 owns them), `get_roster` and the `compose_network` ACL dropped, `access_mam` dropped with MAM absent, `mod_block_strangers` gets `access: stranger_exempt` denying every domain.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Startup logs show two harmless warnings (`mod_mam` recommended for `mod_muc`, `mod_pubsub` recommended for `mod_private`) and `Invalid certificate ... self-signed certificate`, all expected with D-30 and a self-signed per-install certificate.

## User Setup Required

None - no external service configuration required.

## Known Stubs

None.

## Next Phase Readiness

Plan 03 can log in from a real XMPP client against `a.chat.test` on host port 5222 (STARTTLS, PLAIN, certificate pinned from `server.crt` on the data volume). Plan 04 adds the friends-only module build to the Dockerfile.

## Self-Check: PASSED

- Files found: xmpp/ejabberd/Dockerfile, ejabberd.yml, extauth.py, entrypoint.sh, docker-compose.yml
- Commit `6d96c98` is an ancestor of HEAD
- All acceptance_criteria greps returned their expected counts

---
*Phase: 09-jabber-client-access*
*Completed: 2026-11-29*
