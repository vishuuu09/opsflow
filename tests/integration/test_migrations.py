""""Integration tests for Alembic database migrations."""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def _alembic_config(database_url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def test_initial_migration_upgrade_downgrade_and_schema_drift(tmp_path, monkeypatch):
    # The test must use its isolated temporary database, not the CI test DB.
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database_path = tmp_path / "migration_test.db"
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


def test_legacy_database_upgrade_preserves_data_and_matches_models(tmp_path, monkeypatch):
    """Adopt the original OpsFlow schema without losing existing records."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    database_path = tmp_path / "legacy_opsflow.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)

    legacy_schema = [
        """CREATE TABLE customers (
            id INTEGER NOT NULL PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            email VARCHAR(255) NOT NULL,
            phone VARCHAR(30),
            created_at DATETIME NOT NULL
        )""",
        """CREATE TABLE products (
            id INTEGER NOT NULL PRIMARY KEY,
            name VARCHAR(120) NOT NULL,
            sku VARCHAR(60) NOT NULL,
            price FLOAT NOT NULL,
            stock INTEGER NOT NULL
        )""",
        """CREATE TABLE orders (
            id INTEGER NOT NULL PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            status VARCHAR(30) NOT NULL,
            total_amount FLOAT NOT NULL,
            created_at DATETIME NOT NULL,
            FOREIGN KEY(customer_id) REFERENCES customers (id)
        )""",
        """CREATE TABLE order_items (
            id INTEGER NOT NULL PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price FLOAT NOT NULL,
            CONSTRAINT uq_order_product UNIQUE (order_id, product_id),
            FOREIGN KEY(order_id) REFERENCES orders (id),
            FOREIGN KEY(product_id) REFERENCES products (id)
        )""",
        "CREATE INDEX ix_customers_id ON customers (id)",
        "CREATE INDEX ix_customers_name ON customers (name)",
        "CREATE UNIQUE INDEX ix_customers_email ON customers (email)",
        "CREATE INDEX ix_products_id ON products (id)",
        "CREATE INDEX ix_products_name ON products (name)",
        "CREATE UNIQUE INDEX ix_products_sku ON products (sku)",
        "CREATE INDEX ix_orders_id ON orders (id)",
    ]

    try:
        with engine.begin() as connection:
            for statement in legacy_schema:
                connection.exec_driver_sql(statement)
            connection.exec_driver_sql(
                "INSERT INTO customers VALUES (1, 'Legacy Customer', 'legacy@example.com', '12345', '2025-01-01 10:00:00')"
            )
            connection.exec_driver_sql(
                "INSERT INTO products VALUES (1, 'Legacy Product', 'LEG-001', 12.5, 7)"
            )
            connection.exec_driver_sql(
                "INSERT INTO orders VALUES (1, 1, 'completed', 25.0, '2025-01-02 10:00:00')"
            )
            connection.exec_driver_sql(
                "INSERT INTO order_items VALUES (1, 1, 1, 2, 12.5)"
            )

        config = _alembic_config(database_url)
        command.upgrade(config, "head")

        with engine.connect() as connection:
            customer = connection.execute(
                text("SELECT name, email, is_active FROM customers WHERE id = 1")
            ).one()
            product = connection.execute(
                text("SELECT name, sku, stock_quantity, is_active, is_featured FROM products WHERE id = 1")
            ).one()
            order = connection.execute(
                text("SELECT order_number, subtotal, tax, total FROM orders WHERE id = 1")
            ).one()
            item = connection.execute(
                text("SELECT quantity, unit_price, total_price FROM order_items WHERE id = 1")
            ).one()
            assert connection.execute(text("PRAGMA foreign_key_check")).all() == []

        assert customer == ("Legacy Customer", "legacy@example.com", 1)
        assert product == ("Legacy Product", "LEG-001", 7, 1, 0)
        assert order == ("LEGACY-1", 25, 0, 25)
        assert item == (2, 12.5, 25)

        # Existing legacy data must now be on the current model schema.
        command.check(config)
    finally:
        engine.dispose()
