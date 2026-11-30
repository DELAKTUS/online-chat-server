# Phase 5: Attachments - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** 27
**Analogs found:** 25 / 27

All analogs verified git-tracked (from `git ls-files`). Paths relative to repo root.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/app/models/attachment.py` | model | CRUD | `backend/app/models/message.py` | exact |
| `backend/app/models/message.py` (add viewonly `attachment` rel) | model | CRUD | same file, `reply_to` rel lines 47-54 | exact |
| `backend/app/models/models.py` (import) | config | - | itself, lines 1-8 | exact |
| `backend/migrations/versions/0007_create_attachments.py` | migration | - | `0006_add_messages_reply_to_seq.py` (title docstring, revision chain) | role |
| `backend/app/schemas/attachment.py` | schema | request-response | `backend/app/schemas/message.py` | exact |
| `backend/app/schemas/message.py` (add `attachment`, `attachment_id`, `comment`, blank-text exception) | schema | request-response | itself | exact |
| `backend/app/repositories/attachment.py` | repository | CRUD | `backend/app/repositories/message.py` | exact |
| `backend/app/repositories/message.py` (LOADERS add attachment) | repository | CRUD | itself lines 9-12 | exact |
| `backend/app/services/attachment.py` | service | file-I/O | `backend/app/services/message.py` (policy, commit, 404/403) | role |
| `backend/app/services/message.py` (bind in send, comment in edit) | service | CRUD | itself | exact |
| `backend/app/api/v1/endpoints/attachments.py` | route | file-I/O | `endpoints/messages.py` + `auth.py` (`response_model=None`) | role |
| `backend/app/api/v1/api.py` (register router) | config | - | itself | exact |
| `backend/app/core/config.py` (UPLOAD_DIR, MAX_FILE_BYTES, MAX_IMAGE_BYTES, PENDING_UPLOAD_TTL_HOURS) | config | - | itself | exact |
| `backend/app/core/lifespan.py` (startup sweep) | utility | batch | itself | role |
| `backend/app/policy.py` (reuse `can_read_chat`/`can_post`; no new fn unless needed) | policy | - | itself | exact |
| `backend/tests/conftest.py` (`upload_dir` fixture) | test | - | itself `fresh_login_limiter` monkeypatch lines 26-47 | role |
| `backend/tests/test_{services,api,schemas,repositories}/*attachment*.py` | test | - | `test_services/test_message.py`, `test_api/test_messages.py`, `test_schemas/test_message.py`, `test_repositories/test_message.py` | exact |
| `docker-compose.yml` (`uploads` volume) | config | - | itself, `db-data` lines 8-9, 54-55 | exact |
| `frontend/nginx.conf` (`client_max_body_size 21m`) | config | - | itself `location /api/` lines 5-10 | exact |
| `frontend/src/index.css` (epr layer line) | config | - | itself | exact |
| `frontend/src/components/Composer.tsx` (toolbar, paste, drop, chip, blank-with-attachment) | component | event-driven | itself | exact |
| `frontend/src/components/MessageRow.tsx` (render attachment) | component | request-response | itself | exact |
| `frontend/src/components/attachments/AttachmentView.tsx` | component | request-response | `MessageRow.tsx` (Tailwind `border-line`, plain markup) | role |
| `frontend/src/components/attachments/PendingAttachment.tsx` | component | event-driven | `Composer.tsx` reply chip lines 79-90 | role |
| `frontend/src/components/attachments/useUpload.ts` | hook | request-response | `frontend/src/auth/useLogin.ts` + `api/client.ts`/`errors.ts` | role |
| `frontend/src/components/EmojiButton.tsx` | component | event-driven | none | none |
| `frontend/src/ws/events.ts` / `chats/messages.ts` (Message type gets `attachment`) | store | event-driven | themselves | exact |
| `.claude/rules/fastapi-service-architecture.md` (413 row) | doc | - | Errors table | exact |

## Pattern Assignments

### `backend/app/models/attachment.py` (model, CRUD)
**Analog:** `backend/app/models/message.py`

Imports + constraint style (lines 1-32): named `CheckConstraint`/`UniqueConstraint`, `Mapped[...]`, `Uuid`, `DateTime(timezone=True)`, `server_default=func.now()`.
```python
class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("chat_id", "seq", name="uq_messages_chat_seq"),
        CheckConstraint("octet_length(text) <= 3072", name="ck_messages_text_size"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```
Copy for `uploader_id` (nullable, SET NULL, `index=True`, D-23) and `chat_id` (CASCADE, index). Every CHECK name must match between model and migration (`tests/test_migrations.py` compares). Use RESEARCH Pattern 1 for composite FK to `messages(chat_id, id)` and `uq_attachments_message`.

Viewonly relationship on `Message` (lines 47-54) is the template for `Message.attachment` (`viewonly=True, lazy="raise"`, eager-load at query site; RESEARCH Pitfall 2 so message delete does not cascade into attachments):
```python
reply_to: Mapped["Message | None"] = relationship(
    primaryjoin=lambda: and_(foreign(Message.chat_id) == remote(Message.chat_id), ...),
    viewonly=True,
    lazy="raise",
)
```
Also add `from app.models.attachment import Attachment` to `models/models.py` (alphabetical, lines 1-8).

### `backend/migrations/versions/0007_create_attachments.py`
**Analog:** `0006_add_messages_reply_to_seq.py` lines 1-23: one-line title docstring, `revision = "0007"`, `down_revision = "0006"`, `op.create_check_constraint(name, table, sql)`, symmetric `downgrade`. Hand-write all CHECKs with the same names as the model.

### `backend/app/schemas/attachment.py` + `schemas/message.py`
**Analog:** `schemas/message.py`

Validator pattern with exact user text via `PydanticCustomError` (lines 20-32), also answers RESEARCH's "check whether Phase 2 solved it" (yes, K010 reuse):
```python
class MessageText(BaseModel):
    text: str
    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        if "\x00" in value:
            raise PydanticCustomError("message_nul", "Message cannot contain NUL characters")
        if not value.strip():
            raise PydanticCustomError("message_blank", "Message cannot be empty")
        if len(value.encode()) > MAX_MESSAGE_BYTES:
            raise PydanticCustomError("message_too_long", "Message is too long (max 3 KB)")
        return value
```
D-08 change: blank check moves to a `model_validator(mode="after")` on `MessageCreate`/`MessageUpdate` (blank allowed when `attachment_id` set; for edit, allowed when message holds an attachment, so that check is in the service, since the schema cannot know). Reuse the NUL/3072-byte logic for `comment` (trim, blank to None, `PydanticCustomError("comment_too_long", "Comment is too long (max 3 KB)")`); share one helper rather than copy (K010).
Read schema: `ConfigDict(from_attributes=True, json_schema_serialization_defaults_required=True)` (lines 47-49); `Message` (lines 64-73) gains `attachment: AttachmentSchema | None`. `MessageCreate` (35-37) gains `attachment_id: int | None`, `comment: str | None`.

### `backend/app/repositories/attachment.py`
**Analog:** `repositories/message.py` lines 15-53: subclass `BaseRepository[Attachment, BaseModel, BaseModel]`, `super().__init__(Attachment)`, keyword-only after `db`, module singleton at the bottom.
```python
async def get_for_update(self, db, *, chat_id: int, seq: int) -> Message | None:
    stmt = select(Message).where(Message.chat_id == chat_id, Message.seq == seq).with_for_update()
    return await db.scalar(stmt)
...
message_repository = MessageRepository()
```
Methods: `get_pending_for_update`, `bind`, `delete_stale_pending`, `existing_keys`. Create/update/remove only flush (base.py lines 32-63); service commits. Add `joinedload(Message.attachment)` to `LOADERS` (lines 9-12). Scope every query by `chat_id` (K029: one query per page).

### `backend/app/services/attachment.py` (service, file-I/O)
**Analog:** `services/message.py`

Guard sequence to copy (lines 22-25 / 61-64):
```python
if await chat_repository.get(db, chat_id) is None:
    raise HTTPException(status_code=404, detail="Chat not found")
if not await policy.can_post(db, user_id=user.id, chat_id=chat_id):
    raise HTTPException(status_code=403, detail="You are not a member of this chat")
```
Upload uses `can_post`; download uses `can_read_chat` (policy.py lines 12-17). Blob I/O via `asyncio.to_thread` (rule file ORM section). Post-commit blob unlink failure: log warning, never fail (rule file Errors). Classification + bounded copy: RESEARCH "Classification and bounded copy" example (self-checked). Class + `message_service = MessageService()`-style singleton export.

### `backend/app/services/message.py` (bind at send, comment at edit)
Insert in `send` (lines 26-37) inside the existing try/commit: bind attachment after `message_repository.create`, before `db.commit()`. Unique-violation handling already exists (lines 38-45): `IntegrityError` + `exc.orig.diag.constraint_name == "uq_messages_client_msg"` to 409. Extend with `uq_attachments_message` the same way. Rollback expires objects (lines 28-32 read values first). `edit_message` line 72 `changed = message.text != obj_in.text` must also compare comment (comment-only change is a real edit, D-26). `MessageSchema.model_validate(loaded)` publishes already include `attachment` once LOADERS loads it.

### `backend/app/api/v1/endpoints/attachments.py` (route)
**Analog:** `endpoints/messages.py` lines 1-44 and `auth.py` line 56.
```python
router = APIRouter()

@router.post("/{chat_id}/messages", response_model=MessageSchema, status_code=201)
async def send_message(chat_id: RowId, obj_in: MessageCreate,
    db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    return await message_service.send(db, chat_id=chat_id, obj_in=obj_in, user=user)
```
Delete: `status_code=204, response_model=None` (messages.py line 37). Download: `response_model=None`, returns `FileResponse`/`Response` with own `Content-Disposition` (RESEARCH Pattern 5). Path ids use `RowId` (dependencies.py line 13). Upload takes `UploadFile` + `chat_id: int = Form(ge=1, le=2147483647)`. Register in `api/v1/api.py` after line 8 style: `api_router.include_router(attachments.router, prefix="/attachments", tags=["attachments"])` and add to the import on line 3 (alphabetical).

### `backend/app/core/config.py`
Add typed fields with defaults beside lines 9-40, e.g. `UPLOAD_DIR: str = "/data/uploads"`, `MAX_FILE_BYTES: int = 20971520`, `MAX_IMAGE_BYTES: int = 3145728`, `PENDING_UPLOAD_TTL_HOURS: int = 24`. Match file style (`TYPING_RELAY_INTERVAL_SECONDS: float = 2.0`). Defaults must work without `.env`.

### `backend/app/core/lifespan.py` (startup sweep)
Run the sweep once before `yield` (lines 19-24); open `async with SessionLocal() as db:` for one unit of work (rule file ORM). Existing task pattern with done-callback logging (lines 13-21) if sweep is spawned as a task; no periodic worker (D-11).

### `backend/tests/*`
`conftest.py` monkeypatch fixture style (lines 26-47):
```python
@pytest.fixture(autouse=True)
def fresh_login_limiter(monkeypatch):
    monkeypatch.setattr(auth_service, "login_ip_limiter", RateLimiter(...))
```
Add `upload_dir` fixture: `monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))`. DB tests use savepoint `db` fixture (line 82) with real Postgres; API tests via `httpx.AsyncClient(ASGITransport)`. Read the sibling `test_messages.py`/`test_message.py` files for the helper idioms before writing (not excerpted).

### `docker-compose.yml`
Volume pattern lines 8-9 and 54-55:
```yaml
    volumes:
      - db-data:/var/lib/postgresql
...
volumes:
  db-data:
```
Add `uploads:/data/uploads` under `backend` and `uploads:` at the bottom. Backend container user must own the dir (check `backend/Dockerfile` for USER; create/chown dir there).

### `frontend/nginx.conf`
Add `client_max_body_size 21m;` inside `location /api/ {` (lines 5-10). Note `location = /ws` already shows per-location directive style.

### `frontend/src/components/Composer.tsx` (modify)
Already has: byte counter (lines 4-6, 32-34), `canSend` (line 34, must allow empty text with a finished pending upload), target chip row (lines 79-90, reuse markup for attachment chip), Enter-to-send keydown with IME guards (lines 60-75, copy for comment input), error `<p className="text-sm text-red-600">` (lines 121-122, reuse for `role="alert"` upload error), edit draft set-aside via derived-state-in-render (lines 36-44; extend for pending attachment per D-28), `field` ref (line 29) for emoji caret insertion. Props widen: `onSend(text, attachment?)`.

### `frontend/src/components/MessageRow.tsx` (modify)
Body composition lines 50-71 and layout 73-96. Attachment renders under the text line inside the `whitespace-pre-wrap` block, after `body` in both the reply and plain branches. Attachment-only: `{time}{name}:` then the view (D-20). Uses `border-line` token from `index.css` line 9.

### `frontend/src/components/attachments/useUpload.ts`
**Analog:** `api/client.ts` + `api/errors.ts`. Typed client with 401 middleware (client.ts lines 4-15); `errorMessage` (errors.ts lines 1-7) maps `TypeError` and `detail` string; extend with `AbortError` silent and 413 non-JSON mapping (RESEARCH Pattern 7). Paste/drop guard: RESEARCH Pattern 8. Check `frontend/src/auth/useLogin.ts` for the mutation idiom (not excerpted).

### `frontend/src/index.css`
Currently line 1 `@import "tailwindcss";`. Prepend `@layer epr, theme, base, components, utilities;` (RESEARCH Pattern 9). Theme tokens lines 3-10 (`--color-line`).

## Shared Patterns

### Policy on every access
**Source:** `backend/app/policy.py` lines 12-29. **Apply to:** upload, download, discard, edit-comment, delete.
```python
async def can_read_chat(db, *, user_id, chat_id) -> bool:
    return await chat_member_repository.exists(db, chat_id=chat_id, user_id=user_id)
async def can_post(db, *, user_id, chat_id) -> bool:
    return await can_read_chat(db, user_id=user_id, chat_id=chat_id)
```
Services map False to 403 (message.py line 25).

### Transaction and publish-after-commit
**Source:** `services/message.py` lines 33-56. Service commits once, then `await run_after_commit(publish)` with `hub.publish(f"chat:{chat_id}", ...)`. Attachments add no new WS event (D-21).

### Race-safe uniqueness
**Source:** `services/message.py` lines 38-45 (`IntegrityError` + constraint name to 409).

### Schema error texts
**Source:** `schemas/message.py` `PydanticCustomError` so `errors.ts` line 5 shows exact text.

## No Analog Found

| File | Role | Reason |
|---|---|---|
| `frontend/src/components/EmojiButton.tsx` | component | No Radix Popover or lazy component exists; use RESEARCH Pattern 9 (check where Phase 2 Dialog uses `radix-ui` imports, e.g. `ConfirmDialog.tsx`, for import style) |
| Blob store / bounded-copy helper in `services/attachment.py` | utility | No file I/O in the backend yet; use RESEARCH Pattern 2 and the classification example |

## Metadata

**Analog search scope:** `backend/app`, `backend/tests`, `backend/migrations`, `frontend/src`, `docker-compose.yml`, `frontend/nginx.conf`
**Files read:** message model/repo/service/schema/endpoint, base repo, auth endpoint, config, lifespan, policy, api.py, models.py, dependencies.py, conftest (partial), migration 0006, client.ts, errors.ts, Composer.tsx, MessageRow.tsx, index.css, nginx.conf, compose
**Pattern extraction date:** 2026-11-28
