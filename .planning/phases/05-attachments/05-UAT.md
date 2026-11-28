---
status: testing
phase: 05-attachments
source: [05-VERIFICATION.md]
started: 2026-11-28T19:39:35.673Z
updated: 2026-11-28T19:39:35.673Z
---

## Current Test

number: 1
name: Native attach, paste and drop
expected: |
  One pending chip for valid input, pasted-<time> names, no overlay flicker, no tab navigation on a sidebar drop, no drop zone while editing
awaiting: user response

## Tests

### 1. Native attach, paste and drop. On the rebuilt site at http://localhost:8081, attach by button; paste a screenshot, a copied file and spreadsheet cells; drag a desktop file over the message list and the composer; drop on the sidebar; try in edit mode
expected: One pending chip for valid input, pasted-<time> names, no overlay flicker, no tab navigation on a sidebar drop, no drop zone while editing
result: [pending]

### 2. Attachment rendering, download and scroll. Send a PNG and a PDF with comments, slow the image load, click the image and Download the PDF, both at the bottom of the history and scrolled up
expected: A 240 px box is reserved before the image loads, the image opens in a new tab, the PDF downloads, the scroll position holds
result: [pending]

### 3. Emoji and attachment edit lifecycle. Select text and choose an emoji; dismiss the picker with Escape and with an outside click; edit only an attachment comment; open two tabs and upload a large file in one while editing in the other
expected: The emoji replaces the selection and focus returns, requests stay same-origin, the comment edit propagates, the pending chip is unchanged
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
