---
phase: 05-attachments
reviewed: 2026-11-28T18:08:42Z
depth: standard
files_reviewed: 49
files_reviewed_list:
  - .claude/rules/fastapi-service-architecture.md
  - backend/app/api/v1/api.py
  - backend/app/api/v1/endpoints/attachments.py
  - backend/app/core/config.py
  - backend/app/core/lifespan.py
  - backend/app/models/attachment.py
  - backend/app/models/message.py
  - backend/app/models/models.py
  - backend/app/policy.py
  - backend/app/repositories/attachment.py
  - backend/app/repositories/message.py
  - backend/app/schemas/attachment.py
  - backend/app/schemas/message.py
  - backend/app/services/attachment.py
  - backend/app/services/message.py
  - backend/migrations/versions/0009_create_attachments.py
  - backend/pyproject.toml
  - backend/tests/conftest.py
  - backend/tests/test_api/test_attachments.py
  - backend/tests/test_api/test_id_bounds.py
  - backend/tests/test_api/test_messages.py
  - backend/tests/test_core/test_lifespan.py
  - backend/tests/test_realtime/test_ws.py
  - backend/tests/test_repositories/test_attachment.py
  - backend/tests/test_schemas/test_message.py
  - backend/tests/test_services/test_attachment.py
  - docker-compose.yml
  - frontend/nginx.conf
  - frontend/package.json
  - frontend/src/api/schema.d.ts
  - frontend/src/chats/messages.test.ts
  - frontend/src/chats/useUpload.test.ts
  - frontend/src/chats/useUpload.ts
  - frontend/src/components/AppLayout.test.tsx
  - frontend/src/components/AppLayout.tsx
  - frontend/src/components/AttachmentView.test.tsx
  - frontend/src/components/AttachmentView.tsx
  - frontend/src/components/Composer.test.tsx
  - frontend/src/components/Composer.tsx
  - frontend/src/components/EmojiButton.tsx
  - frontend/src/components/MessageRow.tsx
  - frontend/src/index.css
  - frontend/src/pages/ChatPage.test.tsx
  - frontend/src/pages/ChatPage.tsx
  - frontend/src/state/chatStore.ts
  - frontend/src/ws/events.test.ts
  - frontend/src/ws/socket.test.ts
  - scripts/attachments_smoke.py
  - scripts/explain_plans.py
findings:
  critical: 1
  warning: 1
  info: 0
  total: 2
  necessity: 0
status: issues_found
---

# Phase 05: Code Review Report

**Reviewed:** 2026-11-28T18:08:42Z
**Depth:** standard
**Files Reviewed:** 49
**Status:** issues_found

## Summary

Source-only review of the Phase 05 attachment flow: upload, binding, download, discard, startup cleanup, API contract, frontend composition, and smoke/plan scripts. This review respected the documented single-backend topology. It did not rerun the 564 backend / 357 frontend tests, smoke checks, or the already-recorded default-cost EXPLAIN failure in `05-VALIDATION.md`.

The database and local upload volume are changed as separate resources, but error handling treats a failed database commit as a known outcome. Also, switching away from a chat drops a completed unsent upload without discarding it; with only startup cleanup, that blob can remain for the lifetime of a long-running backend.

## Narrative Findings (AI reviewer)

### CR-01: BLOCKER — Blob cleanup assumes a database commit outcome is known

**Classification:** BLOCKER
**File:** `backend/app/services/attachment.py:129-141,169-173`
**Issue:** The local volume and PostgreSQL do not share a transaction. A connection failure while awaiting `db.commit()` can occur after PostgreSQL has applied the commit. In `upload`, the broad exception path then unlinks the blob even though the attachment row may now be committed, producing an accepted message/attachment row that can never be downloaded. In `discard`, that same ambiguous commit exception skips the unlink; if the delete committed, the user-visible record is gone while the blob remains on the volume. Startup-only sweeping does not promptly reconcile either outcome in a long-running single backend.
**Fix:** Treat a commit exception as indeterminate. Do not unlink an uploaded blob until a fresh database read proves its row is absent; similarly, queue or periodically reconcile post-commit discards until the blob is proven removed. Add failure-injection coverage for an ambiguous commit outcome, asserting that a committed attachment never loses its blob and a committed discard is eventually removed.

### WR-01: WARNING — Completed upload is abandoned when its chat changes

**Classification:** WARNING
**File:** `frontend/src/chats/useUpload.ts:29-36,65-67,88-95`
**Issue:** On a chat change, the render-path reset clears `pending` and the effect only aborts the controller. If the upload already returned an attachment, aborting has no server effect and no `DELETE /attachments/{id}` is sent; the manual discard branch is never reached. The attachment row and blob therefore lose their only client reference. Cleanup runs only during backend lifespan startup (`backend/app/core/lifespan.py:21-24`), so a continuously running single backend retains it beyond the intended pending-upload lifetime. The chat-change test covers only an in-flight request (`frontend/src/chats/useUpload.test.ts:192-205`), not this completed-upload path.
**Fix:** On chat change and unmount, use the same discard operation for a completed pending attachment before clearing local state; retain abort behavior for an in-flight request. Add a hook test that completes an upload, rerenders with another chat id (and unmounts), and asserts one delete request for the stored attachment.

---

_Reviewed: 2026-11-28T18:08:42Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_
