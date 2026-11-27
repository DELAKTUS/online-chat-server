---
name: building-fastapi-services
description: Use when adding or changing backend code under `backend/` in this repo — an endpoint, router, entity (model, schema, repository, service), Alembic migration, settings field, policy check, outbound client, lifespan worker or backend test — or when checking a list or message-history query plan with EXPLAIN before merge.
---

# Building FastAPI services

The rules are in `.claude/rules/fastapi-service-architecture.md`; this skill is the how-to, and code shapes are in [templates.md](templates.md). Once `backend/app/` has code, prefer the nearest sibling there over a template.

## New entity

- [ ] `app/models/<entity>.py`, then import it in `app/models/models.py` — templates.md "Model"
- [ ] `app/schemas/<entity>.py` with the five-class family; `Update` rejects `null` for columns that are not nullable — "Schema family"
- [ ] `app/repositories/<entity>.py` subclassing `BaseRepository`, plus scoped `get_by_<parent>` / `count_by_<parent>` — "Concrete repository"
- [ ] `app/services/<entity>.py` raising 404/403/409 (409 on create and on update), committing once, list returning `(items, total)`, module-level singleton — "Service"
- [ ] `app/api/v1/endpoints/<plural>.py` and one `include_router` line in `api/v1/api.py` — "Endpoints", "Router registration"
- [ ] `Depends(current_user)` on every route, and a function in `app/policy.py` for every access decision — "Auth dependency", "Policy"
- [ ] Migration and tests, below

## New endpoint on an existing entity

1. Query missing → add a repository method first; the service never calls `select()`.
2. Offset list → the service returns `(items, total)` from a fetch plus a count over the same filters; the endpoint builds `PaginatedResponse` — templates.md "Endpoints".
3. Message history → keyset on `(chat_id, seq)`, never `skip` — templates.md "Keyset page".
4. Cross-field input checks raise 422 in the endpoint before the service call.
5. A write other users must see live → commit first, then publish — templates.md "Service".

## Changing who can see or do something

1. Add or change the function in `app/policy.py`; never write the check inline.
2. Call it from every entry point the decision covers: the REST service, WebSocket subscription, file download.
3. When the change removes access (ban, removal, leave, room delete, session logout), update the hub after commit in the same service function, so open sockets stop receiving at once.
4. Cover it with a test for each role and each entry point.

## Lifespan and workers

- Use FastAPI's `lifespan` async context manager in `core/lifespan.py`; annotate it `AsyncGenerator[None]` when it yields no state — templates.md "Lifespan". The hub and presence tracker are created there.
- Name long-running worker tasks and report unexpected exits immediately. Keep independent workers isolated; a task group cancels siblings on an unhandled failure.
- On shutdown, cancel worker loops and await them before returning. Propagate cancellation after cleanup; observe worker exceptions.

## Migration

Commands in templates.md "Migrations". Read the generated file every time and add by hand what autogenerate misses: enum value changes, complex constraints, server defaults on existing rows, column reorders. The file gets a one-line title docstring only.

## Tests

- `tests/` mirrors `app/`; the `db` fixture (templates.md "Test db fixture") rolls every test back, including service commits.
- The database is a throwaway PostgreSQL container started by the `database_url` fixture.
- Every directory under `tests/` has an `__init__.py`.
- Entity fixtures (`user`, `room`, …) build the parent chain once, commit, and are reused.
- Read ids into locals before a request that may roll back; the objects are expired afterwards.
- `conftest.py` needs `import app.models.models`, so `create_all` sees every table.
- Patch outbound SMTP and HTTP with `unittest.mock.patch` on the client method.

| Layer | Test | Don't test |
|-------|------|-----------|
| Repository | Custom queries, filter correctness | `BaseRepository` methods (covered once, in `test_base.py`) |
| Service | Business rules, 404/403/409 raises, commit and rollback | Repository internals |
| Policy | Every role against every decision | — |
| API | Status codes, response shape, `current_user` wiring | Service internals |

## Query plan check (K029)

For any list, count, or aggregate over `messages`, `attachments` or `chat_members`:

1. Build the exact statement the repository method ships, with its real `limit` and a chat that has 10,000 or more messages.
2. Compile it with literal binds and run `EXPLAIN (ANALYZE, BUFFERS)` — templates.md "Query plan check" — against the local compose database after loading the demo data. Never the test database: it is near-empty, so every plan looks fine.
3. Block the merge on any row of the plan table in the rule file.
