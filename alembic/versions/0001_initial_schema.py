"""Create the initial OpsFlow schema and adopt the legacy SQLite schema."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

APP_TABLES = {"customers", "products", "orders", "order_items"}


def _create_index_if_missing(name: str, table: str, columns: list[str], unique: bool = False) -> None:
    indexes = {item["name"] for item in inspect(op.get_bind()).get_indexes(table)}
    if name not in indexes:
        op.create_index(name, table, columns, unique=unique)


def _upgrade_legacy_schema() -> None:
    """Upgrade the pre-Alembic OpsFlow schema without discarding its rows."""
    bind = op.get_bind()

    with op.batch_alter_table("customers") as batch:
        batch.alter_column("name", existing_type=sa.String(120), type_=sa.String(100), existing_nullable=False)
        batch.alter_column("phone", existing_type=sa.String(30), type_=sa.String(50), existing_nullable=True)
        batch.add_column(sa.Column("address", sa.Text(), nullable=True))
        batch.add_column(sa.Column("city", sa.String(100), nullable=True))
        batch.add_column(sa.Column("state", sa.String(100), nullable=True))
        batch.add_column(sa.Column("postal_code", sa.String(20), nullable=True))
        batch.add_column(sa.Column("country", sa.String(100), nullable=True))
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
        batch.alter_column("created_at", existing_type=sa.DateTime(), server_default=sa.func.now(), existing_nullable=False)

    bind.execute(sa.text("UPDATE customers SET is_active = 1 WHERE is_active IS NULL"))
    bind.execute(sa.text("UPDATE customers SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL"))
    with op.batch_alter_table("customers") as batch:
        batch.alter_column("is_active", existing_type=sa.Boolean(), nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), nullable=False)

    with op.batch_alter_table("products") as batch:
        batch.alter_column("name", existing_type=sa.String(120), type_=sa.String(150), existing_nullable=False)
        batch.alter_column("sku", existing_type=sa.String(60), type_=sa.String(100), existing_nullable=False)
        batch.alter_column("price", existing_type=sa.Float(), type_=sa.Numeric(10, 2), existing_nullable=False)
        batch.alter_column("stock", new_column_name="stock_quantity", existing_type=sa.Integer(), existing_nullable=False)
        batch.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch.add_column(sa.Column("cost_price", sa.Numeric(10, 2), nullable=True))
        batch.add_column(sa.Column("is_active", sa.Boolean(), nullable=True))
        batch.add_column(sa.Column("is_featured", sa.Boolean(), nullable=True))
        batch.add_column(sa.Column("category", sa.String(100), nullable=True))
        batch.add_column(sa.Column("supplier", sa.String(200), nullable=True))
        batch.add_column(sa.Column("weight", sa.String(50), nullable=True))
        batch.add_column(sa.Column("dimensions", sa.String(100), nullable=True))
        batch.add_column(sa.Column("product_metadata", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))

    bind.execute(sa.text("UPDATE products SET is_active = 1 WHERE is_active IS NULL"))
    bind.execute(sa.text("UPDATE products SET is_featured = 0 WHERE is_featured IS NULL"))
    bind.execute(sa.text("UPDATE products SET cost_price = 0 WHERE cost_price IS NULL"))
    with op.batch_alter_table("products") as batch:
        batch.alter_column("is_active", existing_type=sa.Boolean(), nullable=False)
        batch.alter_column("is_featured", existing_type=sa.Boolean(), nullable=False)
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), nullable=False)

    with op.batch_alter_table("orders") as batch:
        batch.alter_column("status", existing_type=sa.String(30), type_=sa.String(50), existing_nullable=False)
        batch.alter_column("total_amount", new_column_name="total", existing_type=sa.Float(), type_=sa.Numeric(10, 2), existing_nullable=False)
        batch.add_column(sa.Column("order_number", sa.String(50), nullable=True))
        batch.add_column(sa.Column("subtotal", sa.Numeric(10, 2), nullable=True))
        batch.add_column(sa.Column("tax", sa.Numeric(10, 2), nullable=True))
        batch.add_column(sa.Column("shipping_address", sa.Text(), nullable=True))
        batch.add_column(sa.Column("shipping_city", sa.String(100), nullable=True))
        batch.add_column(sa.Column("shipping_state", sa.String(100), nullable=True))
        batch.add_column(sa.Column("shipping_postal_code", sa.String(20), nullable=True))
        batch.add_column(sa.Column("shipping_country", sa.String(100), nullable=True))
        batch.add_column(sa.Column("payment_method", sa.String(50), nullable=True))
        batch.add_column(sa.Column("payment_status", sa.String(50), nullable=True))
        batch.add_column(sa.Column("notes", sa.Text(), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
        batch.alter_column("created_at", existing_type=sa.DateTime(), server_default=sa.func.now(), existing_nullable=False)

    bind.execute(sa.text(
        "UPDATE orders SET order_number = 'LEGACY-' || id, "
        "subtotal = total, tax = 0, payment_status = 'pending' "
        "WHERE order_number IS NULL"
    ))
    bind.execute(sa.text("UPDATE orders SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL"))
    with op.batch_alter_table("orders") as batch:
        batch.alter_column("order_number", existing_type=sa.String(50), nullable=False)
        batch.alter_column("subtotal", existing_type=sa.Numeric(10, 2), nullable=False)
        batch.alter_column("tax", existing_type=sa.Numeric(10, 2), nullable=False)
        batch.alter_column("payment_status", existing_type=sa.String(50), nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), nullable=False)

    with op.batch_alter_table("order_items") as batch:
        batch.alter_column("unit_price", existing_type=sa.Float(), type_=sa.Numeric(10, 2), existing_nullable=False)
        batch.add_column(sa.Column("total_price", sa.Numeric(10, 2), nullable=True))
        batch.add_column(sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
        # The old schema enforced one row per product per order; the current
        # model permits multiple rows and does not declare this constraint.
        batch.drop_constraint("uq_order_product", type_="unique")

    bind.execute(sa.text("UPDATE order_items SET total_price = quantity * unit_price WHERE total_price IS NULL"))
    with op.batch_alter_table("order_items") as batch:
        batch.alter_column("total_price", existing_type=sa.Numeric(10, 2), nullable=False)
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=False)

    # Preserve existing indexes and add every index declared by current models.
    for name, table, columns, unique in [
        ("ix_customers_id", "customers", ["id"], False),
        ("ix_customers_name", "customers", ["name"], False),
        ("ix_customers_email", "customers", ["email"], True),
        ("ix_customers_phone", "customers", ["phone"], False),
        ("ix_customers_is_active", "customers", ["is_active"], False),
        ("ix_customers_created", "customers", ["created_at"], False),
        ("ix_products_id", "products", ["id"], False),
        ("ix_products_name", "products", ["name"], False),
        ("ix_products_sku", "products", ["sku"], True),
        ("ix_products_is_active", "products", ["is_active"], False),
        ("ix_products_category", "products", ["category"], False),
        ("ix_products_featured", "products", ["is_featured"], False),
        ("ix_products_price", "products", ["price"], False),
        ("ix_products_created", "products", ["created_at"], False),
        ("ix_orders_id", "orders", ["id"], False),
        ("ix_orders_order_number", "orders", ["order_number"], True),
        ("ix_orders_customer_id", "orders", ["customer_id"], False),
        ("ix_orders_status", "orders", ["status"], False),
        ("ix_orders_created", "orders", ["created_at"], False),
        ("ix_orders_payment", "orders", ["payment_status"], False),
        ("ix_orders_customer_created", "orders", ["customer_id", "created_at"], False),
        ("ix_orders_status_created", "orders", ["status", "created_at"], False),
        ("ix_orders_total", "orders", ["total"], False),
        ("ix_order_items_id", "order_items", ["id"], False),
        ("ix_order_items_order_id", "order_items", ["order_id"], False),
        ("ix_order_items_product_id", "order_items", ["product_id"], False),
    ]:
        _create_index_if_missing(name, table, columns, unique)


def upgrade() -> None:
    existing = set(inspect(op.get_bind()).get_table_names()) & APP_TABLES
    if existing:
        if existing != APP_TABLES:
            raise RuntimeError(
                "Refusing to migrate a partially initialized OpsFlow database. "
                f"Found application tables: {sorted(existing)}"
            )
        columns = {
            table: {column["name"] for column in inspect(op.get_bind()).get_columns(table)}
            for table in APP_TABLES
        }
        if "stock" not in columns["products"] or "total_amount" not in columns["orders"]:
            raise RuntimeError(
                "OpsFlow tables already exist but do not match the supported legacy schema. "
                "Inspect and back up this database before creating a baseline."
            )
        _upgrade_legacy_schema()
        return

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("postal_code", sa.String(length=20), nullable=True),
        sa.Column("country", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customers_id", "customers", ["id"], unique=False)
    op.create_index("ix_customers_name", "customers", ["name"], unique=False)
    op.create_index("ix_customers_email", "customers", ["email"], unique=True)
    op.create_index("ix_customers_phone", "customers", ["phone"], unique=False)
    op.create_index("ix_customers_is_active", "customers", ["is_active"], unique=False)
    op.create_index("ix_customers_created", "customers", ["created_at"], unique=False)

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sku", sa.String(length=100), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("cost_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("stock_quantity", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_featured", sa.Boolean(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("supplier", sa.String(length=200), nullable=True),
        sa.Column("weight", sa.String(length=50), nullable=True),
        sa.Column("dimensions", sa.String(length=100), nullable=True),
        sa.Column("product_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_products_id", "products", ["id"], unique=False)
    op.create_index("ix_products_name", "products", ["name"], unique=False)
    op.create_index("ix_products_sku", "products", ["sku"], unique=True)
    op.create_index("ix_products_is_active", "products", ["is_active"], unique=False)
    op.create_index("ix_products_category", "products", ["category"], unique=False)
    op.create_index("ix_products_featured", "products", ["is_featured"], unique=False)
    op.create_index("ix_products_price", "products", ["price"], unique=False)
    op.create_index("ix_products_created", "products", ["created_at"], unique=False)

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("order_number", sa.String(length=50), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("subtotal", sa.Numeric(10, 2), nullable=False),
        sa.Column("tax", sa.Numeric(10, 2), nullable=False),
        sa.Column("total", sa.Numeric(10, 2), nullable=False),
        sa.Column("shipping_address", sa.Text(), nullable=True),
        sa.Column("shipping_city", sa.String(length=100), nullable=True),
        sa.Column("shipping_state", sa.String(length=100), nullable=True),
        sa.Column("shipping_postal_code", sa.String(length=20), nullable=True),
        sa.Column("shipping_country", sa.String(length=100), nullable=True),
        sa.Column("payment_method", sa.String(length=50), nullable=True),
        sa.Column("payment_status", sa.String(length=50), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_orders_id", "orders", ["id"], unique=False)
    op.create_index("ix_orders_order_number", "orders", ["order_number"], unique=True)
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], unique=False)
    op.create_index("ix_orders_status", "orders", ["status"], unique=False)
    op.create_index("ix_orders_created", "orders", ["created_at"], unique=False)
    op.create_index("ix_orders_payment", "orders", ["payment_status"], unique=False)
    op.create_index("ix_orders_customer_created", "orders", ["customer_id", "created_at"], unique=False)
    op.create_index("ix_orders_status_created", "orders", ["status", "created_at"], unique=False)
    op.create_index("ix_orders_total", "orders", ["total"], unique=False)

    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_items_id", "order_items", ["id"], unique=False)
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"], unique=False)
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"], unique=False)


def downgrade() -> None:
    for table, indexes in [
        ("order_items", ["ix_order_items_product_id", "ix_order_items_order_id", "ix_order_items_id"]),
        ("orders", ["ix_orders_total", "ix_orders_status_created", "ix_orders_customer_created", "ix_orders_payment", "ix_orders_created", "ix_orders_status", "ix_orders_customer_id", "ix_orders_order_number", "ix_orders_id"]),
        ("products", ["ix_products_created", "ix_products_price", "ix_products_featured", "ix_products_category", "ix_products_is_active", "ix_products_sku", "ix_products_name", "ix_products_id"]),
        ("customers", ["ix_customers_created", "ix_customers_is_active", "ix_customers_phone", "ix_customers_email", "ix_customers_name", "ix_customers_id"]),
    ]:
        for index in indexes:
            op.drop_index(index, table_name=table)
        op.drop_table(table)
