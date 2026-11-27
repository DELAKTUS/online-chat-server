# Phase 5: Attachments - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-27
**Phase:** 05-attachments
**Areas discussed:** Image detection and size-limit refusal, Attachments per message and the comment, Attach paste and drag-and-drop flows, Composer toolbar and emoji picker, Inline image and file card rendering, Message deletion fate of a file and what "manage" means

**Mode:** autonomous. The user asked the advisor to answer every question from the requirements, best practice and senior judgment. The user did not pick options.

---

## Image detection and size-limit refusal

### Q1. What decides that an upload is an "image" for the 3 MB limit and for inline display?

| Option | Description | Selected |
|--------|-------------|----------|
| Magic-byte sniff | The server reads the first bytes against a raster allowlist (PNG, JPEG, GIF, WebP); extension and client MIME are ignored | ✓ |
| Client MIME | The type the browser declares (`image/*`) | |
| Extension | The file name ending | |
| Sniff and extension must agree | A mismatch makes the upload a plain file | |

**Advisor's choice:** Magic-byte sniff. The sniffed type is stored and served; every other file is stored and served as `application/octet-stream` (D-01).
**Notes:** Grounded in S-32 ("only validated raster images are served inline", client MIME never trusted), `.claude/CLAUDE.md` (no `python-magic`) and PITFALLS Pitfall 11 ("image = sniffed raster MIME"). `imghdr` was removed in Python 3.13 (PEP 594), so the four signatures are checked by hand. The agree-with-extension option lets a renamed 5 MB PNG pass as a 20 MB file, which breaks ATT-05. Storing non-images as `application/octet-stream` is the advisor's own addition: the brief did not say what type a non-image gets, and the client's type must not be trusted.
Revised after review: the sniff now decides inline display only. D-02 widens what counts as an image for the 3 MB limit, so D-01 stores only non-images as `application/octet-stream`.

### Q2. Which formats count as images, and how are other image-like formats treated?

| Option | Description | Selected |
|--------|-------------|----------|
| PNG, JPEG, GIF, WebP only | SVG, BMP, TIFF, HEIC, AVIF, ICO are plain files | |
| Add BMP and AVIF | SVG always a file | |
| Every `image/*` under 3 MB | Only the raster four show inline | ✓ (after review) |

**Advisor's choice:** PNG, JPEG, GIF and WebP only (D-02).
**Notes:** The same allowlist as PITFALLS Pitfall 11 and S-32, so one set drives the limit and the display. AVIF needs ISO-BMFF brand parsing that is easy to confuse with HEIC. The `image/*` option needs the extension or client type to find SVG, which Q1 rejects. Phase 8 names the four formats in the README.
Revised after review: a 3-20 MB HEIC, BMP, TIFF or SVG image was accepted as a file, which breaks ATT-05 and the carried rule that an image over 3 MB is never accepted as a plain file. Every image now has the 3 MB limit; only the four raster types show inline. BMP, TIFF, ICO, HEIC and AVIF are found by signature, SVG by its name or client type for the limit only (D-02). D-03 keys the image CHECK on `mime` starting with `image/`, and the D-04 client pre-check uses any `image/*` type.

### Q3. How are 20 MB and 3 MB counted, and is a file of exactly the limit accepted?

| Option | Description | Selected |
|--------|-------------|----------|
| Binary, inclusive | 20,971,520 and 3,145,728 bytes; text says "20 MB" and "3 MB" | ✓ |
| Decimal, inclusive | 20,000,000 and 3,000,000 bytes | |

**Advisor's choice:** Binary, inclusive (D-03).
**Notes:** requirements-v4.txt §3.4 says "Maximum", so the limit itself is accepted. Exact-size test files from `truncate -s 3M` or `dd bs=1M count=3` are 3,145,728 bytes and pass. nginx size suffixes are 1024-based, so `21m` fits. The rule file makes a size limit a DB constraint, so the same numbers go into a CHECK. The brief's third option (binary with "MB" wording) is the same rule and is folded into the first.
Revised after review: the source does not say which MB it means, and macOS shows decimal sizes, so a file Finder shows as "20.5 MB" passes. D-03 keeps the binary limits, marks them as the advisor's reading to confirm, and has the Phase 8 README state that 1 MB is 1,048,576 bytes.

### Q4. When and where is an oversize file refused, and with what wording?

| Option | Description | Selected |
|--------|-------------|----------|
| Client pre-check plus server 413 | Instant inline error under the composer; the server refuses again while writing; nginx's HTML 413 is mapped to the same text | ✓ |
| Server check only | The error appears after the upload fails | |
| Client check with a toast or alert | Plus the server check | |

**Advisor's choice:** Client pre-check plus server 413, with "<name> is larger than 20 MB" and "<name> is an image larger than 3 MB" (D-04).
**Notes:** ATT-05 asks for a clear message. The client check avoids a wasted upload; the server stays the authority. RFC 9110 §15.5.14 names 413 Content Too Large. The rule file Errors table has no 413 row, so this phase adds one. Whether the client also reads the first bytes is left to planning (Claude's Discretion).

---

## Attachments per message and the comment

### Q5. How many attachments can one message carry?

| Option | Description | Selected |
|--------|-------------|----------|
| One; multi-file drop or paste refused | Picker, paste and drop take one file; a clear note refuses more | ✓ |
| One; several files send one message each | Composer loops over the files | |
| Several per message (up to 10) | Each with its own card and comment | |

**Advisor's choice:** One per message, enforced by a unique constraint; a multi-file drop or paste shows "Attach one file per message" (D-05).
**Notes:** requirements-v4.txt §2.6.3 pairs one comment with one attachment, and the Appendix B wireframe shows one card per message. The advisor added that "Attach" is disabled while a file is pending, and that a further paste or drop shows the same note; the brief left the second-file case open.

### Q6. Is the attachment comment the same as the message text, or a separate field?

| Option | Description | Selected |
|--------|-------------|----------|
| Same field | The message text is the comment; no separate text line | |
| Separate | The message keeps its text line; the attachment has its own optional comment shown in the card | ✓ |
| Separate, no message text with an attachment | One visible text per message | |

**Advisor's choice:** Separate field, `attachments.comment` (D-06).
**Notes:** The wireframe shows two texts on one message: "[10:23] You: Here's the file" and, in the card, "comment: latest requirements". §2.6.3 defines the comment as attachment metadata, and ATT-09 says the card shows "name and comment". S-32 left comment storage to S-33, so adding the column is inside this phase's seam. This choice forces the Q13 override below.

### Q7. What is the comment's length limit and how is it enforced?

| Option | Description | Selected |
|--------|-------------|----------|
| 3,072 UTF-8 bytes, own CHECK | Same validator and constant as message text | ✓ |
| Short limit (about 500 characters) | Own CHECK | |
| Text and comment together at most 3 KB | Service-level check across two tables | |

**Advisor's choice:** 3,072 UTF-8 bytes with its own CHECK and the S-08 validator; empty or whitespace-only stored as NULL; over-limit text "Comment is too long (max 3 KB)" (D-07).
**Notes:** Reuses the only text limit in the source (§2.5.2, S-08). A combined limit cannot be a single-row CHECK. A 500-character limit invents a number.
Revised after review: S-08 fixes only the byte limit, and the Phase 2 validator does not trim. D-07 now states the comment's own rules and no longer says "same validator as message text".

### Q8. Which combinations are valid?

| Option | Description | Selected |
|--------|-------------|----------|
| All allowed | Attachment-only messages, replies with an attachment, optional comment; a message needs non-blank text or one attachment | ✓ |
| No attachment in a reply | | |
| Attachment needs text or comment | | |

**Advisor's choice:** All allowed, with one rule: non-blank text or one attachment (D-08).
**Notes:** §2.5.2 lists text, attachments and reply as message content with no exclusions; §2.6.3 and ATT-04 make the comment optional. The Phase 2 composer keeps [Send] disabled for blank input and the server refuses blank text, so this phase relaxes both when an attachment is bound. The binding rules of D-09 (sender's own upload, same chat, not yet bound, idempotent retry) were decided by the advisor from ARCHITECTURE's send flow ("insert, bind attachments") and the Phase 2 `client_msg_id` retry rule.
Revised after review: Phase 2 owns the retry rule (S-19), and its retry answers 409, so D-09 no longer says a retry returns the first message; it follows the Phase 2 rule and never binds the attachment twice. D-09 now also says the send carries `attachment_id` and an optional `comment`, which the service validates and writes when it binds, and that an attachment from another chat answers 404. D-08 extends the blank-text exception to edits, so an attachment-only message can be edited.
Revised in cross-phase reconcile: Phase 2 D-33 refuses blank text with 422 in the server check and its DB invariants hold only length CHECKs, so D-08 no longer hedges on a non-blank DB CHECK; it relaxes the server refusal when an attachment is bound.

---

## Attach, paste and drag-and-drop flows

### Q9. When does the upload run, and what does the user see before sending?

| Option | Description | Selected |
|--------|-------------|----------|
| Upload at once with an XHR progress bar | Chip with name, size, progress, × | |
| Upload at once with "Uploading…" | Existing typed client, `AbortController` for × | ✓ |
| Upload on Send | File held in the browser | |

**Advisor's choice:** Upload at once through the existing typed client, chip shows "Uploading…", [Send] disabled until done (D-10).
**Notes:** S-32 settles upload-then-reference. A progress bar needs `XMLHttpRequest`, a second HTTP path that skips the 401 middleware in `frontend/src/api/client.ts`; on localhost a 20 MB upload ends in about a second. openapi-fetch accepts a `FormData` body and a `signal`. The chip also carries the comment input (see Q13).

### Q10. Where can a file be dropped?

| Option | Description | Selected |
|--------|-------------|----------|
| Over the open chat column | Message list and composer; dashed overlay "Drop file to attach"; window guard | ✓ |
| Only on the message input | | |
| Whole window | Sidebars included | |

**Advisor's choice:** The centre chat column with the overlay and a window-level guard (D-12).
**Notes:** ATT-03 says "onto the chat". The MDN Drag and Drop API says an unhandled drop opens the file in the tab, so the guard is needed whatever the zone. The advisor added that a drop with no chat open does nothing.
Revised in cross-phase reconcile: Phase 7 D-24 removes the composer in a read-only dialog. D-12 now turns the overlay and the drop handler off when the composer is not rendered or a message is being edited (D-28); the window-level guard still cancels the drop.

### Q11. What name does a pasted file without a real name get?

| Option | Description | Selected |
|--------|-------------|----------|
| Timestamped name, no rename | `pasted-YYYY-MM-DD-HH-mm-ss.<ext>` only for empty or generic names | ✓ |
| Timestamped name with rename in the chip | | |
| Browser name as is | Every screenshot is `image.png` | |

**Advisor's choice:** Timestamped name for generic pasted names only, no rename (D-14).
**Notes:** PITFALLS Pitfall 11 says to synthesize a timestamped name. Real names stay exact, so ATT-04 holds. The server-side sanitising and the 255-character cap are the advisor's own values, from Pitfall 11 ("strip path parts and control chars, cap length") and the common file-system name limit.

### Q12. A paste with text and a file, and an abandoned upload: what happens?

| Option | Description | Selected |
|--------|-------------|----------|
| File wins; × deletes at once; startup sweep after 24 h | | ✓ |
| Text wins; sweep at startup with no age limit | | |
| Both pasted; keep unsent uploads until the next send | | |

**Advisor's choice:** The file wins; × deletes the unsent upload at once; the startup sweep removes unsent uploads older than 24 hours and blobs with no row (D-11, D-13).
**Notes:** ATT-02 requires paste to attach. A file copied in a file manager also carries its name as text, so "text wins" would break ATT-02. The sweep was already decided (ARCHITECTURE Pattern 9); only the age was open. 24 hours keeps an open chip valid across a restart.

---

## Composer toolbar and emoji picker

### Q13. How is the composer laid out with the reply chip and a pending attachment?

| Option | Description | Selected |
|--------|-------------|----------|
| Wireframe toolbar; comment typed in the message input | Pending chip shows name, size, × | |
| Wireframe toolbar; pending attachment has its own comment field | Message input stays the message text | ✓ |
| Icons inside the input | No toolbar row | |

**Advisor's choice:** The Appendix B toolbar ("😊", "Attach", "Replying to: <name> ×"), then the pending chip with its own "Comment (optional)" input, then the multiline input and [Send] (D-15).
**Notes:** Override of the advisor's pick. The brief's pick made the message text the comment because it read S-32 as having no comment column. S-32 left comment storage to S-33, and Q6 chose a separate comment to match the wireframe's two texts and ATT-09. With a separate comment, the comment needs its own input; it sits on the pending chip and sends on Enter like the message input. The toolbar row itself is unchanged from the pick.
Revised after review: the wireframe puts the input and [Send] on the right of the same bottom bar as the toolbar, not below it. D-15 now follows that, with the pending chip just above the bar.
Revised in cross-phase reconcile: Phase 3 D-24 puts a fixed-height typing line directly above the composer bar and D-31 forbids moving the reader's view. D-15 now states the order (typing line, then pending chip, then the bar), places the chip inside the composer block, and keeps the reader's position when the chip changes the list height.
Revised in cross-phase reconcile: Phase 3 D-24 also places the Phase 2 "Reconnecting…" bar (Phase 2 D-19) in the composer area. D-15 now orders the block as typing line, "Reconnecting…" bar when shown, pending chip, then the bar.

### Q14. How does the emoji picker behave?

| Option | Description | Selected |
|--------|-------------|----------|
| Stays open for several picks | Caret kept in a ref | |
| Inserts at the caret and closes | Radix Popover; Escape or outside click also close | ✓ |
| Inserts at the end and closes | | |

**Advisor's choice:** Insert at the caret, close after each pick, focus back to the input with the caret after the emoji (D-17).
**Notes:** Judgment. The requirements ask only for emoji and a picker (§2.5.2, §4.3, UI-06). The emoji-picker-react README says to render it inside your own popover and returns the native character. Closing after each pick avoids caret drift on a blurred textarea. Radix `onCloseAutoFocus` must send focus to the input, not the trigger.

---

## Inline image and file card rendering

### Q15. How big is an inline image, and what does clicking it do?

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed box, aspect kept; click opens the original in a new tab | | ✓ |
| Column width, no height cap; no click | | |
| Fixed box; click downloads | | |

**Advisor's choice:** A box 240 px high and at most 360 px wide, never scaled up; a click opens the original in a new tab (D-18).
**Notes:** ATT-09 and §2.6.4. The route already serves the four image types inline (S-32), so no download flag is needed. The pick said "max 360×240"; combined with Q16 the height is fixed at 240 px so the row height is known before load.

### Q16. How is space reserved so that loading an image does not shift the chat?

| Option | Description | Selected |
|--------|-------------|----------|
| Store width and height from parsed headers | Own parser | |
| Store dimensions with Pillow | New dependency | |
| Fixed-height box, image fitted inside | No stored dimensions | ✓ |

**Advisor's choice:** Fixed-height box (D-18).
**Notes:** Best practice: the react-virtuoso troubleshooting guide says to give images an explicit size. Stored dimensions need a multi-format parser plus EXIF orientation, or Pillow, plus columns; K035 prefers removing derived data over storing it. PITFALLS Pitfall 8 names stored dimensions as one way, not the only one.

### Q17. What does the file card show, and where does an image's comment go?

| Option | Description | Selected |
|--------|-------------|----------|
| Name, size, "comment: …", "Download" link; image comment under the image | | ✓ |
| Exactly the wireframe; whole card is the link | | |
| Icon, name, size, comment, Download button | | |

**Advisor's choice:** Name, human-readable size, "comment: <text>" when present and a "Download" link; an image shows "comment: <text>" under the box (D-19, D-20).
**Notes:** Keeps both wireframe lines and adds only stored data and an obvious action. The server's `Content-Disposition: attachment` makes a plain link download. The advisor added the size format (binary units, one decimal) to match D-03, and the attachment-only row shape "[HH:MM] Name:" followed by the block.
Revised in cross-phase reconcile: Phase 2 D-23 rules out cards. D-19 now describes the file block as the flat Appendix B box (1 px gray-300 border, square corners, no shadow, no fill), the wireframe's one exception, and the S-22 alignment line names it.

---

## Message deletion fate of a file and what "manage" means

### Q18. When a message with an attachment is deleted, what happens to the file?

| Option | Description | Selected |
|--------|-------------|----------|
| Removed with the message | Row deleted in the message-delete service, blob unlinked after commit | |
| Kept until the room is deleted | Literal reading of the §5 Notes line | ✓ (after review) |
| Kept, swept after a retention period | | |

**Advisor's choice:** Removed with the message, in the one Phase 3 delete service that Phase 6 reuses, whether the message is hard-deleted or tombstoned (D-25).
**Notes:** §2.4.8 and §2.6.5 protect files only when the uploader loses access; §2.5.5 says deleted messages need not be recoverable. A kept row would stay downloadable by URL for every current member, because download asks only `can_read_chat`. The brief did not ask for confirmation. The advisor still marks it "confirm if wrong" in CONTEXT.md, because it departs from a literal reading of the Notes sentence and deleting a blob is one-way. The wording "whether hard-deleted or tombstoned" is the advisor's, so the rule holds whatever Phase 3 decides for S-24.
Revised after review: the source says twice that files stay stored unless the room is deleted (§5 Notes, §2.4.8), and requirements-v4.txt wins. The "downloadable by URL" reason did not hold, because D-24 already answers 404 for a deleted message's file. D-25 now keeps the row and blob until the chat cascade; the message delete clears the message reference, and the D-11 sweep removes only never-sent uploads.

### Q19. What does "manage" cover, and does access come back when the uploader rejoins?

| Option | Description | Selected |
|--------|-------------|----------|
| Edit and delete on the holding message; rights follow current membership; rejoin restores | | ✓ |
| Also a "Remove attachment" action | | |
| Uploader loses manage rights permanently | | |

**Advisor's choice:** Manage means edit and delete on the message that holds the file. The comment is edited with the message. Every right follows current membership; rejoining restores it (D-26, D-27).
**Notes:** §2.4.8, §2.6.4, §2.6.5 and the wireframe, which has no file-management surface. One membership rule keeps ATT-06 and the Phase 8 PERF-05 checks simple. The advisor added that this phase puts the membership condition into the Phase 3 edit and delete policy functions if they lack it.
Revised after review: Phase 3 owns the edit and delete policy ("author AND can post"), and Phase 7 blocks both in read-only dialogs (S-41), where both users are still members. D-27 now reuses the Phase 3 functions unchanged and drops the membership-only wording; an Assumes line names S-41. D-26 now says the edit request and `message.updated` carry `attachment.comment`, and the composer shows the comment input in edit mode.
Revised in cross-phase reconcile: D-26 now points to D-28 for a pending upload during an edit, a gap Phase 3 D-16 (draft set aside while editing) left open.

---

## Questions decided by the advisor without a separate brief

| Question | Decision | Grounding |
|----------|----------|-----------|
| What does `uploader_id` do on account deletion? | Nullable, ON DELETE SET NULL, never CASCADE (D-23) | S-45 stake in the seam slice; requirements-v4.txt §2.1.5 deletes only owned rooms; PROJECT.md Key Decision on deleted users' messages |
| Can an unsent upload be downloaded? | No; download serves only bound attachments, 404 otherwise (D-24) | Judgment: nothing displays a pending upload, so one rule (visible exactly when its message is) is enough |
| Where does the blob live? | New named volume `uploads` on the backend, directory as a `Settings` field (D-22) | S-32; ATT-08; rule file Config |
| How do attachment fields reach the client? | One `attachment` field on the message payload, null or `{id, original_name, size, mime, comment}`; no new WS event (D-21) | S-04 stake; Phase 2 sends full objects in events (K032) |

---

## Added in cross-phase reconcile

### Q20. What happens to a pending or uploading attachment when the user starts editing a message? [S-33]

| Option | Description | Selected |
|--------|-------------|----------|
| Part of the set-aside draft | [Attach], paste and drop are off in edit mode; the chip is hidden, the upload keeps running, and the chip returns with the draft after save or cancel | ✓ |
| Cancel the pending upload when editing starts | The upload is aborted or deleted | |
| Keep the chip visible during the edit | Two comment inputs show at once | |

**Advisor's choice:** Part of the set-aside draft (D-28).
**Notes:** Phase 3 D-16 sets the unsent draft aside during an edit and restores it after save or cancel; a pending attachment is part of that draft, so cancelling it would lose the user's work. D-26 says editing never replaces or adds a file, and D-05 allows one file per message, so attaching in edit mode has no meaning. Showing only the edited message's comment input avoids two comment fields at once.

---

## Claude's Discretion

- Route paths for upload, pending delete and download.
- How the server stops reading past the limit, as long as at most the limit plus one chunk reaches disk.
- Whether the client pre-check reads the first bytes too.
- How the same-chat invariant is expressed (composite foreign key preferred).
- `Cache-Control` on downloads (must be `private`).
- Volume mount path and directory layout.
- Spinner, overlay and chip styling within the Phase 2 look.
- The sweep query and its place in `app/core/lifespan.py`.

## Deferred Ideas

- Thumbnails and a full-size viewer (ATT-10, v2).
- Several attachments per message.
- An upload progress bar.
- A rename control for files.
- Stored image dimensions.
- A "Remove attachment" action.
- A per-room "Files" panel.
- Per-user storage quotas.
- Virus scanning.
- Image resizing or conversion.
- Resumable uploads.
- Jabber file transfer (out of scope).
