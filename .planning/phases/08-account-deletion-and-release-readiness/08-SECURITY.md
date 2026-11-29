---
phase: "08"
slug: "account-deletion-and-release-readiness"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-11-29"
---

# Phase 08 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| browser -> DELETE /api/v1/users/me | password is untrusted input; account comes only from the session cookie | current password (secret) |
| server -> hub after commit | socket closes and events leave the process only after commit | user ids |
| concurrent requests -> PostgreSQL | deletion races joins, bans, sends, uploads, registrations | room, chat, user, attachment rows |
| browser -> GET /api/v1/attachments/{id} | every download, Range included, is re-authorised | file bytes |
| browser -> POST /api/v1/auth/register | username registry primary key is the race-safe check | username, email |
| server -> browser over /ws | user.deleted carries one integer id | user id |
| operator shell -> python -m app.seed / capacity / explain | run only against their own compose project or the stack database | demo data |
| repository -> public GitHub / Actions runner | tracked files and history become public; CI runs with a read-only token | source, author email |

---

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-08-01 | Spoofing | DELETE /api/v1/users/me with a stolen session | high | mitigate | services/user.py:37 verify_password before writes; 403 "Current password is incorrect" (user.py:42); UAT 08 test 1 | closed |
| T-08-02 | Tampering | cross-site account deletion | medium | mitigate | samesite="lax" (auth.py:50, users.py:32); password in JSON body | closed |
| T-08-03 | Elevation of privilege | deleting another account | high | mitigate | route @router.delete("/me") with Depends(current_user) only (users.py:20-24) | closed |
| T-08-04 | Denial of service | deadlock with owner send or invitation | medium | mitigate | DeadlockDetected restart and 409 (user.py:75-82); races in test_account_races.py:194,219,258 | closed |
| T-08-05 | Information disclosure | deleted user tabs keep receiving events | medium | mitigate | hub.close_user(user_id, 4401) first after commit (user.py:87,100); UAT 08 test 1 second tab | closed |
| T-08-06 | Spoofing | password guessing via delete endpoint | low | accept | see Accepted Risks; enforce_limit "Too many password attempts" (user.py:35) | closed |
| T-08-07 | Elevation of privilege | join racing a ban | high | mitigate | room_repository.get_for_update in join/ban paths (room.py:116, room_moderation.py:22); test_room_races.py:98 | closed |
| T-08-08 | Information disclosure | download by banned or removed user | high | mitigate | policy.can_read_chat per download (attachment.py:160); test_attachment_access.py:90 | closed |
| T-08-09 | Denial of service | 500 on send or upload racing room delete | medium | mitigate | NoResultFound (message.py:31) and ForeignKeyViolation (attachment.py:141-143) to 404; test_room_races.py:234,254 | closed |
| T-08-10 | Tampering | race tests touching compose database | medium | mitigate | PostgresContainer engine (tests/conftest.py:113); lock_timeout 5s TRUNCATE (test_races/conftest.py:25) | closed |
| T-08-11 | Spoofing | re-registering a deleted username | high | mitigate | pk_usernames registry (0012_create_usernames.py:16); test_account_races.py:311 | closed |
| T-08-12 | Denial of service | registry conflict answering 500 | medium | mitigate | pk_usernames mapped to 409 "Username already taken" (auth.py:109-110) | closed |
| T-08-13 | Tampering | migration on live database | medium | mitigate | backfill INSERT before FK (0012_create_usernames.py:18-19) | closed |
| T-08-14 | Information disclosure | user.deleted audience | low | mitigate | id-only event to related users (test_api/test_account_deletion.py:20-74) | closed |
| T-08-15 | Tampering | wrong ON DELETE clause | high | mitigate | confdeltype table test (test_services/test_account_deletion.py:56) | closed |
| T-08-16 | Denial of service | failing publish skipping after-commit chain | low | mitigate | one run_after_commit per step (user.py:100-109) | closed |
| T-08-17 | Denial of service | deadlock between deletion and owner writes | medium | mitigate | same as T-08-04; test_account_races.py:194,219,258 | closed |
| T-08-18 | Spoofing | username reused while deletion commits | high | mitigate | registry primary key; test_account_races.py:311 | closed |
| T-08-19 | Denial of service | request naming a user under deletion | low | mitigate | FK to 404 "No user named" (friend_request.py:77, user_ban.py:74, room_invitation.py:58); test_account_races.py:346-361 | closed |
| T-08-20 | Elevation of privilege | demo password on public deployment | medium | mitigate | no automatic seed (only README.md:39 command); README.md:32 demo-only label | closed |
| T-08-21 | Tampering | seed overwriting reviewer data | medium | mitigate | conflict check and SystemExit(1) (seed.py:38-48) | closed |
| T-08-22 | Tampering | plan check against developer database | low | mitigate | chat-explain project with down -v (08-06-SUMMARY.md:76); db.rollback() (scripts/explain_plans.py:556) | closed |
| T-08-23 | Tampering | capacity run touching reviewer data | high | mitigate | compose project chat-capacity, WEB_PORT 18080, down -v (README.md:51-54) | closed |
| T-08-24 | Elevation of privilege | issue_session bypassing login limiter | medium | mitigate | callers only auth.py:141 (login) and capacity.py:151; no route | closed |
| T-08-25 | Denial of service | slow consumers starving the hub | medium | mitigate | Queue(maxsize=256) and close 1013 (hub.py:28,122); capacity fails on 1013 (capacity.py:375) | closed |
| T-08-26 | Tampering | room names in owned-room list | medium | mitigate | JSX text; no dangerouslySetInnerHTML in frontend/src | closed |
| T-08-27 | Repudiation | accidental deletion | medium | mitigate | Radix AlertDialog with Cancel (ConfirmDialog.tsx:43) and current password required | closed |
| T-08-28 | Information disclosure | password field kept after failure | low | accept | see Accepted Risks | closed |
| T-08-29 | Information disclosure | deleted user name in open tabs | low | mitigate | user.deleted cache patch (ws/events.ts:166); UAT 08 test 2 | closed |
| T-08-30 | Denial of service | duplicate events causing refetch storms | low | mitigate | idempotence test (ws/events.test.ts:914) | closed |
| T-08-31 | Information disclosure | local paths or secrets in tracked files | medium | mitigate | path grep on HEAD outside .planning prints nothing; 08-11 re-scrub (08-11-SUMMARY.md:40) | closed |
| T-08-32 | Tampering | moved action tag | medium | mitigate | actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 (ci.yml:15) | closed |
| T-08-33 | Elevation of privilege | CI token scope | low | mitigate | permissions: contents: read (ci.yml:7-8); no secrets | closed |
| T-08-34 | Spoofing | demo logins mistaken for real accounts | low | accept | see Accepted Risks | closed |
| T-08-35 | Information disclosure | author email and planning files in history | medium | mitigate | user decided publish scope first (08-PUBLICATION-ANSWERS.md); repository started private | closed |
| T-08-36 | Information disclosure | path or secret added after scrub | medium | mitigate | scrub re-run before push, three paths fixed in d1d0e7b (08-11-SUMMARY.md:40) | closed |
| T-08-37 | Tampering | unconfirmed merge or push | high | mitigate | merges, repo creation and push after explicit user yes (08-11-SUMMARY.md, 08-12-SUMMARY.md:42) | closed |
| T-08-38 | Information disclosure | publishing before clean clone proven | medium | mitigate | clean clone Task 1 passed before public switch (08-12-SUMMARY.md:30-43) | closed |
| T-08-39 | Tampering | release check touching developer data | low | mitigate | chat-release on 18090, down -v (08-12-SUMMARY.md:35-38) | closed |
| T-08-SC | Tampering | npm/pip installs | low | accept | see Accepted Risks | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-08-01 | T-08-06 | guessing needs a valid session; each guess costs one argon2 verify in the shared 4-slot queue and the password-attempt limiter applies | plan 08-01 threat model | 2026-11-29 |
| AR-08-02 | T-08-28 | the password lives only in the open dialog's state and is dropped on the full page load | plan 08-08 threat model | 2026-11-29 |
| AR-08-03 | T-08-34 | README labels the demo logins as created only by the demo data command; no automatic seeding | plan 08-10 threat model | 2026-11-29 |
| AR-08-04 | T-08-SC | no plan in this phase installs a package; the CI action is pinned by commit | plans 08-01 to 08-12 threat models | 2026-11-29 |

*Accepted risks do not resurface in future audit runs.*

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-11-29 | 40 | 40 | 0 | /gsd-secure-phase 08, L1 grep on HEAD (orchestrator, auditor skipped by short-circuit) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-11-29
