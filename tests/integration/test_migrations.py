"""Integration tests for Alembic database migrations."""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def _alembic_config(database_url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def test_initial_migration_upgrade_downgrade_and_schema_drift(tmp_path, monkeypatch):
    # The test must use its isolated temporary database, not the CI test DB.\n    monkeypatch.delenv("DATABASE_URL", raising=False)\n    database_path = tmp_path / "migration_test.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    config = _alembic_config(database_url)

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert {
            "customers",
            "products",
            "orders",
            "order_items",
            "alembic_version",
        }.issubset(set(inspector.get_table_names()))

        # Ensure the migration accurately represents the current SQLAlchemy models.
        command.check(config)

        command.downgrade(config, "base")
        assert not {
            "customers",
            "products",
            "orders",
            "order_items",
        }.intersection(inspect(engine).get_table_names())

        command.upgrade(config, "head")
        assert {
            "customers",
            "products",
            "orders",
            "order_items",
        }.issubset(set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()
