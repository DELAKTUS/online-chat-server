from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import CheckConstraint, create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.db.base import Base

BACKEND_DIR = Path(__file__).parents[1]


def test_migrations_match_models(database_url, monkeypatch):
    admin = create_engine(database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text("CREATE DATABASE migration_check"))
    admin.dispose()

    target = make_url(database_url).set(database="migration_check")
    url = target.render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))

    command.upgrade(cfg, "head")
    command.check(cfg)

    engine = create_engine(url)
    inspector = inspect(engine)
    for table in Base.metadata.tables.values():
        migrated = {c["name"] for c in inspector.get_check_constraints(table.name)}
        modelled = {c.name for c in table.constraints if isinstance(c, CheckConstraint)}
        assert migrated == modelled, table.name
    engine.dispose()
