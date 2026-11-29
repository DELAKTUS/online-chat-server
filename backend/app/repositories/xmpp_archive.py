from collections.abc import Sequence
from typing import Any

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

FEDERATION_TRAFFIC = text("""
WITH remote AS (
    SELECT split_part(bare_peer, '@', 2) AS domain,
           strpos(xml, ' from=''' || bare_peer) > 0 AS incoming,
           "timestamp" AS ts
    FROM archive
    WHERE kind = 'chat'
      AND split_part(bare_peer, '@', 2) NOT IN ('', :vhost)
      AND split_part(bare_peer, '@', 2) NOT LIKE '%.' || :vhost
)
SELECT domain,
       count(*) FILTER (WHERE incoming) AS in_all_time,
       count(*) FILTER (WHERE NOT incoming) AS out_all_time,
       count(*) FILTER (
           WHERE incoming AND ts >= (extract(epoch FROM now()) - 3600) * 1000000
       ) AS in_last_hour,
       count(*) FILTER (
           WHERE NOT incoming AND ts >= (extract(epoch FROM now()) - 3600) * 1000000
       ) AS out_last_hour,
       count(*) FILTER (
           WHERE incoming AND ts >= (extract(epoch FROM now()) - 300) * 1000000
       ) AS in_last_5_minutes,
       count(*) FILTER (
           WHERE NOT incoming AND ts >= (extract(epoch FROM now()) - 300) * 1000000
       ) AS out_last_5_minutes
FROM remote
GROUP BY domain
ORDER BY domain
""")


class XmppArchiveRepository:
    async def traffic_by_domain(self, db: AsyncSession, *, vhost: str) -> Sequence[Row[Any]]:
        return (await db.execute(FEDERATION_TRAFFIC, {"vhost": vhost})).all()


xmpp_archive_repository = XmppArchiveRepository()
