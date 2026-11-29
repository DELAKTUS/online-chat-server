from collections.abc import Mapping

from alembic import context
from sqlalchemy import create_engine

import app.models.models
from app.core.config import settings
from app.db.base import Base

target_metadata = Base.metadata


def include_name(name: str | None, type_: str, parent_names: Mapping[str, str | None]) -> bool:
    return type_ != "table" or name in target_metadata.tables


if context.is_offline_mode():
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(settings.DATABASE_URL).connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_name=include_name,
        )
        with context.begin_transaction():
            context.run_migrations()
