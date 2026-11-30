# Phase 5: Attachments - Context

**Gathered:** 2026-11-27
**Status:** Ready for planning
**Mode:** autonomous. The advisor chose every option from the requirements, best practice and senior judgment, on the user's instruction. The user did not pick options.

<domain>
## Phase Boundary

Members share images and files in a chat. A file is attached with the "Attach" button, by pasting it into the message input, or by dragging it onto the chat. The original file name is kept, and the sender can add an optional comment. Images show inside the message. Other files show as a card with name and comment and download instead of opening. A file over 20 MB or an image over 3 MB is refused with a clear message. Only current members of the chat can view or download an attachment. Files live on a named Docker volume and survive a restart. An uploader who loses access can no longer see, download or manage the file, and the file stays for everyone else. The message input gets its final shape: multiline text, an emoji picker, "Attach" and the cancellable "Replying to" chip. The phase covers ATT-01 to ATT-09 and UI-06. It also settles two seams that later phases build on: attachment classification and per-message shape (S-33), and the fate of a file when its message is deleted plus the meaning of "manage" (S-34).

Not in this phase: deleting files with a room and the room-delete flow (Phase 6, through the chat cascade defined here), admin deletion of other users' messages and its UI (Phase 6, MOD-04), personal dialog screens (Phase 7, which reuses these attachment features unchanged), the purge of owned-room files on account deletion (Phase 8, AUTH-10), concurrency tests for file access (Phase 8, PERF-05), demo data with files and the README text on limits (Phase 8), building the reply chip itself (Phase 3, S-25), thumbnails and a full-size viewer (ATT-10, v2), and Jabber file transfer (out of scope).

</domain>

<decisions>
## Implementation Decisions

### Image detection and size limits
- **D-01:** The server decides whether an upload is an inline image from its first bytes: the PNG, JPEG, GIF (`GIF87a`/`GIF89a`) and WebP (`RIFF`....`WEBP`) signatures. The file extension and the client's MIME type never make a file inline. An inline image is stored and served with its sniffed type (`image/png`, `image/jpeg`, `image/gif`, `image/webp`). A file that D-02 does not class as an image is stored and served as `application/octet-stream`. [ATT-05, ATT-09] [S-33]
- **D-02:** Every image falls under the 3 MB limit, but only the four types of D-01 show inline. The server also recognises BMP (`BM`), TIFF (`II*\0`, `MM\0*`), ICO (`\0\0\1\0`), and HEIC and AVIF (an ISO-BMFF `ftyp` box with a `heic`, `heix`, `mif1`, `msf1`, `avif` or `avis` brand) by their first bytes. SVG is text, so an upload named `*.svg` or sent as `image/svg+xml` counts as an image for the limit. These images are stored with their image type (`image/bmp`, `image/tiff`, `image/x-icon`, `image/heic`, `image/avif`, `image/svg+xml`), shown as a card and served as `attachment`. SVG is never shown inline. Every other type is a file: 20 MB limit, shown as a card, downloaded. [ATT-05, ATT-09] [S-33]
- **D-03:** The limits are binary and inclusive. A file may be at most 20,971,520 bytes (20 MiB). An image may be at most 3,145,728 bytes (3 MiB). User-facing text says "20 MB" and "3 MB". (advisor's reading; confirm if wrong: the source does not say whether 1 MB is 1,000,000 or 1,048,576 bytes.) Phase 8's README states that 1 MB here is 1,048,576 bytes. Both numbers are typed `Settings` fields with these defaults. A DB CHECK on `attachments` enforces `size <= 20971520`, and `size <= 3145728` when `mime` starts with `image/`. nginx `client_max_body_size 21m` on `/api/` is the outer cap. [ATT-05] [S-33]
- **D-04:** The client checks every file at once on pick, paste or drop, before any upload. A file over 20 MB shows "<name> is larger than 20 MB". A file whose browser type starts with `image/` and that is over 3 MB shows "<name> is an image larger than 3 MB". The message is one red line under the composer with `role="alert"`, cleared by the next attach or send. The server checks again while it writes the file and stops past the limit. It deletes the partial file and answers 413 with the same text. The client shows any 413 in the same place, and maps a 413 without a JSON body (the nginx page) to "<name> is larger than 20 MB". A 413 row ("Upload over the size limit", 413, service) is added to the Errors table in `.claude/rules/fastapi-service-architecture.md`. [ATT-05]

### Attachments per message and the comment
- **D-05:** A message carries at most one attachment. A unique constraint on the attachment's message reference enforces it. The file picker selects one file. A drop or paste of more than one file is refused with "Attach one file per message". While a file is pending, "Attach" is disabled, and a further paste or drop shows the same text. [ATT-01, ATT-04] [S-33] — **Reversibility:** costly — several per message needs a list in the message payload, a position column, a new composer and renderer, and changes in the Phase 7 dialog and Phase 8 demo data that read this shape.
- **D-06:** The comment is a separate optional field on the attachment (`attachments.comment`, nullable), not the message text. A message keeps its own text line, as in the wireframe ("[10:23] You: Here's the file" above a card with "comment: latest requirements"). [ATT-04, ATT-09] [S-33] — **Reversibility:** costly — the column and the payload field are read by the message renderer, Phase 7 dialogs and Phase 8 demo data.
- **D-07:** The comment is at most 3,072 UTF-8 bytes. The byte limit is the S-08 limit, with its own CHECK on `octet_length`. NUL is refused, surrounding whitespace is trimmed, and an empty or whitespace-only comment is stored as NULL. An over-limit comment is refused with 422 and "Comment is too long (max 3 KB)". [ATT-04] [S-33]
- **D-08:** A message must have non-blank text or one attachment. An attachment-only message is valid and stores empty text. A reply may carry an attachment. The comment is optional. This phase changes the Phase 2 blank-text refusal accordingly: blank text is accepted when an attachment is bound, and [Send] is enabled with an empty input once a pending upload has finished. Phase 2 refuses blank text with 422 in the server check, not in a DB CHECK (Phase 2 D-33); that refusal passes when an attachment is bound. The same exception holds for an edit: the text of a message with an attachment may be edited to blank. [ATT-01, ATT-04, MSG-01, MSG-03] [S-33]
- **D-09:** A send carries `attachment_id` and an optional `comment`. The send service binds the attachment inside the send transaction only if the sender uploaded it, it belongs to the same chat and it is not yet bound to a message. In the same transaction it validates the comment (D-07) and writes it to `attachments.comment`. An unknown attachment, someone else's or one from another chat answers 404. One already bound to another message answers 409. A retry follows the Phase 2 send-retry rule; it never binds the attachment a second time. The database keeps the attachment's chat equal to its message's chat. [ATT-01, ATT-06] [S-33]

### Attach, paste and drag-and-drop flows
- **D-10:** The upload starts as soon as a file is picked, pasted or dropped. It uses the existing typed client in `frontend/src/api/client.ts` with a multipart body and an `AbortController`, so the 401 handling still applies. There is no progress bar. A pending chip above the input shows the file name, the size, "Uploading…" until the upload ends, an × button and a one-line input with the placeholder "Comment (optional)". [Send] stays disabled while the upload runs. A failed upload removes the chip and shows its error in the D-04 place. [ATT-01, ATT-02, ATT-03, ATT-04]
- **D-11:** × on the pending chip aborts a running upload, or deletes a finished unsent upload at once. Only the uploader can delete it, and only while it is not bound to a message. The row is deleted and committed first, then the blob is unlinked. A startup sweep deletes never-sent uploads older than 24 hours and blobs that have no row. It never deletes the file of a deleted message (D-25). There is no periodic worker. [ATT-01, ATT-08]
- **D-12:** A file can be dropped anywhere over the open chat's centre column, message list and composer together. While a drag that carries files is over it, a dashed overlay reads "Drop file to attach". A window-level handler cancels drops outside that column, so the browser never opens the dropped file and leaves the app. With no chat open, a drop does nothing. When the composer is not rendered (a read-only dialog, Phase 7 D-24) or a message is being edited (D-28), the overlay and the drop handler are off; the window-level guard still cancels the drop. [ATT-03]
- **D-13:** When a paste carries a file, the file is attached and the clipboard text is not inserted. A paste with text only behaves as normal. [ATT-02]
- **D-14:** A pasted file whose name is empty or generic (`image.png`, `image.<ext>`) is named `pasted-YYYY-MM-DD-HH-mm-ss.<ext>` from the browser's local time. Every other name is kept exactly. There is no rename control. The server strips path parts and control characters and caps the name at 255 characters. Downloads use this stored name. [ATT-02, ATT-04]

### Composer toolbar and emoji picker
- **D-15:** The composer follows the Appendix B bottom bar. On the left, a toolbar holds "😊", "Attach" and, when replying, the Phase 3 chip "Replying to: <name> ×". On the right of the same bar sit the multiline message input and [Send] under it. From top to bottom the composer block holds the Phase 3 typing line, then the Phase 2 "Reconnecting…" bar when shown, then the pending attachment chip with its comment input (D-10), then that bar. The chip is part of the composer block, outside the scrolling list. When the chip shows or hides, the list height changes, but the reader's position stays as Phase 3 D-31 requires: a reader at the bottom stays at the bottom, and a scrolled-up reader keeps the same messages on screen. The reply chip and the attachment chip can show at the same time. The comment input sends on Enter like the message input. [UI-06, ATT-04]
- **D-16:** "Attach" opens the native file picker with no type filter, so any file type can be chosen. [ATT-01]
- **D-17:** "😊" opens the emoji picker (emoji-picker-react, lazy-loaded) in a Radix Popover. A pick inserts the native emoji at the caret of the message input, replacing any selection, and closes the popover. Focus returns to the message input with the caret after the emoji. Escape or a click outside also closes it. The inserted emoji counts toward the 3 KB byte counter. [UI-06, MSG-01]

### Inline image and file card
- **D-18:** An image shows under the message line in a box 240 px high and at most 360 px wide. The image is fitted inside with its aspect ratio kept and is never scaled up. The box height is fixed before the image loads, so loading never shifts the list. No width or height is stored. The image's `alt` is the file name. A click opens the original in a new browser tab. [ATT-09]
- **D-19:** A file shows under the message line as the Appendix B box: a 1 px gray-300 border, square corners, no shadow and no fill. "File card" in this file means this flat box, not a card component. Line one is the file name. Then the size in binary units with one decimal ("1.2 MB", "340.0 KB"), the line "comment: <text>" when a comment exists, and a "Download" link. The server sends `Content-Disposition: attachment`, so the browser downloads the file. [ATT-09, ATT-04]
- **D-20:** An image's comment shows as the line "comment: <text>" under the image box. An attachment-only message shows the line "[HH:MM] Name:" followed directly by the image or the card. [ATT-04, ATT-09]
- **D-21:** The message payload in REST history and in message events gets one field, `attachment`: null or `{id, original_name, size, mime, comment}`. The client renders an image when `mime` is one of the four image types, else a card. Upload, delete of a pending upload and download are REST only. No new WebSocket event type is added. [ATT-09, MSG-02]

### Storage, access and download
- **D-22:** Blobs live on a new named volume `uploads` mounted into the backend container, writable by the container's user, under random UUID file names. The directory is a typed `Settings` field with a default. The volume keeps files across `docker compose down` and `up`. [ATT-08]
- **D-23:** `attachments.uploader_id` is nullable with ON DELETE SET NULL, never CASCADE. `attachments.chat_id` cascades from the chat. So a file outlives its uploader's account in rooms the uploader did not own, and goes only with its chat. [ATT-07] — **Reversibility:** costly — switching to CASCADE later would delete other members' files on account deletion; Phase 8 builds the account purge on this.
- **D-24:** The download route serves only attachments bound to a message. It asks `app/policy.py` (`can_read_chat`) on every request, so an attachment is visible exactly when its message is. An unsent upload, a deleted message's file or an unknown id answers 404; a non-member gets 403. The response always sets `X-Content-Type-Options: nosniff` and the original name through RFC 5987 `filename*`. Only the four image types are served `inline`; everything else is `attachment`. Uploading asks the same policy function that allows sending a message to that chat. [ATT-06, ATT-09]

### Message deletion and the meaning of "manage"
- **D-25:** Deleting a message that holds an attachment keeps the attachment row and its blob. They go only with the chat, through the chat cascade. The source says this twice: "Files persist after upload unless the room is deleted, even if the original uploader later loses access." (§5 Notes) and "existing files remain stored unless the room itself is deleted" (§2.4.8). The message delete clears the attachment's message reference, and the attachment keeps a mark that it was sent, so the D-11 sweep never removes it. Nobody can reach the file afterwards: the download answers 404 for a deleted message's file (D-24). The one message-delete service of Phase 3, which Phase 6 admin deletion reuses, needs no blob step. [ATT-07, MSG-05, MOD-04] [S-34] — **Reversibility:** easy — kept files can still be purged later; a deleted blob could not be restored.
- **D-26:** "Manage" in ATT-07 means the actions on the message that holds the file: edit and delete. The comment is edited together with the message text in the Phase 3 edit action and gets the same "edited" mark. The edit request and the `message.updated` payload carry `attachment.comment`. In edit mode the composer shows the comment input, filled with the current comment, when the message has an attachment. Editing never replaces or removes the file. There is no file list, no "Remove attachment" action and no file-only delete. A pending upload during an edit follows D-28. [ATT-07, MSG-04, MSG-05] [S-34]
- **D-27:** Every right on a file goes through `app/policy.py`. Viewing and downloading need `can_read_chat`. Editing the comment and deleting the message pass the Phase 3 edit and delete policy functions unchanged, with the Phase 6 admin branch for deletion. An uploader who left or was removed gets 403 on download, edit and delete, and the file stays for the others. A user who rejoins (a public room while not banned, or a private room by invitation) regains access like any member. [ATT-06, ATT-07] [S-34]

- **D-28:** While a message is being edited (Phase 3 D-16), [Attach] is disabled and a paste or drop never attaches a file. A paste inserts its text only, and the drop overlay is off. A pending attachment and its comment belong to the unsent draft that Phase 3 sets aside. The chip is hidden while editing, a running upload keeps going, and the chip comes back with the draft after save or cancel. A failed upload behaves as in D-10. Edit mode shows only the edited message's comment input (D-26). [UI-06, ATT-04, MSG-04] [S-33]

### Carried forward (locked before this discussion)
- `attachments(chat_id, uploader_id, storage_key uuid, original_name, size, mime, message_id NULL until sent)` cascading from the chat; blobs on a named volume; download only through an API route that asks policy on every request, never a static mount; size enforced while streaming (20 MB / 3 MB) plus nginx `client_max_body_size`; `nosniff`; inline only for validated raster images, else `Content-Disposition: attachment`; files stay after the uploader loses access. Comment storage was left to S-33 (D-06). [S-32] (`.planning/research/ARCHITECTURE.md` Pattern 9 and Anti-Pattern 5; `.claude/CLAUDE.md` Web Stack Patterns; requirements-v4.txt §2.6.4-2.6.5)
- An image over 3 MB is refused; it is never accepted as a plain file under 20 MB. [S-33] (ATT-05; ROADMAP Phase 5 SC3)
- One table family: attachments are keyed by `chat_id`, so rooms and personal dialogs share one attachment path with no parallel table. [S-01] (ARCHITECTURE Pattern 6; requirements-v4.txt §2.5.1; MSG-02)
- Every access decision is a function in `app/policy.py`; a policy refusal answers 403; an inline check is a bug. [S-06] (`.claude/rules/fastapi-service-architecture.md` Auth, Errors)
- Each phase ships its own DB invariants; here: the chat cascade, one attachment per message, the attachment and its message in the same chat, the size CHECK and the comment CHECK. [S-07] (`.planning/STATE.md`)
- Message text is at most 3,072 UTF-8 bytes, checked in the schema and by a DB CHECK. [S-08] (REQUIREMENTS MSG-01)
- Files live on the server's local file system, never cloud storage, and survive a restart. (REQUIREMENTS ATT-08 and Out of Scope; requirements-v4.txt §3.4)
- Drag-and-drop upload is a user-chosen extra and is in scope. (`.planning/PROJECT.md` Key Decisions)
- Thumbnails and a full-size viewer are v2. (REQUIREMENTS ATT-10)
- Plain-text rendering only; no markdown and no `dangerouslySetInnerHTML`. (`.claude/CLAUDE.md` Web Stack Patterns)
- Libraries: `python-multipart` 0.0.34 is added in this phase; no `python-magic`; the client MIME type is never trusted; `emoji-picker-react` 5.1.4 lazy-loaded; `radix-ui` for the popover. (`.claude/CLAUDE.md` Supporting Libraries and What NOT to Use; `.planning/STATE.md`)
- Blob deletion order: collect paths in the transaction, commit, unlink after commit; a failure after the commit only logs a warning; a startup sweep removes orphans. (ARCHITECTURE Pattern 9; PITFALLS Pitfall 10; rule file Errors)
- Backend layering endpoint, service, repository, model; every env value a `Settings` field with a default; blocking file I/O through `asyncio.to_thread`. (rule file; `01-CONTEXT.md`)
- The layout follows the Appendix B wireframe, including the composer row "[😊] [Attach] [Replying to: Bob ×]". (`.planning/PROJECT.md` Key Decisions)

### Aligned with phases discussed in parallel
- Phase 2 decided: every WebSocket frame is one JSON object with a `type` field, events are dotted resource plus past tense with the payload under a named key, `message.created` carries the full message as REST history returns it, the events are a Pydantic discriminated union emitted into OpenAPI through an `app.openapi` override, close code 1013 means reconnect and resync and 4401 means the session ended [S-04] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-01, D-02, D-03, D-04, D-05, D-07). This phase builds on it: the `attachment` field of D-21 rides on the full message object in `message.created` and REST history, with no new event type.
- Phase 2 decided: members read the full history from the first message, new and rejoining members alike, and `policy.can_read_chat` is a plain membership check [S-14] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-17). This phase builds on it: any current member can view and download attachments sent before they joined (D-24, D-27).
- Phase 2 decided: Enter sends, Shift+Enter adds a newline, a UTF-8 byte counter shows past 90 % of 3,072 bytes, blank input keeps [Send] disabled with Phase 5 free to accept blank text with an attachment, and a send retry reuses `client_msg_id` and answers 409 on a duplicate [S-19] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-32, D-33, D-34). This phase builds on it: it adds "😊", "Attach", paste, drop, the pending chip and the blank-text exception of D-08 to that composer, the comment input sends on Enter, and a retried send never binds the attachment twice (D-09).
- Phase 2 decided: a row reads "[HH:MM] Name: text" in 24-hour browser-local time, own rows say "You", there is no grouping, a day separator sits between days, a null author renders "deleted user", and text is plain with line breaks kept [S-20] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-35). This phase builds on it: the image box or file card sits under that line (D-18, D-19, D-20).
- Phase 2 decided: the look is dense and flat, with system sans-serif 14 px (13 px for timestamps), a white centre, light-grey side panels, 1 px gray-300 borders, one blue accent, square or `rounded-sm` buttons and no avatars, shadows, cards or bubbles, with tokens in `frontend/src/index.css` via Tailwind v4 `@theme` [S-22] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-23). This phase builds on it: the file block, image box, chips and drop overlay use those tokens. The file block is the flat bordered box that Appendix B draws (D-19), the wireframe's one exception to "no cards", with no shadow and no rounded container.
- Phase 3 decided: delete hard-removes the message row and leaves a `seq` gap, the reply reference is a nullable `reply_to_seq` with no FK, one delete service, one policy function and one `message.deleted` event serve authors and Phase 6 admins, and edit and delete require author AND can-post [S-24] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-01, D-02, D-06, D-07). This phase builds on it: that one delete service clears the attachment's message reference and keeps the file (D-25), and D-27 reuses the edit and delete policy functions unchanged.
- Phase 3 decided: Phase 3 builds the cancellable chip "Replying to: Bob ×" in the bottom bar and Phase 5 places [😊] and [Attach] to its left; an attachment-only original is quoted as "> " plus its original file name [S-25] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-12, D-13, D-14). This phase builds on it: D-15 places the chip in the toolbar without rebuilding it.
- Phase 3 decided: edit happens in the composer with the chip "Editing message ×" and the button label "Save", an unsent draft is set aside while editing and comes back after save or cancel, there is no time limit, a gray "(edited)" shows when `edited_at` is set, the comment is editable in the same action, an attachment message's text may be cleared to empty, a comment-only change is a real edit, and a saved edit publishes `message.updated` with the full message including `attachment` [S-26] (`.planning/phases/03-message-actions-and-history/03-CONTEXT.md`, D-16, D-17, D-18, D-19, D-20, D-36). This phase builds on it: D-26 adds the comment input to edit mode and `attachment.comment` to the edit request and `message.updated`, and D-28 puts a pending attachment into the set-aside draft.
- Phase 4 decided: every message after `last_read_seq` that the viewer did not write counts as unread, including attachment-only and null-author messages, a deleted unread message leaves the count at once, and the tab title reads "(N) Chat" with the "99+" cap [S-31] (`.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md`, D-20, D-21, D-24, D-25). This phase builds on it: an attachment message, also one with empty text, counts as an ordinary message.
- Phase 2 decided: on lost access the server commits, sends `membership.revoked` to `user:{id}`, unsubscribes the user's sockets and publishes `member.left`; every tab drops the room and its cache, and the open tab lands on Public Rooms with a short notice [S-36] (`.planning/phases/02-realtime-room-chat/02-CONTEXT.md`, D-38). This phase builds on it: nothing file-specific; downloads answer 403 and already rendered images fail to load.
- Phase 7 decided: a dialog is read-only when the pair are not friends or either has banned the other; send, edit, delete and upload then get 403 "This conversation is read-only", both participants still read history and download its attachments, and the composer and attachment button are replaced by one read-only line [S-41] (`.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md`, D-23, D-24, D-25). This phase builds on it: upload, edit and delete go through the same policy functions that refuse sending (D-24, D-27), downloads stay open to both participants, and drop and paste attach nothing while the composer is not rendered (D-12).
- Phase 8 decided: `attachments.uploader_id` is nullable ON DELETE SET NULL, so files the deleted user uploaded to chats they did not own stay reachable by current members; each owned room is deleted through the Phase 6 room-deletion service; dialog chats, their messages and their files stay; a deleted actor shows as "deleted user" [S-45] (`.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md`, D-08, D-09, D-10, D-13). This phase builds on it: D-23 builds that FK clause in the first `attachments` migration, owned-room files go with the chat cascade, and dialog files stay reachable by the remaining participant.

### Claude's Discretion
- Route paths for upload, pending delete and download within `/api/v1`.
- How the server stops reading past the limit (reading the request stream itself, or `UploadFile` with a size check while copying to the volume), as long as no more than the limit plus one chunk reaches disk and the partial file is removed.
- Whether the client pre-check also reads the first bytes of the file to match D-01 exactly, or relies on the browser type.
- How the attachment-and-message same-chat invariant is expressed (a composite foreign key is preferred).
- `Cache-Control` on downloads, which must be `private`.
- The volume mount path and the directory layout under it.
- Spinner, overlay and chip styling within the Phase 2 look.
- The sweep query and where it runs in `app/core/lifespan.py`.
- How a deleted message's kept file is told apart from a never-sent upload (for example a `sent_at` set at bind), as long as the sweep never removes it (D-25).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Source requirements and wireframes
- `.planning/reference/requirements-v4.txt` §2.4.8 (lost access, files stay), §2.5.1-2.5.5 (dialogs share attachments; message content, edit, delete), §2.6.1-2.6.5 (attachments), §3.4 (local storage, 20 MB and 3 MB), §4.3 (message composition), §5 Notes (room delete removes attachments; "Files persist after upload unless the room is deleted…"), Appendix B main chat wireframe (file card and composer row)
- `.planning/REQUIREMENTS.md` — ATT-01 to ATT-09, UI-06, MSG-01 to MSG-05, ATT-10 (v2), Out of Scope table
- `.planning/ROADMAP.md` — Phase 5 goal and success criteria 1-5; Phases 6 and 8 consume the attachment model
- `.planning/PROJECT.md` — Key Decisions (drag-and-drop extra, wireframe layout, deleted-user handling, one backend process)

### Attachment design and pitfalls
- `.planning/research/ARCHITECTURE.md` — Pattern 9 (authorised streaming, blobs deleted after commit), Anti-Pattern 5 (static mount), Data Model Sketch (`attachments` row)
- `.planning/research/PITFALLS.md` — Pitfall 8 (image layout shift), Pitfall 10 (DB and file system delete order), Pitfall 11 (path traversal, XSS, size limits, nginx body limit, paste names)
- `.planning/research/FEATURES.md` — section F (attachments) and section G (composer, emoji)
- `.planning/research/STACK.md` — `python-multipart`, `emoji-picker-react`, no `python-magic`, upload serving policy

### Backend conventions
- `.claude/rules/fastapi-service-architecture.md` — layers, Errors table (gains the 413 row of D-04), Auth (policy as the only authority, files never on a static mount), ORM (`asyncio.to_thread`, invariants as DB constraints), Config
- `.claude/skills/building-fastapi-services/SKILL.md` and `.claude/skills/building-fastapi-services/templates.md` — endpoint, entity, migration, policy and test templates
- `.claude/CLAUDE.md` — pinned stack, Web Stack Patterns (Uploads, Rendering), nginx `client_max_body_size 21m`
- `AGENTS.md` — repository rules

### Prior and parallel phases
- `.planning/phases/01-runnable-stack-and-accounts/01-CONTEXT.md` — Settings-with-defaults pattern and carried stack decisions
- `.planning/phases/02-realtime-room-chat/02-CONTEXT.md` — the Phase 2 values behind S-04, S-14, S-19, S-20, S-22 and S-36 (discussed in parallel; read the final version)

### Decisions of other phases
- `.planning/phases/03-message-actions-and-history/03-CONTEXT.md` — delete, reply reference, delete event, edit and delete policy (S-24); the reply chip and quote of an attachment-only message (S-25); edit in the composer and the comment edit (S-26); the typing line above the composer and the scroll rule D-31 (S-28, S-29)
- `.planning/phases/04-presence-and-unread-indicators/04-CONTEXT.md` — unread counts include attachment-only messages (S-31)
- `.planning/phases/07-friends-user-bans-and-personal-dialogs/07-CONTEXT.md` — read-only dialogs refuse upload, edit and delete and keep downloads (S-41)
- `.planning/phases/08-account-deletion-and-release-readiness/08-CONTEXT.md` — `attachments.uploader_id` ON DELETE SET NULL and owned-room deletion through the room-delete service (S-45)

### Integration files
- `frontend/nginx.conf` — no `client_max_body_size` yet, so uploads over 1 MB fail until it is set
- `docker-compose.yml` — no `uploads` volume on the backend yet
- `backend/pyproject.toml` — no `python-multipart` yet
- `backend/app/core/config.py` — gains the upload directory and the two byte limits
- `backend/app/core/lifespan.py` — empty lifespan; gains the startup sweep
- `frontend/src/api/client.ts` — the typed client with the 401 middleware that uploads reuse

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/app/api/dependencies.py` (`current_user`, `current_session`): the upload, pending-delete and download routes depend on them.
- `backend/app/core/config.py` `Settings`: holds the upload directory and the limits 20,971,520 and 3,145,728 as typed fields with defaults.
- `backend/app/repositories/base.py` `BaseRepository`: the attachment repository subclasses it.
- `frontend/src/api/client.ts` and `frontend/src/api/errors.ts`: uploads go through the same openapi-fetch client (multipart body, `signal`) and the same error mapping; no second HTTP path.
- The `gen:api` script regenerates `frontend/src/api/schema.d.ts` once the attachment schemas and the `attachment` message field exist.
- From Phases 2 and 3, not yet in the repository: `app/policy.py` (`can_read_chat` and the send check), the chats and messages models, the message send and delete services, the composer, the message row and the reply chip.

### Established Patterns
- Endpoint, service, repository, model; the service commits once and publishes after the commit.
- Every env value is a `Settings` field with a default, so `docker compose up` works with no `.env`.
- A policy refusal answers 403; a duplicate or illegal state answers 409; a failure after the commit only logs.
- Frontend: TanStack Query with the typed client, Tailwind classes, Radix primitives; vitest and Testing Library tests beside the components.
- ruff, mypy and Biome; no lazy imports; no comments beyond a short why.

### Integration Points
- `frontend/nginx.conf`: add `client_max_body_size 21m` to `location /api/`.
- `docker-compose.yml`: add the `uploads` named volume to `backend` and to the top-level `volumes`.
- `backend/pyproject.toml` and `uv.lock`: add `python-multipart` 0.0.34.
- `backend/app/api/v1/api.py`: register the attachments router.
- `app/policy.py`: upload uses the send check, download uses `can_read_chat`; message edit and delete use the Phase 3 policy functions unchanged (D-27).
- Phase 2 message send service: bind the pending attachment in the send transaction (D-09) and accept blank text with an attachment (D-08); the message schema gains `attachment` (D-21).
- Phase 3 message delete service: clear the attachment's message reference and keep the row and blob (D-25); Phase 3 edit action: accept the comment and blank text with an attachment (D-08, D-26).
- `backend/app/core/lifespan.py`: startup sweep of unsent uploads older than 24 hours and of blobs with no row (D-11).
- Frontend composer and message row from Phases 2 and 3: "😊", "Attach", paste, drop overlay, pending chip, image box and file card.

</code_context>

<specifics>
## Specific Ideas

- Composer bar from Appendix B: "[😊] [Attach] [Replying to: Bob ×]" on the left; the multiline input with "[ Send ]" under it on the right.
- Wireframe file card under "[10:23] You: Here's the file": "spec-v3.pdf" and "comment: latest requirements".
- Limits: 20,971,520 bytes ("20 MB") per file and 3,145,728 bytes ("3 MB") per image, inclusive (binary reading, to confirm); nginx `client_max_body_size 21m`; comment at most 3,072 UTF-8 bytes.
- Inline image formats: PNG, JPEG, GIF, WebP. BMP, TIFF, ICO, HEIC, AVIF and SVG are images for the 3 MB limit but show as a card.
- Texts: "<name> is larger than 20 MB", "<name> is an image larger than 3 MB", "Attach one file per message", "Comment is too long (max 3 KB)", "Comment (optional)", "Uploading…", "Drop file to attach", "comment: <text>", "Download".
- Pasted file name: `pasted-YYYY-MM-DD-HH-mm-ss.<ext>`; stored names capped at 255 characters.
- Image box: 240 px high, at most 360 px wide, never scaled up; a click opens the original in a new tab.
- Unsent uploads are swept at startup after 24 hours.
- Source wording kept in view: §2.6.5 "the user can no longer see, download, or manage it"; §5 "Files persist after upload unless the room is deleted, even if the original uploader later loses access."

</specifics>

<deferred>
## Deferred Ideas

- Thumbnails and a full-size image viewer or lightbox (ATT-10, v2).
- Several attachments per message (album messages).
- An upload progress bar (needs an XMLHttpRequest path beside the typed client).
- A rename control for pasted or picked files.
- Stored image width and height for exact aspect boxes.
- A "Remove attachment" action that keeps the message text.
- A per-room "Files" panel or gallery.
- Per-user storage quotas.
- Virus or malware scanning of uploads.
- Image resizing, compression or format conversion.
- Resuming interrupted uploads.
- Jabber file transfer (XEP-0363 HTTP File Upload) — out of scope.

</deferred>

---

*Phase: 05-attachments*
*Context gathered: 2026-11-27*
