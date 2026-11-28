import asyncio
import re
import sys
import uuid
from typing import Any

from sqlalchemy import event, text

from app.db.base import SessionLocal, engine
from app.repositories.attachment import attachment_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.message import message_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository

USERS, ROOMS, BIG_MEMBERS, BIG_MESSAGES, PAGE, JOINED = 5000, 2000, 1000, 10500, 50, 10
UNSENT, KEYS = 200, 1000
FORBIDDEN = (
    "Seq Scan on messages",
    "Seq Scan on chat_members",
    "Seq Scan on attachments",
    "temp written",
)


async def seed(db) -> tuple[int, list[int], list[int], int]:
    user_ids = sorted(
        await db.scalars(
            text(
                "INSERT INTO users (email, username, password_hash) "
                "SELECT 'xplan' || n || '@seed.test', 'xplan' || n, 'x' "
                "FROM generate_series(1, :n) AS n RETURNING id"
            ),
            {"n": USERS},
        )
    )
    chat_ids = sorted(
        await db.scalars(
            text("INSERT INTO chats (kind) SELECT 'room' FROM generate_series(1, :n) RETURNING id"),
            {"n": ROOMS},
        )
    )
    owners = {"chat_ids": chat_ids, "owner_ids": user_ids[:ROOMS]}
    await db.execute(
        text(
            "INSERT INTO chat_members (chat_id, user_id, role) "
            "SELECT c, u, 'admin' FROM unnest(CAST(:chat_ids AS int[]), CAST(:owner_ids AS int[])) "
            "AS t(c, u)"
        ),
        owners,
    )
    await db.execute(
        text(
            "INSERT INTO rooms (chat_id, name, description, visibility, owner_id) "
            "SELECT c, 'xplan-room-' || i, 'seed room ' || i, 'public', u "
            "FROM unnest(CAST(:chat_ids AS int[]), CAST(:owner_ids AS int[])) "
            "WITH ORDINALITY AS t(c, u, i)"
        ),
        owners,
    )
    probe = user_ids[ROOMS]
    big = chat_ids[0]
    memberships = [
        (chat_ids[0], user_ids[:BIG_MEMBERS]),
        *((chat_id, [probe]) for chat_id in chat_ids[:PAGE]),
    ]
    for chat_id, members in memberships:
        await db.execute(
            text(
                "INSERT INTO chat_members (chat_id, user_id, role) "
                "SELECT :chat_id, u, 'member' FROM unnest(CAST(:members AS int[])) AS u "
                "ON CONFLICT DO NOTHING"
            ),
            {"chat_id": chat_id, "members": members},
        )
    await db.execute(
        text(
            "INSERT INTO chat_members (chat_id, user_id, role) "
            "SELECT (CAST(:chat_ids AS int[]))[1 + (u * k * 37 + k) % :rooms], "
            "(CAST(:user_ids AS int[]))[u], 'member' "
            "FROM generate_series(1, :users) AS u CROSS JOIN generate_series(1, :joined) AS k "
            "ON CONFLICT DO NOTHING"
        ),
        {
            "chat_ids": chat_ids,
            "user_ids": user_ids,
            "rooms": ROOMS,
            "users": USERS,
            "joined": JOINED,
        },
    )
    await db.execute(
        text(
            "INSERT INTO messages (chat_id, seq, author_id, text, client_msg_id, reply_to_seq) "
            "SELECT :chat_id, n, (CAST(:authors AS int[]))[1 + n % :members], 'message ' || n, "
            "gen_random_uuid(), CASE WHEN n > 25 AND n % 10 = 0 THEN n - 25 END "
            "FROM generate_series(1, :total) AS n"
        ),
        {
            "chat_id": big,
            "authors": user_ids[:BIG_MEMBERS],
            "members": BIG_MEMBERS,
            "total": BIG_MESSAGES,
        },
    )
    await db.execute(
        text("DELETE FROM messages WHERE chat_id = :chat_id AND seq % 500 = 0"), {"chat_id": big}
    )
    await db.execute(
        text("UPDATE chats SET last_seq = :total WHERE id = :chat_id"),
        {"total": BIG_MESSAGES, "chat_id": big},
    )
    await db.execute(
        text(
            "INSERT INTO room_bans (chat_id, user_id) "
            "SELECT c, :probe FROM unnest(CAST(:chats AS int[])) AS c"
        ),
        {"probe": probe, "chats": chat_ids[1:4] + chat_ids[PAGE : PAGE + 10]},
    )
    await db.execute(
        text(
            "INSERT INTO attachments "
            "(chat_id, uploader_id, message_seq, storage_key, original_name, size, mime, sent_at) "
            "SELECT chat_id, author_id, seq, gen_random_uuid(), 'file-' || seq || '.bin', 1024, "
            "'application/octet-stream', now() "
            "FROM messages WHERE chat_id = :chat_id AND seq % 10 <> 0"
        ),
        {"chat_id": big},
    )
    await db.execute(
        text(
            "INSERT INTO attachments "
            "(chat_id, uploader_id, storage_key, original_name, size, mime, created_at) "
            "SELECT :chat_id, :uploader_id, gen_random_uuid(), 'unsent-' || n || '.bin', 1024, "
            "'application/octet-stream', "
            "now() - CASE WHEN n % 2 = 0 THEN interval '30 hours' ELSE interval '0' END "
            "FROM generate_series(1, :unsent) AS n"
        ),
        {"chat_id": big, "uploader_id": user_ids[0], "unsent": UNSENT},
    )
    await db.execute(text("ANALYZE"))
    return probe, chat_ids, user_ids, big


async def main() -> None:
    captured: list[tuple[str, str, Any]] = []
    current: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        if current:
            captured.append((current[0], statement, parameters))

    async with SessionLocal() as db:
        try:
            probe, chat_ids, _, big = await seed(db)
            page_ids = chat_ids[:PAGE]
            sent_keys = await db.scalars(
                text("SELECT storage_key FROM attachments WHERE sent_at IS NOT NULL LIMIT :n"),
                {"n": KEYS // 2},
            )
            keys = [*sent_keys, *(uuid.uuid4() for _ in range(KEYS // 2))]
            unsent_id = await db.scalar(
                text("SELECT id FROM attachments WHERE sent_at IS NULL LIMIT 1")
            )
            calls = {
                "members of the 1,000-member room": lambda: chat_member_repository.list_members(
                    db, chat_id=big
                ),
                "history, newest page": lambda: message_repository.get_page(
                    db, chat_id=big, before_seq=None, after_seq=None, limit=PAGE
                ),
                "history, before_seq 120": lambda: message_repository.get_page(
                    db, chat_id=big, before_seq=120, after_seq=None, limit=PAGE
                ),
                "resync, after_seq 10400": lambda: message_repository.get_page(
                    db, chat_id=big, before_seq=None, after_seq=10400, limit=PAGE
                ),
                "single message with its quote": lambda: message_repository.get_loaded(
                    db, chat_id=big, seq=10490
                ),
                "row lock of a message": lambda: message_repository.get_for_update(
                    db, chat_id=big, seq=10490
                ),
                "attachment of a message": lambda: attachment_repository.get_by_message(
                    db, chat_id=big, seq=10491
                ),
                "stale unsent uploads": lambda: attachment_repository.delete_stale_pending(
                    db, older_than_hours=24
                ),
                "orphan key lookup": lambda: attachment_repository.existing_keys(db, keys=keys),
                "upload row lock": lambda: attachment_repository.get_for_update(
                    db, attachment_id=unsent_id
                ),
                "catalog page, search": lambda: room_repository.list_public(
                    db, q="room-19", skip=0, limit=PAGE
                ),
                "catalog count, search": lambda: room_repository.count_public(db, q="room-19"),
                "catalog page, no search": lambda: room_repository.list_public(
                    db, q="", skip=0, limit=PAGE
                ),
                "catalog count, no search": lambda: room_repository.count_public(db, q=""),
                "member counts of a page": lambda: chat_member_repository.count_by_chats(
                    db, chat_ids=page_ids
                ),
                "membership of a page": lambda: chat_member_repository.member_chat_ids(
                    db, user_id=probe, chat_ids=page_ids
                ),
                "bans of a page": lambda: room_ban_repository.banned_chat_ids(
                    db, user_id=probe, chat_ids=page_ids
                ),
                "chat list of a member": lambda: chat_member_repository.list_chats_for_user(
                    db, user_id=probe
                ),
                "unread count of the 1,000-member room": lambda: (
                    chat_member_repository.count_unread(db, chat_id=big, user_id=probe)
                ),
                "read cursor update": lambda: chat_member_repository.advance_read_cursor(
                    db, chat_id=big, user_id=probe, seq=10400
                ),
                "chat ids of a member": lambda: chat_member_repository.chat_ids_for_user(
                    db, user_id=probe
                ),
            }
            event.listen(engine.sync_engine, "before_cursor_execute", capture)
            for label, call in calls.items():
                current[:] = [label]
                await call()
            current.clear()
            event.remove(engine.sync_engine, "before_cursor_execute", capture)

            connection = await db.connection()
            # SSD-grade cost: the default 4.0 prices an index probe as a disk seek
            await connection.exec_driver_sql("SET LOCAL random_page_cost = 1.1")
            failed = False
            for label, statement, parameters in captured:
                rows = await connection.exec_driver_sql(
                    "EXPLAIN (ANALYZE, BUFFERS) " + statement, parameters
                )
                plan = "\n".join(rows.scalars())
                print(f"=== {label}\n{plan}\n")
                bad = [word for word in FORBIDDEN if word in plan]
                bad += [f"Batches: {n}" for n in re.findall(r"Batches: (\d+)", plan) if int(n) > 1]
                if bad:
                    failed = True
                    print(f"FAIL {label}: {bad}")
        finally:
            await db.rollback()
    if failed:
        sys.exit(1)
    print("EXPLAIN OK")


asyncio.run(main())
