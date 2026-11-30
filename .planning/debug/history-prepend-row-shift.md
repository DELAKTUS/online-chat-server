---
status: diagnosed
trigger: "history-prepend-row-shift: Pages of 50 load as the top is approached, no visible jump or flicker, quotes render, the top row ends with 'Beginning of #long-history'."
created: 2026-11-29T07:56:24.962Z
updated: 2026-11-29T08:18:37.646Z
audit_acknowledged:
  milestone: v1.0
  at: 2026-11-30
  status: diagnosed
---

## Current Focus

hypothesis: CONFIRMED. Two causes, both coming from react-virtuoso's rAF-deferred item ResizeObserver (MessageList does not set skipAnimationFrameInResizeObserver).
(T) Transient. Virtuoso jumps the prepended page by 50 x lastSize (25 px) = 1250. It learns the real height of the prepended rows it renders in the landing frame only on the next animation frame. So exactly one painted frame shows those rows taller than estimated (42 px for the reply row that ends every seeded page).
(L) Lasting. The correction for that error goes through virtuoso's "upward scrolling compensation", which runs only while scrollDirection === "up". A 50 ms throttle, started by the user's last scroll-container emission, resets the direction to "none". When the deferred correction arrives after that reset, it is discarded and the rows stay shifted.
test: done (see Evidence). Instrumented production build of a frontend copy, served over the 8083 stack, with per-frame early and late (painted) samples.
expecting: n/a (diagnose only)
next_action: return ROOT CAUSE FOUND to the orchestrator (goal: find_root_cause_only). No repo files changed.
bug_class: Bohrbug for the transient (every page, deterministic). Timing-dependent Mandelbug for the lasting part (race between a 50 ms throttle and a 2-frame deferral).
reasoning_checkpoint:
  hypothesis: "A visible row shifts because virtuoso processes the real heights of the prepended rows rendered in the landing frame one animation frame late (rAF in its item ResizeObserver). The painted landing frame shows the height error (T). The late correction is gated on scrollDirection === 'up', and a 50 ms throttle resets the direction before the late correction arrives in some pages (L)."
  confirming_evidence:
    - "Late (pre-paint) per-frame sample: baseline paints exactly 1 frame with ref +42 on every non-lasting page (115/115 across runs). With skipAnimationFrameInResizeObserver: 0 painted frames shifted (178 pages across idle, wheel, delay 900, CPU 4x, and +210/+282 px errors)."
    - "Lasting 42 px shift iff virtuoso logged the compensation with dir=none and did not apply it (37/37 lasting pages dropped, 0 lasting with the compensation applied). It persists for the full 3 s window (180 frames)."
    - "Shift magnitude equals the height error of the prepended rows rendered in the landing frame: 42 (reply), +21 per extra line on the last or second-to-last row (105/210/147), +240 for an image box (282). +0 for the third-to-last row or a mid-page row (mid:40)."
  falsification_test: "If skip=true still painted a shifted frame, or a lasting shift appeared with the compensation applied, or the shift tracked the whole page's height error, the hypothesis would be wrong. None was observed."
  fix_rationale: "Not applied (diagnose only). Direction: process the measurements before paint, so the compensation runs in the landing frame inside the direction window."
  blind_spots: "Only headless Chrome on macOS. Not tested in Firefox or Safari, on touch/momentum scrolling (iOS deviation path), or on a real slow device. skip=true raises 'ResizeObserver loop completed with undelivered notifications' window error events (about 1 per page). The direction gate is still there with skip: worst measured margin 9 ms under 4x CPU throttle."
  candidate_causes:
    - "code (library): react-virtuoso item ResizeObserver defers with requestAnimationFrame. CONFIRMED (transient, and the lasting race)."
    - "code (library): upward compensation gated on scrollDirection 'up' plus the 50 ms Mt throttle. CONFIRMED (lasting)."
    - "config: MessageList Virtuoso props (skipAnimationFrameInResizeObserver unset; defaultItemHeight unset). The first is the lever; defaultItemHeight ELIMINATED as a fix."
    - "data: seed puts a reply row (67 px) at the end of every page, right where the landing frame renders. Amplifier that explains the constant 42, not a cause."
    - "environment: response latency and scroll timing set the lasting rate (0/16 at 900 ms delay, 4-42% at ~20 ms)."
  and_gate: "yes for the lasting shift: it needs the height error in a rendered landing row AND the rAF deferral AND direction reset to 'none' (opener to compensation >= ~50 ms). The transient needs only the height error plus the rAF deferral."

## Symptoms

expected: Pages of 50 load as the top is approached, no visible jump or flicker, quotes render, the top row ends with 'Beginning of #long-history'. Phase decision D-27 (03-CONTEXT.md): "Prepending a page keeps the messages on screen in place".
actual: Observed in an automated Chrome run on a 10,500-message room: each time an older page lands a visible row shifts 42 px. It returns after 1 to 2 frames; in one run it was still shifted after 500 ms on 67 of 209 pages (2 of 6 in a second run, 0 of 12 with a 2.5 s window, 0 of 5 when the response was delayed by 900 ms). Per-frame trace: scrollTop is set to 1250 (50 rows x 25 px), scrollHeight grows by 42, then scrollTop corrects to 1292. In the seed every tenth row is a reply, which renders taller than a plain row.
errors: None reported
reproduction: Test 2 in UAT (03-UAT.md)
started: Discovered during UAT

## Eliminated

- hypothesis: firstItemIndex/anchor miscomputed in MessageList (wrong prepend count)
  evidence: the jump is exactly 50 x 25 = 1250 and the error is 42 / scales with per-row height, never a multiple of 25; unshift offset logged 1250 every page
  timestamp: 2026-11-29T08:18:37.646Z

- hypothesis: MessageList removal-restore effect (restore ref + rAF scrollTop write) interferes on prepend
  evidence: it only arms when a seq was removed (prepend removes none); skip=true removes the shift with that code unchanged
  timestamp: 2026-11-29T08:18:37.646Z

- hypothesis: browser scroll anchoring moves content
  evidence: virtuoso sets overflow-anchor: none on list/items (index.mjs:2562); shift equals the measured height error and disappears with skip
  timestamp: 2026-11-29T08:18:37.646Z

- hypothesis: header (HistoryRow) height change between "Loading older messages" and the next state
  evidence: header is fixed h-8; shift tracks the rendered prepended rows' height error (42/105/147/210/282) and is 0 with skip
  timestamp: 2026-11-29T08:18:37.646Z

- hypothesis: missing defaultItemHeight is the cause / setting it fixes it
  evidence: defaultItemHeight feeds lastSize: with 67 the prepend jump became 3350 and a 42 px shift lasted on 4/4 pages (out/dih-idle-900.json). It cannot match a mixed-height page
  timestamp: 2026-11-29T08:18:37.646Z

- hypothesis: lasting shift self-heals after some time (UAT 2.5 s window 0/12)
  evidence: with a 3 s window 5/12 pages stayed shifted for all 180 frames; UAT 0/12 was variance
  timestamp: 2026-11-29T08:18:37.646Z

## Evidence

- timestamp: 2026-11-29T08:00:19.387Z
  checked: .planning/debug/knowledge-base.md
  found: file does not exist; no prior resolved sessions
  implication: no known-pattern candidate

- timestamp: 2026-11-29T08:00:19.387Z
  checked: frontend/src/components/MessageList.tsx
  found: Virtuoso with firstItemIndex prepend (anchor.firstIndex - prepended), alignToBottom, Header HistoryRow (h-8 = 32 px), no defaultItemHeight, no skipAnimationFrameInResizeObserver, no increaseViewportBy. MessageRow: reply rows render 3 lines (header, quote, body) vs 1 line for a plain row; image attachments reserve h-[240px]
  implication: row heights vary; virtuoso must estimate unmeasured prepended rows

- timestamp: 2026-11-29T08:00:19.387Z
  checked: react-virtuoso 4.18.24 dist/index.mjs:2213-2236 (upward scroll fix system, beforeUnshiftWith handler)
  found: on prepend of S items the offset is S * (lastSize + gap) (uniform estimate, 50*25 = 1250); sets deviation then scrollBy(offset) in rAF / on deviationCommitted
  implication: the 1250 jump in the UAT trace is virtuoso's uniform estimate; real heights of the rendered new rows are learned only after render

- timestamp: 2026-11-29T08:00:19.387Z
  checked: react-virtuoso dist/index.mjs:300-310 (qe, item ResizeObserver)
  found: ResizeObserver callback runs the measurement synchronously only when skipAnimationFrameInResizeObserver is true; otherwise requestAnimationFrame(l)
  implication: default config processes real row sizes one frame after the browser has already laid out (and painted) the taller rows: candidate for the 1-2 frame transient

- timestamp: 2026-11-29T08:00:19.387Z
  checked: react-virtuoso dist/index.mjs:2164-2186 and 1381-1394, Mt at 112
  found: size-change compensation for rows above the viewport ("Upward scrolling compensation") is filtered by !recalcInProgress && !scrollingInProgress && scrollTop !== 0 && scrollDirection === "up". scrollDirection is set from scroll events (kept while a virtuoso scrollBy is <200 ms old) and forced to "none" by a 50 ms throttle (Mt) after scroll events
  implication: a size correction that lands when no scroll event happened in the last <=50 ms is dropped: candidate for the lasting shift

- timestamp: 2026-11-29T08:00:19.387Z
  checked: UAT scripts scratchpad/uat3/test2.out (wheel -1500, then idle until page lands and 500 ms window ends)
  found: 209/209 pages transient 42 px, 67/209 still 42 px at 500 ms; test2b (900 ms response delay, idle): 0/5 shifted at 1.5 s
  implication: lasting part is timing dependent; the 900 ms result must be explained by any hypothesis for the lasting part

- timestamp: 2026-11-29T08:18:37.646Z
  checked: Experiment harness: scratchpad/debug3/fe (copy of frontend, alias react-virtuoso to patched/react-virtuoso.mjs, which logs unshift, scrollBy, RO deferral, compensation filter inputs, direction, scroll-container emissions). Built to dist-base / dist-skip / dist-dih. scratchpad/debug3/run.js serves a dist over http://localhost:8083 by routing /assets/* and records early (rAF start) and late (fresh ResizeObserver after rAF and layout = painted) per-frame samples of a mid-viewport reference row
  found: baseline reproduces the UAT trace exactly: early frames 0 -> 1250 (marginTop 1250) -> 1250 (paddingTop 1200, scrollHeight +42, ref +42) -> 1292 (ref back)
  implication: harness is faithful to the reported behaviour

- timestamp: 2026-11-29T08:18:37.646Z
  checked: late (painted) samples, baseline, out/base-idle-0.json and others
  found: the frame in which deviation goes to 0 commits inside the rAF phase and lays out the prepended rows at real height (ref 375 vs 333). The item RO fires after that layout but defers to the next rAF, where comp 42 / compApply scrollBy(+42) run. Exactly 1 painted frame is shifted (histogram {1: all non-lasting pages})
  implication: transient is real (not a sampling artifact) and is caused by the rAF deferral in the item ResizeObserver

- timestamp: 2026-11-29T08:18:37.646Z
  checked: baseline batches, correlation of painted lasting shift with logged compensation
  found: idle delay 0: 4/30 lasting; wheel delay 0: 9/30, 5/20, 5/12 (3 s window); idle/wheel delay 900: 0/16; CPU 4x: 1/15. Every lasting page had comp {amount:42, dir:"none"} with no compApply (37/37); every applied comp had dir "up" and no lasting shift. Lasting shift persisted the whole 3 s window (180 frames)
  implication: lasting shift = dropped upward compensation; it never self-heals. The UAT 0/12 (2.5 s) and 0/5 (900 ms) results are explained by run-to-run variance and by the slow-response timing respectively

- timestamp: 2026-11-29T08:18:37.646Z
  checked: timing of the direction throttle window vs compensation (sc/dir logs, out/tw-900.json, out/tw-3000.json)
  found: window opener = scroll-container emission at scrollTop 0 from the user reaching the top, 10-40 ms before the prepend scrollBy. The deferred comp lands 16-31 ms after the scrollBy. Dropped iff opener-to-comp >= ~50 ms (e.g. 22+30, 40+28, 36+16 dropped; 26+22, 18+19 applied). The scrollBy re-emits the scan's stale "up" but does not restart an already open window. With a 900 ms response delay the scrollBy itself opens a fresh window, so comp at +25 ms is always inside it
  implication: lasting part is a race between virtuoso's 50 ms direction throttle and the 2-frame deferral

- timestamp: 2026-11-29T08:18:37.646Z
  checked: scaling experiment: Playwright route rewrites the older-page JSON (delay 900, so the compensation is never dropped)
  found: painted transient = 42 (unchanged), last:+3 lines 105, last:+8 lines 210, second-to-last:+5 lines 147, third-to-last:+5 lines 42, mid-page (item 25):+40 lines 42, image attachment on last row 282 (42+240). Line height 21 px
  implication: the shift scales with the height error of the prepended rows rendered in the landing frame (the last 2 rows of the page, which overlap the 32 px header area at the top of the viewport), NOT with the whole page's error. Unrendered rows are compensated later as they scroll in

- timestamp: 2026-11-29T08:18:37.646Z
  checked: skip variant (skipAnimationFrameInResizeObserver={true}) batches
  found: idle 0: 0/30 painted shift; wheel 0: 0/30 and 0/30; CPU 4x wheel: 0/20; last:+8 and image: 0/8 (comp 210 and 282 applied in the landing frame). comp lands 1-16 ms after scrollBy (same frame), opener-to-comp max 39 ms (41 ms at 4x CPU), dir always "up"
  implication: removing the rAF deferral removes the transient and keeps the compensation inside the direction window, so the lasting race also disappears in practice

- timestamp: 2026-11-29T08:18:37.646Z
  checked: unpatched live bundle served by the 8083 stack (no asset routing), wheel delay 0, 20 pages
  found: 20/20 pages paint one 42 px shifted frame; 1/20 lasting 42 px for the whole window
  implication: same behaviour without my instrumentation; patched logging does not create the effect

- timestamp: 2026-11-29T08:18:37.646Z
  checked: skip variant side effect (window error events, with and without my sampler RO)
  found: "ResizeObserver loop completed with undelivered notifications." about 1 per prepend (12 per 10 wheel pages, 7 per 5 idle pages); base 0. Not a console error or pageerror. The app has no window error handler (grep frontend/src)
  implication: fix direction carries a benign but visible-to-error-trackers trade-off; the fixer must decide or suppress at the source

## Resolution

root_cause: "Two causes, both coming from react-virtuoso 4.18.24's item ResizeObserver deferring measurements to the next requestAnimationFrame. MessageList.tsx does not set skipAnimationFrameInResizeObserver. (1) Transient, every page: virtuoso offsets a prepended page by 50 x lastSize (25 px) = 1250. The prepended rows it renders in the landing frame (the last 2 rows of the page; in the seed the last is always a 67 px reply row) are laid out and painted at real height one frame before the compensating scrollBy. The result is one painted frame shifted by those rows' height error (42 px; +21 px per extra text line; +240 px for an image row). (2) Lasting, 4-42% of pages when the response is fast, 0% when it is slow: that compensation goes through virtuoso's upward-scrolling-compensation stream, which runs only while scrollDirection === 'up'. The direction is reset to 'none' by a 50 ms throttle started by the user's last scroll emission 10-40 ms before the prepend. When the 2-frame-deferred measurement arrives after the reset (opener to compensation >= ~50 ms), the compensation is discarded and the rows stay shifted permanently."
fix: (not applied: goal find_root_cause_only)
verification: "Diagnosis only. Discriminating measurements: 37/37 lasting pages had the compensation dropped with dir=none. skipAnimationFrameInResizeObserver gave 0 painted shifted frames over 178 pages, including 4x CPU throttle and 210/282 px errors. Shift magnitude tracks only the rendered landing rows' height error. Reproduced on the unpatched live bundle (20/20 transient, 1/20 lasting)."
files_changed: []
oracle_type: derived (reference row screen position before vs after prepend, sampled after rAF and layout = painted frame)
specialist_hint: react
harness: scratchpad/debug3/run.js (args: dist scenario delay pages out.json [mutate]; env WIN, THROTTLE, NOSAMPLE), scratchpad/debug3/fe (patched copy), scratchpad/debug3/out/*.json
