---
phase: "09"
slug: "jabber-client-access"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 09 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Jabber client (host) -> ejabberd :5222 | untrusted clients; STARTTLS required before SASL PLAIN; any authenticated local user can address any local JID and browse public MUCs | web username and password, stanzas |
| ejabberd extauth script -> backend /internal/xmpp/auth | credentials from an untrusted Jabber client, relayed inside the compose network with the shared secret header | username, password (secret), shared secret |
| host -> backend | the backend publishes no host port; nginx proxies only /api/, /ws and /mailpit/ | none (the internal route is unreachable from the host) |
| compose network -> ejabberd admin API :5281 | any container on the network can reach it; the backend is the intended caller; api_permissions limits source addresses and commands | usernames, roster items, room names, affiliations |
| backend -> ejabberd admin API | outbound HTTP after commit (roster, MUC, kick, unregister) and the reconcile every 5 minutes; a failure must not fail the web request | usernames, chat ids, room titles; no password |
| browser / reset link / deletion dialog -> backend | the actor comes from the session, the reset token or the current password; the after-commit sync acts on committed rows only | session cookie, reset token, current password |
| web database -> ejabberd Mnesia | the database is the source of truth; ejabberd holds a rebuildable copy | friend pairs, public rooms, room bans |
| smoke container -> web REST API and ejabberd :5222 | test setup over the compose network with run-stamped data; real client traffic over STARTTLS with the certificate pinned | throwaway test accounts |
| PyPI -> xmpp/client image and backend runtime image | third-party code pulled at build: slixmpp 1.17.0 and httpx 0.29.0, both from committed lock files | package code |
| README -> reviewer's client setup | wrong instructions could lead reviewers to weaken TLS or edit system files needlessly | client configuration steps |

---

## Threat Register

T-09-SC is declared once per plan, so its rows carry the plan id.

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-09-01 | Spoofing | POST /internal/xmpp/auth | high | mitigate | `backend/app/api/internal.py:14-19` compare_digest dependency runs before any lookup; `backend/app/main.py:38` /internal prefix; nginx proxies only /api/, /ws, /mailpit/; backend has no `ports:`; test_xmpp_auth.py:64 (403) | closed |
| T-09-02 | Spoofing | Jabber password guessing to bypass the web limiter | high | mitigate | `backend/app/services/auth.py:59,79-82` xmpp_limiter, key `xmpp\|username`, returns false before hashing; test_xmpp_auth.py:78 (6th attempt, 5 hashes), :102 | closed |
| T-09-03 | Information disclosure | unknown username timing | medium | mitigate | `backend/app/services/auth.py:84-86` unknown user is checked against DUMMY_HASH; spy test test_xmpp_auth.py:57 | closed |
| T-09-04 | Denial of service | anyone can lock a user's Jabber login with 5 wrong passwords (RESEARCH Pitfall 8) | medium | accept | Accepted per D-04 (extauth carries no client IP). README.md:105 states the 5-failure, 5-minute Jabber lock | closed |
| T-09-05 | Elevation of privilege | default shared secret is public in the repository | medium | mitigate | Route is internal only (main.py:38, nginx.conf, backend publishes no port); `docker-compose.yml:34,60` XMPP_AUTH_SECRET overrides it for both services | closed |
| T-09-06 | Denial of service | Jabber login burst exhausting the hash pool | medium | mitigate | `backend/app/core/security.py:13-21` slots 4, queue 64, 503 when full; `ejabberd.yml:19` extauth_pool_size 4; refund at auth.py:87-88; test_xmpp_auth.py:112 | closed |
| T-09-SC (09-01) | Tampering | npm/pip/cargo installs | low | accept | Accepted: the plan installs no package. Git log shows dependency-file commits only in 09-03 and 09-05 | closed |
| T-09-07 | Elevation of privilege | ejabberd admin API | high | mitigate | Only 5222 is published (`docker-compose.yml:50-51`); `ejabberd.yml:55-72` allows private IPs and an explicit command list with no `register`; 02-SUMMARY probe got 403 for register | closed |
| T-09-08 | Information disclosure | SASL PLAIN credentials on 5222 | high | mitigate | `ejabberd.yml:32` starttls_required; `:20` X-OAUTH2 disabled; c2s listener only on 5222, no direct TLS; 03 K020 mutation for the SASL list | closed |
| T-09-09 | Spoofing | shared stock private key in the image | high | mitigate | `xmpp/ejabberd/entrypoint.sh:5-12` RSA 2048 key made on the volume at first start, chmod 600; no .pem/.key/.crt in git; fingerprint probe in 02-SUMMARY | closed |
| T-09-10 | Elevation of privilege | accounts created on the Jabber side | high | mitigate | No mod_register and no `acl:` in ejabberd.yml; `extauth.py:11,35` answers 0 to setpass/tryregister; backend enum gives 422 (test_xmpp_auth.py:142) | closed |
| T-09-11 | Spoofing | s2s from internet servers | medium | mitigate | `ejabberd.yml:22` s2s_access: none; no s2s listener in `listen:`; 5269 not published (compose:50-51; 02-SUMMARY probe) | closed |
| T-09-12 | Denial of service | Jabber outage taking down the web app | medium | mitigate | No service except the `tools`-profile xmpp-smoke depends on ejabberd (compose:37-39,78-82); 02-SUMMARY: /login answers 200 with ejabberd stopped | closed |
| T-09-13 | Tampering | extauth stdout framing corrupted by log output | low | mitigate | `xmpp/ejabberd/extauth.py:23` is the only print and goes to stderr; stdout carries frames only (:36-37) | closed |
| T-09-SC (09-02) | Tampering | apk installs in the image | low | accept | Accepted: `xmpp/ejabberd/Dockerfile:3` apk python3 and openssl from the base Alpine repositories; recorded in the 09-02 threat model | closed |
| T-09-14 | Spoofing | smoke TLS trust | medium | mitigate | `xmpp/client/chat_xmpp/client.py:64` create_default_context(cafile=server.crt); grep finds no CERT_NONE and no check_hostname override | closed |
| T-09-15 | Information disclosure | certificate volume in the smoke container | low | mitigate | `docker-compose.yml:88` volume mounted `:ro`; client reads only server.crt (client.py:16); entrypoint.sh:12 sets server.pem to 600 (see note) | closed |
| T-09-16 | Denial of service | repeated smoke runs hitting the sign-up limiter | low | accept | Accepted in plan 03 (D-05). smoke.py:602 prints a "restart backend" message | closed |
| T-09-SC (09-03) | Tampering | pip install of slixmpp (SUS in RESEARCH audit) | high | mitigate | 03-SUMMARY records user approval before `uv lock`; `xmpp/client/pyproject.toml:6` pins slixmpp==1.17.0; Dockerfile:6 runs `uv sync --locked`; uv.lock is committed | closed |
| T-09-17 | Information disclosure | presence probing and typing from strangers | high | mitigate | `mod_local_friends_only.erl:12,27-35` user_receive_packet drops msg/presence/iq from local strangers; smoke stranger b-e (smoke.py:131-151) | closed |
| T-09-18 | Tampering | roster rewrite through subscription stanzas | high | mitigate | erl:51-53 `{stop,false}` for local senders; `ejabberd.yml:7,43-44,132` denies roster edits; smoke j (smoke.py:197-205); 04 K020 proof | closed |
| T-09-19 | Spoofing | forged type=error stanzas carrying attacker text | high | mitigate | erl:13,38-43 drops errors clients send to strangers; erl:32,56-57 strips bodies on receive; smoke h (smoke.py:164-172) | closed |
| T-09-20 | Elevation of privilege | directed presence opening mod_block_strangers | high | mitigate | erl:60-62 asks only `mod_roster:is_subscribed` and ignores pres_a; smoke g, k (smoke.py:159-163); 04 headline mutation proof | closed |
| T-09-21 | Information disclosure | offline storage of stranger messages | medium | mitigate | erl:14,45-49 offline_message_hook at priority 30; smoke i (smoke.py:187-190) | closed |
| T-09-22 | Denial of service | bounce errors for every refused chat state | low | accept | Accepted per D-20 and RESEARCH OQ3: one policy-violation per refused stanza (erl:65-67) | closed |
| T-09-SC (09-04) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; module compiled with the image's own Erlang (ejabberd Dockerfile:4-5, compile.sh) | closed |
| T-09-23 | Tampering | roster written for a pair the policy does not allow | high | mitigate | `friend_request.py:140-149,127-128` add_rosteritem only after lock, ban check and commit; the reconcile adds only policy pairs (xmpp_sync.py:31-38); test_friend_request.py:72 | closed |
| T-09-24 | Denial of service | ejabberd slow or down during accept | medium | mitigate | run_after_commit (hub.py:158-162); 5 s timeout (config.py:39, xmpp_client.py:15,24); switch xmpp_client.py:21; tests test_friend_request.py:102, test_xmpp_client.py:47,54; README:54 | closed |
| T-09-25 | Information disclosure | admin API errors logged | low | mitigate | `xmpp_client.py:27,29` error text holds the command plus repr or status plus body; no password field in any admin call | closed |
| T-09-SC (09-05) | Tampering | pip: httpx promoted to runtime (SUS in RESEARCH audit) | high | mitigate | 05-SUMMARY records approval of httpx 0.29.0 with unchanged hashes; `backend/pyproject.toml:18`; backend Dockerfile:6 runs `uv sync --locked` | closed |
| T-09-26 | Elevation of privilege | banned user keeps a roster item after a failed sync | high | mitigate | `user_ban.py:59-60` deletes both items outside the friendship `if`; reconcile xmpp_sync.py:37-38; test_user_ban.py:54 (never-friends case) | closed |
| T-09-27 | Spoofing | forged type=error stanzas from the banned user | high | mitigate | Plan 04 hook (erl:38-43); smoke checks both forged-error forms after the ban (smoke.py:381-390) | closed |
| T-09-28 | Information disclosure | presence of the banner visible to the banned user | medium | mitigate | Roster items deleted (user_ban.py:59-60) and the presence filter (erl:27-35); smoke checks directed presence both ways and the roster (smoke.py:378-379,396-402) | closed |
| T-09-SC (09-06) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; no dependency-file commit in 09-06 | closed |
| T-09-29 | Elevation of privilege | banned user stays in or rejoins the MUC | high | mitigate | Outcast set at the only room-ban site (room_moderation.py:81-90), restored at room.py:224-227, repaired by xmpp_sync.py:75-79; smoke removal and refused rejoin (smoke.py:565-586) | closed |
| T-09-30 | Information disclosure | private rooms visible on the MUC service | high | mitigate | room.py:71-74 (create), :213-223 (visibility change), :267-268 (delete); tests test_room.py:93,105,168,176,209 | closed |
| T-09-31 | Spoofing | Jabber users creating rooms that look like web rooms | medium | mitigate | `ejabberd.yml:103` access_create: nobody; smoke checks a new address is refused and no room created (smoke.py:513-514) | closed |
| T-09-32 | Spoofing | anonymous nicknames hiding the speaker | medium | mitigate | `ejabberd.yml:115` anonymous: false; smoke checks real JIDs (smoke.py:485-486) | closed |
| T-09-33 | Tampering | occupant invitations carrying text to a chosen user, including a banned user to the banner | medium | mitigate | `ejabberd.yml:112,120` allow_user_invites: false, moderated: false; backend sets only outcast/none; smoke not-allowed and no delivery (smoke.py:547-556) | closed |
| T-09-SC (09-07) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; no dependency-file commit in 09-07 | closed |
| T-09-34 | Spoofing | attacker keeps a live Jabber session after the owner resets the password | high | mitigate | `auth.py:238,244` kick after the reset commit; `ejabberd.yml:17` auth_use_cache false; test_xmpp_sessions.py:31; smoke.py:635 plus the 03 K020 cache mutation | closed |
| T-09-35 | Information disclosure | a reused username inheriting roster, offline messages or affiliations | high | mitigate | `user.py:75,112-126` unregister and reverse delete_rosteritem after commit; test_xmpp_sessions.py:93; 08-03-SUMMARY:58 says `D-11 outcome: retire` | closed |
| T-09-36 | Elevation of privilege | unregister reaching a live account | high | mitigate | Grep: `xmpp_client.unregister` is called only at user.py:112, after the commit at :75; retire tests test_auth.py:101,111; extauth removeuser is true only when the web user is gone (auth.py:77-78) | closed |
| T-09-37 | Repudiation | a failed Jabber cleanup unnoticed | low | mitigate | `backend/app/realtime/hub.py:158-162` logs "Post-commit step failed" with exc_info; reconcile at xmpp_sync.py:37-38 | closed |
| T-09-44 | Denial of service | under `D-11 outcome: free`, unregister and reverse roster cleanup hitting a same-name account registered between the deletion commit and these calls | low | accept | Accepted in plan 08 for the `free` outcome. Not applicable: 08-SUMMARY records `D-11 outcome: retire` | closed |
| T-09-SC (09-08) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; no dependency-file commit in 09-08 | closed |
| T-09-38 | Elevation of privilege | stale roster item or missing outcast after a failed push | high | mitigate | `xmpp_sync.py:29-38,40-79` deletes stale items and restores titles and outcasts; startup plus 300 s (lifespan.py:27, config.py:43); test_xmpp_sync.py:75,236,266,287; test_lifespan.py:85 | closed |
| T-09-39 | Tampering | reconcile deleting items it does not own (bridge or federation contacts) | medium | mitigate | `xmpp_sync.py:22-26` requires both JIDs to end in `@XMPP_DOMAIN`; `:50-55` fullmatch on room-(\d+); gw.a.chat.test and b.chat.test cases at test_xmpp_sync.py:86-87,275 | closed |
| T-09-40 | Denial of service | reconcile blocking startup or dying on one bad pass | medium | mitigate | `lifespan.py:27-29` task is not awaited before yield; `xmpp_sync.py:91-97` logs and retries; test_lifespan.py:95,120 | closed |
| T-09-41 | Denial of service | reconcile cost per pass | low | accept | Accepted in plan 09 (RESEARCH OQ2): 2 roster listings plus 2 calls per public room every 5 minutes | closed |
| T-09-SC (09-09) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; no dependency-file commit in 09-09 | closed |
| T-09-42 | Spoofing | reviewer trusting an unknown certificate | low | accept | Accepted in plan 10: the certificate is generated locally (entrypoint.sh:5-12); README.md:66-67 says to accept it once for localhost:5222 | closed |
| T-09-43 | Information disclosure | undocumented lockout and session behaviour surprising reviewers | low | mitigate | README.md:104 lists which events end Jabber connections; README.md:105 states the per-username Jabber lockout | closed |
| T-09-SC (09-10) | Tampering | npm/pip/cargo installs | low | accept | Accepted: no package; no dependency-file commit in 09-10 | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-09-01 | T-09-04 | extauth carries no client IP, so the Jabber limiter is keyed by username alone and 5 wrong passwords lock that username's Jabber login for 5 minutes; web sign-in keeps its own limiter; the README states the limit (D-04) | plan 09-01 threat model | 2026-11-29 |
| AR-09-02 | T-09-16 | the smoke registers one or two accounts per run and can reach the sign-up limiter after several runs; it prints a message to restart the backend; D-05 forbids weakening the limiter | plan 09-03 threat model | 2026-11-29 |
| AR-09-03 | T-09-22 | a sender gets one policy-violation error per refused stanza, which is the decided D-20 behaviour (RESEARCH Open Question 3) | plan 09-04 threat model | 2026-11-29 |
| AR-09-04 | T-09-44 | applies only when a deleted username can be registered again; 08-03 SUMMARY records `D-11 outcome: retire`, so the username registry refuses the name and the window does not exist | plan 09-08 threat model | 2026-11-29 |
| AR-09-05 | T-09-41 | the reconcile costs two roster listings plus two calls per public room every 5 minutes, fine at demo and PERF-03 scale (RESEARCH Open Question 2) | plan 09-09 threat model | 2026-11-29 |
| AR-09-06 | T-09-42 | the self-signed certificate is generated on the reviewer's own machine at first start; the README says to accept it once for localhost:5222 only | plan 09-10 threat model | 2026-11-29 |
| AR-09-07 | T-09-SC (09-01, 09-02, 09-04, 09-06, 09-07, 09-08, 09-09, 09-10) | these plans install no package; plan 09-02 takes python3 and openssl from the base image's Alpine repositories | plans 09-01, 09-02, 09-04, 09-06, 09-07, 09-08, 09-09, 09-10 threat models | 2026-11-29 |

*Accepted risks do not resurface in future audit runs.*

---

## Observations (non-blocking)

- T-09-15: `xmpp/client/Dockerfile` sets no `USER`, so the smoke container runs as root and mode 600 on `server.pem` does not stop it from reading the private key. Its read-only mount exposes the whole `ejabberd-data` volume (Mnesia included), not only the certificate. The controls the plan declares are present, and the exposure is limited to the `tools`-profile smoke container, so the row stays closed.
- SUMMARYs 09-02, 09-08 and 09-09 have no Threat Flags section; the other seven record "None".

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-29 | 54 | 54 | 0 | /gsd-secure-phase 09, gsd-security-auditor at ASVS L1 (grep depth; live probes and smoke results taken from the SUMMARYs) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-29
