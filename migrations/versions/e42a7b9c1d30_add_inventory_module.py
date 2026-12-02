
"""Add NOVA inventory module."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e42a7b9c1d30"
down_revision: Union[str, Sequence[str], None] = "d91e6a2b4f80"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inventory_warehouses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), nullable=False),
        sa.Column("warehouse_code", sa.String(60), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.UniqueConstraint("company_id", "warehouse_code", name="uq_inventory_warehouse_company_code"),
    )
    op.create_index("ix_inventory_warehouses_company_id", "inventory_warehouses", ["company_id"])

    op.create_table(
        "inventory_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), nullable=False),
        sa.Column("sku", sa.String(80), nullable=False),
        sa.Column("name", sa.String(250), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("specification", sa.Text()),
        sa.Column("category", sa.String(120)),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("minimum_stock", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.UniqueConstraint("company_id", "sku", name="uq_inventory_item_company_sku"),
        sa.CheckConstraint("minimum_stock >= 0", name="ck_inventory_item_minimum_stock_nonnegative"),
    )
    op.create_index("ix_inventory_items_company_id", "inventory_items", ["company_id"])

    op.create_table(
        "inventory_balances",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), nullable=False),
        sa.Column("warehouse_id", sa.String(36), nullable=False),
        sa.Column("item_id", sa.String(36), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["warehouse_id"], ["inventory_warehouses.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"]),
        sa.UniqueConstraint("warehouse_id", "item_id", name="uq_inventory_balance_warehouse_item"),
        sa.CheckConstraint("quantity >= 0", name="ck_inventory_balance_quantity_nonnegative"),
    )
    op.create_index("ix_inventory_balances_company_id", "inventory_balances", ["company_id"])
    op.create_index("ix_inventory_balances_warehouse_id", "inventory_balances", ["warehouse_id"])
    op.create_index("ix_inventory_balances_item_id", "inventory_balances", ["item_id"])

    op.create_table(
        "inventory_receipts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), nullable=False),
        sa.Column("warehouse_id", sa.String(36), nullable=False),
        sa.Column("purchase_order_id", sa.String(36), nullable=False),
        sa.Column("receipt_number", sa.String(80), nullable=False),
        sa.Column("supplier_delivery_note", sa.String(120)),
        sa.Column("notes", sa.Text()),
        sa.Column("status", sa.String(20), nullable=False, server_default="posted"),
        sa.Column("received_by", sa.Integer(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["warehouse_id"], ["inventory_warehouses.id"]),
        sa.ForeignKeyConstraint(["purchase_order_id"], ["procurement_purchase_orders.id"]),
        sa.ForeignKeyConstraint(["received_by"], ["users.id"]),
        sa.UniqueConstraint("company_id", "receipt_number", name="uq_inventory_receipt_company_number"),
    )
    op.create_index("ix_inventory_receipts_company_id", "inventory_receipts", ["company_id"])
    op.create_index("ix_inventory_receipts_warehouse_id", "inventory_receipts", ["warehouse_id"])
    op.create_index("ix_inventory_receipts_purchase_order_id", "inventory_receipts", ["purchase_order_id"])

    op.create_table(
        "inventory_receipt_lines",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("receipt_id", sa.String(36), nullable=False),
        sa.Column("purchase_order_item_id", sa.String(36), nullable=False),
        sa.Column("item_id", sa.String(36), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.ForeignKeyConstraint(["receipt_id"], ["inventory_receipts.id"]),
        sa.ForeignKeyConstraint(["purchase_order_item_id"], ["procurement_purchase_order_items.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"]),
    )
    op.create_index("ix_inventory_receipt_lines_receipt_id", "inventory_receipt_lines", ["receipt_id"])
    op.create_index("ix_inventory_receipt_lines_purchase_order_item_id", "inventory_receipt_lines", ["purchase_order_item_id"])
    op.create_index("ix_inventory_receipt_lines_item_id", "inventory_receipt_lines", ["item_id"])

    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), nullable=False),
        sa.Column("warehouse_id", sa.String(36), nullable=False),
        sa.Column("item_id", sa.String(36), nullable=False),
        sa.Column("receipt_line_id", sa.String(36)),
        sa.Column("movement_type", sa.String(30), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("reference_type", sa.String(40)),
        sa.Column("reference_id", sa.String(36)),
        sa.Column("notes", sa.Text()),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["warehouse_id"], ["inventory_warehouses.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"]),
        sa.ForeignKeyConstraint(["receipt_line_id"], ["inventory_receipt_lines.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.CheckConstraint("quantity > 0", name="ck_inventory_movement_quantity_positive"),
    )
    op.create_index("ix_inventory_movements_company_id", "inventory_movements", ["company_id"])
    op.create_index("ix_inventory_movements_warehouse_id", "inventory_movements", ["warehouse_id"])
    op.create_index("ix_inventory_movements_item_id", "inventory_movements", ["item_id"])
    op.create_index("ix_inventory_movements_receipt_line_id", "inventory_movements", ["receipt_line_id"])
    op.create_index("ix_inventory_movements_movement_type", "inventory_movements", ["movement_type"])
    op.create_index("ix_inventory_movements_reference_id", "inventory_movements", ["reference_id"])
    op.create_index("ix_inventory_movements_created_at", "inventory_movements", ["created_at"])


def downgrade() -> None:
    op.drop_table("inventory_movements")
    op.drop_table("inventory_receipt_lines")
    op.drop_table("inventory_receipts")
    op.drop_table("inventory_balances")
    op.drop_table("inventory_items")
    op.drop_table("inventory_warehouses")
