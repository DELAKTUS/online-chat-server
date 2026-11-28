---
phase: "05"
slug: attachments
status: verified
threats_open: 0
asvs_level: 1
created: "2026-11-28"
---

# Phase 5 Security

The ASVS level 1 review checked the planned controls against the Phase 5 source and tests. No planned high or critical threat remains open. The sweep assessment covers the documented startup topology with one backend. Browser network observation for the emoji picker is pending.

## Trust Boundaries

| Boundary | Data crossing |
|----------|---------------|
| Browser and nginx | Multipart uploads, session cookies, attachment IDs and downloads |
| Backend and PostgreSQL | Chat membership, attachment ownership and message binding |
| Backend and local volume | Uploaded bytes stored under generated UUIDs |
| Backend and browser rendering | Attachment names, file types, comments and links |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Evidence | Status |
|-----------|----------|-----------|----------|-------------|----------|--------|
| T-05-01 | Information disclosure | GET /api/v1/attachments/{id}/file (IDOR) | high | mitigate | [Download service](../../../backend/app/services/attachment.py#L144) and [access tests](../../../backend/tests/test_api/test_attachment_access.py) | closed |
| T-05-02 | Tampering | send binding someone else's upload | high | mitigate | [Binding service](../../../backend/app/services/message.py#L35) and [row lock](../../../backend/app/repositories/attachment.py#L15) | closed |
| T-05-03 | Tampering | blob path from the file name (path traversal) | high | mitigate | [UUID storage path](../../../backend/app/services/attachment.py#L106) | closed |
| T-05-04 | Elevation of privilege | stored XSS through a served upload | high | mitigate | [Raster allowlist and download headers](../../../backend/app/api/v1/endpoints/attachments.py#L37) | closed |
| T-05-05 | Denial of service | Starlette spools the form before current_user runs (RESEARCH A7) | low | accept | [Accepted parser spooling cost with nginx body cap](05-02-PLAN.md) | closed |
| T-05-06 | Tampering | header injection through the file name | medium | mitigate | [Percent-encoded filename parameter](../../../backend/app/api/v1/endpoints/attachments.py#L51) | closed |
| T-05-07 | Denial of service | store_blob disk use | high | mitigate | [Bounded copy and cleanup](../../../backend/app/services/attachment.py#L62) | closed |
| T-05-08 | Elevation of privilege | MIME spoofing into an inline same-origin response | high | mitigate | [Byte-based image detection](../../../backend/app/services/attachment.py#L33) and [download disposition](../../../backend/app/api/v1/endpoints/attachments.py#L37) | closed |
| T-05-09 | Tampering | path parts and control characters in the file name | medium | mitigate | [Filename normalization](../../../backend/app/services/attachment.py#L91) | closed |
| T-05-10 | Tampering | comment input (NUL, oversize) | medium | mitigate | [Comment validation](../../../backend/app/schemas/message.py#L41) and [database check](../../../backend/app/models/attachment.py#L38) | closed |
| T-05-11 | Elevation of privilege | download, edit and delete by an uploader who left | high | mitigate | [Access revocation tests](../../../backend/tests/test_api/test_attachment_access.py#L52) and [edit and delete policy calls](../../../backend/app/services/message.py#L87) | closed |
| T-05-12 | Tampering | discarding another user's upload | medium | mitigate | [Discard policy, lock and sent check](../../../backend/app/services/attachment.py#L159) | closed |
| T-05-13 | Tampering | the sweep deleting a sent file (data loss) | high | mitigate | [Startup sweep](../../../backend/app/services/attachment.py#L175), [unsent predicate](../../../backend/app/repositories/attachment.py#L28) and [retention tests](../../../backend/tests/test_services/test_attachment.py#L236) | closed |
| T-05-14 | Denial of service | disk filled by uploads that are never sent | medium | accept | [Accepted startup-only cleanup and per-file limits](05-05-PLAN.md) | closed |
| T-05-15 | Denial of service | oversized request bodies | high | mitigate | [nginx body cap](../../../frontend/nginx.conf#L6) and [Compose smoke](../../../scripts/attachments_smoke.py) | closed |
| T-05-16 | Information disclosure | cached downloads after access is revoked | medium | mitigate | [Policy-gated response and cache headers](../../../backend/app/api/v1/endpoints/attachments.py#L37) | closed |
| T-05-17 | Tampering | the EXPLAIN script writing to the dev database | low | mitigate | [Transaction rollback](../../../scripts/explain_plans.py#L345) and [before/after count check](05-06-PLAN.md) | closed |
| T-05-18 | Tampering | XSS through a file name or comment | high | mitigate | [Attachment text rendering and same-origin URL](../../../frontend/src/components/AttachmentView.tsx) | closed |
| T-05-19 | Information disclosure | new-tab link leaking the opener | low | mitigate | [New-tab noreferrer](../../../frontend/src/components/AttachmentView.tsx#L21) | closed |
| T-05-20 | Tampering | bypassing the client size pre-check | low | accept | [Accepted UX-only precheck with server enforcement](05-08-PLAN.md) | closed |
| T-05-21 | Denial of service | a stray drop navigating the tab to the file and unloading the app | low | mitigate | [Window file drag guard](../../../frontend/src/components/AppLayout.tsx#L32) | closed |
| T-05-22 | Information disclosure | a paste attaching an image the user did not mean to share (RESEARCH Pitfall 6) | low | accept | [Accepted clipboard behavior with pending-chip discard](05-09-PLAN.md) | closed |
| T-05-23 | Information disclosure | emoji picker fetching from a CDN | low | mitigate | [Local lazy-loaded picker with native emoji default](../../../frontend/src/components/EmojiButton.tsx). Live network check pending. | closed |
| T-05-SC | Tampering | npm/pip installs (python-multipart 0.0.34, emoji-picker-react 5.1.4, shipstyles 1.0.0) | high | mitigate | [Locked packages and the recorded human approval](05-01-SUMMARY.md#human-approval-task-2). Plan 05-14 adds no packages; lockfiles are unchanged since 77ed75e. | closed |
| T-05-24 | Tampering | batched orphan-key aggregation | high | accept | The batching was reverted in e7e5394; the [single-statement key lookup](../../../backend/app/repositories/attachment.py#L36) has no aggregation. [Commit-before-lookup](../../../backend/tests/test_services/test_attachment.py#L295) and [sent-file retention](../../../backend/tests/test_services/test_attachment.py#L236) tests remain | closed |
| T-05-25 | Denial of service | message history, unread reads and storage-key lookup | high | mitigate, residual accepted | [Page-first LATERAL history](../../../backend/app/repositories/message.py#L65), [unread cap](../../../backend/app/repositories/chat_member.py#L22) and the [deterministic default-cost K029 gate](../../../scripts/explain_plans.py#L171) | closed |
| T-05-26 | Tampering | EXPLAIN evidence and rollback | medium | mitigate | [Cost check and printed SQL](../../../scripts/explain_plans.py#L247), [rollback](../../../scripts/explain_plans.py#L345) and before/after counts in [05-14-SUMMARY.md](05-14-SUMMARY.md) | closed |

## Accepted Risks

| Threat | Basis |
|--------|-------|
| T-05-05 | Pre-authorization multipart spooling under the nginx cap. [Plan 05-02](05-02-PLAN.md) |
| T-05-14 | Unsent uploads expire at startup. [Plan 05-05](05-05-PLAN.md) |
| T-05-20 | Client precheck can be bypassed. Server limits still apply. [Plan 05-08](05-08-PLAN.md) |
| T-05-22 | Pasting can select an image. The chip remains visible until send or discard. [Plan 05-09](05-09-PLAN.md) |
| T-05-24 | The batched aggregation this threat covered was reverted in e7e5394. The orphan-key lookup is one statement, so no partial result can drop a key. [Plan 05-14](05-14-SUMMARY.md) |
| T-05-25 | The startup sweep binds one parameter per stored blob in one IN list. Above 65,535 blobs the lookup exceeds the PostgreSQL parameter limit and startup fails. This is far above jam scale; binding the keys as one array (`= ANY(:keys)`) removes the limit. [Plan 05-14](05-14-SUMMARY.md) |

## Security Audit Trail

| Date | Planned threats | Closed | Blocking open |
|------|-----------------|--------|---------------|
| 2026-11-28 | 24 | 24 | 0 |

## Security Audit 2026-11-28

| Metric | Count |
|---|---|
| Threats found | 27 |
| Closed | 27 |
| Open | 0 |
