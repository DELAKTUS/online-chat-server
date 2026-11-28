# Phase 7: Friends, User Bans and Personal Dialogs - Pattern Map

**Mapped:** 2026-11-29
**Files analyzed:** 41 (new and modified)
**Analogs found:** 38 / 41

All analogs are git-tracked (checked via `git ls-files` on the tree listing). Phase 6 invitation code is the closest analog for most backend files. Line numbers refer to the files at mapping time.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match |
|---|---|---|---|---|
| `backend/migrations/versions/0010_create_friends_and_bans.py` | migration | CRUD | `migrations/versions/0007_create_room_invitations.py` | exact |
| `backend/app/models/friend_request.py` | model | CRUD | `models/room_invitation.py` | exact |
| `backend/app/models/friendship.py` | model | CRUD | `models/room_invitation.py` | role-match |
| `backend/app/models/user_ban.py` | model | CRUD | `models/room_ban.py` | exact |
| `backend/app/models/dm_pair.py` | model | CRUD | `models/chat_member.py` (CheckConstraint) | role-match |
| `backend/app/models/models.py` (mod) | config | n/a | itself (import list) | exact |
| `backend/app/repositories/friend_request.py` | repository | CRUD | `repositories/room_invitation.py` | exact |
| `backend/app/repositories/friendship.py` (+ `lock_pair`, `messaging_allowed`) | repository | CRUD | `repositories/room_invitation.py` | role-match |
| `backend/app/repositories/user_ban.py` | repository | CRUD | `repositories/room_ban.py` | exact |
| `backend/app/repositories/dm_pair.py` | repository | CRUD | `repositories/room_invitation.py` | role-match |
| `backend/app/repositories/chat_member.py` (mod: `list_chats_for_user` outer join Room, dm partner lateral) | repository | request-response | itself, lines 15-53 | exact |
| `backend/app/schemas/friend_request.py`, `friendship.py`, `user_ban.py` | schema | request-response | `schemas/room_invitation.py` | exact |
| `backend/app/schemas/chat.py` (mod: `room` nullable, `partner`, `can_post`) | schema | request-response | itself | exact |
| `backend/app/schemas/events.py` (mod: 6 events + union) | schema | event-driven | itself, lines 90-121 | exact |
| `backend/app/services/friend_request.py` | service | CRUD + event-driven | `services/room_invitation.py` | exact |
| `backend/app/services/friendship.py` (remove friend, accept write step) | service | CRUD + event-driven | `services/room.py` `join_write_step` + `services/room_invitation.py` | role-match |
| `backend/app/services/user_ban.py` (ban write step, unban, list) | service | CRUD + event-driven | `services/room_moderation.py` (not read) + `services/room_invitation.py` | role-match |
| `backend/app/api/v1/endpoints/friend_requests.py`, `friendships.py`, `user_bans.py` | controller | request-response | `endpoints/invitations.py` | exact |
| `backend/app/api/v1/api.py` (mod) | route | n/a | itself, lines 3-24 | exact |
| `backend/app/policy.py` (mod: `messaging_allowed`, `can_post` dm-aware, friend/ban refusals, presence audience) | policy | request-response | itself | exact |
| `backend/app/services/presence.py` + `realtime/presence.py` (mod: exclude frozen dm topic) | service | pub-sub | `services/presence.py` lines 10-20 | exact |
| `backend/app/services/chat.py` (mod: members for dm, list) | service | request-response | itself | exact |
| `backend/app/realtime/ws.py` (mod: typing drop uses dm-aware `can_post`) | hub endpoint | event-driven | itself, lines 92-106 | exact |
| `backend/tests/test_api/test_friend_requests.py`, `test_friendships.py`, `test_user_bans.py` | test | request-response | `tests/test_api/test_room_invitations.py` | exact |
| `backend/tests/test_repositories/test_friendship.py` etc. | test | CRUD | `tests/test_repositories/test_room_invitation.py` | exact |
| `backend/tests/test_policy.py` (mod) | test | n/a | itself | exact |
| `frontend/src/pages/ContactsPage.tsx` (+ test) | component | request-response | `rooms/BannedUsersTab.tsx` + `rooms/InviteForm.tsx` | role-match |
| `frontend/src/contacts/useFriendRequests.ts`, `useUserBans.ts`, `useFriendActions.ts` | hook | request-response | `chats/useInvitations.ts` | exact |
| `frontend/src/components/SendFriendRequestDialog.tsx` | component | request-response | `components/RightPanel.tsx` `InviteUser` + `rooms/InviteForm.tsx` | exact |
| `frontend/src/components/MemberMenu.tsx` | component | request-response | `components/RightPanel.tsx` (Radix Dialog usage); DropdownMenu has no analog | partial |
| `frontend/src/components/Sidebar.tsx` (mod: CONTACTS, PAST DIALOGS) | component | request-response | itself, lines 28-87 | exact |
| `frontend/src/components/RightPanel.tsx` (mod: dm branch, member menu) | component | request-response | itself, lines 87-148 | exact |
| `frontend/src/components/AppLayout.tsx` (mod: "Contacts (N)") | component | request-response | itself, lines 20 and 68-70 | exact |
| `frontend/src/pages/ChatPage.tsx`, `components/Composer.tsx`, `MessageRow.tsx`, `MessageActionsMenu.tsx` (mod: read-only) | component | request-response | themselves | exact |
| `frontend/src/ws/events.ts` (mod: 6 cases) | utility | event-driven | itself, lines 83-95 | exact |
| `frontend/src/chats/useChats.ts` (mod: `sortedRooms`, add dm selectors) | utility | transform | itself, lines 14-21 | exact |
| `frontend/src/App.tsx` (mod: `/contacts` route) | route | n/a | itself, line 50 | exact |
| `frontend/src/api/schema.d.ts` | config | n/a | generated by openapi-typescript; do not hand-edit | n/a |

## Pattern Assignments

### `backend/migrations/versions/0010_create_friends_and_bans.py` (migration)

**Analog:** `backend/migrations/versions/0007_create_room_invitations.py` (latest revision is `0009`; this is `0010`, `down_revision = "0009"`).

One-line title docstring only, explicit named constraints and indexes (lines 1-48):
```python
"""Create room invitations."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "room_invitations",
        sa.Column("chat_id", sa.Integer(),
            sa.ForeignKey("rooms.chat_id", ondelete="CASCADE"), nullable=False),
        ...
        sa.Column("created_at", sa.DateTime(timezone=True),
            server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("chat_id", "invitee_id", name="pk_room_invitations"),
    )
    op.create_index("ix_room_invitations_invitee_id", "room_invitations", ["invitee_id"])
def downgrade() -> None:
    op.drop_index(...); op.drop_table("room_invitations")
```
Apply: FKs to `users.id` `ondelete="CASCADE"`; CHECK `user_low < user_high` named `ck_*` (see `ck_chats_kind` in `models/chat.py` line 11); `index=True` on every FK. Constraint names matter: services catch `IntegrityError` by `diag.constraint_name`.

### `backend/app/models/friend_request.py`, `friendship.py`, `user_ban.py`, `dm_pair.py` (model)

**Analogs:** `models/room_invitation.py` (pair/PK + relationships), `models/room_ban.py` (directed user ban), `models/chat.py` line 11 (CheckConstraint).

Excerpt `models/room_ban.py` lines 10-22 (copy for `user_ban`: PK `(banner_id, banned_id)`, `created_at` server default, relationships with `foreign_keys=[...]`):
```python
class RoomBan(Base):
    __tablename__ = "room_bans"
    __table_args__ = (PrimaryKeyConstraint("chat_id", "user_id", name="pk_room_bans"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user: Mapped[User] = relationship(foreign_keys=[user_id])
```
Rules: typed `Mapped[...]`, one file per model, add each to `models/models.py` (currently 10 imports, alphabetical), timestamps DB-side, never `lazy="joined"`. Canonical pair: `user_low`/`user_high` plus `CheckConstraint("user_low < user_high", name="ck_..._order")`; RESEARCH Pattern 1 (lines 310-372) has the full column list.

### `backend/app/repositories/friend_request.py`, `friendship.py`, `user_ban.py`, `dm_pair.py` (repository)

**Analogs:** `repositories/room_invitation.py`, `repositories/room_ban.py`.

Pattern (room_invitation.py lines 10-45): module-level `_LOADED` joinedload tuple, subclass `BaseRepository[Model, BaseModel, BaseModel]`, keyword-only args after `db`, singleton at the bottom:
```python
_LOADED = (joinedload(RoomInvitation.room).joinedload(Room.owner), joinedload(RoomInvitation.inviter))

class RoomInvitationRepository(BaseRepository[RoomInvitation, BaseModel, BaseModel]):
    def __init__(self) -> None:
        super().__init__(RoomInvitation)

    async def list_for_invitee(self, db: AsyncSession, *, invitee_id: int) -> list[RoomInvitation]:
        stmt = select(RoomInvitation).where(RoomInvitation.invitee_id == invitee_id).options(*_LOADED)
        return list(await db.scalars(stmt))

    async def delete_for_room(self, db, *, chat_id) -> list[int]:
        stmt = delete(RoomInvitation).where(RoomInvitation.chat_id == chat_id).returning(RoomInvitation.invitee_id)
        return list(await db.scalars(stmt))

room_invitation_repository = RoomInvitationRepository()
```
Reuse `delete(...).returning(...)` for the ban step: deleting both-direction requests and the banned->banner `room_invitations` returns the ids needed for `invitation.deleted` events (D-28). Add a repository method on `room_invitation_repository` for "delete invitations where inviter=banned and invitee=banner" (no existing one). Batched check shape: `room_ban.py` `banned_chat_ids` lines 14-20 (`IN (...)` batch returning a set), the model for `messaging_allowed` batched variant. `lock_pair()` goes in `friendship.py`; RESEARCH A10 says use `text("SELECT pg_advisory_xact_lock(:a, :b)")` with bound params (K023: separate statements, one transaction). Lists are unpaged by D-08 (documented departure; no `PaginatedResponse`), so the invitation-style `list[...]` response is the analog.

### `backend/app/repositories/chat_member.py` (modify `list_chats_for_user`)

Current (lines 39-53) uses an inner `.join(Room, Room.chat_id == Chat.id)` that drops dm chats, and builds the capped lateral unread count (lines 15-28):
```python
stmt = (
    select(Chat, Room, ChatMember.last_read_seq, unread.c.unread_count)
    .join(ChatMember, ChatMember.chat_id == Chat.id)
    .join(Room, Room.chat_id == Chat.id)
    .join(unread, true())
    .where(ChatMember.user_id == user_id)
    .options(joinedload(Room.owner))
)
```
Change to `outerjoin(Room, ...)`, add a `LEFT JOIN LATERAL (... LIMIT 1)` partner lookup on `chat_members` (RESEARCH Pattern 5/Pitfall 2, K029) plus friendship/ban flags for `can_post`. Return type `list[tuple[Chat, Room, int, int]]` widens; update `services/chat.py` `list_for_user` (lines 16-19) and `endpoints/chats.py` (lines 15-30) together (K021). `schemas/chat.py` `ChatListItem.room: Room` becomes `Room | None` and gains partner and `can_post` (D-18, K032). Grep all `room_repository`/`ChatListItem` consumers; room-only routes must reject dm chat ids (RESEARCH Pitfall 3).

### `backend/app/schemas/friend_request.py`, `friendship.py`, `user_ban.py` (schema)

**Analog:** `schemas/room_invitation.py` (lines 9-23).
```python
class InvitationCreate(BaseModel):
    username: Username
class InvitationRef(BaseModel):
    chat_id: int
class Invitation(BaseModel):
    chat_id: int
    room: Room
    inviter_id: int
    inviter: UserRef
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
```
Use `Username` (from `schemas/user.py` line 61) for the username body; request text field: trim, blank to `None`, `max_length=500`, reject NUL (RESEARCH "Request text and username input schema", Pitfall 6). `...Ref` classes carry ids only for removal events; read schema keeps id field plus resolved `UserRef` beside it (K032). `from_attributes=True`, never `class Config`.

### `backend/app/schemas/events.py` (modify)

**Analog:** lines 90-121. Each event is `class X(BaseModel): type: Literal["dotted.name"] = "dotted.name"; <resource>: Schema`, then added to the `ServerEvent` union:
```python
class InvitationDeleted(BaseModel):
    type: Literal["invitation.deleted"] = "invitation.deleted"
    invitation: InvitationRef
...
ServerEvent = Annotated[ MessageCreated | ... | InvitationDeleted | RoomUpdated, Field(discriminator="type")]
```
Add `FriendRequestCreated/Deleted`, `FriendshipCreated/Deleted`, `UserBanCreated/Deleted` exactly as D-38 names and shapes (the three `*.deleted` carry ids only). `tests/test_openapi.py` and `frontend/src/api/schema.d.ts` regenerate from this union.

### `backend/app/services/friend_request.py`, `friendship.py`, `user_ban.py` (service, D-40 write step + wrapper)

**Analogs:** `services/room_invitation.py` (send/accept/decline, IntegrityError to 409, after-commit publish) and `services/room.py` lines 84-113 (`join_write_step` returns `AfterCommit`, never commits).

Send pattern (room_invitation.py lines 28-76):
```python
refusal = await policy.invite_refusal(db, room=room, inviter_id=inviter_id)
if refusal:
    raise HTTPException(status_code=403, detail=refusal)
invitee = await user_service.get_by_username(db, username=obj_in.username)  # 404 'No user named "x"'
invitee_id = invitee.id          # read ids before rollback (MissingGreenlet)
username = invitee.username
...
try:
    await room_invitation_repository.create(db, obj_in={...})
    await db.commit()
except IntegrityError as exc:
    await db.rollback()
    if isinstance(exc.orig, psycopg.Error) and exc.orig.diag.constraint_name == "pk_room_invitations":
        raise HTTPException(status_code=409, detail=f"{username} already has a pending invitation") from exc
    raise
loaded = await room_invitation_repository.get_loaded(db, chat_id=chat_id, invitee_id=invitee_id)
async def publish() -> None:
    hub.publish(f"user:{invitee_id}", InvitationCreated(invitation=InvitationSchema.model_validate(loaded)))
await run_after_commit(publish)
```
Accept pattern (lines 78-106): write step is called inside the try, row removed, single commit, then `after_commit` runs `join_work()` and publishes:
```python
join_work = await room_service.join_write_step(db, chat_id=chat_id, user=user)
await room_invitation_repository.remove(db, id=(chat_id, user_id))
await db.commit()
...
async def after_commit() -> None:
    await join_work()
    publish_deleted(user_id, chat_id)
await run_after_commit(after_commit)
```
Write-step shape to copy for accept (dialog get-or-create) from `room.py` 84-113: create `chat_members` via `chat_member_repository.create(db, obj_in={"chat_id", "user_id", "role": "member", "last_read_seq": await chat_repository.last_seq(...)})` and in `after_commit` call `hub.subscribe_user(user_id, f"chat:{chat_id}")`, then publish. Presence status for `friendship.created.partner.status` comes from `presence.status(user_id)` (`realtime/presence.py` line 61) or `presence.published.get(...)` (room.py line 106).

Notes:
- First statement of every pair-mutating step (send, accept, remove, ban) is `lock_pair` (RESEARCH Pattern 2). `invite` already uses `room_repository.get_for_update` the same way.
- Refusal order, texts and status codes: D-05, D-29, D-34; follow RESEARCH Pattern 3 (lines 390-431). 422 for self cases is raised in the endpoint before the service (rule file Errors table).
- A ban's after-commit work publishes `invitation.deleted` via `publish_deleted` (room_invitation.py lines 23-24; import it, do not duplicate), `friendship.deleted` to both, `user_ban.created` to the banner only, no event to the banned user (D-30).
- Removing access also updates the hub after commit in the same service function (rule file Auth). Dialog subscription is not revoked on freeze (D-26 keeps both subscribed); no `revoke_membership`.
- Logging: after-commit failures are swallowed by `run_after_commit` (hub.py lines 158-162).

### `backend/app/api/v1/endpoints/friend_requests.py`, `friendships.py`, `user_bans.py` (controller)

**Analog:** `endpoints/invitations.py` (lines 1-37), route-thin: `RowId` path type, `Depends(get_db)`, `Depends(current_user)`, `response_model`, `status_code=201` on create, `204` plus `response_model=None` on delete.
```python
@router.post("/{chat_id}/accept", response_model=RoomSchema, status_code=201)
async def accept_invitation(chat_id: RowId, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    return await room_invitation_service.accept(db, chat_id=chat_id, user=user)

@router.delete("/{chat_id}", status_code=204, response_model=None)
async def decline_invitation(...):
    await room_invitation_service.decline(db, chat_id=chat_id, user=user)
```
Register in `api/v1/api.py` (alphabetical imports lines 3-13, one `include_router(..., prefix=..., tags=[...])` per line, lines 16-24); prefix set only there. Cross-field 422 ("You cannot add yourself", "You cannot ban yourself") raised in the endpoint before the service.

### `backend/app/policy.py` (modify)

**Analog:** itself. Today `can_post` equals `can_read_chat` (lines 12-17), all decisions are small async functions taking keyword-only args and calling repositories:
```python
async def can_post(db, *, user_id: int, chat_id: int) -> bool:
    return await can_read_chat(db, user_id=user_id, chat_id=chat_id)

async def room_ban_refusal(db, *, chat_id: int, user_id: int) -> str | None:
    if await banned_room_ids(db, user_id=user_id, chat_ids=[chat_id]):
        return "You are banned from this room"
    return None
```
Add: `messaging_allowed(a, b)` (friends and no ban either direction; single and batched), dm-aware `can_post` (room chat unchanged; dm requires the predicate), `friend_request_refusal`, extend `invite_refusal` / invite accept with the one-direction S-38 rule (D-29). `can_edit_message`/`can_delete_message` already route through `can_post` (lines 20-31), so a dm-aware `can_post` freezes edit/delete/upload (`services/message.py` 25/97/141, `services/attachment.py` 103) with no per-site change. `can_delete_message` falls through to `is_room_admin`, which is false for dm members (role `member` only); verify (K021). Policy only reads through repositories, never writes. Extend `tests/test_policy.py`.

### `backend/app/services/presence.py` / `realtime/presence.py` (modify, D-31)

**Analog:** `services/presence.py` lines 10-20: viewer topics are `user:{id}` plus `chat:{id}` for each `policy.readable_chat_ids`; `policy.can_see_presence` is a pure set-intersection (`policy.py` line 78). A frozen dm topic must be excluded from both `viewer_topics` and `subject_topics` (subjects come from `presence.topics_of`, `realtime/presence.py` 73-77, connection topics). `readable_chat_ids` also feeds ws subscription (`ws.py` line 54), which must keep frozen dms, so add a separate presence-audience id function in policy rather than changing `readable_chat_ids`. Presence for dm friends needs `presence.changed` still delivered through the shared `chat:{id}` topic while friends; on freeze consider republish rules per RESEARCH Pattern 7 (lines 476-479).

### `backend/app/realtime/ws.py` (modify)

**Analog:** lines 92-116. Typing already calls `policy.can_post` and `continue`s silently when false (D-25 satisfied once `can_post` is dm-aware); keep the `except SQLAlchemyError` guard. No new client frame types.

### `backend/tests/test_api/test_friend_requests.py`, `test_friendships.py`, `test_user_bans.py` (test)

**Analog:** `tests/test_api/test_room_invitations.py`. Helpers and fixtures to reuse (lines 1-60): `open_socket`, `next_event`, `send`, `ws_connect`, `signed_in_client`, `bob_client`, `carol_client`, `user`/`bob`/`carol`, and `assert_nothing_pending` (lines 38-41), which proves a socket received nothing (use for D-30 "banned user hears nothing"). Style: real SQL via `db` fixture, per-URL helper functions, `async def test_...` names that state behavior. Also cover the pair-lock race (accept vs ban) per K020, and `EXPLAIN` check of the chat-list query (K029).

### `frontend/src/ws/events.ts` (modify)

**Analog:** itself, lines 83-95. Cache patches use `queryClient.setQueryData<T[]>(key, old => old && [...old.filter(...), item])` for created and `old?.filter(...)` for deleted; removal events carry ids only and read from cache:
```ts
case "invitation.created": {
  const { invitation } = event;
  queryClient.setQueryData<Invitation[]>(["invitations"],
    (old) => old && [...old.filter((item) => item.chat_id !== invitation.chat_id), invitation]);
  break;
}
case "invitation.deleted":
  queryClient.setQueryData<Invitation[]>(["invitations"], (old) =>
    old?.filter((item) => item.chat_id !== event.invitation.chat_id));
  break;
```
Add cases for the six events (`["friend-requests"]`, `["user-bans"]`, `["chat-list"]` patch for friendship). `friendship.created` patches the chat-list row (partner with status, `can_post: true`) and seeds `usePresenceStore.getState().apply(...)`; `friendship.deleted` flips the row's `can_post` to false. D-26 live freeze: when `useChatStore.getState().openChatId` equals the chat id, clear draft/edit state (see `membership.revoked` branch lines 63-82 for the `useChatStore.getState()` pattern). Also add a `useMe`-style "Contacts (N)" source: the incoming requests query must load at app start like `useInvitations` (RESEARCH Pitfall 11). Tests: `ws/events.test.ts`.

### `frontend/src/contacts/*.ts` hooks

**Analog:** `chats/useInvitations.ts` (lines 1-15), verbatim shape:
```ts
export function useInvitations() {
  return useQuery({
    queryKey: ["invitations"],
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
    queryFn: async () => {
      const { data, error } = await client.GET("/api/v1/invitations/");
      if (error) throw error;
      return data;
    },
  });
}
```
Infinite staleTime because WS events keep the cache live. Friends derive from `useChats()` dm rows, no separate friends query (RESEARCH Pattern 8). Mutations: copy `rooms/moderation.ts` `useRoleChange` (lines 15-30, `useMutation` + `if (error) throw error`) and `BannedUsersTab.tsx` unban (lines 26-34).

### `frontend/src/pages/ContactsPage.tsx`

**Analogs:** `rooms/InviteForm.tsx` (add-friend and ban-by-username forms) and `rooms/BannedUsersTab.tsx` (list rows, empty line, Unban button, `DATE_TIME` formatter). Form excerpt (InviteForm.tsx lines 9-47): `useMutation` with `client.POST(...)`, `onSubmit` with `event.preventDefault()`, input `maxLength={32}` with `.toLowerCase()`, `errorMessage(invite.error)` in `text-red-600`, success line, `rounded-sm bg-accent px-3 py-1 text-white disabled:opacity-50` button. Lists are unpaged (D-08), so use simple `<ul>`, not `useInfiniteQuery`. Presence marker: `components/PresenceMarker.tsx` (`<PresenceMarker name status />`). Confirmations: `components/ConfirmDialog.tsx` (props `open, onOpenChange, title, description, action, onConfirm, pending, error, trigger`), titles and text from D-35; reset the mutation in `onOpenChange` like `LeaveRoom` (RightPanel.tsx lines 38-58). Replace `<PlaceholderPage text="No contacts yet" />` at `App.tsx` line 50. Test analogs: `pages/SessionsPage.test.tsx`, `rooms/ManageRoomDialog.test.tsx` (uses `test-utils.tsx`).

### `frontend/src/components/SendFriendRequestDialog.tsx` and `MemberMenu.tsx`

**Analog:** `RightPanel.tsx` `InviteUser` (lines 62-85) for the Radix `Dialog` skeleton (`Dialog.Portal/Overlay/Content aria-describedby={undefined}`, Title, `Dialog.Close aria-label="Close"`) wrapping an `InviteForm`-shaped form with an extra optional message textarea. Radix `DropdownMenu` has no existing usage in the repo (`radix-ui` umbrella package is already imported as `import { Dialog } from "radix-ui"`, so `import { DropdownMenu } from "radix-ui"`); follow RESEARCH Pattern 10 (lines 498-518) and Pitfall 10 (tests must open the menu). Sidebar CONTACTS "⋯" menu (D-14) uses the same component.

### `frontend/src/components/Sidebar.tsx` (modify)

**Analog:** itself. Replace lines 82-83 (`<h2>CONTACTS</h2><p>No contacts yet</p>`) with CONTACTS and PAST DIALOGS groups. Reuse `RoomLink` shape (lines 16-26: `NavLink` to `/chats/${chat.chat_id}`, `chat.unread_count > 0 && \` (${formatCount(...)})\``), `needle` filter (lines 40-42), and `sortedRooms` in `chats/useChats.ts` lines 14-21 (add `sortedDialogs` there; it filters `kind === "room"`, which stays valid but `chat.room` becomes nullable so `Sidebar.tsx` lines 33 and 42 and `RightPanel.tsx` line 89 need null-safe updates). Presence glyph without suffix is a new variant of `PresenceMarker.tsx` (it always prints the suffix, lines 14-17).

### `frontend/src/components/RightPanel.tsx`, `ChatPage.tsx`, `Composer.tsx`, `MessageRow.tsx`, `MessageActionsMenu.tsx` (modify)

**Analog:** themselves. `RightPanel` uses `useMembers(chatId)`, `usePresenceStore`, `PresenceMarker`, Virtuoso list (lines 87-148); add a dm branch (header "Members (2)", no Room info/Manage/Invite/Leave) and wrap member rows in `MemberMenu` for room chats (own row plain). `ChatPage.tsx` line 49 reads viewer role via `useMembers`; line 272 renders `Composer`: swap for the read-only line when `chat.can_post === false` (D-24); hide the `MessageActionsMenu` "⋯" button when no item remains.

### `frontend/src/components/AppLayout.tsx` (modify)

**Analog:** itself. Line 20 `useInvitations()` and line 68 render `Private Rooms{invitations?.length ? \` (${invitations.length})\` : ""}`; copy exactly for `<Link to="/contacts">Contacts{incoming.length ? \` (${incoming.length})\` : ""}</Link>` at line 70.

## Shared Patterns

### Two-part write step plus route wrapper (D-40)
**Source:** `services/room.py` lines 36-82 (`create_write_step` returns `(Room, AfterCommit)`; `create_room` runs it in `try`, commits once, rolls back and maps `IntegrityError`, then `await run_after_commit(after_commit)`). `AfterCommit` and `run_after_commit` are imported from `app.realtime.hub` (hub.py lines 158-162). **Apply to:** friend request create/accept, remove friend, ban.

### IntegrityError to 409 by constraint name
**Source:** `services/room_invitation.py` lines 53-62. **Apply to:** all duplicate pending request / duplicate ban / existing friendship inserts. Read ORM attributes into locals before the `rollback()` (lines 31, 39-40).

### Username lookup and error text
**Source:** `services/user.py` lines 11-15 (`user_service.get_by_username` raises 404 `No user named "x"`). **Apply to:** add-friend and ban-by-username routes (D-05, D-34); no lookup endpoint.

### Hub publish topics
**Source:** `realtime/hub.py` lines 55-105: `hub.publish(f"user:{id}", Event(...))`, `hub.subscribe_user(user_id, f"chat:{chat_id}")`, `hub.publish_union(topics, event)`. **Apply to:** every D-38 event (all on `user:{id}`), dialog subscribe on accept.

### Policy owns every access decision
**Source:** `policy.py` (all of it) and rule file Auth section. **Apply to:** every service, ws typing, attachment download/upload; no inline friend or ban checks.

### Frontend error and mutation conventions
**Source:** `api/errors.ts` `errorMessage`, `api/client.ts` `client.GET/POST/DELETE` with `{ data, error }` and `if (error) throw error;` (InviteForm.tsx lines 11-15). Styling tokens: `border-line`, `bg-panel`, `bg-accent`, `text-red-600`. **Apply to:** all new hooks and components.

### Tests
**Source:** `tests/test_api/test_room_invitations.py` (lines 1-60), `tests/conftest.py` fixtures, `frontend/src/test-utils.tsx`. Backend tests run on real Postgres via the savepoint `db` fixture; frontend tests use vitest + Testing Library.

## No Analog Found

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `backend/app/repositories/friendship.py` `lock_pair()` | repository | CRUD | No advisory lock exists yet; use RESEARCH Pattern 2 (bound `text()` call, A10) |
| LATERAL partner lookup in `chat_member.py` | repository | request-response | Only the capped-unread lateral (lines 15-28) exists; copy its `.lateral()` construction style, query text from RESEARCH Pattern 5 |
| `frontend/src/components/MemberMenu.tsx` (Radix DropdownMenu) | component | request-response | No DropdownMenu in the repo; use RESEARCH Pattern 10 |
| `services/room_moderation.py` equivalent for ban | service | CRUD | Not read in this pass; planner should read it before writing `user_ban` service (it holds room ban, remove and hub revoke patterns) |

## Metadata

**Analog search scope:** `backend/app/**`, `backend/migrations/versions`, `backend/tests/test_api`, `frontend/src/**`
**Files read:** about 40 (full or targeted)
**Pattern extraction date:** 2026-11-29
