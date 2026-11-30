# Phase 10: Federation, Load Test, Admin Screens and Bridge - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 10-Federation, Load Test, Admin Screens and Bridge
**Areas discussed:** Server B shape and how a reviewer reaches it, Who may send personal messages across federation, Load test command, scenario and report, Federation traffic statistics, Connection dashboard screen layout and behaviour, Site admin seeding across restarts, Bridge identity, direction mechanism and what crosses it, Bridge time box and outcome if dropped
**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Server B shape and how a reviewer reaches it

### Q1: What is server B?

| Option | Description | Selected |
|--------|-------------|----------|
| B-lite | One ejabberd container for b.chat.test, internal auth, own accounts, no backend, DB or web app | ✓ |
| Full second stack | backend-b, db-b, web-b and ejabberd-b under a second project or profile |  |
| Two ejabberds sharing one backend | Each web user homed on A or B through a users.xmpp_home_domain column; Phase 9 auth checks the host |  |

**Advisor's choice:** B-lite (D-01). Needs confirmation: it relies on the remote-domain exemption in D-05.
**Notes:** Source §6 asks for two federating servers with 50+ clients each; nothing asks for a second web app. B-lite is the cheaper valid option named in .claude/CLAUDE.md Federation topology and ARCHITECTURE.md Topology. Only the shared-backend option keeps friends-only literal across federation, at the cost of a migration, a Phase 9 auth change and a heavier login burst on one worker (PITFALLS 17, 18). Added by the advisor: B data on its own named volume (load-test accounts are kept, D-12), and no friends-only rule between B users because B has no web app.
**Revised in cross-phase reconcile:** D-01 now states the start rule Phase 9 settled: plain `docker compose up`, no profile (`09-CONTEXT.md` D-06). Server B runs Phase 9's derived image with internal auth (`09-CONTEXT.md` D-08).
**Revised in cross-phase reconcile:** Phase 9 added one switch for local friends-only enforcement and runs B with it off (`09-CONTEXT.md` D-36), so D-01 now names that switch as how B has no friends-only rule.

### Q2: How do accounts on server B exist so a reviewer can check A-to-B messaging by hand?

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed demo accounts on B from env | Created at B first start with documented credentials |  |
| In-band registration open on B | Reviewer registers from their Jabber client |  |
| No standing B accounts | Load test registers its own; README gives one ejabberdctl register command | ✓ |

**Advisor's choice:** No standing B accounts (D-02).
**Notes:** PROJECT.md Key Decision and ROADMAP Phase 8 criterion 3: demo data only by command or flag, nothing by default (DEPL-05). ejabberdctl register is the documented container path (processone CONTAINER.md). In-band registration depends on the reviewer's client.
**Revised in cross-phase reconcile:** the B account command now uses the service name `ejabberd-b`, because Phase 9 names server A's service `ejabberd`; the old name `xmpp-b` did not follow that naming.

### Q3: Is server B's c2s port published on the host?

| Option | Description | Selected |
|--------|-------------|----------|
| Published on a second host port from env | ${XMPP_B_C2S_PORT:-5223}:5222 | ✓ |
| Not published | Manual check through a scripted slixmpp smoke command |  |
| Published only under an opt-in profile or flag | Extra config path |  |

**Advisor's choice:** Published on host port 5223 from env (D-03).
**Notes:** ROADMAP criterion 1 is checked by hand by reviewers. Mirrors the settled A port (S-48). Every port is a setting with a working default (rule file Config).

---

## Who may send personal messages across federation

### Q4: Which inbound one-to-one messages from a remote domain reach a local user?

| Option | Description | Selected |
|--------|-------------|----------|
| Any sender on the federated peer domain | No friendship needed; one per-domain rule | ✓ |
| Only mutual roster subscriptions | Jabber-native consent; load test must pre-subscribe 50+ pairs |  |
| Any remote domain at all | No rule; safety depends on port 5269 staying internal |  |

**Advisor's choice:** Any sender on the peer domain (D-05). Needs confirmation: it relaxes the PROJECT.md friends-only Key Decision for remote senders.
**Notes:** REQUIREMENTS XMPP-05 and XMPP-06 need delivery both ways; remote JIDs cannot be web friends because XMPP-12 is v2. PITFALLS 16 recommends accepting s2s delivery for the demo. ejabberd docs: mod_block_strangers access with a server ACL whitelists a domain. The mechanism itself is Phase 9 (S-53), so CONTEXT records only the rule.
**Revised after review:** the exemption narrows a locked PROJECT.md Key Decision, so CONTEXT now makes the user's confirmation a gate before execution (Status, D-05); if refused, D-01 switches to two ejabberds sharing one backend.
**Revised in cross-phase reconcile:** D-05 contradicts the literal XMPP-04 in REQUIREMENTS.md, and that text was not changed anywhere a verifier checks. D-05 now says that on confirmation XMPP-04 is narrowed to local senders with the peer-domain exemption beside it before verification, and the README line under "Interpretations and known limits" names XMPP-04. The exemption itself stays: the source requires messages between servers A and B (requirements-v4.txt §6), and a B-lite user can never be a web friend.

### Q5: May a local user send one-to-one messages to remote JIDs under the same rule?

| Option | Description | Selected |
|--------|-------------|----------|
| Symmetric | Local users may message any JID on the peer domain; s2s only with the peer | ✓ |
| Outbound only to roster entries | No stock ejabberd mechanism |  |
| Outbound unrestricted | Server dials any domain a client names |  |

**Advisor's choice:** Symmetric (D-06).
**Notes:** ejabberd top-level s2s_access (default all) can reuse the same peer ACL. Requirement XMPP-05 "both directions".

### Q6: Can a local user stop a specific remote sender?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, through the Jabber client block list | XEP-0191, ejabberd mod_blocking, no web UI | ✓ |
| No per-sender blocking | Documented as a known limit |  |
| Only by removing the peer domain | Admin-level, ends federation for everyone |  |

**Advisor's choice:** Client block list (D-07).
**Notes:** Best practice: XEP-0191 §6 matches a single JID or a whole domain; source §2.3.5 bans are between web users and cannot target remote JIDs.

### Q7: Where is the allowed-peer-domain rule configured?

| Option | Description | Selected |
|--------|-------------|----------|
| Derived from the two vhost settings | Each server's peer is the other vhost; no new knob | ✓ |
| One env setting XMPP_FEDERATED_DOMAINS | Explicit list; repeats the vhosts |  |
| Static per-server config files | Literals in YAML |  |

**Advisor's choice:** Derived from the vhost settings (D-08).
**Notes:** Rule file Config (every domain a setting) and global K006 (no knob for a hypothetical third server). EJABBERD_MACRO_* carries env values into ejabberd config (CONTAINER.md).

---

## Load test command, scenario and report

### Q8: What is the one documented command?

| Option | Description | Selected |
|--------|-------------|----------|
| docker compose run --rm loadtest | Service under a loadtest profile; naming it enables the profile | ✓ |
| docker compose --profile loadtest run --rm loadtest | Same, with a redundant flag |  |
| ./scripts/loadtest.sh wrapper | Needs bash; repeats depends_on |  |

**Advisor's choice:** docker compose run --rm loadtest (D-09).
**Notes:** Docker Compose profiles docs: a targeted service starts with its profile. Works on every reviewer OS; exit code passes through. Matches PITFALLS 18 and ARCHITECTURE loadtest row.
**Revised in cross-phase reconcile:** Phase 9 D-05 has the load test create its server-A accounts with a backend CLI command, and a slixmpp container cannot run `docker compose run backend`. Two commands would break XMPP-06 ("started by one documented command"). D-09 now adds a one-shot `loadtest-accounts` service in the `loadtest` profile, built from the backend image, which `loadtest` waits on with `condition: service_completed_successfully`.

### Q9: What scenario runs by default?

| Option | Description | Selected |
|--------|-------------|----------|
| 50 per side, fixed pairs, 10 messages each way, ramp about 10/s | Flags override; exact per-pair accounting | ✓ |
| 60 per side | Margin above "50+" |  |
| Fan-out to random B clients | Non-deterministic accounting |  |

**Advisor's choice:** 50 per side, fixed pairs, 10 messages each way per pair, ramp about 10 per second (D-10).
**Notes:** Source §6 "50+ clients" and "A to B and back"; XMPP-06 "50 or more". Ramp is the PITFALLS 18 guard against login bursts. Correction: the advice stated 1000 messages per direction; 50 pairs times 10 is 500, which CONTEXT records.

### Q10: What does the report contain, and when does the command fail?

| Option | Description | Selected |
|--------|-------------|----------|
| Summary per direction; non-zero exit on any failed login or lost message | Latency reported, not gated | ✓ |
| Same plus non-zero exit when p95 exceeds 3 s | Gates on a target written for web delivery |  |
| Report only, always exit 0, plus a JSON file | Hides loss; file has no consumer |  |

**Advisor's choice:** Summary per direction with exit on loss or failed login (D-11).
**Notes:** XMPP-06 asks how many arrived and how fast, with no threshold; the 3-second target in source §3 is for web delivery. Decided by the advisor where ADVICE left it open: a message not received within 30 seconds counts as lost, so "lost" is well defined (ADVICE named 30 s as an example).

### Q11: What happens to the load-test accounts?

| Option | Description | Selected |
|--------|-------------|----------|
| Created idempotently with a prefix and kept | loadtest-a-NNN, loadtest-b-NNN | ✓ |
| Created and deleted every run | Deletion cascade on A can fail |  |
| Created once and hidden on A | New flag and filters in every user query |  |

**Advisor's choice:** Created idempotently and kept (D-12).
**Notes:** DEPL-05 (nothing by default) holds because only the command creates them. The source has no global user directory, so they are not visible. K035: on A they go through the user-creation path, not the rate-limited public route; the exact path follows S-49 (Phase 9).
**Revised after review:** D-12 now names the shared user-creation function from D-22.
**Revised in cross-phase reconcile:** D-12 now says the server-A accounts come from the backend CLI command that Phase 10 builds (`09-CONTEXT.md` D-05), run by the `loadtest-accounts` service. The load-test container registers only its B accounts. The "internal route" option is removed from Claude's Discretion.
**Revised in cross-phase reconcile:** Phase 8 retires deleted usernames (`08-CONTEXT.md` D-11), so a deleted load-test account's name answers 409 on re-creation and is not "already exists". D-12 now makes the command name it and exit non-zero, with `docker compose down -v` as the reset, as the demo seed does (`08-CONTEXT.md` D-16); skipping it would only move the failure to a login.
**Revised in cross-phase reconcile:** D-12 now says "already exists" means a `users` row with that name. A 409 alone is not that test, because a retired name (a `usernames` row with no `users` row, `08-CONTEXT.md` D-11) answers 409 too and stays a failure.

---

## Federation traffic statistics

### Q12: What is the source of the federation message counts?

| Option | Description | Selected |
|--------|-------------|----------|
| ejabberd mod_mam on SQL, aggregated by remote domain and direction | Counts all real federated chat traffic, persists | ✓ |
| mod_metrics UDP counters | Counts all stanzas, no domain breakdown, IPv4-only target |  |
| Load-test results recorded with the backend | Only load-test traffic |  |
| MAM plus s2s counts plus last load-test result | Largest surface |  |
| Sampled s2s connection counts | Connections, not traffic |  |

**Advisor's choice:** mod_mam on SQL for server A (D-13). Needs confirmation: it fixes Phase 9 storage and turns on an archive that XMPP-14 defers.
**Notes:** XMPP-09 and ROADMAP criterion 4 require real measurements. .claude/CLAUDE.md Dashboard data names MAM aggregation as the most promising source. ejabberd pg schema has bare_peer, kind and an indexed timestamp; direction must be read from the stored stanza (mod_mam_sql store ignores it), with a combined count as fallback. Added by the advisor: peers on A's own vhost and its subdomains are excluded, otherwise bridge traffic to gw.a.chat.test would count as federation.
**Revised after review:** D-13 said Phase 9's config carries SQL MAM, but Phase 9 D-09 and D-30 keep Mnesia and switch MAM off; Phase 10 now adds `mod_mam` `db_type: sql` itself. K035 needs deletion and retention rules: rows are never pruned and a deleted user's rows go with the account. In D-14, the "Messages exchanged" fallback is dropped so the screen has one layout; direction is read from the stored stanza's `from` address.

### Q13: Which figures does the statistics screen show?

| Option | Description | Selected |
|--------|-------------|----------|
| Per remote domain in and out, plus server-wide s2s connection counts | One GROUP BY plus two API calls | ✓ |
| Plus the last load-test summary | Needs an ingest path |  |
| Totals only | No domain breakdown |  |
| Per-domain counts plus a per-minute chart | New dependency |  |

**Advisor's choice:** Per remote domain in and out, plus s2s connection counts (D-14).
**Notes:** Judgment: smallest screen that shows real traffic by peer; reuses the dashboard API client; no chart dependency.
**Revised after review:** D-14 now has one layout, "Messages in" and "Messages out"; the spike-dependent "Messages exchanged" fallback is removed.

### Q14: Over what window are the counts kept?

| Option | Description | Selected |
|--------|-------------|----------|
| All time plus last hour and last 5 minutes from stored rows | Survives restarts | ✓ |
| Since server start, reset on restart | Looks like a bug after a restart |  |
| Rolling 24 hours only | Hides older traffic |  |

**Advisor's choice:** All time, last hour, last 5 minutes (D-15).
**Notes:** Judgment: archive rows persist and the timestamp is indexed. The K029 plan check on the archive query is left to research (CONTEXT Claude's Discretion).

### Q15: If MAM is the source, may Jabber clients fetch their own archive?

| Option | Description | Selected |
|--------|-------------|----------|
| Allow it, lock archiving on, README notes it as incidental | Stock config only | ✓ |
| Keep it server-side | No stock switch; needs a custom module |  |
| Avoid by not using MAM | Weaker stats |  |

**Advisor's choice:** Allow, lock archiving on, note as incidental (D-16).
**Notes:** mod_mam options have no switch that blocks client queries; XMPP-14 is v2, not Out of Scope, so an unclaimed extra does not contradict REQUIREMENTS.
**Revised after review:** client archive retrieval is the archive part of v2 XMPP-14, so D-16 now says it is delivered early, lists it under the README known limits and makes it a user confirmation before execution.

---

## Connection dashboard screen layout and behaviour

### Q16: How are the two screens organised and labelled?

| Option | Description | Selected |
|--------|-------------|----------|
| One /admin page with two tabs | "Connection dashboard" and "Federation traffic statistics" | ✓ |
| Two pages with two menu entries | Second admin item in the menu |  |
| One page with two stacked sections | Reads as one screen |  |

**Advisor's choice:** One page, two tabs (D-17).
**Notes:** 02-CONTEXT.md D-22 reserves one "Admin" item before Sign out; source §6 names two screens. Radix Tabs is in the pinned stack.
**Revised after review:** the second tab uses the source §6 wording "Federation traffic info/statistics".

### Q17: Which servers does the dashboard show?

| Option | Description | Selected |
|--------|-------------|----------|
| Server A only | One outbound client; A's s2s links show the federation | ✓ |
| A and B side by side | Second API, partial-outage states |  |
| A in full plus B's s2s counts | Mirrors A's numbers |  |

**Advisor's choice:** Server A only (D-04).
**Notes:** Judgment: XMPP-08 is met by A's view; B's side appears in the load-test report.

### Q18: What columns does the connection list show?

| Option | Description | Selected |
|--------|-------------|----------|
| JID, resource, IP, connection type, connected for; s2s incoming and outgoing counts | Only what the API measures | ✓ |
| JID and connected since only | Thin |  |
| Every connected_users_info field | Noise on one node |  |

**Advisor's choice:** Five client columns plus s2s counts (D-18). Needs confirmation: XMPP-08 says "lists the server-to-server links", but the API gives only counts.
**Notes:** ejabberd admin API reference: connected_users_info fields; incoming_s2s_number and outgoing_s2s_number return integers; no command lists links with a domain. Labelling counts with the configured peer would be an assumed, not measured, value. Added by the advisor: research re-checks for a per-link command and uses it if found.
**Revised after review:** XMPP-08 asks for a list, so D-18 now shows one row per direction with "Remote domain", "Direction" and "Connections". The domain is the peer, the only one D-06 lets connect, so it is enforced by config, not assumed. The 26.09 API index lists only three s2s commands; a per-link command found by research replaces the rows.

### Q19: How does the data refresh, and what shows when ejabberd is unreachable?

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-refresh every 5 s; banner over the last data on 503 | Built-in query polling | ✓ |
| Manual Refresh button | Static during the load test |  |
| Live push over the WebSocket | Worker plus admin-only fan-out |  |

**Advisor's choice:** 5-second refresh, banner "Jabber server unavailable" (D-19).
**Notes:** TanStack Query refetchInterval keeps the last good data on error; the 503 mapping is in the rule file Errors table.
**Revised after review:** D-19 now states that both admin endpoints answer 503 when ejabberd is unreachable, including statistics.

### Q20: What does a non-admin see if they open the admin URL directly?

| Option | Description | Selected |
|--------|-------------|----------|
| Menu entry hidden; "Not allowed" page; API 403 | Visible refusal | ✓ |
| Menu entry hidden; silent redirect home | Refusal not demonstrable |  |
| Menu entry hidden; not-found page | No such page exists |  |

**Advisor's choice:** "Not allowed" page with API 403 (D-20).
**Notes:** ROADMAP criterion 3 "other users are refused" is clicked through by reviewers; reuses the App.tsx guard pattern.

---

## Site admin seeding across restarts

### Q21: What are the default credentials and env names?

| Option | Description | Selected |
|--------|-------------|----------|
| ADMIN_EMAIL=admin@chat.test, ADMIN_PASSWORD=admin12345, username fixed "admin" | Matches .test domains | ✓ |
| ADMIN_EMAIL=admin@example.com, ADMIN_PASSWORD=changeme123 | Other domain family |  |
| Random password printed to the log | No documented default |  |

**Advisor's choice:** admin@chat.test / admin12345, username admin (D-21).
**Notes:** XMPP-07 and ROADMAP criterion 3 require documented defaults. 01-CONTEXT.md D-08 (8 characters), D-09 (.test accepted), D-10 (admin reserved). S-54 settles the is_admin flag.
**Revised after review:** the D-21 reversibility note said Phase 8 reads `users.is_admin`, but Phase 8 runs first; it now names the admin policy check and the `me` schema.

### Q22: What does a later start do when the admin row exists?

| Option | Description | Selected |
|--------|-------------|----------|
| Nothing: create only if missing | UI password change survives restarts | ✓ |
| Reconcile at every start | Reverts a UI password change |  |
| Create if missing and re-assert is_admin | Guards against a writer that does not exist |  |

**Advisor's choice:** Create only if missing (D-22).
**Notes:** XMPP-07 says "created at first start". K035: the password has one owner, the change and reset flows (AUTH-07, AUTH-08). Seeding cannot reuse AuthService.register (refuses "admin", rate-limited).
**Revised after review:** D-22 now names the shared user-creation function below the register limiter; the reserved-name check stays in `UserCreate` on the public route. A retired `admin` name skips the seed with a warning.
**Revised in cross-phase reconcile:** D-22 now calls the bulk command Phase 10's (D-12), as `09-CONTEXT.md` D-05 does; both files had named the other phase as its builder.

### Q23: Can the site admin delete their own account?

| Option | Description | Selected |
|--------|-------------|----------|
| No, refused | Special case in the Phase 8 flow |  |
| Yes, recreated on the next start | Falls out of create-if-missing | ✓ |
| Yes, never recreated | Needs a seeded marker |  |

**Advisor's choice:** Yes, recreated on the next start (D-23).
**Notes:** AUTH-10 holds for every user; S-54 makes the admin a normal row; no extra code.
**Revised after review:** Phase 8 D-11 retires deleted usernames in the shared creation path, so recreation is not guaranteed. D-23 now follows Phase 8's rule [S-45]: under retirement the seed skips and that volume has no site admin; an Assumed line is added.
**Revised in cross-phase reconcile:** Phase 8 has decided retirement in D-11 (pending the user's confirmation of that reading), so D-23 now states it as Phase 8's decision, the Assumed line becomes a "Phase 8 decided" line, and D-23 notes that Phase 8's fallback, which frees the name, lets the next start recreate the admin.

---

## Bridge identity, direction mechanism and what crosses it

### Q24: Which identity and mechanism does the bridge use?

| Option | Description | Selected |
|--------|-------------|----------|
| Gateway component on gw.a.chat.test | slixmpp ComponentXMPP in the backend; web users appear as alice@gw.a.chat.test | ✓ |
| Same login JIDs via send_message API and MAM tailing | No slixmpp in the path; reads ejabberd tables; loop marker needed |  |
| Shadow XMPP session per web user | Up to 300 extra sessions; auth bypass |  |

**Advisor's choice:** Gateway component (D-24). Needs confirmation: Jabber users see a second contact address per person.
**Notes:** XMPP-10 requires slixmpp in the bridge code. ARCHITECTURE.md Level 2 rates the gateway the best candidate. Loops are impossible by routing; policy and the S-02 create path apply directly. Added by the advisor (D-26): every new dialog message, from the web or the bridge, goes to the other participant's login JID, never to the author; only local web users may send through the bridge.
**Revised in cross-phase reconcile:** D-26 now covers delivery past Phase 9's stranger filter. A gateway address is never in a roster, because the roster is exactly the friend list and the reconcile removes extra items (`09-CONTEXT.md` D-11, D-22). So, only if the bridge ships, `gw.a.chat.test` is admitted in the `mod_block_strangers` `access` rule and the custom filter (`09-CONTEXT.md` D-18, D-19). The roster-push option is removed from Claude's Discretion.
**Revised in cross-phase reconcile:** D-26 no longer admits `gw.a.chat.test` in the custom filter. `09-CONTEXT.md` D-18 limits that filter to user accounts on the local vhost, so a subdomain sender is governed only by the D-19 `access` rule, which is the one place D-26 now admits the gateway.

### Q25: Which web chats are bridged?

| Option | Description | Selected |
|--------|-------------|----------|
| Personal dialogs only | README says room histories are separate | ✓ |
| Dialogs plus public rooms if Phase 9 maps them to MUC | MUC impersonation problem |  |
| Dialogs and rooms both required | Raises the odds of a total drop |  |

**Advisor's choice:** Personal dialogs only (D-25).
**Notes:** XMPP-11 speaks of "the recipient's Jabber client"; XMPP-03 covers rooms through Phase 9 MUC; .claude/CLAUDE.md J4 notes a bot cannot impersonate users in a MUC.

### Q26: What crosses the bridge besides plain text?

| Option | Description | Selected |
|--------|-------------|----------|
| Text only; "[attachment: <file name>]" placeholder; no edits, deletes, replies | No URL setting, no auth leak | ✓ |
| Text plus a download link | Link needs a web sign-in |  |
| Text only; attachment messages not bridged | Silent gaps |  |

**Advisor's choice:** Text plus placeholder (D-27).
**Notes:** Judgment: REQUIREMENTS Out of Scope lists HTTP file upload; the placeholder avoids silent loss.

### Q27: What happens to a Jabber message the web side refuses?

| Option | Description | Selected |
|--------|-------------|----------|
| XMPP error to the sender, nothing stored | Standard RFC 6120 error stanza | ✓ |
| Dropped silently | Sender thinks it arrived |  |
| Refused at ejabberd before delivery | Stanza size is not body bytes |  |

**Advisor's choice:** XMPP error, nothing stored (D-28).
**Notes:** RFC 6120 §8.3 error conditions; XEP-0191 uses service-unavailable for blocked senders. S-08 limits text to 3072 bytes. Refinement by the advisor: policy-violation for oversize text, service-unavailable for policy refusals.
**Revised in cross-phase reconcile:** D-28 now refuses not-friends and ban cases with `policy-violation` "Messages from strangers are rejected", as `09-CONTEXT.md` D-20 does for the same rule, so the error does not depend on the recipient address. Oversize text gets `not-acceptable`; a sender outside `a.chat.test` keeps `service-unavailable`.

---

## Bridge time box and outcome if dropped

### Q28: How big is the time box, and when does it start?

| Option | Description | Selected |
|--------|-------------|----------|
| Half a day after criteria 1 to 4 pass | Go/no-go spike first | ✓ |
| One full day after criteria 1 to 4 pass | Eats final verification time |  |
| No fixed length, stop on a blocker | Contradicts "time-boxed" |  |

**Advisor's choice:** Half a day, after criteria 1 to 4, with a go/no-go spike (D-29).
**Notes:** XMPP-11 and ROADMAP criterion 5 say time-boxed; source §6 makes Jabber conditional on finishing earlier work; PROJECT.md Key Decision orders the bridge last.

### Q29: What counts as shipped?

| Option | Description | Selected |
|--------|-------------|----------|
| Both directions pass an automated end-to-end test | Plus one policy refusal and one hand check | ✓ |
| One direction ships | Contradicts XMPP-11 |  |
| Hand demonstration only | No regression guard |  |

**Advisor's choice:** Automated test of both directions and one refusal (D-30).
**Notes:** XMPP-11 names both directions; K018 and K020 require evidence that fails when behaviour breaks; XMPP-04 requires the refusal.

### Q30: If dropped, what happens to the code, and what does the README say?

| Option | Description | Selected |
|--------|-------------|----------|
| Code removed; one README sentence | Easy to misread |  |
| Code kept behind a disabled flag | Dead code (K015), speculative flag (K006) |  |
| Code removed; README support-level table | Works for both outcomes | ✓ |

**Advisor's choice:** Code never merged; README support-level table (D-31).
**Notes:** AGENTS.md K011 (explicit decision on abandoned code), global K015; source §6 "choose jabber protocol support level you can afford".
**Revised after review:** the project uses no main-branch merges (`.planning/config.json` branching_strategy none), so D-31 now forks the bridge branch from the Phase 10 working branch and a drop means it is never merged into it.
**Revised in cross-phase reconcile:** Phase 9 ships offline storage (`09-CONTEXT.md` D-31), so D-31 marks it supported in the README table, and the Phase Boundary and Deferred Ideas no longer list it as v2.

---

## Claude's Discretion

- ejabberd mechanics for the peer-domain rule (mod_block_strangers ACL, s2s_access, EJABBERD_MACRO_*, mod_blocking), verified in the federation spike.
- How the load-test container creates A accounts within S-49, its password default, and raising ejabberd shaper limits if throttling appears.
  **Revised in cross-phase reconcile:** A accounts come from the D-12 backend command; the open item is now how the load-test container creates B accounts.
- How the backend reaches A's archive tables, how direction is read, and the K029 plan check on the archive query.
- Whether a per-link s2s listing command exists in ejabberd 26.09.
- Admin API paths, the admin policy function name, query retry settings.

**Revised after review:** the per-link s2s item now only swaps D-18's row source; direction extraction is fixed to the stanza's `from` address; the site-admin check is a `app/policy.py` function asked by the admin service, not a dependency.
- Roster push for gateway contacts, component reconnect, behaviour when the recipient has no Jabber session.
  **Revised in cross-phase reconcile:** roster push for gateway contacts is removed; D-26 admits the gateway domain in Phase 9's `access` rule instead.
- Code context: Phase 10 extends Phase 9's ejabberd admin API client with its read commands and reuses its URL and timeout Settings instead of adding a second client (K010).
- README wording for the exemption, the two addresses and the incidental archive.

## Deferred Ideas

- Admin actions on the dashboard (kick a session, close an s2s link).
- Server B on the dashboard; last load-test result on the statistics screen; traffic charts and export.
- Bridging rooms to MUC; presence for gateway contacts.
- XMPP-12, XMPP-13, XMPP-14 (v2).
- More site admins or an admin-management screen; a web UI for peer domains; a third server or public federation.
