# Phase 9: Jabber Client Access - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 9-Jabber Client Access
**Areas discussed:** Jabber sign-in and accounts, ejabberd in the compose stack, Friend list as roster and presence, Web security events and live Jabber connections, Friends-only and ban rule for local personal messages, Public rooms as multi-user chats, Enabled Jabber feature set, Reviewer's Jabber client and proof of the criteria

**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Jabber sign-in and accounts

### Q1: Which mechanism makes a Jabber login check the web password?

| Option | Description | Selected |
|--------|-------------|----------|
| External auth | Python extauth script in a derived image asks an internal backend endpoint that runs `verify_password`; SASL PLAIN only | ✓ |
| Internal auth synced on every write and sign-in | Backend calls `register`/`change_password`/`unregister` on registration, change, reset, deletion and each web sign-in; SCRAM possible |  |
| Internal auth synced at registration and password set only | Existing users must set a new password before Jabber works |  |

**Advisor's choice:** External auth (D-01).
**Notes:** Requirement XMPP-01 and AUTH-09; K035 one source of truth; `.claude/CLAUDE.md` Auth bridge ranks extauth first and internal sync as fallback. The third option breaks XMPP-01 for accounts made before ejabberd ran. No override.

### Q1a (added by advisor, not in ADVICE): Which extauth commands does the backend answer, and how is the endpoint kept internal?

| Option | Description | Selected |
|--------|-------------|----------|
| `auth` and `isuser` only; endpoint outside `/api`, shared secret | `setpass` and `tryregister` refused; nginx proxies only `/api/` and `/mailpit/`; backend publishes no port | ✓ |
| Endpoint under `/api/v1/internal` with a secret | Reachable from the host through nginx; secret is the only guard |  |

**Advisor's choice:** `auth` and `isuser`; endpoint outside `/api` with a shared secret (D-02).
**Notes:** Judgment from `frontend/nginx.conf` (proxies `/api/` only) and the ADVICE note that nginx must not expose the endpoint. Refusing `setpass`/`tryregister` keeps the web app the only place passwords change (AUTH-08).
**Revised after review:** D-02 now states the `removeuser` answer (true only when no web user has that username); D-15 never stated it.

### Q2: How should a login burst behave, and when does a password change apply to Jabber?

| Option | Description | Selected |
|--------|-------------|----------|
| Cache off, `extauth_pool_size` 4, hash pool unchanged | Change, reset and deletion apply at the next Jabber login; ejabberd queues the burst | ✓ |
| Cache off, own hash pool for Jabber | Second semaphore and settings; duplicates `run_in_slot` |  |
| Cache on with 60 s TTL | Old password works up to the TTL |  |
| Defaults | Cache on for 1 hour; pool size = CPU cores |  |

**Advisor's choice:** Cache off, pool size 4, shared pool unchanged (D-03).
**Notes:** Best practice: ejabberd authentication docs recommend no cache when credentials change outside ejabberd; AUTH-07/AUTH-08 must hold on Jabber. Pool size equal to `PASSWORD_HASH_CONCURRENCY` keeps Jabber under the 64 queue limit. No override.

### Q3: Are wrong Jabber passwords rate limited?

| Option | Description | Selected |
|--------|-------------|----------|
| Separate per-username limiter on the verify endpoint | Key `xmpp|<username>`, 5 in 300 s from existing settings | ✓ |
| Shared per-user limiter with web sign-in | Re-keys the verified Phase 1 web limiter |  |
| `mod_fail2ban` only | IP-based; host clients can share one address behind port publishing |  |

**Advisor's choice:** Separate per-username limiter (D-04).
**Notes:** Requirement AUTH-12 applies to every sign-in path. Reuses `RateLimiter` (K010). `mod_fail2ban` is turned off in D-30 for the shared-address reason. No override.

### Q4: Which path do scripts use to create many Jabber-capable accounts?

| Option | Description | Selected |
|--------|-------------|----------|
| Backend CLI calling the shared user-creation service | `docker compose run backend ...`; no rate-limit bypass | ✓ |
| Public registration with a bypass setting | Weakens a security control |  |
| ejabberd-only accounts | Impossible with extauth on server A; outside friend and ban policy |  |

**Advisor's choice:** Backend CLI calling the shared user-creation service (D-05).
**Notes:** Prior decision D-01 (extauth makes the users table the only account store); DEPL-05 already needs a documented command; K010. Refinement, not an override: Phase 10 builds the bulk command, since it is its only consumer; Phase 9 fixes the path. Whether it is a subcommand of the Phase 8 demo command depends on S-47.
**Revised in cross-phase reconcile:** D-05 no longer names `docker compose run backend ...`; Phase 10 owns XMPP-06 and runs the command from its one-shot `loadtest-accounts` service (10-CONTEXT D-09, D-12).
**Revised in cross-phase reconcile:** D-05 adds the Phase 10 site admin seed (10-CONTEXT D-22) to the list of account creators, since it also makes a server-A login through the shared user-creation service.

---

## ejabberd in the compose stack

### Q5: Does ejabberd start with plain `docker compose up`?

| Option | Description | Selected |
|--------|-------------|----------|
| Default-on | Part of plain `up`; nothing depends on it |  |
| Behind `--profile jabber` | Second command; reviewers may skip it |  |
| Default-on for servers, one-shot tools behind a profile | Servers start with `up`; smoke check and load test run with `docker compose run` | ✓ |

**Advisor's choice:** Default-on for servers; one-shot tools behind a profile (D-06, D-07).
**Notes:** Requirement DEPL-01 ("the whole application ... with no other setup"), requirements-v4.txt §7, XMPP-05 ("started by docker compose"). This overrides the older profile suggestion in `.planning/research/ARCHITECTURE.md`, which predates the requirements. Port published as `${XMPP_PORT:-5222}` like `WEB_PORT`.
**Revised in cross-phase reconcile:** D-07 names server A's compose service `ejabberd`, because Phase 10 names server B `ejabberd-b` after it (10-CONTEXT D-02) and its compose wiring refers to A by service name.

### Q6: How is the ejabberd image produced?

| Option | Description | Selected |
|--------|-------------|----------|
| Derived image built by compose | Adds python3, script and config; UID 9000; env macros per server | ✓ |
| Stock image with bind mounts | No Python for extauth; host permission issues |  |
| Stock image plus init sidecar | Extra service; macros already cover per-server values |  |

**Advisor's choice:** Derived image (D-08).
**Notes:** Prior decision: `.claude/CLAUDE.md` Auth bridge prescribes a derived image for extauth. `.gitattributes` already forces LF. No override.
**Revised after review:** D-08 adds the auth method to the env values, so the image serves either S-55 option instead of pre-deciding it.

### Q7: Where does ejabberd keep its own state?

| Option | Description | Selected |
|--------|-------------|----------|
| Mnesia on a named volume | Zero setup; rebuildable copy; SQL MAM still possible per module | ✓ |
| Separate database in the app Postgres | initdb on reused volumes, credentials; no Phase 9 need |  |
| Ephemeral, rebuilt every start | Empty rosters and rooms until reconcile runs |  |

**Advisor's choice:** Mnesia on a named volume (D-09).
**Notes:** Best practice: ejabberd default; `mod_mam` `db_type` overrides storage per module, so Phase 10 is not locked. K035: web DB stays the source. No override.

### Q8: Start order, health rule and how a reviewer sees Jabber is down

| Option | Description | Selected |
|--------|-------------|----------|
| Waits for backend healthy, own healthcheck, nothing depends on it | Unhealthy shows in `docker compose ps`; web unaffected | ✓ |
| Starts independently, no healthcheck | Wedged server shows as running |  |
| One-shot reconcile container waits on ejabberd healthy | A Jabber failure makes `up` report a failed dependency |  |

**Advisor's choice:** Waits for backend, own healthcheck, nothing depends on it, restarts unless stopped (D-10).
**Notes:** Prior decision: Core Value and ARCHITECTURE Internal Boundaries; existing compose healthcheck pattern. No override.

---

## Friend list as roster and presence

### Q9: What is a user's Jabber roster?

| Option | Description | Selected |
|--------|-------------|----------|
| Mirrored, read-only friend list | Backend writes items on accept, remove, ban; `mod_roster` `access` denies client edits and subscriptions | ✓ |
| Pushed but editable | Non-friends and banned users can send subscription requests |  |
| Independent | Contacts managed in the client; ban rule bypassed through presence |  |

**Advisor's choice:** Mirrored, read-only (D-11).
**Notes:** Requirement 2.3.5 ("cannot contact ... in any way"), XMPP-02, XMPP-04; S-40 and S-06 keep friendships the source. The roster is the input for the D-18 filter. No override.
**Revised after review:** D-11 now says the spike checks that outgoing subscription requests are blocked and D-21 drops any that get through; it contradicted the old D-21.
**Revised in cross-phase reconcile:** D-11 limits "exactly the friend list" to roster items for accounts on `a.chat.test`, because the Phase 10 bridge may add contacts on `gw.a.chat.test` (10-CONTEXT D-24, D-26).

### Q10: Does a Jabber-only connection make the user online on the web?

| Option | Description | Selected |
|--------|-------------|----------|
| No; web presence from browser tabs only | S-30 unchanged; README states it | ✓ |
| Yes, as one more tab | Needs about 1 s polling of ejabberd; core depends on Jabber |  |
| Yes, online only | Same coupling; AFK wrong for Jabber users |  |

**Advisor's choice:** No (D-12).
**Notes:** Requirement: requirements-v4.txt §2.2.2, §2.2.3 and §5 define presence by browser tabs; settled S-30. No override.

### Q11: Do Jabber contacts see a web-only friend as online?

| Option | Description | Selected |
|--------|-------------|----------|
| No; channels separate until the Phase 10 bridge | README states it | ✓ |
| Yes, backend pushes web presence | `set_presence` needs a live session; needs one fake session per user |  |

**Advisor's choice:** No (D-13).
**Notes:** Prior decision: `.claude/CLAUDE.md` J1 to J4, without the bridge web and Jabber share accounts only. No override.

---

## Web security events and live Jabber connections

### Q12: Which web events end live Jabber connections?

| Option | Description | Selected |
|--------|-------------|----------|
| Reset and deletion kick; change keeps them | Mirrors SESS-04 | ✓ |
| Reset, change and deletion kick | Asymmetric with SESS-04 |  |
| Only deletion kicks | A reset leaves an attacker connected |  |

**Advisor's choice:** Reset and deletion kick; change keeps them (D-14).
**Notes:** Requirement SESS-04 and AUTH-10; after-commit failure rule from the backend rule file. No override.

### Q12a (added by advisor, not in ADVICE): What happens to ejabberd's stored data for a deleted user?

| Option | Description | Selected |
|--------|-------------|----------|
| Removed at deletion | Roster, offline queue and room affiliations removed; a reused username inherits nothing | ✓ |
| Left in Mnesia | A new owner of the same username could inherit roster or queued messages |  |

**Advisor's choice:** Removed at deletion (D-15).
**Notes:** Judgment: with external auth ejabberd's own removal hook does not run when the web row disappears; S-45 leaves username reuse open, so the cleanup must not depend on it. Research picks the command.

### Q13: Are Jabber connections shown on the Sessions screen?

| Option | Description | Selected |
|--------|-------------|----------|
| No; web sessions only | README says so; admin dashboard in Phase 10 lists them | ✓ |
| Yes, read-only rows | Rows without logout break the screen's contract |  |
| Yes, with a kick action | Client reconnects with the same password |  |

**Advisor's choice:** No (D-16).
**Notes:** Requirement: requirements-v4.txt §2.2.4 describes browser sessions that can each be logged out. No override.

### Q14: Does sign out or a single-session logout affect Jabber?

| Option | Description | Selected |
|--------|-------------|----------|
| No; independent | Only D-14 events end Jabber | ✓ |
| "Log out all others" also kicks Jabber | No such action exists; kick does not last |  |

**Advisor's choice:** No (D-17).
**Notes:** Requirement: requirements-v4.txt §5 "Sign out logs out the current browser session only"; AUTH-06. No override.

---

## Friends-only and ban rule for local personal messages

### Q15: Which mechanism enforces the rule inside ejabberd?

| Option | Description | Selected |
|--------|-------------|----------|
| Stock modules: locked roster plus `mod_block_strangers` | `allow_local_users: false`; `access` ACL gives a per-domain allowance | ✓ |
| Custom module calling a backend policy endpoint per message | Erlang build path; HTTP round trip per message |  |
| Privacy or blocking lists written by the backend | Clients can edit or deactivate them |  |

**Advisor's choice:** Stock modules (D-18, D-19).
**Notes:** Best practice from ejabberd source (`mod_block_strangers.erl`, `mod_roster.erl`, `ejabberd_c2s.erl`); keeps S-06 and leaves Phase 10 a per-domain point (S-62). No override.
**Revised after review:** stock modules cannot meet requirements-v4.txt §2.3.5 "in any way" and §2.3.6, so D-18 adds a small custom ejabberd filter module for what stock config leaves open.
**Revised in cross-phase reconcile:** D-18 states that the custom filter acts only on local-vhost user senders, and every other domain goes only through the `mod_block_strangers` `access` rule. Phase 10 needs peer-domain senders (10-CONTEXT D-05) and the bridge gateway (D-26) to pass once admitted there.

### Q15a (added by advisor, not in ADVICE): Is server-to-server traffic open in Phase 9?

| Option | Description | Selected |
|--------|-------------|----------|
| Refused (`s2s_access` denies all) | No message to or from other servers, including public ones, until Phase 10 opens the partner domain | ✓ |
| Stock (open) | Users could message any public XMPP server; outgoing messages to non-friends there are not filtered by `mod_block_strangers` |  |

**Advisor's choice:** Refused in Phase 9 (D-19).
**Notes:** Judgment from XMPP-04: `mod_block_strangers` filters incoming messages only, so open s2s would let a local user message remote non-friends. Federation is Phase 10 (XMPP-05).
**Revised after review:** D-19 no longer says Phase 10 opens the access rule for the partner domain; what the rule admits is S-62, owned by Phase 10.
**Revised in cross-phase reconcile:** D-19 says the same rule can admit the Phase 10 bridge gateway subdomain, because the bridge sends dialog messages from `<author>@gw.a.chat.test` (10-CONTEXT D-26), which would otherwise be dropped as strangers.

### Q16: What does the sender see when a message is refused?

| Option | Description | Selected |
|--------|-------------|----------|
| Stock bounce: `policy-violation` "Messages from strangers are rejected" | No code; visible refusal | ✓ |
| Bounce with custom text | Needs custom code |  |
| Silent drop | Not possible with stock config |  |

**Advisor's choice:** Stock bounce (D-20).
**Notes:** Best practice: requirements set no error text; a visible refusal is easier for reviewers to verify. No override.

### Q17: Which stanzas does the rule cover besides chat messages?

| Option | Description | Selected |
|--------|-------------|----------|
| Stock coverage | Messages with body or subject refused, room private messages off, roster locked; body-less typing, presence and IQ pass |  |
| Also refuse subscriptions and typing from non-friends | Needs a small Erlang module | ✓ |
| Every stanza from a non-friend | Breaks MUC and disco (XMPP-03) |  |

**Advisor's choice:** Refuse every stanza from a local sender outside the roster, including subscriptions, typing and presence (D-21). Originally stock coverage with two known limits.
**Notes:** Requirement XMPP-04 and criterion 4 name personal messages. The residual subscription request from a banned user touches requirements-v4.txt §2.3.5 "in any way"; closing it needs custom Erlang, so the user should confirm the reading. Added from Q25 coherence: the filter must also cover messages stored for offline recipients; research confirms `mod_block_strangers` filters the offline hook in 26.09.1.
**Revised after review:** the two accepted limits (directed-presence bypass, subscription requests and typing from a banned user) broke requirements-v4.txt §2.3.5 and §2.3.6 and the PROJECT.md Key Decision; D-21 now has no known limits and D-34 tests them.
**Revised in cross-phase reconcile:** D-21 notes that mediated room invitations are off (D-27) and that direct invitations meet the filter, because Phase 7 D-29 says a banned user cannot invite the banner and a MUC invitation would otherwise reach the banner from the room address.

### Q18: How is ejabberd kept in step, and what if it is unreachable?

| Option | Description | Selected |
|--------|-------------|----------|
| After-commit push plus non-blocking reconcile at start, repeated on an interval | Push failure logged; reconcile heals drift | ✓ |
| After-commit push plus retry queue | In-memory queue lost on restart; still needs a start reconcile |  |
| Periodic reconcile only | A ban leaks for one interval; fails criterion 4 when tested at once |  |

**Advisor's choice:** After-commit push plus reconcile every 5 minutes (D-22).
**Notes:** Prior decision: backend rule file after-commit pattern; Core Value (startup must not wait for Jabber). The ADVICE entry left the interval open; this discussion set 5 minutes (about 300 roster reads per run at this scale). One task also reconciles MUCs and outcasts (K008).
**Revised in cross-phase reconcile:** D-22 manages only roster items whose JID is a user on `a.chat.test` and leaves other domains in place, so the reconcile does not remove Phase 10 bridge contacts (10-CONTEXT D-24, Claude's Discretion on gateway roster items).

---

## Public rooms as multi-user chats

### Q19: One MUC per public room, or an independent MUC service?

| Option | Description | Selected |
|--------|-------------|----------|
| Provisioned, full lifecycle | Create, rename, destroy on delete or private, reconcile |  |
| Provisioned, histories separate and stated | Same lifecycle; README says histories are separate | ✓ |
| Independent MUC service | Fails XMPP-03 |  |

**Advisor's choice:** Provisioned with separate histories (D-23, D-25).
**Notes:** Requirement XMPP-03, ROOM-05, ROOM-08, ROOM-09; S-35 after-commit pattern; scope ladder (no bridge in Phase 9). No override.
**Revised after review:** the carried-forward line cited ROADMAP, which does not state the limit; it now cites PROJECT.md Key Decisions, and D-25 is marked as a reading of XMPP-03 for the user to confirm.

### Q20: What is a mirrored room's address?

| Option | Description | Selected |
|--------|-------------|----------|
| `room-<chat_id>@conference.a.chat.test`, web name as title | Survives renames | ✓ |
| `<room-name>@conference.a.chat.test` | Rename means destroy and recreate |  |
| Name address plus hidden id alias | ejabberd has no room aliases |  |

**Advisor's choice:** Stable id (D-24).
**Notes:** Judgment: ROOM-09 allows renames; one title update beats destroy, recreate and re-ban. Independent of the S-11 charset. No override.

### Q21: How does MUC presence relate to web membership?

| Option | Description | Selected |
|--------|-------------|----------|
| Independent; only room-banned users refused | No join callback; member count stays web-only | ✓ |
| Members-only MUC synced from `chat_members` | Jabber users must join on the web first |  |
| MUC join creates web membership | Needs custom hook or watcher bot |  |

**Advisor's choice:** Independent (D-26).
**Notes:** Requirement ROOM-04 and requirements-v4.txt §5 ("may be joined by any authenticated user unless banned"); consistent with separate histories. No override.

### Q22: Which web moderation state carries over to the MUC?

| Option | Description | Selected |
|--------|-------------|----------|
| Bans as outcasts plus owner and admins mapped | Bans and config could change inside ejabberd |  |
| Bans as outcasts only; moderation stays on the web | `room_bans` stays the source; outcast kicked at once | ✓ |
| Nothing live; reconcile at intervals | Breaks "at once" in MOD-09 |  |

**Advisor's choice:** Bans as outcasts only (D-27).
**Notes:** Prior decision S-10 and K035; MOD-09. Verified in `mod_muc_room.erl` that outcast removes the occupant with status 301. No override.
**Revised in cross-phase reconcile:** D-27 creates mirrored rooms with `allow_user_invites: false` and no moderator occupants, so occupants cannot send mediated invitations; this keeps Phase 7 D-29 (a banned user cannot invite the banner).

### Q23: Can Jabber users create their own MUC rooms?

| Option | Description | Selected |
|--------|-------------|----------|
| No; backend admin API only | Room list equals the public catalog | ✓ |
| Yes, temporary rooms | List no longer matches; `room-<id>` squatting |  |

**Advisor's choice:** No (D-28).
**Notes:** Judgment: no requirement asks for Jabber-only rooms; stock `access_create` is all, so one config line. No override.

### Q23a (added by advisor, not in ADVICE): Are mirrored rooms anonymous?

| Option | Description | Selected |
|--------|-------------|----------|
| Non-anonymous | Every occupant sees the real address of the others | ✓ |
| Semi-anonymous (stock) | A user can pick another user's name as nickname and hide behind it |  |

**Advisor's choice:** Non-anonymous (D-29).
**Notes:** Judgment: usernames are public on the web anyway; showing real addresses stops nickname impersonation with one room option.

---

## Enabled Jabber feature set

### Q24: Which client-facing modules stay enabled?

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal | Clients degrade without vCard, carbons, stream management |  |
| Stock minus bypassers | Off: registration, HTTP upload, PubSub and avatar, proxy65, STUN/TURN, MQTT, push, MAM, anonymous login | ✓ |
| Stock minus bypassers plus MAM | Second message store; pre-empts Phase 10 |  |

**Advisor's choice:** Stock minus bypassers (D-30).
**Notes:** Requirement: REQUIREMENTS.md Out of Scope (HTTP upload, PubSub, Jingle), XMPP-14 defers MAM; `mod_register` would let clients change or delete credentials. `mod_fail2ban` added to the off list from Q3. No override.
**Revised after review:** D-30 names the conflict with the `.claude/CLAUDE.md` J1 MAM must-ship item; REQUIREMENTS v2 XMPP-14 wins.

### Q25: Is a message to an offline Jabber user stored?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, via `mod_offline`, after the friend and ban filter | Matches requirements-v4.txt §5 offline delivery | ✓ |
| No | Sender gets an error; looks like a bug |  |

**Advisor's choice:** Yes (D-31).
**Notes:** Judgment: requirements-v4.txt §5 "Messages sent to offline users are persisted"; XMPP-14 defers it but does not forbid it. The advisor required the check to sit on the send path; with D-18 the filter is `mod_block_strangers`, which runs on the recipient side, so D-21 instead requires it to cover the offline hook, and D-34 tests an offline recipient. Refinement, not an override.
**Revised after review:** D-31 and the Phase Boundary state that offline storage is pulled forward from v2 XMPP-14 because of §5, and that carbons and stream management stay on untested.

---

## Reviewer's Jabber client and proof of the criteria

### Q26: What does c2s transport security look like?

| Option | Description | Selected |
|--------|-------------|----------|
| STARTTLS required, self-signed cert with explicit names, kept on the volume | One trust prompt | ✓ |
| STARTTLS optional | Clients refuse PLAIN over clear text; passwords in clear |  |
| Direct TLS on 5223 too | Second port and docs; no requirement |  |

**Advisor's choice:** STARTTLS required (D-32).
**Notes:** Best practice: ejabberd default listener requires STARTTLS; extauth means SASL PLAIN. ejabberd issue #2863 (auto cert issued for localhost) motivates explicit names. No override.
**Revised after review:** D-32 keeps the certificate on the D-09 volume and generates it at first start; the discretion item no longer allows image build.
**Revised in cross-phase reconcile:** D-32 takes the certificate names from D-08's vhost and conference host values, because Phase 10 runs server B from the same image (10-CONTEXT D-01, D-03). It no longer says port 5223 does not exist: host port 5223 is server B's STARTTLS c2s port (10-CONTEXT D-03), and server A has no direct-TLS listener.

### Q27: Which client settings does the documentation give?

| Option | Description | Selected |
|--------|-------------|----------|
| One named client | Gajim has no maintained macOS build |  |
| Any client, four generic settings, verified examples, hosts line as fallback | Works on any reviewer OS | ✓ |
| Hosts file for everyone | Needs admin rights on the reviewer machine |  |

**Advisor's choice:** Generic settings with examples (D-33).
**Notes:** Requirement: PROJECT.md Constraints (Verification: nothing may depend on what a reviewer lacks). README layout is Phase 8 (S-46). No override.

### Q28: How does Phase 9 prove criteria 1 to 4?

| Option | Description | Selected |
|--------|-------------|----------|
| slixmpp smoke check via `docker compose run --rm xmpp-smoke` | Real stack, one command, non-zero on failure | ✓ |
| slixmpp tests in pytest against an ejabberd testcontainer | Rebuilds compose inside pytest |  |
| Manual checklist only | No Python XMPP code; criterion 4 by hand |  |

**Advisor's choice:** Smoke check plus one manual real-client login in UAT (D-34).
**Notes:** Prior decision: `scripts/smoke.py` pattern; K018. The advisor added the offline-recipient and post-ban cases from Q17 and Q25. No override.
**Revised after review:** D-34 also checks the banned-pair subscription, typing and presence cases and the directed-presence path, after the D-21 revision.
**Revised in cross-phase reconcile:** D-34 also checks that an occupant's mediated room invitation is refused, after the D-27 revision.

### Q29: Where does the slixmpp code live?

| Option | Description | Selected |
|--------|-------------|----------|
| Separate top-level package and image, shared connect module | Backend image untouched; smoke and load test share code | ✓ |
| Backend dev dependency | Backend image builds with `--no-dev` |  |
| One standalone script per purpose | Copied TLS and connect logic (K010) |  |

**Advisor's choice:** Separate package and image (D-35).
**Notes:** Prior decision: ARCHITECTURE Recommended Project Structure keeps Jabber tools out of the core; `backend/Dockerfile` uses `uv sync --locked --no-dev`; K008 (two call sites), K010. No override.
**Revised after review:** D-35 no longer forbids slixmpp in the backend for a bridge; where bridge code runs is S-57 (Phase 10).

---

## Added in cross-phase reconcile

### Q30: How does server B run the same image without Phase 9's friends-only rules?

Phase 10 runs server B from the Phase 9 image with internal auth and no web app, and states that no friends-only rule applies between B's users (10-CONTEXT D-01). Phase 9's config locks the roster and drops senders outside it, so B users could neither add contacts nor message each other.

| Option | Description | Selected |
|--------|-------------|----------|
| One env switch for local friends-only enforcement, on by default, off on B | Roster lock, local `mod_block_strangers` and custom filter go together; independent of auth method | ✓ |
| Tie the rules to the auth method (off with internal auth) | Breaks server A under the D-01 fallback, which uses internal auth |  |
| Keep the rules on B and offer no B-local messaging | Contradicts Phase 10 D-01, the S-55 owner |  |

**Choice:** One env switch (D-36) [S-50, S-55].
**Grounding:** S-55 is settled by Phase 10 (B-lite with internal auth and free B-local messaging); Phase 9 owns the image (S-50) and must make that topology pure configuration. XMPP-04 binds only users of the web app, which live on A, so A keeps the rules on under either auth variant. One switch for the three parts that always go together follows K006 and K008.

## Claude's Discretion

- Directory names for the ejabberd build context and the slixmpp package, and the smoke service's profile name.
- Internal endpoint path, secret header, extauth HTTP timeout and Settings field names.
- Admin API network restriction and the pinned API version for two-shape commands.
- Healthcheck command, node-name setting, and the certificate path on the volume (generated at first start).
- Roster group name, the D-15 cleanup command, reconcile batching, smoke user count and wait time.

## Deferred Ideas

- MAM, stream resumption, typing states and tested carbons (v2 XMPP-14); Phase 10 switches on `mod_mam` on server A for statistics (S-56), so clients there get an archive as a side effect.
- Private rooms as members-only MUCs.
- Remote contacts (v2 XMPP-12) and rooms across federation (v2 XMPP-13).
- Room message bridging (Phase 10, S-57).
- Browser Jabber access over WebSocket or BOSH.
- A trusted local CA.
- Cross-channel presence (Phase 10 bridge, if built).
