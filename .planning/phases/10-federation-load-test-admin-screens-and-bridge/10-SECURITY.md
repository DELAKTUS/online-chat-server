---
phase: "10"
slug: "federation-load-test-admin-screens-and-bridge"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-11-30"
---

# Phase 10 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| ejabberd A <-> ejabberd B (s2s :5269) | two servers in one compose network; dialback only, no CA; each admits only its peer | stanzas between a.chat.test and b.chat.test |
| compose network -> ejabberd admin API :5281 | not published on the host; api_permissions limits source addresses and commands | usernames, archive deletion, connection and s2s counts |
| ejabberd A -> chat Postgres | ejabberd stores MAM in the chat database, in tables the models do not define | archived stanzas |
| browser -> /api/v1/admin/xmpp/* | site admin only; the backend calls ejabberd, the browser never does | JIDs, IP addresses, resource strings, federation counts |
| loadtest container -> ejabberd A and B | ordinary accounts with a known password setting | test messages |
| backend gateway component -> ejabberd A :5347 (gw.a.chat.test) | XEP-0114 shared secret; port not published, B binds loopback | dialog messages both ways |
| Jabber client -> gateway -> web dialog | sender authenticated by ejabberd A; message stored through message_service.send and its policy | message text |
| PyPI -> backend image | slixmpp 1.17.0 added to the backend | package code |

---

## Threat Register

T-10-SC is declared once per plan; its rows carry the plan id.

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-10-01 | Spoofing | s2s admission on A and B | high | mitigate | `xmpp/ejabberd/ejabberd.yml:8,28,32` PEER macro, `s2s_access: s2s` allowing only `server: PEER`; smoke `xmpp/client/chat_xmpp/smoke.py:642` "a to a non-peer domain refused" (forbidden) | closed |
| T-10-02 | Elevation of privilege | register over mod_http_api | medium | mitigate | `ejabberd.yml:9,80-85` "peer accounts" group, `REGISTER_API: nobody` on A; docker-compose.yml publishes neither 5281 nor 5347 | closed |
| T-10-03 | Spoofing | peer domain spoofed inside the compose network | low | accept | see Accepted Risks | closed |
| T-10-04 | Elevation of privilege | ejabberd A holding the chat database credentials | medium | accept | see Accepted Risks | closed |
| T-10-05 | Repudiation | client switching archiving off | low | mitigate | `xmpp/ejabberd/archive.yml:16` `access_preferences: none`; smoke asserts forbidden | closed |
| T-10-06 | Tampering | Alembic autogenerate dropping ejabberd tables | medium | mitigate | `backend/migrations/env.py:13,23,33` include_name filter; `backend/tests/test_migrations.py:38` test_alembic_ignores_tables_the_models_do_not_define | closed |
| T-10-07 | Spoofing | documented default admin credentials | medium | accept | see Accepted Risks | closed |
| T-10-08 | Elevation of privilege | is_admin set through a name or email collision | high | mitigate | `backend/app/services/auth.py:108-126` ensure_site_admin; `backend/tests/test_services/test_auth.py:89,103,117,133` existing admin untouched, admin-named user never promoted, taken email and retired name create nothing | closed |
| T-10-09 | Elevation of privilege | backend permission group on ejabberd A | medium | mitigate | `ejabberd.yml:87-105` backend group adds only remove_mam_for_user, connected_users_info, incoming_s2s_number, outgoing_s2s_number; no s2s control command listed; 5281 unpublished | closed |
| T-10-10 | Information disclosure | deleted user's messages kept in the archive | medium | mitigate | `backend/app/services/user.py:113` remove_mam_for_user after commit; `backend/tests/test_api/test_xmpp_sessions.py:76,139` call order and failure | closed |
| T-10-11 | Information disclosure | JIDs and IP addresses on the dashboard | high | mitigate | `backend/app/services/admin.py:21` policy.can_view_site_admin before any call; `backend/tests/test_api/test_admin.py:63,71,171,182` 401 and 403 on both endpoints | closed |
| T-10-12 | Tampering | statistics SQL | medium | mitigate | `backend/app/repositories/xmpp_archive.py:14-15` text() with bound :vhost only | closed |
| T-10-13 | Denial of service | statistics aggregate polled every 5 s | low | accept | see Accepted Risks | closed |
| T-10-14 | Tampering | client-chosen resource strings on the dashboard | medium | mitigate | no dangerouslySetInnerHTML or innerHTML anywhere in `frontend/src` (grep empty); React text rendering only | closed |
| T-10-15 | Information disclosure | hiding the Admin item as the only control | low | accept | see Accepted Risks | closed |
| T-10-16 | Spoofing | load-test accounts with a shared known password | medium | accept | see Accepted Risks | closed |
| T-10-17 | Denial of service | login burst through extauth's argon2 slots | low | mitigate | `xmpp/client/chat_xmpp/loadtest.py:71,109` --ramp default 10 logins/s | closed |
| T-10-18 | Repudiation | a load-test report that hides losses | medium | mitigate | `xmpp/client/tests/test_loadtest.py:44,52,75` late and missing messages are lost, a loss fails the run | closed |
| T-10-19 | Information disclosure | documented default admin and load-test passwords | low | accept | see Accepted Risks | closed |
| T-10-20 | Elevation of privilege | component secret on 5347 | medium | mitigate | `docker-compose.yml:63-64` GW_IP/GW_SECRET macros, 5347 not published; `ejabberd.yml:12,51-52` B default GW_IP 127.0.0.1 | closed |
| T-10-21 | Spoofing | sender impersonation through the gateway | high | mitigate | `backend/app/services/xmpp_inbound.py:37-38` foreign domain refused, `:49` unknown user refused; stored via message_service.send; `backend/tests/test_services/test_xmpp_inbound.py:157` | closed |
| T-10-22 | Elevation of privilege | messages to non-friends or banned users through the gateway | high | mitigate | `xmpp_inbound.py:54` policy.post_refusal on every inbound message; `test_xmpp_inbound.py:98,108,121` stranger, ban both ways, frozen dialog | closed |
| T-10-23 | Denial of service | oversized or looping messages | medium | mitigate | `xmpp_inbound.py:41-43` BridgedMessageCreate validation (3072 bytes) before storage; `test_xmpp_inbound.py:132`; `backend/tests/test_services/test_xmpp_gateway.py:177-178` never sends to the gateway domain or the author | closed |
| T-10-24 | Tampering | partial bridge code after a drop | medium | mitigate | not triggered: the bridge shipped after the hand check (merge ccd058c of gsd/phase-10-bridge, 10-11-SUMMARY) | closed |
| T-10-SC (10-01..10-08, 10-10, 10-11) | Tampering | package installs | high | accept | these plans install no package | closed |
| T-10-SC (10-09) | Tampering | slixmpp into the backend | high | mitigate | user approved at the blocking checkpoint (2026-11-29T20:04Z); `backend/pyproject.toml:19` slixmpp==1.17.0, uv.lock sha256 equal to PyPI and xmpp/client/uv.lock (10-09-SUMMARY) | closed |

*Status: open · closed*
*Severity: critical · high · medium · low*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-10-01 | T-10-03 | dialback resolves through compose DNS; the compose network is one trust zone | plan 10-01 | 2026-11-29 |
| AR-10-02 | T-10-04 | ejabberd A uses the same database literals the compose file already carries; same trust zone | plan 10-02 | 2026-11-29 |
| AR-10-03 | T-10-07, T-10-19 | documented default admin and load-test passwords for jam reviewers; ADMIN_PASSWORD and LOADTEST_PASSWORD override on a fresh volume | plans 10-03, 10-08 | 2026-11-29 |
| AR-10-04 | T-10-13 | admin-only aggregate, measured under 500 ms at 1,000,000 rows; K029 exception confirmed by the user | user (phase 10 decisions) | 2026-11-29 |
| AR-10-05 | T-10-15 | hiding the menu item is cosmetic; the API answers 403 | plan 10-06 | 2026-11-29 |
| AR-10-06 | T-10-16 | load-test accounts are ordinary users with a password setting, listed in the README | plan 10-07 | 2026-11-29 |

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-30 | 26 | 26 | 0 | orchestrator inline, ASVS L1 grep depth (register authored at plan time, short-circuit to write) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-30
