# Phase 5: Attachments - Research

**Researched:** 2026-11-27
**Domain:** Authorised file upload/download on FastAPI + PostgreSQL 18, composite-FK data model, React composer (paste, drag-and-drop, emoji picker)
**Confidence:** HIGH for the backend data model and HTTP behaviour (probed in throwaway containers this session); MEDIUM for the frontend composer details (library sources read, browser behaviour not run in a real browser)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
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

### Deferred Ideas (OUT OF SCOPE)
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
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ATT-01 | Attach images and files of any type with an upload button | Pattern 2 (upload route, `UploadFile`), Pattern 4 (bind in the send transaction), frontend Pattern 7 (typed multipart upload with `signal`) |
| ATT-02 | Attach by pasting into the message input | Pattern 8 (`onPaste` + `clipboardData.files`, D-14 naming); jsdom test recipe verified |
| ATT-03 | Attach by dragging onto the chat | Pattern 8 (drop zone + window guard, `types.includes("Files")`) |
| ATT-04 | Original file name kept; optional comment | Name cleaning (Pattern 2), `attachments.comment` with `octet_length` CHECK (Pattern 1), comment validator (Code Examples) |
| ATT-05 | 20 MB file / 3 MB image refused with a clear message | `store_blob` bounded copy (self-checked at the exact boundaries), DB CHECKs (probed), nginx `client_max_body_size 21m`, client pre-check, 413 mapping |
| ATT-06 | Only current members view or download | Pattern 5 (download asks `can_read_chat` per request, never a static mount) |
| ATT-07 | File stays after uploader loses access; uploader loses see/download/manage | Composite FK `ON DELETE SET NULL (message_seq)` keeps the row on message delete (probed); `uploader_id` SET NULL (probed); policy reuse D-27 |
| ATT-08 | Stored on local FS, survives restart | Named volume `uploads`, `UPLOAD_DIR` setting, startup sweep (Pattern 6) |
| ATT-09 | Images inline; other files as a download card | Magic-byte sniff (self-checked), `Content-Disposition` built by hand (Starlette does not always emit `filename*`, probed), `nosniff`, Pitfall 7 (image box); D-19 flat file card: name, binary size, "comment: …" line, "Download" link |
| UI-06 | Multiline input, emoji picker, attach, cancellable reply chip | emoji-picker-react 5.1.4 API read from the package, Radix Popover `onCloseAutoFocus`, caret insertion recipe; reply chip is Phase 3's |
</phase_requirements>

## Summary

The phase is mostly plumbing that the stack already supports; the risk sits in four exact spots, and all four were checked in throwaway containers this session.

First, the data model. Messages in this project are addressed by `(chat_id, seq)` (Phase 2 S-01, Phase 3 routes `/chats/{chat_id}/messages/{seq}`). A composite foreign key `attachments(chat_id, message_seq) → messages(chat_id, seq)` with PostgreSQL's column-list action `ON DELETE SET NULL (message_seq)` expresses three locked decisions at once: the attachment's chat always equals its message's chat (D-09), a message delete clears only the reference and keeps the row (D-25), and `UNIQUE (chat_id, message_seq)` allows one attachment per message (D-05). SQLAlchemy 2.1.9 emits that clause, PostgreSQL 18 enforces it, Alembic 1.20.1 reflects it with no autogenerate diff, and a chat delete still cascades cleanly. One trap was found: an ORM relationship from `Message` to `Attachment` that is not `viewonly=True` makes `db.delete(message)` try to null `attachments.chat_id` and fail with a NOT NULL violation.

Second, the upload. FastAPI 0.165.0 / Starlette 1.10.0 spool an `UploadFile` to a temporary file (rolled to disk past 1 MiB) and expose `.size`. The simplest compliant design (explicitly allowed in Claude's Discretion) sniffs the first 64 KiB, picks the 3 MiB or 20 MiB limit, and copies to the volume in a worker thread, stopping and deleting the partial file at limit + 1 byte. nginx currently has no `client_max_body_size`, so every upload over 1 MB fails in compose today. Third, the download. Starlette's `FileResponse(filename=...)` writes `filename="spec-v3.pdf"` for plain ASCII names and `filename*=utf-8''...` only for other names, and it never answers 304. D-24 asks for `filename*` always, so the route sets `Content-Disposition` itself. Fourth, the composer. openapi-fetch 0.17.0 passes a `FormData` body through and drops `Content-Type` so the boundary is set. The typed schema calls the file field `string`, so one cast or a `bodySerializer` is needed. emoji-picker-react 5.1.4 defaults to native emoji, needs no CSS import, and for Tailwind v4 wants `cssLayer="epr"` plus a layer-order declaration.

**Primary recommendation:** Build one `attachments` table with the composite FK `ON DELETE SET NULL (message_seq)`, a `sent_at` mark, and the size/comment CHECKs. Use three routes under `/api/v1/attachments` (upload, discard pending, download). Upload goes through `UploadFile` plus a bounded threaded copy. Download goes through `FileResponse` with a hand-built `Content-Disposition`. Keep the ORM relationship `viewonly=True`, and let the database do the message-delete bookkeeping.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Image/file classification and size limits | API / Backend (`services/attachment.py` + sync blob helper) | Browser (pre-check for fast feedback only) | Client type is never trusted (D-01); the browser check is UX only (D-04) |
| Outer body cap | nginx (`client_max_body_size 21m` on `/api/`) | — | Stops oversized bodies before the app spools them |
| Blob storage | Local FS on named volume `uploads` | Database (row with `storage_key`) | ATT-08; the row is the source of truth (K035), the blob is keyed by UUID |
| Invariants (one per message, same chat, sizes, comment bytes, uploader SET NULL, chat CASCADE) | Database constraints | Service checks for friendly errors | Rule file ORM: an invariant is a DB constraint (S-07) |
| Who may upload / view / download / edit / delete | `app/policy.py` (`can_post`, `can_read_chat`, Phase 3 edit/delete functions) | — | S-06: inline checks are bugs |
| Binding at send, comment write | API / Backend (Phase 2 send service extended) | Database (conditional row lock) | One transaction with the message insert (D-09) |
| Clearing the reference on message delete | Database (FK action) | — | Phase 3 delete service needs no change (D-25) |
| Orphan and stale-pending cleanup | API lifespan (startup) | — | D-11: startup sweep, no periodic worker |
| Paste, drop, emoji, pending chip, image box, file card | Browser / Client | — | UI-06, ATT-02/03/09 |

## Standard Stack

### Core (already pinned; nothing new except two packages)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| python-multipart | 0.0.34 | Multipart parsing behind FastAPI `UploadFile`/`Form` | Required by FastAPI for form/file params; FastAPI 0.165.0's own `standard` extra requires `python-multipart>=0.0.18` [VERIFIED: PyPI JSON for fastapi 0.165.0 requires_dist] |
| FastAPI / Starlette | 0.165.0 / 1.10.0 (transitive) | `UploadFile`, `FileResponse` | Already pinned; behaviour probed this session [VERIFIED: probe container] |
| SQLAlchemy / Alembic | 2.1.9 / 1.20.1 | Composite FK with `SET NULL (col)` | Probed: DDL, enforcement, reflection, no autogenerate diff [VERIFIED: probe container] |
| emoji-picker-react | 5.1.4 | Emoji picker in a Radix Popover | Pinned in `.claude/CLAUDE.md`; native emoji by default, no CDN, no CSS import [CITED: package README.md in emoji-picker-react-5.1.4.tgz] |
| radix-ui | 1.8.1 | `Popover` for the picker | Pinned; `Popover` is re-exported from `@radix-ui/react-popover` 1.3.1, which has `onCloseAutoFocus` [VERIFIED: radix-ui-1.8.1 dist/index.d.ts line 37-38, react-popover dist/index.d.ts line 70] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| openapi-fetch | 0.17.0 (installed) | Upload with `FormData` body and `signal` | Always; no second HTTP path (D-10) |
| stdlib `uuid`, `urllib.parse.quote`, `asyncio.to_thread`, `pathlib` | — | Storage keys, RFC 5987 header, blocking file I/O | Always |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `UploadFile` + bounded copy | Streaming `request.stream()` through `python_multipart.MultipartParser` callbacks | Never spools the body to `/tmp`; about 60 more lines and hand-written form parsing. Only worth it if "reaches disk" in the discretion item is read to include the temp spool |
| Hand-built `Content-Disposition` | `FileResponse(filename=...)` | Starlette emits `filename*` only for names that need percent-encoding; D-24 says always [VERIFIED: probe output] |
| `python-magic` | Own 30-line signature check | Excluded by `.claude/CLAUDE.md` (last release 2022); D-01/D-02 list the exact signatures |
| nginx `X-Accel-Redirect` | `FileResponse` from the backend | Not needed at 300 users (ARCHITECTURE Pattern 9 trade-off) |

**Installation:**
```bash
cd backend && uv add python-multipart==0.0.34      # updates pyproject.toml and uv.lock
cd frontend && npm install --save-exact emoji-picker-react@5.1.4
# radix-ui@1.8.1 is installed by Phase 2 (Dialog/Accordion); add it here only if Phase 2 has not
```

**Version verification:** `npm view emoji-picker-react@5.1.4` → published 2026-10-25, peer `react >=16.8`, one dependency `shipstyles 1.0.0`, no postinstall [VERIFIED: npm registry]. PyPI `python-multipart` latest is 0.0.34, `requires_python >=3.11`, source github.com/Kludex/python-multipart [VERIFIED: PyPI JSON].

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| emoji-picker-react@5.1.4 | npm | 5.1.4 published 2026-10-25 (project years old) | 2,748,800/wk | github.com/ealush/emoji-picker-react | OK | Approved |
| shipstyles@1.0.0 (transitive of emoji-picker-react) | npm | created 2026-09-09 | 990,576/wk | github.com/ealush/shipstyles (same maintainer) | OK | Approved |
| python-multipart@0.0.34 | PyPI | 0.0.34 published 2026-11-16 | unknown (PyPI gives none) | github.com/Kludex/python-multipart | SUS (reasons: `too-new`, `unknown-downloads`) | Flagged — planner must add checkpoint |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** `python-multipart` [WARNING: flagged as suspicious — verify before using.] The flag comes from release age (11 days) and missing PyPI download data, not from content. FastAPI 0.165.0's own metadata names this package, and the repo is the Starlette maintainer's. The planner still adds a `checkpoint:human-verify` before `uv add`. The check: `uv lock` resolves 0.0.34 from pypi.org and its hash matches the PyPI page. Fallback: pin the previous 0.0.x release that FastAPI accepts (`>=0.0.18`).

`npm view emoji-picker-react scripts.postinstall` and `shipstyles` → none [VERIFIED: npm registry].

## Architecture Patterns

### System Architecture Diagram

```
 pick / paste / drop (browser)
      │  client pre-check: size, browser type (D-04)  ──fail──► red role="alert" line
      ▼
 POST /api/v1/attachments  multipart{chat_id, file}   (cookie, AbortController)
      │
 nginx /api/  client_max_body_size 21m ──over──► 413 HTML (client maps to "<name> is larger than 20 MB")
      ▼
 Starlette form parse → UploadFile (spooled temp file, .size)
      ▼
 current_user → attachment_service.upload
      ├─ policy.can_post(chat)  ──no──► 403 (read-only dialog text from Phase 7)
      ├─ to_thread(store_blob): sniff first 64 KiB → limit 3 MiB|20 MiB → copy to UPLOAD_DIR/<uuid>
      │        └─ past limit: unlink partial ──► 413 "<name> is (an image) larger than …"
      ├─ insert attachments row (message_seq NULL, sent_at NULL) → commit ──fail──► unlink blob, re-raise
      ▼
 201 {id, original_name, size, mime, comment:null}  → pending chip "Uploading…" → ready
      │
      │  [Send]  POST /chats/{id}/messages {text, client_msg_id, attachment_id, comment}
      ▼
 message send service (Phase 2) – one transaction:
      allocate seq (chat row lock), then lock attachment (id, chat, uploader, unsent) ──none──► 404 ; already sent ──► 409
      insert message, UPDATE attachment SET message_seq, sent_at=now(), comment
      COMMIT → publish message.created {message{…, attachment{…}}}
      ▼
 every member's tab renders  image box (4 inline types) | flat file card
      │
      ▼
 GET /api/v1/attachments/{id}/file
      ├─ row bound to a message? no ──► 404
      ├─ policy.can_read_chat(chat) no ──► 403
      ├─ stat blob (to_thread) missing ──► 404
      └─ FileResponse: Content-Type sniffed|octet-stream, inline|attachment; filename*=UTF-8''…,
                       nosniff, Cache-Control: private, no-cache

 message delete (Phase 3)  → DB FK SET NULL (message_seq): row + blob kept, download now 404
 chat delete (Phase 6/8)   → DB CASCADE removes rows; service unlinks blobs after commit
 startup (lifespan)        → delete unsent rows > 24 h; unlink blobs whose name has no row
```

### Recommended Project Structure
```
backend/app/
├── models/attachment.py            # Attachment model; Message gains viewonly relationship
├── schemas/attachment.py           # AttachmentSchema (id, original_name, size, mime, comment)
├── repositories/attachment.py      # get_pending_for_update, bind, delete_stale_pending, existing_keys
├── services/attachment.py          # upload, discard_pending, open_download, sweep; store_blob helper
├── api/v1/endpoints/attachments.py # POST "", DELETE "/{attachment_id}", GET "/{attachment_id}/file"
└── core/config.py                  # UPLOAD_DIR, MAX_FILE_BYTES, MAX_IMAGE_BYTES, PENDING_UPLOAD_TTL_HOURS
backend/migrations/versions/000N_create_attachments.py
frontend/src/  (follow the folders Phase 2/3 actually create for the composer and message row)
├── …/attachments/AttachmentView.tsx      # image box or flat file card
├── …/attachments/PendingAttachment.tsx   # chip: name, size, "Uploading…", ×, comment input
├── …/attachments/useUpload.ts            # client.POST + AbortController + 413 mapping
└── …/composer/EmojiButton.tsx            # Popover + lazy EmojiPicker
```

### Pattern 1: The `attachments` table and its constraints
**What:** One table keyed by `chat_id` (S-01). `message_seq` stays NULL until the message is sent. `sent_at` marks a file that was ever sent, so the D-11 sweep spares a deleted message's file (D-25).
**When to use:** The single migration of this phase.
```python
# Probed against postgres:18-alpine with SQLAlchemy 2.1.9 this session
class Attachment(Base):
    __tablename__ = "attachments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chat_id", "message_seq"], ["messages.chat_id", "messages.seq"],
            ondelete="SET NULL (message_seq)", name="fk_attachments_message",
        ),
        UniqueConstraint("chat_id", "message_seq", name="uq_attachments_message"),
        UniqueConstraint("storage_key", name="uq_attachments_storage_key"),
        CheckConstraint("size <= 20971520", name="ck_attachments_size"),
        CheckConstraint("mime NOT LIKE 'image/%' OR size <= 3145728", name="ck_attachments_image_size"),
        CheckConstraint("octet_length(comment) <= 3072", name="ck_attachments_comment_bytes"),
        CheckConstraint("message_seq IS NULL OR sent_at IS NOT NULL", name="ck_attachments_bound_is_sent"),
        Index("ix_attachments_pending_created_at", "created_at", postgresql_where=text("sent_at IS NULL")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    uploader_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    message_seq: Mapped[int | None] = mapped_column(BigInteger)
    storage_key: Mapped[uuid.UUID]
    original_name: Mapped[str] = mapped_column(String(255))
    size: Mapped[int] = mapped_column(BigInteger)
    mime: Mapped[str] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
```
Probe results (verbatim output):
```
CONSTRAINT fk_attachments_message FOREIGN KEY(chat_id, message_seq) REFERENCES messages (chat_id, seq) ON DELETE SET NULL (message_seq)
after message delete: [(1, 1, None, True), (2, 1, 2, True), (3, 2, 1, True)]
after chat delete: [(3, 2, 1)]
after user delete: [(3, None)]
REFUSED ... (9,2,77,1,'x') -> ForeignKeyViolation ... "fk_attachments_message"
REFUSED ... (9,2,1,1,'x') -> UniqueViolation ... "uq_attachments_message"
REFUSED ... 3145729,'image/svg+xml' -> CheckViolation ... "ck_attachments_image_size"
REFUSED ... 20971521,'application/octet-stream' -> CheckViolation ... "ck_attachments_size"
reflected: [..., ('fk_attachments_message', {'ondelete': 'SET NULL (message_seq)'})]
diff: []
```
- The `chats`, `messages` and `users` names are from the Phase 2 contract (S-01: `chats(id, …)`, `messages((chat_id,seq) unique, …)`). The FK target needs a real UNIQUE constraint or unique index on `messages(chat_id, seq)`. The `chats.id` column name is assumed (A1).
- `chat_id` is `index=True`, as the rule file asks. The unique constraint `(chat_id, message_seq)` also serves the history join, so no extra index is needed for it.
- The partial index `ix_attachments_pending_created_at` serves the sweep predicate (`sent_at IS NULL AND created_at < …`, Pattern 6); the rule file wants an index on every filtered column, and `attachments` is a K029 large table. It goes into the model and the migration. It was added after the probe above and is not in its output [ASSUMED: plan shape not EXPLAINed].
- The migration is hand-checked. `tests/test_migrations.py` runs `command.check` and compares CHECK names between models and migrations (lines 27 and 32), so every CHECK above goes into both the model and the migration with the same name.

### Pattern 2: Upload route and bounded copy
**What:** `POST /api/v1/attachments` with multipart fields `chat_id` and `file`; 201 with `AttachmentSchema`.
```python
# endpoint (route-thin)
@router.post("", status_code=201, response_model=AttachmentSchema)
async def upload_attachment(
    chat_id: int = Form(ge=1),
    file: UploadFile = File(),
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> Attachment:
    return await attachment_service.upload(db, user=user, chat_id=chat_id, upload=file)
```
Service order: `policy.can_post` → 403. Then clean the name: `PurePosixPath(name.replace("\\", "/")).name`, drop control characters, cap at 255, empty → `"file"`. Then `await asyncio.to_thread(store_blob, upload.file, settings.UPLOAD_DIR / str(key), …)`; `UploadTooLarge` → `HTTPException(413, f"{name} is an image larger than 3 MB" | f"{name} is larger than 20 MB")`. Then `attachment_repository.create` → `commit`, and on failure unlink the blob in a thread, then re-raise. `store_blob` is in Code Examples.
- Probe: `UploadFile.size` = 2097152 for a 2 MiB part, and the spool had rolled to disk (`rolled: True`). The filename arrives unsanitised (`'a b%22c/../é.png'`), so cleaning is mandatory [VERIFIED: probe output].
- Read `settings.UPLOAD_DIR` at call time, never at import time, so tests can `monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)`.

### Pattern 3: Settings, volume and nginx
```python
UPLOAD_DIR: Path = Path("/data/uploads")
MAX_FILE_BYTES: int = 20_971_520
MAX_IMAGE_BYTES: int = 3_145_728
PENDING_UPLOAD_TTL_HOURS: int = 24
```
```yaml
  backend:
    volumes:
      - uploads:/data/uploads
volumes:
  db-data:
  uploads:
```
```nginx
    location /api/ {
        client_max_body_size 21m;
        ...
```
- Today `docker-compose.yml` declares only `db-data` (lines 54-55) and `frontend/nginx.conf` `location /api/` (line 5) has no `client_max_body_size`, so nginx's 1 MB default applies [VERIFIED: read docker-compose.yml, frontend/nginx.conf]. 21m = 22,020,096 bytes leaves about 1 MiB for multipart framing above 20,971,520.
- `backend/Dockerfile` has no `USER` line (line 1 `FROM python:3.13-slim-trixie`, line 4 `WORKDIR /app`), so the process runs as root and a fresh named volume is writable [VERIFIED: read backend/Dockerfile]. If a later phase adds a non-root user, the mount point must be created and chowned in the image first (PITFALLS 11).
- The DB CHECK numbers are literals, while the limits are settings. Raising a setting above the CHECK makes inserts fail with IntegrityError. Treat the settings as "may only be lowered", or change both.

### Pattern 4: Binding at send (Phase 2 send service extension)
**What:** Inside the existing send transaction, allocate `seq` first (Phase 2 chat row lock), then lock the attachment row, check it, and bind.
```python
# repository
async def get_pending_for_update(self, db, *, attachment_id: int, chat_id: int, uploader_id: int) -> Attachment | None:
    stmt = (select(Attachment)
            .where(Attachment.id == attachment_id, Attachment.chat_id == chat_id,
                   Attachment.uploader_id == uploader_id)
            .with_for_update())
    return await db.scalar(stmt)

# service, inside the send transaction
... allocate seq (Phase 2: UPDATE chats ... RETURNING last_seq, takes the chat row lock) ...
att = await attachment_repository.get_pending_for_update(db, attachment_id=..., chat_id=..., uploader_id=user.id)
if att is None: raise HTTPException(404, "Attachment not found")
if att.sent_at is not None: raise HTTPException(409, "Attachment already sent")
... insert message (Phase 2) ...
await attachment_repository.bind(db, attachment_id=att.id, seq=seq, comment=comment)  # UPDATE … SET message_seq=:seq, sent_at=now(), comment=:c
```
- Checking `sent_at`, not `message_seq`, also refuses re-binding the file of a deleted message. Its `message_seq` is NULL again, but it must stay unreachable (D-25).
- `FOR UPDATE` serialises two concurrent sends of the same attachment. The second one sees `sent_at` set and gets 409. A retried send after a lost 201 gets 409 from either the Phase 2 `client_msg_id` constraint or this check, and the client resyncs (Phase 2 D-34).
- Lock order is chat row, then attachment row. Room delete (Phase 6 Pattern 4, `DELETE FROM chats`) locks the chat row and then cascades into `attachments`; locking the attachment first in the send would invert that order and deadlock (a review probe on postgres:18-alpine reported `ERROR:  deadlock detected` while updating `chats`; not re-run here). A 404/409 after the seq allocation rolls the increment back, so no gap remains. Phase 8 race pair (4), send-with-attachment vs room delete, covers this order.
- `sent_at = func.now()` keeps the timestamp DB-side, as the rule file asks.
- The send schema gains `attachment_id: int | None` and `comment: str | None`. A comment without `attachment_id` → 422 in the endpoint (cross-field rule). Blank text is allowed only with `attachment_id` (D-08).
- After commit, `message.created` and the 201 carry `attachment`. Load it (refresh, or selectinload on re-read) before building the payload. An unloaded attribute on an async session raises `MissingGreenlet`.

### Pattern 5: Download route
```python
@router.get("/{attachment_id}/file", response_class=FileResponse, response_model=None,
            responses={200: {"content": {"application/octet-stream": {}, "image/png": {}}}})
async def download_attachment(attachment_id: int, user=Depends(current_user), db=Depends(get_db)) -> FileResponse:
    att, path, stat = await attachment_service.open_download(db, user=user, attachment_id=attachment_id)
    inline = att.mime in INLINE_IMAGE_TYPES
    return FileResponse(path, media_type=att.mime, stat_result=stat, headers={
        "Content-Disposition": f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(att.original_name, safe='')}",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-cache",
    })
```
`open_download` does the following. Row missing or `message_seq IS NULL` → 404. `policy.can_read_chat` false → 403. Then `await asyncio.to_thread(os.stat, path)`, and `FileNotFoundError` → 404.
- Starlette probe, verbatim: `'inline; filename="spec-v3.pdf"'`, `"inline; filename*=utf-8''a%20b.pdf"`, `"inline; filename*=utf-8''r%C3%A9sum%C3%A9.pdf"`. A conditional request with the returned ETag got `200`, not 304 [VERIFIED: probe output]. So the header is built by hand (D-24 says always `filename*`). Starlette uses `setdefault` for the header, so the custom value wins.
- Passing `stat_result` avoids a 500. Starlette's `FileResponse` raises `RuntimeError("File at path … does not exist")` while sending a missing file [ASSUMED from Starlette source knowledge; not reproduced].
- `Cache-Control: private, no-cache`: access can be revoked at any moment (MOD-09), so the browser must ask the server every time. Without 304 support, every remount of a virtualised image row re-downloads it (≤ 3 MiB). That is acceptable at this scale; a 304 path can be added later.
- The Phase 1 convention for non-JSON routes is `response_model=None` (`auth.py` line 56: `@router.post("/logout", status_code=204, response_model=None)`) [VERIFIED: read backend/app/api/v1/endpoints/auth.py].

### Pattern 6: Pending discard and startup sweep
- `DELETE /api/v1/attachments/{id}` → 204. The repository fetches by `(id, uploader_id=user.id)` FOR UPDATE: none → 404; `sent_at` set → 409; else delete row, commit, then `to_thread(path.unlink, missing_ok=True)`. An unlink failure logs a warning (rule file Errors).
- Sweep in `lifespan` before `yield`. Use one `async with SessionLocal() as db` unit of work. (1) `DELETE FROM attachments WHERE sent_at IS NULL AND created_at < now() - make_interval(hours => :ttl)` (served by `ix_attachments_pending_created_at`, Pattern 1; include it in the K029 EXPLAIN), then commit. (2) List `UPLOAD_DIR` in a thread. For batches of up to 1000 names that parse as UUIDs, `SELECT storage_key FROM attachments WHERE storage_key = ANY(:batch)` (served by `uq_attachments_storage_key`; K029 rules out a full read of the table), and unlink the names not returned. Keep step (2) a separate statement after step (1) (K023). (3) Wrap each unlink in `try/except OSError` with a warning. The sweep runs before the app serves requests, so no upload is in flight.
- The sweep never touches a sent file. A deleted message's file keeps its row (`sent_at` set), and its blob name is in the table.
- Test the sweep as a plain async function with `tmp_path`. httpx `ASGITransport` does not run lifespan.

### Pattern 7: Frontend upload through the typed client
```ts
// openapi-typescript 7.13 emits the UploadFile field as `file: string` (probed), so the real File rides in the serializer
const controller = new AbortController();
const { data, error, response } = await client.POST("/api/v1/attachments", {
  body: { chat_id: chatId, file: file.name },
  bodySerializer: () => {
    const form = new FormData();
    form.append("chat_id", String(chatId));
    form.append("file", file);
    return form;
  },
  signal: controller.signal,
});
if (response.status === 413) setError(typeof error?.detail === "string" ? error.detail : `${file.name} is larger than 20 MB`);
```
- openapi-fetch 0.17.0 `defaultBodySerializer` returns a `FormData` unchanged, and the request then omits `Content-Type` "if serialized body is FormData; browser will correctly set Content-Type & boundary" (dist/index.mjs lines 60-62, 477-478). `FetchOptions<T> = RequestOptions<T> & Omit<RequestInit, "body" | "headers">` (index.d.mts line 96), so `signal` passes through [VERIFIED: read node_modules/openapi-fetch]. A jsdom run produced `multipart/form-data; boundary=----formdata-undici-…`.
- An error body that is not JSON (the nginx 413 page) arrives as a string: `let error = await response.text(); try { error = JSON.parse(error) } catch {}` (lines 196-199). Hence the `typeof error?.detail` check.
- An abort rejects with a `DOMException` named `AbortError`. `errorMessage` (`errors.ts` line 2) maps only `TypeError` to "Network error. Try again.", so an abort would show "Something went wrong". Catch `AbortError` first and stay silent (× is a user action).
- The 401 middleware in `client.ts` (line 10) applies to uploads automatically. `<img src>` requests bypass it, and an expired session just shows a broken image.

### Pattern 8: Paste, drop and the window guard
```ts
// paste on the message textarea (D-13, D-14, D-05)
onPaste={(e) => {
  const files = Array.from(e.clipboardData.files);
  if (files.length === 0 || editing) return;            // text-only paste and edit mode stay native (D-28)
  e.preventDefault();
  if (files.length > 1 || pending) return setError("Attach one file per message");
  attach(renamePasted(files[0]));
}}
const renamePasted = (f: File) => {
  if (f.name && !/^image\.[a-z0-9]+$/i.test(f.name)) return f;
  const ext = f.name.split(".").pop() || f.type.split("/")[1] || "bin";
  const d = new Date(); const p = (n: number) => String(n).padStart(2, "0");
  const name = `pasted-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}-${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}.${ext}`;
  return new File([f], name, { type: f.type });
};
// window guard, mounted once at the app shell (D-12)
useEffect(() => {
  const cancel = (e: DragEvent) => { if (e.dataTransfer?.types.includes("Files")) e.preventDefault(); };
  window.addEventListener("dragover", cancel);
  window.addEventListener("drop", cancel);
  return () => { window.removeEventListener("dragover", cancel); window.removeEventListener("drop", cancel); };
}, []);
```
- Drop zone on the centre column: `onDragEnter`/`onDragOver` with `preventDefault()` and `types.includes("Files")` show the overlay. A depth counter (+1 on enter, −1 on leave) stops the overlay flickering when the pointer crosses child elements. `onDrop` resets the counter, refuses more than one file, then attaches.
- Test recipe proven in this repo's jsdom: `fireEvent.paste(textarea, { clipboardData: { files: [new File(["x"], "image.png", { type: "image/png" })], types: ["Files"], getData: () => "" } })` delivers the files. `@testing-library/dom` copies `dataTransfer`/`clipboardData` onto the event (events.js lines 77-93) [VERIFIED: vitest 5.1.2 run]. `fireEvent.drop(el, { dataTransfer: {...} })` works the same way.
- Do not assert on the multipart body via `await request.formData()` in jsdom. jsdom's `File` is not undici's `File`, and the read fails with `assert(typeof value === "string" && webidl.is.USVString(value) || webidl.is.File(value))`. Spy on `client.POST` (`vi.spyOn(client, "POST")`) and inspect the `FormData` from the `bodySerializer` result instead [VERIFIED: vitest run output this session].

### Pattern 9: Emoji picker in a Radix Popover, inserted at the caret
```tsx
const EmojiPicker = lazy(() => import("emoji-picker-react"));
<Popover.Root open={open} onOpenChange={setOpen}>
  <Popover.Trigger asChild><button type="button" aria-label="Emoji">😊</button></Popover.Trigger>
  <Popover.Portal>
    <Popover.Content onCloseAutoFocus={(e) => { e.preventDefault(); textareaRef.current?.focus(); }}>
      <Suspense fallback={<div className="h-[400px] w-[320px]" />}>
        <EmojiPicker cssLayer="epr" previewConfig={{ showPreview: false }}
          onEmojiClick={({ emoji }) => { insertAtCaret(emoji); setOpen(false); }} />
      </Suspense>
    </Popover.Content>
  </Popover.Portal>
</Popover.Root>
// insertAtCaret: read selectionStart/End from the textarea ref, set text = before + emoji + after,
// then in a layout effect (or requestAnimationFrame) setSelectionRange(start + emoji.length, same)
```
- `onEmojiClick: (emoji: EmojiClickData, event: MouseEvent, api?) => void`, `EmojiPicker as default`, `cssLayer?: string` [VERIFIED: emoji-picker-react-5.1.4 dist/index.d.ts lines 247, 262, 280 and the final `export { … EmojiPicker as default … }`]. README: "native emoji are the default, so the picker never contacts a CDN"; "with Tailwind v4 … pass `cssLayer="epr"` and declare the layer first — `@layer epr, theme, base, components, utilities;`" [CITED: package README.md lines 55, 132, 221-222]. `frontend/src/index.css` is today exactly `@import "tailwindcss";`, so the layer line goes above it.
- `Popover.Content` returns focus to the trigger on close by default. `onCloseAutoFocus` with `preventDefault()` is how D-17 ("focus returns to the message input") is met. `selectionStart`/`selectionEnd` survive the blur, so read them on click.
- `lazy()` + `Popover.Content` (mounted only while open) keeps the picker chunk out of the initial bundle until the first open.

### Anti-Patterns to Avoid
- **A writable ORM relationship `Message.attachment`:** `db.delete(message)` then nulls both FK columns, and the probe failed with `IntegrityError null value in column "chat_id" of relation "attachments" violates not-null constraint`. Use `relationship(viewonly=True)` and eager-load with `selectinload`. Probed: loads correctly, and the delete leaves `(1, 1, None)`.
- **Static mount or a predictable path for blobs:** Anti-Pattern 5 of ARCHITECTURE; the policy must run per request.
- **Using the client name or MIME for anything but SVG classification and the display name:** D-01.
- **Writing to `<uuid>` before the policy check:** a non-member must never leave a blob behind.
- **Unlinking blobs before commit:** a rollback would leave rows without files (PITFALLS 10).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Multipart parsing | Own boundary parser | FastAPI `UploadFile` (python-multipart) | Edge cases in headers, encodings, limits |
| Range/ETag/streaming of a file | Own chunked generator | Starlette `FileResponse` (+ `stat_result`) | Range support and thread-offloaded reads come free |
| Clearing the message reference on delete | A step in the Phase 3 delete service | FK `ON DELETE SET NULL (message_seq)` | Atomic, covers admin delete (Phase 6) for free, and no code path can forget it |
| Same-chat and one-per-message rules | Service checks only | Composite FK + `UNIQUE (chat_id, message_seq)` | Race-safe (S-07) |
| Emoji grid, search, skin tones | Own picker | emoji-picker-react 5.1.4 | Accessibility, keyboard nav, OS glyph detection |
| Popover focus and dismissal | Own outside-click logic | Radix `Popover` | Escape, outside click, focus return (D-17) |
| Multipart `Content-Type` with boundary | Setting the header by hand | Let fetch set it (openapi-fetch drops it for `FormData`) | A hand-set header lacks the boundary and the server cannot parse it |

**Key insight:** The database already knows how to keep the attachment consistent with messages and chats. Let constraints and FK actions do it, and keep the service code to the two things the database cannot do: the bytes on disk and the policy.

## Common Pitfalls

### Pitfall 1: nginx 1 MB default
**What goes wrong:** Uploads over 1 MB fail with nginx's HTML 413 only in compose; the tests pass.
**How to avoid:** `client_max_body_size 21m;` in `location /api/`. Add a compose smoke with curl through port 8080 using a 19 MiB file (expect 201), a 21 MiB file (expect 413 from the app or nginx) and a 4 MiB PNG (expect 413 with the image text).
**Warning signs:** `413 Request Entity Too Large` HTML in the network tab.

### Pitfall 2: Non-viewonly relationship breaks message delete
See Anti-Patterns. The probe shows it fails at commit, so Phase 3's delete tests catch it only if a message with an attachment is deleted in a test. Add that test in this phase.

### Pitfall 3: `BM` (BMP) and `\0\0\1\0` (ICO) signatures are short
**What goes wrong:** Any file whose first two bytes are "BM" (a CSV starting "BMW,…") is classed as an image. Over 3 MB it is refused as "an image larger than 3 MB", and below that it is stored as `image/bmp`.
**How to avoid:** Keep D-02's "recognise BMP by its first bytes", but read a few more of them. Require the DIB header size at offset 14 to be one of 12, 40, 52, 56, 64, 108 or 124; for ICO require a non-zero image count at bytes 4-5. The self-check in Code Examples shows the CSV case is no longer misclassified.

### Pitfall 4: Starlette `filename` vs `filename*`
ASCII names get `filename="…"`. D-24 wants `filename*`, so build the header yourself. Use `quote(name, safe='')`, so `/`, `;` and `"` are encoded too. Starlette's own call uses the default `safe='/'`.

### Pitfall 5: Browser-encoded filenames
The HTML form-data encoding writes `"` as `%22` and CR/LF as `%0D`/`%0A` in multipart filenames. The probe received `'a b%22c/../é.png'`. Names with a double quote are therefore stored with a literal `%22`. D-14 says the name is kept exactly, so leave it [ASSUMED for browser behaviour; the probe used httpx].

### Pitfall 6: Pasting from office apps attaches an image
**What goes wrong:** Spreadsheet and word-processor copies often put an image representation on the clipboard beside the text. With D-13 ("When a paste carries a file, the file is attached and the clipboard text is not inserted"), pasting cells into the message input attaches `image.png` instead of inserting text [ASSUMED: browser/OS behaviour, not tested here].
**How to avoid within D-13:** None without changing the decision. Listed under Open Questions for the user.

### Pitfall 7: Image box shifts the list
D-18 fixes the box height at 240 px before load. Render a `div` of fixed height with the `img` inside, using `max-h-full max-w-[360px] object-contain`. Do not use `w-full`, because D-18 says never scale up. Then Phase 3's scroll rules (D-31) are not disturbed by late loads.

### Pitfall 8: Abort shown as an error
See Pattern 7. Filter `AbortError` before `errorMessage`.

### Pitfall 9: The settings and the CHECK disagree
See Pattern 3. The CHECK literals must equal the default settings.

### Pitfall 10: Unauthenticated spooling
FastAPI reads the form body before dependencies run, so a request without a session cookie can still make the server spool up to 21 MiB to `/tmp` before the 401. Starlette deletes the spool when the request ends, and nginx bounds the size. This is an accepted risk at this scale; note it in the threat model [ASSUMED: FastAPI request-handling order from training knowledge].

### Pitfall 11: History query cost
Adding `attachment` to every history row must not add a query per row. `selectinload(Message.attachment)` issues one `(chat_id, message_seq) IN (…)` query per page, served by `uq_attachments_message`. Run the K029 EXPLAIN on a database with attachments present. The Phase 8 seed creates none (08-CONTEXT D-18), so insert a few thousand attachment rows into the dev database for the check.

## Code Examples

### Classification and bounded copy (self-checked this session with `python3 -I`)
```python
INLINE_IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp"})
HEIF_BRANDS = {b"heic", b"heix", b"mif1", b"msf1", b"avif", b"avis"}
BMP_DIB_SIZES = {12, 40, 52, 56, 64, 108, 124}
CHUNK = 64 * 1024


def sniff_image(head: bytes, name: str, declared: str | None) -> str | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:2] == b"BM" and len(head) >= 18 and struct.unpack_from("<I", head, 14)[0] in BMP_DIB_SIZES:
        return "image/bmp"
    if head[:4] in (b"II*\0", b"MM\0*"):
        return "image/tiff"
    if head[:4] == b"\0\0\1\0" and len(head) >= 6 and int.from_bytes(head[4:6], "little") > 0:
        return "image/x-icon"
    if head[4:8] == b"ftyp":
        box = min(int.from_bytes(head[:4], "big"), len(head))
        brands = {head[8:12]} | {head[i : i + 4] for i in range(16, box - 3, 4)}
        if brands & HEIF_BRANDS:
            return "image/avif" if brands & {b"avif", b"avis"} else "image/heic"
    if name.lower().endswith(".svg") or declared == "image/svg+xml":
        return "image/svg+xml"
    return None


def store_blob(src: BinaryIO, dest: Path, name: str, declared: str | None,
               file_max: int, image_max: int) -> tuple[str, int]:
    head = src.read(CHUNK)
    image = sniff_image(head, name, declared)
    limit = image_max if image else file_max
    size = 0
    try:
        with dest.open("xb") as out:
            chunk = head
            while chunk:
                size += len(chunk)
                if size > limit:
                    raise UploadTooLarge(is_image=image is not None)
                out.write(chunk)
                chunk = src.read(CHUNK)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return image or "application/octet-stream", size
```
Checked: a PNG of exactly 3,145,728 bytes is stored; one byte more raises with `is_image=True` and leaves no file; a 3,145,729-byte text file is stored as `application/octet-stream`; an empty file is stored with size 0; `cars.csv` starting `BMW,` is not an image; HEIC (`ftypheic … mif1heic`) and AVIF are detected; an MP4 `ftypmp42` is not; `a.SVG` is `image/svg+xml`; `a.html` declared `image/png` is not an image; the ICO condition accepts `\0\0\1\0` with image count 1 and refuses count 0 and a 4-byte head (checked on the condition alone, `python3 -I`, during review). At most limit + 1 chunk (64 KiB) is read, and nothing past the limit is written. Output: `all blob checks passed`.
- `UploadTooLarge` is a small domain exception the service maps to 413. Give it a non-generic name and keep it in the service module.
- Opening with mode `"xb"` refuses to overwrite an existing blob; a UUID collision is theoretical, and the mode costs nothing.

### Comment normalisation (send and edit schemas)
```python
@field_validator("comment")
@classmethod
def normalise_comment(cls, v: str | None) -> str | None:
    if v is None:
        return None
    if "\x00" in v:
        raise ValueError("Comment must not contain NUL")
    v = v.strip()
    if len(v.encode()) > 3072:
        raise ValueError("Comment is too long (max 3 KB)")
    return v or None
```
Pydantic prefixes `ValueError` messages with "Value error, ". `errors.ts` reads `detail[0].msg` (line 5), so the user would see "Value error, Comment is too long (max 3 KB)". Use `PydanticCustomError("comment_too_long", "Comment is too long (max 3 KB)")` to get the exact D-07 text. Check whether Phase 2's text validator already solved this, and copy that approach (K010).

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `ON DELETE SET NULL` nulls every FK column | `ON DELETE SET NULL (col_list)` | PostgreSQL 15 | Makes the composite-FK design possible on PG 18 [VERIFIED: probe] |
| `format: binary` for file fields | `contentMediaType: application/octet-stream` (OpenAPI 3.1) | FastAPI on Pydantic 2 | openapi-typescript emits `string`; use `bodySerializer` [VERIFIED: probe] |
| emoji-picker-react v4 (CSS, image emoji default) | v5: native default, injected scoped CSS, `cssLayer` | 5.0 | No CDN calls; Tailwind v4 layering via `cssLayer` [CITED: README] |

**Deprecated/outdated:**
- `starlette.testclient` with `httpx` warns (`StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead`). The repo's tests use `httpx.AsyncClient(transport=ASGITransport(app))`, which is not affected [VERIFIED: probe output, backend/tests/conftest.py].

## Locked Decisions Contradicted by Evidence

None. Every locked decision checked this session works as written. Two need care in implementation, but neither is contradicted:
- D-24 "always … RFC 5987 `filename*`": Starlette's `FileResponse(filename=…)` does not do this for plain ASCII names (probe: `'inline; filename="spec-v3.pdf"'`). The route sets the header itself (Pattern 5).
- D-02 BMP `BM`: workable, but two bytes alone misclassify text files. A longer signature still matches "by their first bytes" (Pitfall 3).

## Decisions awaiting user confirmation

- **D-03** CONFIRMED by the user on 2026-11-28. (advisor's reading; confirm if wrong: the source does not say whether 1 MB is 1,000,000 or 1,048,576 bytes.) Limits are binary and inclusive: 20,971,520 bytes per file and 3,145,728 bytes per image. Changing this later means changing two `Settings` defaults, the two CHECK literals in a new migration, and the Phase 8 README line. The decimal reading would refuse files the binary reading accepts, so binary is the reviewer-friendly side.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Phase 2 creates `chats(id)` and `messages` with a UNIQUE constraint (or unique index) on `(chat_id, seq)` and a `seq` of a type matching `message_seq` (BIGINT recommended). Rests on S-01 and Phase 2 carried-forward schema | Pattern 1 | FK creation fails; adjust the column type or add the constraint |
| A2 | Phase 2 provides `policy.can_post(db, user_id, chat_id)` (ARCHITECTURE flow, Phase 7 "dialog `can_post`") and `policy.can_read_chat` (Phase 2 D-17). Exact signatures unknown | Patterns 2, 5 | Rename at call sites only |
| A3 | Phase 3 edit and delete services address messages by `(chat_id, seq)` (03-CONTEXT: "`PATCH` and `DELETE` on `/api/v1/chats/{chat_id}/messages/{seq}`") and delete via `db.delete`/SQL DELETE | Patterns 1, 4 | None for SQL DELETE; ORM delete needs the viewonly relationship (Pitfall 2) |
| A4 | Phase 3 keeps the unsent draft (text, reply target) somewhere the pending attachment can join (D-28 rests on Phase 3 D-16) | Pattern 8 | The planner adds the attachment to whatever draft store Phase 3 built |
| A5 | Phase 2 installs `radix-ui@1.8.1` (Phase 2 D-12/D-25 use Dialog and Accordion) | Standard Stack | Add it in this phase instead |
| A6 | Starlette `FileResponse` raises at send time for a missing file, so a pre-stat is needed | Pattern 5 | None: the pre-stat is harmless either way |
| A7 | FastAPI parses the form body before running `current_user` | Pitfall 10 | None for correctness; threat-model note only |
| A8 | Browsers encode `"` as `%22` in multipart filenames, and office apps put an image on the clipboard beside text | Pitfalls 5, 6 | Cosmetic name issue; surprising paste behaviour (Open Question 1) |
| A9 | Phase 2's message schema and history endpoint return ORM objects through `MessageSchema`, which gains `attachment: AttachmentSchema \| None` | Pattern 4 | The field is added wherever Phase 2 builds the message object |

## Open Questions (RESOLVED)

1. **Paste from office apps (D-13).**
   - What we know: D-13 attaches any file in the paste and drops the text.
   - What's unclear: whether a spreadsheet/word-processor copy (text plus image) should insert text instead. Not tested in a real browser here.
   - Recommendation: build D-13 as written; check it once by hand in the end-of-phase browser verification; raise with the user only if it bites.
   - RESOLVED: plan 05-09 Task 1 builds D-13 as written; its human check records what a spreadsheet paste does and reports it to the user only if it attaches an image (T-05-22 accepted).
2. **Who may discard a pending upload, and through which function?**
   - What we know: D-11 says only the uploader, only while unbound. D-27 says every right on a file goes through `app/policy.py`, and D-09 already answers 404 for someone else's attachment.
   - Recommendation: scope the repository query by `uploader_id` (404 otherwise), as D-09 does for binding. This is a scoping filter, not a role decision. If the plan checker reads D-27 strictly, add a one-line `policy.can_discard_upload`.
   - RESOLVED: the strict reading. Plan 05-11 Task 1 adds the one-line `policy.can_use_upload` (the uploader right) and asks it at bind; plan 05-05 Task 1 asks the same function for the discard. The lookup is by id under a row lock, and a refusal answers 404 as D-09 requires.
3. **Edit request: comment absent vs null.**
   - Recommendation: touch `attachments.comment` only when `"comment" in body.model_fields_set`; null clears it. A comment on a message without an attachment → 422.
   - RESOLVED: plan 05-04 Task 2 touches the comment only when `"comment" in obj_in.model_fields_set`, and null clears it. A comment sent for a message without an attachment is ignored rather than refused, because no client sends one (05-04 Task 2 action).
4. **Strict reading of "reaches disk" (discretion item 2).**
   - What we know: with `UploadFile`, Starlette spools the whole body (≤ 21 MiB, the nginx cap) to a temp file before the endpoint runs (probe: `rolled: True`). Only limit + one chunk reaches the uploads volume.
   - Recommendation: the discretion text names `UploadFile` as acceptable, so use it; switch to stream parsing only if the user objects.
   - RESOLVED: plan 05-02 Task 1 takes the file as `UploadFile`; plan 05-03 Tasks 1 and 2 replace its copy with the bounded copy, so at most the limit plus one 64 KiB chunk reaches the uploads volume (05-03 Decisions recorded).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker / Compose | Test DB (testcontainers), compose smoke | ✓ | 29.8.2 / v5.6.0 | — |
| uv | Backend deps and tests | ✓ | 0.11.21 locally (image uses 0.13.10) | — |
| Node / npm | Frontend build and tests | ✓ | v26.12.0 / 11.20.0 | — |
| postgres:18-alpine, python:3.13-slim-trixie images | Probes, tests | ✓ (pulled) | 18.x / 3.13 | — |
| python-multipart | Upload route | ✗ (not in `backend/pyproject.toml` lines 5-17) | — | none; install (SUS checkpoint) |
| emoji-picker-react | Emoji picker | ✗ (not in `frontend/package.json`) | — | none; install |

**Missing dependencies with no fallback:** python-multipart and emoji-picker-react are not installed yet; both are installs within this phase.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | Backend: pytest 9.2.0 + pytest-asyncio 1.5.0 + testcontainers 4.15.0 (`postgres:18-alpine`). Frontend: vitest 5.1.2 + @testing-library/react 16.3.3 on jsdom 31 |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]`; `frontend/vite.config.ts` (`environment: "jsdom"`, `setupFiles: ["./src/test-setup.ts"]`, which stubs `fetch`) |
| Quick run command | `cd backend && uv run pytest -q tests/test_services/test_attachment.py tests/test_api/test_attachments.py` ; `cd frontend && npx vitest run src/<path>/attachments` |
| Full suite command | `cd backend && uv run pytest -q && uv run ruff check . && uv run mypy app` ; `cd frontend && npm test && npm run lint && npx tsc --noEmit` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ATT-01 | Upload returns 201 with name/size/mime; send with `attachment_id` binds; second bind 409; foreign/unknown 404 | API + service | `uv run pytest -q tests/test_api/test_attachments.py tests/test_services/test_message.py -k attach` | ❌ Wave 0 |
| ATT-01 | Attach button opens picker with no `accept` filter; pending chip shows "Uploading…" then ready | component | `npx vitest run …/PendingAttachment.test.tsx` | ❌ Wave 0 |
| ATT-02 | Paste with a file attaches and inserts no text; generic name becomes `pasted-…`; two files → "Attach one file per message" | component | `npx vitest run …/Composer.test.tsx -t paste` | ❌ Wave 0 |
| ATT-03 | Drag with Files shows "Drop file to attach"; drop attaches; overlay off while editing | component | `npx vitest run …/Composer.test.tsx -t drop` | ❌ Wave 0 |
| ATT-04 | Name kept (path parts and control chars stripped, 255 cap); comment trimmed, blank → NULL, >3072 bytes → 422 "Comment is too long (max 3 KB)" | schema + API | `uv run pytest -q tests/test_schemas/test_attachment.py` | ❌ Wave 0 |
| ATT-05 | 3,145,728-byte PNG ok, +1 → 413 image text, no blob left; 20,971,521-byte file → 413; client pre-check texts | service + component | `uv run pytest -q tests/test_services/test_attachment.py -k limit` | ❌ Wave 0 |
| ATT-05 | nginx passes 19 MiB, refuses 22 MiB | compose smoke (manual-run script) | `curl -s -o /dev/null -w '%{http_code}' -b cookie -F chat_id=1 -F file=@19m.bin http://localhost:8080/api/v1/attachments` | ❌ |
| ATT-06 | Download: member 200, non-member 403, unsent 404, deleted message 404 | API | `uv run pytest -q tests/test_api/test_attachments.py -k download` | ❌ Wave 0 |
| ATT-07 | Uploader leaves → 403 on download/edit/delete, others 200; message delete keeps row + blob; uploader account delete sets `uploader_id` NULL | API + repository | `uv run pytest -q tests/test_api/test_attachments.py -k lost_access` | ❌ Wave 0 |
| ATT-08 | Blob written under `UPLOAD_DIR`; sweep removes unsent >24 h and nameless blobs, never a sent file | service | `uv run pytest -q tests/test_services/test_attachment.py -k sweep` | ❌ Wave 0 |
| ATT-08 | Files survive `docker compose down && up` | manual (end-of-phase) | — | — |
| ATT-09 | Headers: 4 types `inline`, others `attachment`, always `filename*=UTF-8''`, `nosniff`, `Cache-Control: private, no-cache`; UI renders img box vs flat card with "Download" | API + component | `uv run pytest -q tests/test_api/test_attachments.py -k headers` ; `npx vitest run …/AttachmentView.test.tsx` | ❌ Wave 0 |
| UI-06 | Emoji inserted at caret replacing selection, focus back on input; reply chip and attachment chip together; Attach disabled while editing | component | `npx vitest run …/Composer.test.tsx -t emoji` | ❌ Wave 0 |
| (all) | Migration matches models, incl. CHECK names | migration | `uv run pytest -q tests/test_migrations.py` | ✅ |

K020 note: each blob test must fail if the behaviour breaks. For example, the "no blob left" test asserts `not any(tmp_path.iterdir())`, and the sweep test asserts the sent file's blob still exists.

### Sampling Rate
- **Per task commit:** the quick run command for the touched side.
- **Per wave merge:** both full suites.
- **Phase gate:** full suites green, the K029 EXPLAIN for the history query with attachments, the compose smoke through port 8080, then `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `backend/tests/conftest.py` — an `upload_dir` fixture: `monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path)`; chat/member fixtures come from Phases 2-3
- [ ] `backend/tests/test_services/test_attachment.py`, `backend/tests/test_api/test_attachments.py`, `backend/tests/test_schemas/test_attachment.py`, `backend/tests/test_repositories/test_attachment.py`
- [ ] Frontend tests beside `AttachmentView`, `PendingAttachment`, composer paste/drop/emoji; use `vi.spyOn(client, "POST")` for upload bodies (Pattern 8)
- [ ] A small compose smoke script for the nginx limit (scratch or `scripts/`, per the plan)

## Security Domain

### Applicable ASVS Categories (Level 1)

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes (inherited) | `current_user` on all three routes |
| V3 Session Management | yes (inherited) | Same-origin cookie; `<img>` sends it automatically |
| V4 Access Control | yes | `policy.can_post` on upload, `policy.can_read_chat` on every download, uploader-scoped pending discard, Phase 3 policies for edit/delete |
| V5 Input Validation | yes | Magic-byte sniff, size limits while copying, DB CHECKs, name cleaning, comment validator |
| V6 Cryptography | no | UUID4 storage keys are random identifiers, not secrets (the route is policy-checked) |
| V12 Files and Resources | yes | Storage outside web root, UUID names, no user path, `nosniff`, forced download for non-raster, size limits at nginx and app |

### Known Threat Patterns for FastAPI + nginx file serving

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Stored XSS via uploaded HTML/SVG served same-origin | Tampering / Elevation | `attachment` disposition + `application/octet-stream` or `image/svg+xml` + `nosniff`; only 4 sniffed raster types inline |
| Path traversal via filename | Tampering | Blob path is `UPLOAD_DIR / str(uuid)` only; name stored in DB only |
| Header injection via filename | Tampering | Control chars stripped; `quote(name, safe='')` in `filename*` |
| IDOR on attachment id | Information disclosure | `can_read_chat` per request; 404 for unsent and deleted-message files |
| Revoked member keeps access via cache | Information disclosure | `Cache-Control: private, no-cache`; no static mount |
| Disk exhaustion | Denial of service | nginx 21m cap, app limits, 24 h sweep of unsent uploads; per-user quota deferred |
| Binding someone else's upload | Tampering | Repository filter on `uploader_id` and `chat_id` + `FOR UPDATE` |
| Race: upload vs room delete / ban | Tampering | Chat CASCADE + policy at bind time; Phase 8 race pair (4) proves it |

## Project Constraints (from CLAUDE.md)

- Backend layering endpoint → service → repository → model; services commit once and publish after commit; no `select()` in services (rule file Layers).
- Every access decision is a function in `app/policy.py`; uploads are served only through a route that asks the policy per request, never a static mount (rule file Auth).
- Every env value is a typed `Settings` field with a default; storage paths and limits are settings (rule file Config).
- Blocking file I/O via `asyncio.to_thread` (rule file ORM).
- Invariants as DB constraints; `index=True` on FKs; timestamps DB-side (rule file ORM).
- A failure after commit (blob unlink, publish) logs a warning and never fails the request (rule file Errors). The 413 row is added to the Errors table (D-04).
- Migration files carry a one-line title docstring only; read every autogenerated migration (rule file Tests and migrations).
- Never a lazy load: eager-load with `selectinload` at the query site (rule file ORM); `viewonly=True` on `Message.attachment` (this research).
- K012 no lazy imports in Python. (A frontend `React.lazy` dynamic import is a code-split, not a circular-import workaround.) K016 no comments beyond a 1-2 line why; K025 no `noqa`; K026 no Co-Authored-By trailer.
- K029: EXPLAIN the history query with the attachment load, and the sweep DELETE, on demo-sized data before merge.
- K032: the message payload embeds `attachment` (D-21); no second request.
- K020: tests must fail when the behaviour breaks.
- Stack: no `python-magic`; plain-text rendering; no `dangerouslySetInnerHTML` (`.claude/CLAUDE.md`).
- GSD: edits go through `/gsd-execute-phase`.

## Sources

### Primary (HIGH confidence)
- Probe containers this session (`postgres:18-alpine`, `python:3.13-slim-trixie` with fastapi 0.165.0, python-multipart 0.0.34, sqlalchemy 2.1.9, psycopg 3.3.9, alembic 1.20.1, httpx 0.29.0): composite FK DDL and enforcement, cascades, reflection and autogenerate diff, ORM viewonly vs writable delete, `UploadFile.size`/spool, `FileResponse` headers and conditional behaviour, OpenAPI shape of the file field. All containers, the network and the scratch symlink were removed afterwards.
- Repository files read this session: `backend/app/core/config.py`, `backend/app/core/lifespan.py`, `backend/app/api/v1/api.py`, `backend/app/api/dependencies.py`, `backend/app/repositories/base.py`, `backend/pyproject.toml`, `backend/Dockerfile`, `backend/tests/conftest.py`, `backend/tests/test_migrations.py`, `docker-compose.yml`, `frontend/nginx.conf`, `frontend/src/api/client.ts`, `frontend/src/api/errors.ts`, `frontend/package.json`, `frontend/vite.config.ts`, `frontend/src/test-setup.ts`, `frontend/src/index.css`
- `frontend/node_modules/openapi-fetch/dist` (0.17.0) and `openapi-typescript` 7.13.0 run on a sample schema; vitest 5.1.2 jsdom run
- npm tarballs: emoji-picker-react 5.1.4 (README, dist/index.d.ts), radix-ui 1.8.1, @radix-ui/react-popover 1.3.1
- npm registry and PyPI JSON metadata; `gsd-tools package-legitimacy check`

### Secondary (MEDIUM confidence)
- https://openapi-ts.dev/openapi-fetch/api — `bodySerializer` for `multipart/form-data` (webfetch, LOW by the classifier; it agrees with the installed source)
- Planning artifacts: 05-CONTEXT.md, 02/03/04/06/07/08-CONTEXT.md, ARCHITECTURE Pattern 9, PITFALLS 8/10/11, requirements-v4 §2.6, §3.4, §4.3, §5, Appendix B

### Tertiary (LOW confidence)
- Browser clipboard behaviour for office apps and multipart filename escaping (training knowledge, flagged [ASSUMED])

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions and metadata checked on the registries; library APIs read from the shipped packages
- Architecture: HIGH — the data model and HTTP behaviour were executed against the pinned versions
- Pitfalls: MEDIUM — backend pitfalls reproduced; browser-side pitfalls partly assumed

**Research date:** 2026-11-27
**Valid until:** 2026-12-27 (pinned stack; re-check if Phase 2 changes the `messages` key)
