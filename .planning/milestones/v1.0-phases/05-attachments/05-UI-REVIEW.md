# Phase 05 — UI Review

**Audited:** 2026-11-28
**Baseline:** Abstract six-pillar standards, constrained by locked Phase 5 decisions in `05-CONTEXT.md` (no UI-SPEC exists)
**Screenshots:** not captured (server answered on `http://localhost:8081`, but no local Playwright binary was available; no installs or persistent browser settings were used)
**Interaction captures:** off (interaction_capture=false)

This is a source-only audit. Human checks remain pending for the rebuilt site: desktop/tablet/mobile composition, picker placement, focus rings, drag overlay behavior, upload progress/error states, image loading layout stability, and same-origin download behavior.

## Pillar Scores

| Pillar | Score | Key Finding |
|--------|-------|-------------|
| 1. Copywriting | 3/4 | Phase copy is mostly implemented exactly, but several controls remain visually generic and runtime states were not observed. |
| 2. Visuals | 2/4 | The structure follows the wireframe, but the attachment chip and controls lack clear visual hierarchy and screenshot evidence. |
| 3. Color | 3/4 | Tokenized neutral/accent colors are present and restrained; attachment-specific contrast and 60/30/10 balance remain unverified. |
| 4. Typography | 3/4 | The phase uses the intended system-sans/dense scale, with minor hierarchy concerns around metadata and controls. |
| 5. Spacing | 2/4 | Core spacing is compact, but arbitrary dimensions and sparse component spacing need visual validation across breakpoints. |
| 6. Experience Design | 3/4 | Loading, error, disabled, paste/drop, retry, discard, and edit paths are covered in source/tests; real-browser interaction and accessibility behavior remain unverified. |

**Overall: 16/24**

## Top 3 Priority Fixes

1. **Verify and tune the pending attachment chip and composer at 375px/768px/1440px** — long names, comments, and the toolbar can crowd or wrap unpredictably — use bounded flex text, explicit overflow behavior, and confirm the send control remains reachable.
2. **Give attachment controls and status states a deliberate visual hierarchy** — `Attach`, `Send`, the discard ×, `Uploading…`, and `Download` currently inherit mostly browser/default button/link styling — apply the existing square/`rounded-sm`, border, accent, disabled, and focus treatments consistently.
3. **Run the pending browser checks for picker/drop/focus/image states** — source tests cannot prove popover placement, outside dismissal, keyboard focus, fixed image-box stability, or drop-overlay layering — exercise those flows on the rebuilt `:8081` site before shipping.

## Detailed Findings

### Pillar 1: Copywriting (3/4)

**WARNING** — The locked strings are present: `Comment (optional)`, `Uploading…`, `Drop file to attach`, `Attach one file per message`, the size errors, `Comment is too long (max 3 KB)`, `Download`, and `Save`/`Send` in `frontend/src/components/Composer.tsx:143-245`, `frontend/src/pages/ChatPage.tsx:204-207`, and `frontend/src/chats/useUpload.ts:38-85`.

**WARNING** — `frontend/src/components/Composer.tsx:148-159` renders the pending file name, size, status, and an icon-only ×, but the chip has no explanatory label beyond the file name and no visible affordance text for discard. The aria label helps assistive technology, but visual users receive only a glyph.

**WARNING** — The generic `Save` label is locked for edit mode, so it is acceptable here; however, button/link styling is not evident in source and needs human review to ensure the action reads clearly as a control.

### Pillar 2: Visuals (2/4)

**WARNING** — The intended dense flat layout is structurally represented: toolbar left, multiline composer/send right (`Composer.tsx:179-233`), fixed image box (`AttachmentView.tsx:17-31`), and flat file block (`AttachmentView.tsx:34-42`).

**WARNING** — Controls are mostly unstyled (`Composer.tsx:181-189`, `Composer.tsx:230-232`, `AttachmentView.tsx:39-41`). Without screenshot evidence, there is no proof of the required visual hierarchy, square control treatment, hover/focus treatment, or disabled contrast.

**WARNING** — The pending row is a single unbounded flex line (`Composer.tsx:148-159`). Long filenames can compete with `Uploading…` and the discard control; no truncation or wrapping policy is present.

### Pillar 3: Color (3/4)

**WARNING** — The palette is tokenized in `frontend/src/index.css:4-10` (`accent`, `panel`, `line`) and red/gray semantic utility classes are used for errors/status. This is consistent with the locked one-blue-accent, white-centre, gray-panel direction.

**WARNING** — The attachment-specific source uses `border-line` and `bg-white`, but no explicit accent treatment for primary actions or links (`AttachmentView.tsx:35-41`, `Composer.tsx:203-232`). The 60/30/10 distribution and contrast of disabled controls cannot be confirmed without rendering.

**WARNING** — `frontend/src/index.css:8-10` contains three hardcoded token values, which is appropriate for the project token layer; no component-level hardcoded colors were found in the audited attachment sources.

### Pillar 4: Typography (3/4)

**WARNING** — `frontend/src/index.css:5-7` establishes system sans with 14px base and 13px small text, matching the locked Phase 2 direction. Timestamps and supporting status/error text use `text-sm` (`MessageRow.tsx:45-47`, `Composer.tsx:151-176`, `Composer.tsx:235-245`).

**WARNING** — Attachment filename, size, comment, status, and actions have no explicit typographic hierarchy (`AttachmentView.tsx:35-41`). The result may be readable but is not demonstrated as a deliberate file-card hierarchy.

**WARNING** — The audited source uses a small, controlled set of sizes and primarily `font-semibold`; no obvious font-scale sprawl was found. Runtime line wrapping at narrow widths remains pending.

### Pillar 5: Spacing (2/4)

**WARNING** — The composer uses compact scale spacing (`px-3 py-2`, `gap-2`, `gap-1`) and the file card uses `my-1 px-2 py-1` (`Composer.tsx:143-180`, `AttachmentView.tsx:35`). This aligns with the dense brief.

**WARNING** — Attachment visuals rely on arbitrary dimensions `h-[240px]`, `max-w-[360px]`, and picker fallback `h-[400px] w-[320px]` (`AttachmentView.tsx:20-25`, `EmojiButton.tsx:30`). The first two are explicitly locked requirements; the picker fallback is an unverified layout choice and may create excessive blank space or overflow on small screens.

**WARNING** — The pending chip has no max-width, truncation, or responsive stacking (`Composer.tsx:148-159`), so spacing behavior for long names and narrow viewports is a concrete risk.

### Pillar 6: Experience Design (3/4)

**WARNING** — Source coverage is strong for the declared phase states: disabled Attach/send conditions (`Composer.tsx:79-83`, `184-186`, `230`), upload progress text and errors (`Composer.tsx:149-176`, `242-245`), size validation and one-file rejection (`useUpload.ts:38-85`), abort/discard (`useUpload.ts:88-95`), paste/drop (`Composer.tsx:223-228`, `ChatPage.tsx:166-207`), retry (`MessageRow.tsx:60-69`), and edit-mode isolation (`Composer.tsx:145-147`, `ChatPage.tsx:127-136`).

**WARNING** — `EmojiButton.tsx:16-39` has a lazy picker, focus return, Escape/outside dismissal through Radix, and a loading fallback, but only source/tests support this; no real browser interaction capture was authorized.

**WARNING** — `AttachmentView.tsx:20-27` reserves the required 240px image box and uses the required alt text/new-tab link, but image load/error behavior and the actual no-layout-shift result remain human checks.

**WARNING** — The phase summaries explicitly leave real-browser compose-stack, two-tab propagation, focus, network-origin, and lost-access checks pending. Treat those as unverified rather than passing them from unit-test evidence.

## Files Audited

- `.planning/phases/05-attachments/05-CONTEXT.md`
- `.planning/phases/05-attachments/05-01-PLAN.md` through `05-13-PLAN.md`
- `.planning/phases/05-attachments/05-01-SUMMARY.md` through `05-13-SUMMARY.md`
- `frontend/src/components/Composer.tsx`
- `frontend/src/components/AttachmentView.tsx`
- `frontend/src/components/EmojiButton.tsx`
- `frontend/src/chats/useUpload.ts`
- `frontend/src/pages/ChatPage.tsx`
- `frontend/src/components/MessageRow.tsx`
- `frontend/src/components/MessageList.tsx`
- `frontend/src/components/AppLayout.tsx`
- `frontend/src/index.css`
- `frontend/src/components/Composer.test.tsx`
- `frontend/src/components/AttachmentView.test.tsx`
- `frontend/src/pages/ChatPage.test.tsx`
- `frontend/src/chats/useUpload.test.ts`

