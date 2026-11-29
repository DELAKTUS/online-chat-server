import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.xmpp_archive import xmpp_archive_repository

VHOST = "a.chat.test"

ARCHIVE_DDL = """
CREATE TABLE archive (
    username text NOT NULL,
    "timestamp" bigint NOT NULL,
    peer text NOT NULL,
    bare_peer text NOT NULL,
    xml text NOT NULL,
    txt text NOT NULL DEFAULT '',
    id bigserial NOT NULL,
    kind text NOT NULL DEFAULT '',
    nick text NOT NULL DEFAULT '',
    origin_id text NOT NULL DEFAULT '',
    created_at timestamp NOT NULL DEFAULT now()
)
"""

INSERT_ROW = text(
    'INSERT INTO archive (username, "timestamp", peer, bare_peer, xml, kind) '
    "VALUES ('alice', :ts, :peer, :bare_peer, :xml, :kind)"
)


async def add_row(
    db: AsyncSession, *, peer: str, incoming: bool, age: float = 10, kind: str = "chat"
) -> None:
    local = "alice@a.chat.test"
    sender, receiver = (f"{peer}/desk", local) if incoming else (f"{local}/laptop", peer)
    xml = (
        f"<message xml:lang='en' to='{receiver}' from='{sender}' type='{kind}' "
        "id='m1' xmlns='jabber:client'><body>hi</body></message>"
    )
    await db.execute(
        INSERT_ROW,
        {
            "ts": int((time.time() - age) * 1_000_000),
            "peer": f"{peer}/desk",
            "bare_peer": peer,
            "xml": xml,
            "kind": kind,
        },
    )


async def traffic(db: AsyncSession) -> dict[str, tuple[int, ...]]:
    rows = await xmpp_archive_repository.traffic_by_domain(db, vhost=VHOST)
    return {
        row.domain: (
            row.in_all_time,
            row.out_all_time,
            row.in_last_hour,
            row.out_last_hour,
            row.in_last_5_minutes,
            row.out_last_5_minutes,
        )
        for row in rows
    }


async def test_counts_split_by_direction_and_window(db):
    await db.execute(text(ARCHIVE_DDL))
    for incoming in (True, False):
        for age in (10, 1000, 10000):
            await add_row(db, peer="carol@b.chat.test", incoming=incoming, age=age)

    assert await traffic(db) == {"b.chat.test": (3, 3, 2, 2, 1, 1)}


async def test_direction_follows_the_sender_not_the_row_order(db):
    await db.execute(text(ARCHIVE_DDL))
    await add_row(db, peer="carol@b.chat.test", incoming=True)
    await add_row(db, peer="carol@b.chat.test", incoming=False)
    await add_row(db, peer="carol@b.chat.test", incoming=False)

    assert await traffic(db) == {"b.chat.test": (1, 2, 1, 2, 1, 2)}


async def test_local_domains_and_group_chat_are_not_remote_traffic(db):
    await db.execute(text(ARCHIVE_DDL))
    for peer in ("bob@a.chat.test", "room-1@conference.a.chat.test", "bob@gw.a.chat.test"):
        await add_row(db, peer=peer, incoming=True)
    await add_row(db, peer="carol@b.chat.test", incoming=True, kind="groupchat")
    await add_row(db, peer="dave@c.chat.test", incoming=False)

    assert await traffic(db) == {"c.chat.test": (0, 1, 0, 1, 0, 1)}


async def test_empty_archive_has_no_rows(db):
    await db.execute(text(ARCHIVE_DDL))

    assert await traffic(db) == {}


async def test_domains_are_ordered_by_name(db):
    await db.execute(text(ARCHIVE_DDL))
    await add_row(db, peer="x@d.chat.test", incoming=True)
    await add_row(db, peer="x@b.chat.test", incoming=True)

    assert list(await traffic(db)) == ["b.chat.test", "d.chat.test"]
