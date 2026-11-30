# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-11-30
**Phases:** 10 | **Plans:** 129 | **Tasks:** 264 | **Commits:** 776 over 4 days

### What Was Built
- Accounts with revocable server-side sessions, a Sessions screen and password reset through Mailpit, from one `docker compose up`
- Realtime public and private rooms over one WebSocket per tab: keyset history with infinite scroll, replies, edits, deletes, typing
- Presence across tabs, unread counts, attachments with member-only download, moderation and the Manage room dialog
- Friends, user-to-user bans, personal dialogs, account deletion, demo seed and a 300-user capacity check
- Jabber on ejabberd with web credentials, two federated servers, a 50+50 client load test, admin dashboards and a personal-message bridge

### What Worked
- Fine-grained plans (129 plans, most finished in 2–6 minutes) kept every change small and reviewable
- Each phase got a goal-backward verification and a UAT, and the milestone audit then passed all 101 requirements, 55 seams and 32 flows
- Stack-level proof scripts ran against the real compose stack: `ws_smoke.py` (delivery and presence latency), `explain_plans.py` (K029 plan checks on 10,500 messages), and the capacity check in its own compose project
- One policy module and an after-commit side-effect pattern (each write step returns its publish work) kept authorization and realtime events consistent across phases
- Package-legitimacy checkpoints before each dependency install

### What Was Inefficient
- Later phases edited shared files (`policy.py`, `config.py`, `services/message.py`, `AppLayout.tsx`), so the VERIFICATION.md of phases 1–9 went stale and the close needed an override
- Phases 1–3 needed two or three review and fix rounds; Phase 6 review findings were never triaged
- Nyquist validation never ran (`gsd-validate-phase` is off), so all VALIDATION.md files stayed `draft`
- The history row shift took a debug session, a fix plan and a per-frame harness, and a 1-in-80 residual still remains
- One summary (04-08) had YAML frontmatter that does not parse, so its one-liner was lost to tooling

### Patterns Established
- Bounded per-connection `asyncio.Queue` in one in-process hub, with no broker
- Keyset pagination on `(chat_id, seq)` with forward `after_seq` resync after reconnects
- Files served only through a policy-checked route: inline for raster images, attachment plus `nosniff` for everything else
- Throwaway compose projects for load and capacity checks, removed with `down -v`

### Key Lessons
1. When a phase touches a shared module, re-run the verifiers of earlier phases that cover it before the milestone close, not at it.
2. Triage review findings in the phase that raised them; an untriaged list turns into audit debt.
3. Either turn the validation step on or drop its gate; a gate that never runs only leaves `draft` files behind.
4. Prove a library timing behaviour (scroll anchoring, ResizeObserver) with a per-frame harness before planning the fix.

### Cost Observations
- Model mix: not recorded
- Sessions: not recorded
- Notable: running executors in sequence (there was no remote) used about one phase of context per session

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Sessions | Phases | Key Change |
|-----------|----------|--------|------------|
| v1.0 | not recorded | 10 | First milestone; fine-grained plans with per-phase verification and UAT |

### Cumulative Quality

| Milestone | Tests | Coverage | Zero-Dep Additions |
|-----------|-------|----------|-------------------|
| v1.0 | 795 backend test functions | not measured | not counted |

### Top Lessons (Verified Across Milestones)

1. (Needs a second milestone to cross-check.)
