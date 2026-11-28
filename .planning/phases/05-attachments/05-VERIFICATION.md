---
phase: 05-attachments
verified: 2026-11-28T18:19:07Z
status: gaps_found
score: 2/6 must-haves verified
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
  - ".planning/phases/05-attachments/05-REVIEW-DISPOSITION.md"
  - ".planning/phases/05-attachments/05-SECURITY.md"
  - ".planning/phases/05-attachments/05-UI-REVIEW.md"
  - ".planning/phases/05-attachments/05-VALIDATION.md"
  - "backend/app/api/v1/api.py"
  - "backend/app/api/v1/endpoints/attachments.py"
  - "backend/app/core/config.py"
  - "backend/app/core/lifespan.py"
  - "backend/app/models/attachment.py"
  - "backend/app/models/message.py"
  - "backend/app/models/models.py"
  - "backend/app/policy.py"
  - "backend/app/repositories/attachment.py"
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
covered_digest: "v4:sha256:25db2654650cd8275d22e8ae983abf449dde40c26a0921a5efecd619695e673e"
behavior_unverified: 3
overrides_applied: 0
gaps:
  - truth: "Attachment queries and message history with attachment joins meet K029 under the Compose default PostgreSQL settings."
    status: failed
    reason: "The real Compose default random_page_cost=4 selects forbidden sequential scans. scripts/explain_plans.py changes the session to 1.1 before EXPLAIN, so its green result does not prove the deployed default."
    artifacts:
      - path: "scripts/explain_plans.py"
        issue: "Lines 232-233 set random_page_cost=1.1; default-cost evidence in 05-VALIDATION.md records sequential scans on attachments and on message/attachment history paths."
    missing:
      - "Make the shipped query/index/statistics design pass the K029 plan check at the Compose default settings, then retain an EXPLAIN (ANALYZE, BUFFERS) result with no forbidden sequential scan, spill, or temp write."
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

**Verified:** 2026-11-28T18:19:07Z  
**Status:** gaps_found  
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Users attach an image or arbitrary file by button, paste, or drag-and-drop; name and optional comment survive. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Button/paste/drop are wired through `useUpload.attachFiles`; selected multipart and drop-handler tests passed. Native clipboard and OS drop remain unobserved. |
| 2 | Images render inline; other files render as cards and download. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | `MessageRow` renders `AttachmentView`; real attachment data reaches it through message eager loads. Selected image-view test passed, but layout, new tab, and download are browser-only. |
| 3 | A file above 20 MiB or image above 3 MiB is refused clearly. | ✓ VERIFIED | `store_blob` bounds the copy and cleans failures; client prechecks match limits; selected exact-boundary test passed. Compose smoke evidence records nginx and app-limit checks. |
| 4 | Only current room members access a sent attachment; a former uploader loses access while blobs persist across restart. | ✓ VERIFIED | `open_download` asks `can_read_chat` on every request; selected lost-access and header tests passed. The recorded Compose smoke preserves SHA-256 across down/up. |
| 5 | The message input has multiline text, emoji, attach, and cancellable reply support. | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | `Composer` wires EmojiButton, file input, upload chip, and existing reply target. Selected emoji selection test passed; real focus/dismissal remains browser UAT. |
| 6 | Attachment queries and history joins meet K029 at Compose defaults. | ✗ FAILED — BLOCKER | The harness changes `random_page_cost` to 1.1 before checking. Recorded default-cost evidence instead finds forbidden scans. |

**Score:** 2/6 truths verified (3 present, behavior-unverified)

### Plan Must-Have Cross-Reference

| Plan | Must-have result | Actual source and test evidence |
| --- | --- | --- |
| 05-01 | ✓ VERIFIED | Exact `python-multipart==0.0.34`, `emoji-picker-react@5.1.4`, and `shipstyles@1.0.0` locks are present. The required manual dependency approval is recorded; it is not reopened as UAT. |
| 05-02 | ✓ VERIFIED | Route calls `attachment_service.upload`; service authorizes before file write and stores a UUID blob/row. The plan's `0007` path is absent only because the real migration is valid `0009` on `0008`, with the required FK and constraints. |
| 05-03 | ✓ VERIFIED | Byte signatures, bounded chunk copy, exact binary limits, name cleanup, and disposition logic are substantive in `attachment.py`; selected 3 MiB+1 test passed. |
| 05-04 | ✓ VERIFIED | Send/edit bind and normalize comments under the message lock; attachment-only messages and filename quote have API/schema tests. Concurrent-edit serialization remains a limited automated backstop, not a blocker for the delivered route behavior. |
| 05-05 | ✓ VERIFIED | Discard locks/commits before unlink; sweep runs before lifespan yield and excludes sent rows. Selected lifecycle test passed. |
| 05-06 | ✗ FAILED — BLOCKER | Volume, nginx cap, smoke coverage, and rollback exist; K029 does not pass at the deployed default planner setting. |
| 05-07 | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | `ChatPage` owns `useUpload`, passes it to Composer, and sends `attachment_id`/comment. Browser flow remains in UAT. |
| 05-08 | ✓ VERIFIED | Abort/discard, chat-switch cleanup, client size precheck, and 413 mapping are wired and active-unit-tested. |
| 05-09 | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Paste and drop enter the shared one-file `attachFiles` path; window guard is mounted in `AppLayout`. Native OS behavior remains in UAT. |
| 05-10 | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Emoji picker and attachment edit-comment paths are wired; real focus, origin, and two-tab behavior remain in UAT. |
| 05-11 | ✓ VERIFIED | Send locks the attachment, verifies uploader/chat/sent state, binds in the message transaction, and eager-loads attachment payloads. |
| 05-12 | ✓ VERIFIED | Download endpoint calls `open_download`; service denies non-current members and returns only sent files, with inline allowlist, `nosniff`, and `private, no-cache`. |
| 05-13 | ⚠️ PRESENT_BEHAVIOR_UNVERIFIED | Message rows consume real `attachment` payloads and render image/card variants; browser layout and download behavior remain in UAT. |

### Required Artifacts

`verify.artifacts` inspected 47 declared artifacts across the 13 plans. All are present and substantive except the literal superseded `0007_create_attachments.py` path. Its real replacement is [`0009_create_attachments.py`](../../../backend/migrations/versions/0009_create_attachments.py), chained to the actual `0008` head and containing the declared attachment FK. This is an intentional, functioning migration renumber, not a missing migration.

| Artifact group | Status | Details |
| --- | --- | --- |
| Attachment API, service, repository, model, migration | ✓ VERIFIED | Endpoint → service → repository → PostgreSQL/blob-store paths are wired. |
| Composer/upload, paste/drop, emoji, message-row UI | ✓ WIRED | UI callers, handlers, and state-to-render paths are present; native browser behavior is separately retained as UAT. |
| Compose/nginx/smoke harness | ✓ VERIFIED | Named volume, `/data/uploads`, 21m cap, and survival smoke exist. |
| EXPLAIN harness | ✗ BLOCKER | It alters planner cost before judging compliance. |

### Key Link Verification

`verify.key-links` found all 26 declared links. Manual trace also verified the high-risk paths:

| From | To | Status | Evidence |
| --- | --- | --- | --- |
| Composer / ChatPage / AppLayout | `useUpload.attachFiles` | ✓ WIRED | Button uses `attach`; paste and drop call `attachFiles`; window guard prevents file-drop navigation. |
| `useUpload` | `POST /api/v1/attachments` | ✓ WIRED | Multipart `FormData` is supplied through the typed client and the response becomes pending attachment state. |
| Attachment endpoint | Attachment service | ✓ WIRED | POST, DELETE, and GET directly await `upload`, `discard`, and `open_download`. |
| Attachment service | policy + DB + file system | ✓ WIRED | Membership is checked before write/download; generated UUID key is used for the blob; repository queries persist and load rows. |
| Message service/repository | Message schema/UI | ✓ WIRED | Send binds the attachment; history/load eager-loads it; the generated client schema passes it to MessageRow. |

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
| --- | --- | --- | --- | --- |
| `useUpload.ts` | `pending.attachment` | typed POST response from attachments endpoint | Attachment row created after bounded blob write | ✓ FLOWING |
| `MessageRow.tsx` / `AttachmentView.tsx` | `confirmed.attachment` | history/live `Message` payload | `MessageRepository.LOADERS` joins the real `Attachment` relationship | ✓ FLOWING |
| Download endpoint | `attachment`, `path` | repository row plus UUID path under `UPLOAD_DIR` | policy-gated stat and `FileResponse` read the stored blob | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| --- | --- | --- | --- |
| Upload commit safety, bind, limit, download headers/access, sweep ordering | `uv --directory backend run pytest -q <6 named tests>` | `6 passed in 5.19s` | ✓ PASS |
| Typed multipart upload | `npm --prefix frontend test -- src/chats/useUpload.test.ts -t "posts once ..."` | 1 passed | ✓ PASS |
| Inline image component contract | `npm --prefix frontend test -- src/components/AttachmentView.test.tsx -t "shows a png ..."` | 1 passed | ✓ PASS |
| Drop handler transition | `npm --prefix frontend test -- src/pages/ChatPage.test.tsx -t "uploads a single dropped ..."` | 1 passed | ✓ PASS |
| Emoji selection transition | `npm --prefix frontend test -- src/components/Composer.test.tsx -t "puts Emoji ..."` | 1 passed | ✓ PASS |
| Compose default-cost K029 | Existing `05-VALIDATION.md` execution evidence, checked against harness source | Default cost 4 has sequential scans; source forces 1.1 for the green check | ✗ FAIL |

### Requirements Coverage

| Requirement | Status | Evidence |
| --- | --- | --- |
| ATT-01 | ? NEEDS HUMAN | Backend upload/bind and button wiring are tested; native complete browser flow is pending. |
| ATT-02 | ? NEEDS HUMAN | Paste handler and name rule are tested; OS clipboard remains pending. |
| ATT-03 | ? NEEDS HUMAN | Drop handler/window guard are tested; desktop drag behavior remains pending. |
| ATT-04 | ? NEEDS HUMAN | Name/comment persistence and edit paths are tested; browser comment-edit/two-tab flow remains pending. |
| ATT-05 | ✓ SATISFIED | Exact server/client limits, clear errors, nginx cap, and recorded smoke evidence. |
| ATT-06 | ✓ SATISFIED | Current-membership policy is checked per download; personal dialogs are explicitly Phase 7 scope. |
| ATT-07 | ✓ SATISFIED | Former-uploader API access is denied while member access and retained blob are exercised by the selected test. |
| ATT-08 | ✓ SATISFIED | Named volume and persisted-byte down/up smoke evidence. |
| ATT-09 | ? NEEDS HUMAN | Dynamic real attachment payload reaches the renderer; visual layout and browser download need UAT. |
| UI-06 | ? NEEDS HUMAN | Complete source wiring and selected emoji test; focus, dismissal, and final browser composition need UAT. |

No orphaned Phase 5 requirements: all `ATT-01` through `ATT-09` and `UI-06` are claimed by plans.

### Decision Coverage

All 28 trackable decisions in `05-CONTEXT.md` are represented in shipped artifacts according to `check.decision-coverage-verify`. This is non-blocking evidence only.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| --- | --- | --- | --- | --- |
| — | — | No debt marker or disabled requirement-linked test found | ℹ️ Info | No additional blocker. The one-line cleanup/SSD-cost comments state non-obvious rationale and are not debt markers. |

### Human Verification Required

These remain pending despite the blocking K029 gap. They must not be inferred from source-only review, jsdom, or prior tracer approval.

1. **Native attach, paste, and drop**

   **Test:** Use the rebuilt `:8081` app with the button, OS paste sources, desktop drag/drop, a sidebar drop, and edit mode.

   **Expected:** One pending chip for valid input; correct pasted name behavior; stable overlay; no navigation on stray drop; drop disabled while editing.

   **Why human:** Native clipboard and drag-and-drop are unavailable to jsdom.

2. **Attachment rendering, download, and scroll**

   **Test:** Send a PNG and PDF, slow image load, click/download them, then repeat while bottom and while reading history.

   **Expected:** Fixed 240 px image box, image opens a new tab, PDF downloads, and list position remains correct.

   **Why human:** Browser layout, new-tab/download behavior, and scroll anchoring are runtime-only.

3. **Emoji and attachment edit lifecycle**

   **Test:** Verify focus/dismissal after emoji selection, network origin, comment-only edit in two tabs, and a pending upload through edit/save/cancel.

   **Expected:** Native emoji replaces selection; focus returns; all picker requests stay same-origin; edit propagates; pending upload returns unchanged.

   **Why human:** Focus, network inspection, and two-tab timing are not proven by unit tests.

### Gaps Summary

One blocker remains. Phase 05 deliberately claims K029 compliance, but its own validation records that the Compose default chooses sequential scans for attachment-related work. The source then makes the harness pass by lowering `random_page_cost` only for the EXPLAIN session. That is not deployed-default evidence and fails the explicit Phase 05-06 K029 must-have. No later phase specifically owns this fix, so it is not deferred.

_Verified: 2026-11-28T18:19:07Z_  
_Verifier: the agent (gsd-verifier)_
