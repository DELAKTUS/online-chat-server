import asyncio
import sys
import uuid
from typing import Any

from sqlalchemy import event, text

from app.db.base import SessionLocal, engine
from app.repositories.attachment import attachment_repository
from app.repositories.chat_member import chat_member_repository
from app.repositories.friend_request import friend_request_repository
from app.repositories.friendship import friendship_repository
from app.repositories.message import message_repository
from app.repositories.room import room_repository
from app.repositories.room_ban import room_ban_repository
from app.repositories.room_invitation import room_invitation_repository
from app.repositories.user_ban import user_ban_repository

USERS, ROOMS, BIG_MEMBERS, BIG_MESSAGES, PAGE, JOINED = 5000, 2000, 1000, 10500, 50, 10
BIG_BANS, PROBE_INVITATIONS = 300, 40
RING, RING_DIALOGS, PROBE_DIALOGS = 300, 25, 50
RING_KINDS = ["friend"] * 16 + ["ban", "request", "request", "none"]
PROBE_KINDS = ["friend"] * 40 + ["ban"] * 2 + ["request"] * 4 + ["none"] * 4
UNSENT, KEYS, SECONDARY_MESSAGES = 200, 1000, 3
TOUCHED = (
    "usernames",
    "users",
    "chats",
    "chat_members",
    "rooms",
    "room_bans",
    "room_invitations",
    "messages",
    "attachments",
    "friend_requests",
    "friendships",
    "user_bans",
    "dm_pairs",
)
ANALYZE = "ANALYZE " + ", ".join(TOUCHED)
LARGE_TABLES = {"messages", "attachments", "chat_members"}
JOINS = {"Nested Loop", "Hash Join", "Merge Join"}
INSERT_INVITATIONS = text(
    "INSERT INTO room_invitations (chat_id, invitee_id, inviter_id) "
    "SELECT c, :probe, :inviter FROM unnest(CAST(:chats AS int[])) AS c"
)
DIALOG_ROWS = (
    "FROM unnest(CAST(:chat_ids AS int[]), CAST(:lows AS int[]), CAST(:highs AS int[]), "
    "CAST(:kinds AS text[]), CAST(:flips AS bool[])) AS t(c, low, high, kind, flip)"
)


async def seed(db) -> tuple[int, list[int], list[int], int]:
    await db.execute(
        text(
            "INSERT INTO usernames (username) SELECT 'xplan' || n FROM generate_series(1, :n) AS n"
        ),
        {"n": USERS},
    )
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
            "INSERT INTO room_bans (chat_id, user_id, banned_by) "
            "SELECT :chat_id, u, :owner FROM unnest(CAST(:banned AS int[])) AS u"
        ),
        {
            "chat_id": big,
            "owner": user_ids[0],
            "banned": user_ids[BIG_MEMBERS : BIG_MEMBERS + BIG_BANS],
        },
    )
    await db.execute(INSERT_INVITATIONS, invitations(probe, user_ids, chat_ids))
    await seed_dialogs(db, probe, user_ids)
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
    await db.execute(text(ANALYZE))
    return probe, chat_ids, user_ids, big


def invitations(probe: int, user_ids: list[int], chat_ids: list[int]) -> dict[str, Any]:
    return {
        "probe": probe,
        "inviter": user_ids[0],
        "chats": chat_ids[100 : 100 + PROBE_INVITATIONS],
    }


async def seed_dialogs(db, probe: int, user_ids: list[int]) -> None:
    pairs = [
        *(
            (user_ids[i], user_ids[(i + k) % RING])
            for i in range(RING)
            for k in range(1, RING_DIALOGS + 1)
        ),
        *((probe, user_ids[RING + j]) for j in range(PROBE_DIALOGS)),
    ]
    kinds = [*RING_KINDS * (RING * RING_DIALOGS // len(RING_KINDS)), *PROBE_KINDS]
    chat_ids = list(
        await db.scalars(
            text("INSERT INTO chats (kind) SELECT 'dm' FROM generate_series(1, :n) RETURNING id"),
            {"n": len(pairs)},
        )
    )
    dialogs = {
        "chat_ids": chat_ids,
        "lows": [min(pair) for pair in pairs],
        "highs": [max(pair) for pair in pairs],
        "kinds": kinds,
        "flips": [(n + n // 20) % 2 == 1 for n in range(len(pairs))],
    }
    for statement in (
        "INSERT INTO chat_members (chat_id, user_id, role) "
        "SELECT c, u, 'member' " + DIALOG_ROWS + ", LATERAL (VALUES (low), (high)) AS m(u)",
        "INSERT INTO dm_pairs (user_low, user_high, chat_id) SELECT low, high, c " + DIALOG_ROWS,
        "INSERT INTO friendships (user_low, user_high) SELECT low, high "
        + DIALOG_ROWS
        + " WHERE kind = 'friend'",
        "INSERT INTO user_bans (banner_id, banned_id) "
        "SELECT CASE WHEN flip THEN high ELSE low END, CASE WHEN flip THEN low ELSE high END "
        + DIALOG_ROWS
        + " WHERE kind = 'ban'",
        "INSERT INTO friend_requests (sender_id, recipient_id, text) "
        "SELECT CASE WHEN flip THEN high ELSE low END, CASE WHEN flip THEN low ELSE high END, 'hi' "
        + DIALOG_ROWS
        + " WHERE kind = 'request'",
    ):
        await db.execute(text(statement), dialogs)
    await db.execute(
        text("INSERT INTO user_bans (banner_id, banned_id) VALUES (:probe, :banned)"),
        {"probe": probe, "banned": user_ids[0]},
    )
    await db.execute(text(ANALYZE))


async def seed_secondary_rooms(db, chat_ids: list[int], user_ids: list[int]) -> None:
    secondary = {"chat_ids": chat_ids[1:], "owner_ids": user_ids[1:ROOMS], "n": SECONDARY_MESSAGES}
    await db.execute(
        text(
            "INSERT INTO messages (chat_id, seq, author_id, text, client_msg_id) "
            "SELECT c, n, u, 'secondary ' || n, gen_random_uuid() "
            "FROM unnest(CAST(:chat_ids AS int[]), CAST(:owner_ids AS int[])) AS t(c, u) "
            "CROSS JOIN generate_series(1, :n) AS n"
        ),
        secondary,
    )
    await db.execute(
        text(
            "INSERT INTO attachments "
            "(chat_id, uploader_id, message_seq, storage_key, original_name, size, mime, sent_at) "
            "SELECT chat_id, author_id, seq, gen_random_uuid(), 'file-' || seq || '.bin', 1024, "
            "'application/octet-stream', now() "
            "FROM messages WHERE chat_id = ANY(CAST(:chat_ids AS int[]))"
        ),
        {"chat_ids": chat_ids[1:]},
    )
    await db.execute(
        text("UPDATE chats SET last_seq = :n WHERE id = ANY(CAST(:chat_ids AS int[]))"),
        {"n": SECONDARY_MESSAGES, "chat_ids": chat_ids[1:]},
    )
    await db.execute(text(ANALYZE))


async def reset_dead_tuples() -> None:
    # Rolled-back seeds leave dead tuples that skew estimates; only plain VACUUM resets n_dead_tup.
    await engine.dispose()
    async with engine.connect() as conn:
        conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
        for table in TOUCHED:
            await conn.execute(text(f"VACUUM FULL {table}"))
            await conn.execute(text(f"VACUUM {table}"))
        await conn.execute(text("SELECT pg_stat_force_next_flush()"))
        dead = (
            await conn.execute(
                text(
                    "SELECT relname, n_dead_tup FROM pg_stat_user_tables "
                    "WHERE schemaname = 'public' AND relname = ANY(CAST(:tables AS text[])) "
                    "AND n_dead_tup > 0"
                ),
                {"tables": list(TOUCHED)},
            )
        ).all()
    if dead:
        raise SystemExit(f"dead tuples remain after VACUUM FULL: {dead}")
    print(f"dead tuples: 0 in {', '.join(TOUCHED)}")


def render(node: dict[str, Any], depth: int = 0) -> list[str]:
    index = f" using {node['Index Name']}" if "Index Name" in node else ""
    relation = f" on {node['Relation Name']}" if "Relation Name" in node else ""
    batches = f" batches={node['Hash Batches']}" if "Hash Batches" in node else ""
    line = (
        f"{'  ' * depth}{node['Node Type']}{index}{relation} (estimated rows={node['Plan Rows']} "
        f"actual rows={node['Actual Rows']} loops={node['Actual Loops']}{batches})"
    )
    return [line, *(row for child in node.get("Plans", []) for row in render(child, depth + 1))]


def violations(node: dict[str, Any], path: str = "", truncated: bool = False) -> list[str]:
    name = f"{path}/{node['Node Type']}" + (
        f" on {node['Relation Name']}" if "Relation Name" in node else ""
    )
    found = []
    if "Seq Scan" in node["Node Type"] and node.get("Relation Name") in LARGE_TABLES:
        found.append(f"{name}: sequential scan of a large table")
    if node.get("Hash Batches", 1) > 1:
        found.append(f"{name}: hash spilled into {node['Hash Batches']} batches")
    if node.get("Temp Written Blocks", 0) > 0:
        found.append(f"{name}: {node['Temp Written Blocks']} temporary blocks written")
    children = node.get("Plans", [])
    if node["Node Type"] in JOINS and not truncated:
        for child in children:
            estimated, actual = child["Plan Rows"], child["Actual Rows"]
            if child["Actual Loops"] == 0:
                continue
            overestimated = estimated > 1 if actual == 0 else estimated > actual * 10
            underestimated = actual > 0 and estimated < actual / 10
            # A merge join stops reading an input once the other is exhausted, so fewer rows
            # than estimated is not a misestimate there.
            if underestimated or overestimated and node["Node Type"] != "Merge Join":
                found.append(
                    f"{name}/{child['Node Type']}: join input estimated {estimated} rows, "
                    f"actual {actual}"
                )
    capped = node["Node Type"] == "Limit" and node["Actual Rows"] >= node["Plan Rows"]
    for child in children:
        found += violations(child, name, truncated or capped)
    return found


async def unindexed_foreign_keys(db) -> list[str]:
    rows = await db.execute(
        text(
            "SELECT c.conrelid::regclass::text, c.conname, a.attname "
            "FROM pg_constraint c "
            "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
            "WHERE c.contype = 'f' AND c.confrelid IN ('users'::regclass, 'chats'::regclass) "
            "AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid "
            "AND i.indkey[0] = c.conkey[1] AND i.indpred IS NULL) "
            "ORDER BY 1, 2"
        )
    )
    return [f"{table}.{column} ({name})" for table, name, column in rows]


async def explain_user_delete(db, probe: int, big: int) -> None:
    await db.execute(
        text("UPDATE messages SET author_id = :probe WHERE chat_id = :chat_id AND seq % 10 = 3"),
        {"probe": probe, "chat_id": big},
    )
    await db.execute(
        text(
            "UPDATE attachments SET uploader_id = :probe "
            "WHERE chat_id = :chat_id AND message_seq % 10 = 3"
        ),
        {"probe": probe, "chat_id": big},
    )
    await db.execute(text(ANALYZE))
    connection = await db.connection()
    plan = await connection.exec_driver_sql(
        "EXPLAIN (ANALYZE, BUFFERS) DELETE FROM users WHERE id = %(id)s", {"id": probe}
    )
    print("=== DELETE of a user who authored messages and uploaded attachments")
    print("\n".join(line for (line,) in plan))
    print()


async def run(workload: str, mixed: bool) -> bool:
    captured: list[tuple[str, str, Any]] = []
    current: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        if current:
            captured.append((current[0], statement, parameters))

    failed = False
    await reset_dead_tuples()
    async with SessionLocal() as db:
        try:
            cost = await db.scalar(text("SHOW random_page_cost"))
            print(f"##### workload: {workload}, random_page_cost={cost}")
            if cost != "4":
                raise SystemExit(f"random_page_cost is {cost}, expected the Compose default 4")
            probe, chat_ids, user_ids, big = await seed(db)
            if mixed:
                await seed_secondary_rooms(db, chat_ids, user_ids)
            page_ids = chat_ids[:PAGE]
            sent_keys = await db.scalars(
                text("SELECT storage_key FROM attachments WHERE sent_at IS NOT NULL LIMIT :n"),
                {"n": KEYS // 2},
            )
            keys = [*sent_keys, *(uuid.uuid4() for _ in range(KEYS // 2))]
            unsent_id = await db.scalar(
                text("SELECT id FROM attachments WHERE sent_at IS NULL LIMIT 1")
            )
            friend, banned, requested = (user_ids[RING + j] for j in (0, 40, 42))
            dialog_id = await db.scalar(
                text(
                    "SELECT chat_id FROM dm_pairs WHERE user_low = :friend AND user_high = :probe"
                ),
                {"friend": friend, "probe": probe},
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
                "ban list page of the 1,000-member room": lambda: room_ban_repository.list_by_room(
                    db, chat_id=big, skip=0, limit=PAGE
                ),
                "ban count of the 1,000-member room": lambda: room_ban_repository.count_by_room(
                    db, chat_id=big
                ),
                "pending invitations of a user": lambda: (
                    room_invitation_repository.list_for_invitee(db, invitee_id=probe)
                ),
                "owned rooms summary of the big room's owner": lambda: (
                    room_repository.owned_summary(db, owner_id=user_ids[0])
                ),
                "member ids of the 1,000-member room": lambda: chat_member_repository.user_ids(
                    db, chat_id=big
                ),
                "room role of a member": lambda: chat_member_repository.room_role(
                    db, chat_id=big, user_id=probe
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
                "frozen dialogs of a member": lambda: chat_member_repository.frozen_dialog_ids(
                    db, user_id=probe
                ),
                "dialog partner": lambda: chat_member_repository.partner_id(
                    db, chat_id=dialog_id, user_id=probe
                ),
                "messaging allowed of a pair": lambda: friendship_repository.messaging_allowed(
                    db, user_a=probe, user_b=friend
                ),
                "friendship of a pair": lambda: friendship_repository.exists_pair(
                    db, user_a=probe, user_b=friend
                ),
                "ban either way of a pair": lambda: user_ban_repository.exists_between(
                    db, user_a=probe, user_b=banned
                ),
                "pending request of a pair": lambda: friend_request_repository.get_pair(
                    db, user_a=probe, user_b=requested
                ),
                "friend requests of a user": lambda: friend_request_repository.list_for_user(
                    db, user_id=probe
                ),
                "user bans of a user": lambda: user_ban_repository.list_for_banner(
                    db, banner_id=probe
                ),
                "invitations from a banned user": lambda: (
                    room_invitation_repository.delete_from_inviter(
                        db, inviter_id=user_ids[0], invitee_id=probe
                    )
                ),
            }
            event.listen(engine.sync_engine, "before_cursor_execute", capture)
            for label, call in calls.items():
                current[:] = [label]
                await call()
            current.clear()
            event.remove(engine.sync_engine, "before_cursor_execute", capture)

            missing = await unindexed_foreign_keys(db)
            for foreign_key in missing:
                failed = True
                print(f"FAIL {workload} / foreign key without an index: {foreign_key}")
            print(f"{workload}: {len(missing)} foreign keys into users and chats without an index")
            await db.execute(
                text(
                    "UPDATE chat_members SET last_read_seq = 0 "
                    "WHERE chat_id = :chat_id AND user_id = :user_id"
                ),
                {"chat_id": big, "user_id": probe},
            )
            await db.execute(INSERT_INVITATIONS, invitations(probe, user_ids, chat_ids))
            connection = await db.connection()
            orphan = [c for c in captured if c[0] == "orphan key lookup"]
            print(f"orphan key lookup: {len(orphan)} statements for {len(keys)} keys")
            for label, statement, parameters in captured:
                rows = await connection.exec_driver_sql(
                    "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement, parameters
                )
                plan = rows.scalar_one()[0]["Plan"]
                print(f"=== {workload} / {label}\nSQL: {statement}\nPARAMETERS: {parameters}")
                print("\n".join(render(plan)))
                for problem in violations(plan):
                    failed = True
                    print(f"FAIL {workload} / {label}: {problem}")
                print()
            print(f"{workload}: {len(captured)} statements explained")
            await explain_user_delete(db, probe, big)
        finally:
            await db.rollback()
    return not failed


async def main() -> None:
    results = [await run("concentrated", mixed=False), await run("mixed", mixed=True)]
    if not all(results):
        sys.exit(1)
    print("EXPLAIN OK")


asyncio.run(main())
