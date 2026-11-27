from alembic import context
from sqlalchemy import create_engine

import app.models.models
from app.core.config import settings
from app.db.base import Base

target_metadata = Base.metadata

if context.is_offline_mode():
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(settings.DATABASE_URL).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
