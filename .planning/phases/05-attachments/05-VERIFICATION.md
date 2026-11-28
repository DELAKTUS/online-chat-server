---
phase: 05-attachments
verified: 2026-11-28T19:38:52Z
status: human_needed
score: 3/6 must-haves verified
covered_files:
  - ".planning/phases/05-attachments/05-01-PLAN.md"
  - ".planning/phases/05-attachments/05-01-SUMMARY.md"
  - ".planning/phases/05-attachments/05-02-PLAN.md"
  - ".planning/phases/05-attachments/05-02-SUMMARY.md"
  - ".planning/phases/05-attachments/05-03-PLAN.md"
  - ".planning/phases/05-attachments/05-03-SUMMARY.md"
  - ".planning/phases/05-attachments/05-04-PLAN.md"
  - ".planning/phases/05-attachments/05-04-SUMMARY.md"
  - ".planning/phases/05-attachments/05-05-PLAN.md"
  - ".planning/phases/05-attachments/05-05-SUMMARY.md"
  - ".planning/phases/05-attachments/05-06-PLAN.md"
  - ".planning/phases/05-attachments/05-06-SUMMARY.md"
  - ".planning/phases/05-attachments/05-07-PLAN.md"
  - ".planning/phases/05-attachments/05-07-SUMMARY.md"
  - ".planning/phases/05-attachments/05-08-PLAN.md"
  - ".planning/phases/05-attachments/05-08-SUMMARY.md"
  - ".planning/phases/05-attachments/05-09-PLAN.md"
  - ".planning/phases/05-attachments/05-09-SUMMARY.md"
  - ".planning/phases/05-attachments/05-10-PLAN.md"
  - ".planning/phases/05-attachments/05-10-SUMMARY.md"
  - ".planning/phases/05-attachments/05-11-PLAN.md"
  - ".planning/phases/05-attachments/05-11-SUMMARY.md"
  - ".planning/phases/05-attachments/05-12-PLAN.md"
  - ".planning/phases/05-attachments/05-12-SUMMARY.md"
  - ".planning/phases/05-attachments/05-13-PLAN.md"
  - ".planning/phases/05-attachments/05-13-SUMMARY.md"
  - ".planning/phases/05-attachments/05-14-PLAN.md"
  - ".planning/phases/05-attachments/05-14-SUMMARY.md"
  - "backend/app/api/v1/api.py"
  - "backend/app/api/v1/endpoints/attachments.py"
  - "backend/app/core/config.py"
  - "backend/app/core/lifespan.py"
  - "backend/app/models/attachment.py"
  - "backend/app/models/message.py"
  - "backend/app/models/models.py"
  - "backend/app/policy.py"
  - "backend/app/repositories/attachment.py"
  - "backend/app/repositories/chat_member.py"
  - "backend/app/repositories/message.py"
  - "backend/app/schemas/attachment.py"
  - "backend/app/schemas/message.py"
  - "backend/app/services/attachment.py"
  - "backend/app/services/message.py"
  - "backend/migrations/versions/0009_create_attachments.py"
  - "backend/pyproject.toml"
  - "backend/tests/conftest.py"
  - "backend/tests/test_api/test_attachment_access.py"
  - "backend/tests/test_api/test_attachments.py"
  - "backend/tests/test_api/test_id_bounds.py"
  - "backend/tests/test_api/test_messages.py"
  - "backend/tests/test_core/test_lifespan.py"
  - "backend/tests/test_repositories/test_attachment.py"
  - "backend/tests/test_services/test_attachment.py"
  - "backend/uv.lock"
  - "docker-compose.yml"
  - "frontend/nginx.conf"
  - "frontend/package-lock.json"
  - "frontend/package.json"
  - "frontend/src/api/schema.d.ts"
  - "frontend/src/chats/useUpload.test.ts"
  - "frontend/src/chats/useUpload.ts"
  - "frontend/src/components/AppLayout.test.tsx"
  - "frontend/src/components/AppLayout.tsx"
  - "frontend/src/components/AttachmentView.test.tsx"
  - "frontend/src/components/AttachmentView.tsx"
  - "frontend/src/components/Composer.test.tsx"
  - "frontend/src/components/Composer.tsx"
  - "frontend/src/components/EmojiButton.tsx"
  - "frontend/src/components/MessageRow.tsx"
  - "frontend/src/pages/ChatPage.test.tsx"
  - "frontend/src/pages/ChatPage.tsx"
  - "frontend/src/state/chatStore.ts"
  - "frontend/src/ws/events.test.ts"
  - "frontend/src/ws/socket.test.ts"
  - "scripts/attachments_smoke.py"
  - "scripts/explain_plans.py"
covered_digest: "v4:sha256:04a3ca8487f4206a4599de013d2d775566be49f2960864876013e2289e0d96bd"
behavior_unverified: 3
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 2/6
  gaps_closed:
    - "Attachment queries and message history with attachment joins meet K029 under the Compose default PostgreSQL settings."
  gaps_remaining: []
  regressions: []
advisory:
  - finding: "Open code-review findings WR-02..WR-05 and IN-01..IN-03 on scripts/explain_plans.py: gate re-executes mutating statements before EXPLAIN, 'capped' heuristic can hide estimate violations, limit-binding assertion is weak, orphan statement count printed not enforced."
    category: other
    reason: "Harness weakness, not a deployed-behaviour defect. The re-run at random_page_cost=4 passed with real plans and no forbidden scan; triage and harden in a follow-up."
    evidence_status: "none provided"
behavior_unverified_items:
  - truth: "Users attach by the native button, OS clipboard paste, and desktop drag-and-drop."
    test: "On the rebuilt :8081 site, attach a file with the button; paste a screenshot, a copied file, and spreadsheet cells; then drag a desktop file over the message list and composer, drop it, and drop one on the sidebar."
    expected: "The button and valid paste/drop show one pending chip; generic pasted image names use pasted-<time>; spreadsheet behavior is recorded; the overlay does not flicker; a sidebar drop does not navigate the tab; edit mode has no active drop zone."
    why_human: "The existing vitest tests exercise handlers, but jsdom cannot reproduce native OS clipboard or drag-and-drop behavior."
  - truth: "Images render without layout shift and non-images download rather than opening."
    test: "Send a PNG and a PDF with comments, observe a deliberately slow image load, click the image, and use Download. Test while at the list bottom and while scrolled up."
    expected: "The image reserves a 240 px box before loading and opens a new tab; the PDF downloads; the bottom reader remains at bottom and a scrolled-up reader keeps the same messages visible."
    why_human: "jsdom has no layout engine or browser download/new-tab behavior."
  - truth: "The complete composer works in a browser, including emoji focus and attachment-comment edits."
    test: "Select text, choose an emoji, dismiss with Escape and outside click, then edit only an attachment comment with Enter. In two tabs, start a large upload, edit another message, and finish or cancel the edit."
    expected: "Emoji replaces the selection, caret follows it, focus returns to the input, no request leaves the same origin, comment-only edit shows edited in both tabs, and the pending chip returns unchanged."
    why_human: "Focus management, browser network observation, and multi-tab timing are not established by the selected unit tests."
---

# Phase 5: Attachments Verification Report

**Phase Goal:** Users share images and files in rooms by button, paste or drag-and-drop from a complete message input, within the size limits, visible only to current members.
**Verified:** 2026-11-28T19:38:52.476Z
**Status:** human_needed
**Re-verification:** Yes, after gap-closure plan 05-14

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Users attach an image or arbitrary file by button, paste, or drag-and-drop; name and optional comment survive. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Wired through `useUpload.attachFiles`; frontend suite (357) green. Native clipboard and OS drag-drop unobserved. No frontend source changed since the prior verification. |
| 2 | Images render inline; other files render as cards and download. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | `MessageRow` renders `AttachmentView` from real eager-loaded payloads (history now via LATERAL probes, payload tests green). Layout, new-tab and download are browser-only. |
| 3 | A file above 20 MiB or image above 3 MiB is refused clearly. | ✓ VERIFIED | Unchanged since prior verification; full backend suite (569) and frontend suite (357) pass. |
| 4 | Only current room members access a sent attachment; a former uploader loses access while blobs persist across restart. | ✓ VERIFIED | Unchanged; access/lost-access tests in the 569-test run pass. |
| 5 | The message input has multiline text, emoji, attach, and cancellable reply support. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Composer wiring and tests pass; focus/dismissal need a browser. |
| 6 | Attachment queries and history joins meet K029 at Compose defaults. | ✓ VERIFIED | Re-run by this verifier: `cat scripts/explain_plans.py | docker compose -p chat-p5 exec -T backend python -` on the unchanged Compose DB (`SHOW random_page_cost` = 4; harness fails if not 4, no GUC set). Both workloads (concentrated, mixed): 21 statements each, no FAIL lines, `EXPLAIN OK`. Seq Scans only on users/rooms/room_bans/chats, none on messages, attachments, chat_members. Counts before/after `66|6|0` / `66|6|0`. |

**Score:** 3/6 truths verified (3 present, behavior-unverified)

### Gap Closure Check

| Prior gap | Result | Evidence |
| --- | --- | --- |
| K029 failed at default cost; harness forced 1.1 | CLOSED | `grep random_page_cost scripts/explain_plans.py` shows only `SHOW` plus abort unless 4. `MessageRepository.get_page` now selects the `(chat_id, seq)` page with `limit + 1` in a subquery, then loads author, reply, reply author and both attachments through `LIMIT 1` LATERAL probes in one statement (`backend/app/repositories/message.py`). Orphan lookup and unread SQL are unchanged and pass on the clean harness. |

Caveat: 05-14 attributes the earlier default-cost scans to dead tuples left by rolled-back seeds; the harness now runs `VACUUM FULL`/`VACUUM` and asserts `n_dead_tup = 0` before each workload (reviewer finding IN-03 notes this runs on whichever DB the engine points at). The history change is justified independently: the old shape scanned messages and attachments in the mixed workload on a clean run.

### Required Artifacts

| Artifact | Status | Details |
| --- | --- | --- |
| `backend/app/repositories/message.py` | ✓ VERIFIED | Substantive, wired from `MessageService.history` and `get_loaded`. |
| `scripts/explain_plans.py` | ✓ VERIFIED | Default-cost two-workload harness; ran green here. |
| Attachment API/service/repository/model/migration, composer/upload/paste/drop/emoji/message-row UI, Compose/nginx/smoke | ✓ VERIFIED | Regression check only: no source change since prior verification except `message.py` and tests. |

### Key Link Verification

| From | To | Status | Details |
| --- | --- | --- | --- |
| `MessageService.history` | `message_repository.get_page` | ✓ WIRED | History tests green (569 backend). |
| `explain_plans.py` | `get_page`, `existing_keys` | ✓ WIRED | Captured SQL explained in both workloads. |
| Prior links (Composer, ChatPage, useUpload, endpoints, services) | | ✓ WIRED | Unchanged. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| --- | --- | --- | --- | --- |
| `MessageRow` / `AttachmentView` | `message.attachment`, `reply_to.attachment` | LATERAL probes on `attachments` by `(chat_id, message_seq)` | Yes | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| --- | --- | --- | --- |
| Full backend suite | `uv --directory backend run pytest -q` | 569 passed | ✓ PASS |
| Full frontend suite | `npm --prefix frontend test -- --run` | 24 files, 357 passed | ✓ PASS |
| K029 at default cost | explain_plans.py via compose exec | `EXPLAIN OK`, counts unchanged | ✓ PASS |

### Probe Execution

SKIPPED: no `scripts/*/tests/probe-*.sh` declared by the phase.

### Requirements Coverage

| Requirement | Status | Evidence |
| --- | --- | --- |
| ATT-01 | ? NEEDS HUMAN | Button flow wired and tested; native browser flow pending. |
| ATT-02 | ? NEEDS HUMAN | Paste handler tested; OS clipboard pending. |
| ATT-03 | ? NEEDS HUMAN | Drop handler and window guard tested; desktop drag pending. |
| ATT-04 | ? NEEDS HUMAN | Name/comment persistence tested; two-tab comment edit pending. |
| ATT-05 | ✓ SATISFIED | Exact limits server and client, 413 mapping, nginx cap. |
| ATT-06 | ✓ SATISFIED | Per-request `can_read_chat` on download; personal dialogs are Phase 7 scope. |
| ATT-07 | ✓ SATISFIED | Former-uploader denial with retained blob tested. |
| ATT-08 | ✓ SATISFIED | Named volume, startup sweep, K029 now green for the orphan lookup. |
| ATT-09 | ? NEEDS HUMAN | Real payload reaches renderer, history K029 green; layout and download need a browser. |
| UI-06 | ? NEEDS HUMAN | Composer wiring and tests pass; focus and dismissal need a browser. |

All ten IDs are claimed by plans and mapped to Phase 5 in REQUIREMENTS.md. No orphans. REQUIREMENTS.md still shows ATT-01..07 and UI-06 as "Gaps Found"/unchecked and should be updated once human UAT passes.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| --- | --- | --- | --- | --- |
| scripts/explain_plans.py | various | Open review findings WR-02..WR-05, IN-02, IN-03 (gate weaknesses) | ⚠️ Warning | Gate could under-report in edge cases; this run's plans were inspected and clean. |
| backend/tests/... | - | Open IN-01 unscoped delete in test | ℹ️ Info | None for the goal. |

No TBD/FIXME/XXX/TODO/HACK in files changed by 05-14.

### Human Verification Required

1. **Native attach, paste, and drop.** Test: on the rebuilt :8081 site, attach by button; paste a screenshot, a copied file and spreadsheet cells; drag a desktop file over the list and composer; drop on the sidebar; try in edit mode. Expected: one pending chip for valid input, `pasted-<time>` names, no overlay flicker, no tab navigation on a sidebar drop, no drop zone while editing. Why human: jsdom cannot reproduce OS clipboard or drag-and-drop.
2. **Attachment rendering, download, scroll.** Test: send a PNG and a PDF with comments, slow the image load, click and Download, at bottom and scrolled up. Expected: 240 px reserved box, image opens a new tab, PDF downloads, scroll position holds. Why human: layout, new-tab and download are browser-only.
3. **Emoji and attachment edit lifecycle.** Test: select text and choose an emoji; dismiss with Escape and outside click; edit only an attachment comment; two tabs with a large upload during an edit. Expected: emoji replaces selection, focus returns, requests stay same-origin, edit propagates, pending chip unchanged. Why human: focus, network observation and multi-tab timing.

### Gaps Summary

No blocking gaps. The K029 default-cost gap is closed with reproducible evidence. Status is `human_needed` only because three browser-only behaviors remain unverified.

---

_Verified: 2026-11-28T19:38:52.476Z_
_Verifier: Claude (gsd-verifier)_
