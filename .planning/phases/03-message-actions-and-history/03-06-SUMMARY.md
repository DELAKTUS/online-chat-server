---
phase: 03-message-actions-and-history
plan: 06
subsystem: ui
tags: [react, radix-ui, dropdown-menu, vitest, composer]
requires:
  - phase: 03-message-actions-and-history
    provides: reply_to_seq on the message POST body and reply rendering (plans 01, 05)
provides:
  - MessageActionsMenu with the Reply item on every confirmed row
  - Composer reply chip with Cancel reply, Esc cancel and focus on target
  - reply_to_seq carried on PendingMessage through send and Retry
affects: [03-08, 03-09]
actuals:
  tokens: 14000
  tasks: 2
  commits: 4
plan_head_before: aee3917d7c2450d1058e460022a76e9fe2d463c4
plan_head_after: ee31ed86e0b3125665ae6eca2462ec16d7f81f44
tech-stack:
  added: []
  patterns: [menu item action runs from onCloseAutoFocus after the menu closes, state reset during render on chatId change]
key-files:
  created:
    - frontend/src/components/MessageActionsMenu.tsx
  modified:
    - frontend/src/components/MessageRow.tsx
    - frontend/src/components/MessageList.tsx
    - frontend/src/components/Composer.tsx
    - frontend/src/components/Composer.test.tsx
    - frontend/src/pages/ChatPage.tsx
    - frontend/src/pages/ChatPage.test.tsx
    - frontend/src/state/chatStore.ts
    - frontend/src/App.test.tsx
    - frontend/src/ws/events.test.ts
key-decisions:
  - "Chosen menu item runs from onCloseAutoFocus with preventDefault, so focus lands on the input and not back on the trigger"
  - "Reply target lives in ChatPage state and is cleared during render when chatId changes, so returning to a chat does not restore it"
  - "displayName exported from MessageRow and shared by row author, quote author and chip"
requirements-completed: [MSG-03]
coverage:
  - id: D1
    description: "Every confirmed row has a Message actions button that opens a menu with Reply; pending rows have none"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#gives every confirmed row a Message actions button and no pending row"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#lists only Reply for another user's message"
        status: pass
    human_judgment: false
  - id: D2
    description: "Choosing Reply shows the chip with You, deleted user or the username, replaces on another Reply, and focuses the input"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#shows the chip with the author's name and focuses the input"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#names the viewer You and a null author deleted user in the chip"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#replaces the chip when Reply is chosen on another message"
        status: pass
    human_judgment: false
  - id: D3
    description: "Send posts reply_to_seq and clears the chip; Cancel reply and Esc cancel; chat switch drops the target"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#posts reply_to_seq of the target and clears the chip"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#cancels the chip from the button and from Esc, and the next send is not a reply"
        status: pass
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#clears the chip when another chat opens and does not restore it on return"
        status: pass
    human_judgment: false
  - id: D4
    description: "A failed reply keeps reply_to_seq and Retry resends the identical body"
    requirement: MSG-03
    verification:
      - kind: unit
        ref: "frontend/src/pages/ChatPage.test.tsx#keeps reply_to_seq when a failed reply is retried"
        status: pass
    human_judgment: false
  - id: D5
    description: "Button visibility on hover, keyboard focus, open menu and touch screens (CSS only, jsdom cannot render it)"
    requirement: MSG-03
    verification: []
    human_judgment: true
    rationale: "Tailwind group-hover and pointer-coarse variants are not evaluated by jsdom; a person must look at hover and a touch device"
duration: 4min
completed: 2026-11-28
status: complete
---

# Phase 3 Plan 06: Reply Menu and Composer Chip Summary

**Row "⋯" Radix menu with Reply, a cancellable "Replying to: name" chip that takes input focus, and reply_to_seq sent and kept through Retry**

## Performance

- **Duration:** 4 min
- **Started:** 2026-11-28T02:45:20Z
- **Completed:** 2026-11-28T02:49:30Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- `MessageActionsMenu` (Radix DropdownMenu): "⋯" trigger named "Message actions", shown on hover, focus-within, open and `pointer-coarse`, with one "Reply" item; confirmed rows only.
- `Composer` takes `target` and `onCancelTarget`: chip "Replying to: <name>" with "Cancel reply" above the input row, Esc cancels outside IME composition, the textarea is focused when a target is set.
- `ChatPage` holds the target per open chat, resets it on chatId change, posts `reply_to_seq`, clears the chip on send; `PendingMessage.reply_to_seq` makes Retry byte-identical.

## Task Commits

1. **Task 1: menu with Reply and the chip** - `668380a` (test, RED), `5d05892` (feat)
2. **Task 2: send, cancel, Retry** - `06315cd` (test, RED), `ee31ed8` (feat)

**Plan metadata:** see the docs(03-06) commit

## Files Created/Modified
- `frontend/src/components/MessageActionsMenu.tsx` - the "⋯" menu with the Reply item
- `frontend/src/components/MessageRow.tsx` - group wrapper, menu sibling, exported `displayName`
- `frontend/src/components/MessageList.tsx` - passes `onReply` to rows
- `frontend/src/components/Composer.tsx` - `ComposerTarget`, chip, Esc cancel, focus on target
- `frontend/src/pages/ChatPage.tsx` - target state, reply-aware send
- `frontend/src/state/chatStore.ts` - `PendingMessage.reply_to_seq`
- tests: `ChatPage.test.tsx`, `Composer.test.tsx`, `App.test.tsx`, `events.test.ts`

## Decisions Made
- The chosen item's action runs from `onCloseAutoFocus` (with `preventDefault`) instead of inside `onSelect`. Running it in `onSelect` set the target while the modal menu still held its focus trap for one more render, so the textarea lost focus and the input ended on `body`. Plans 08 and 09 reuse the same ref for their items.
- Target state resets by comparing chatId during render, the pattern already used in `MessageList`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Existing PendingMessage fixtures lacked the new required field**
- **Found during:** Task 2 (`npm run build`, `tsc --noEmit`)
- **Issue:** `App.test.tsx` and `ws/events.test.ts` build `PendingMessage` literals without `reply_to_seq`
- **Fix:** added `reply_to_seq: null` to both fixtures
- **Files modified:** frontend/src/App.test.tsx, frontend/src/ws/events.test.ts
- **Verification:** vitest 161 passed, lint and build exit 0
- **Committed in:** ee31ed8

**2. [Rule 1 - Bug] Plan's focus approach left the input unfocused**
- **Found during:** Task 1
- **Issue:** focusing the textarea from the Composer effect in the same commit as the menu close is undone by the menu's focus trap
- **Fix:** Reply runs from `onCloseAutoFocus` after the menu has closed (see Decisions)
- **Files modified:** frontend/src/components/MessageActionsMenu.tsx
- **Verification:** "shows the chip with the author's name and focuses the input" fails without it
- **Committed in:** 5d05892

---

**Total deviations:** 2 auto-fixed (1 blocking, 1 bug)
**Impact on plan:** None on scope; behaviour matches D-12, D-13, D-21.

## Issues Encountered
Virtuoso rows are not accessible to `getByRole` until measured, so the new tests use `findByRole` for the menu button.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Plans 08 and 09 add Edit and Delete items to `MessageActionsMenu` and the edit variant to `ComposerTarget`.
- Hover, keyboard-focus and touch visibility of the "⋯" button is CSS-only and untested in jsdom (coverage D5, human judgment).

---
*Phase: 03-message-actions-and-history*
*Completed: 2026-11-28*

## Self-Check: PASSED
