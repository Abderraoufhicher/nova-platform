
"""Add project, item category and cancellation fields to purchase orders."""

from alembic import op
import sqlalchemy as sa


revision = "f5a8c2d91e40"
down_revision = "e42a7b9c1d30"
branch_labels = None
depends_on = None


def upgrade():
    # Manual purchase orders
    op.add_column(
        "procurement_manual_purchase_orders",
        sa.Column("project_name", sa.String(length=250), nullable=True),
    )
    op.add_column(
        "procurement_manual_purchase_orders",
        sa.Column("cost_center", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "procurement_manual_purchase_orders",
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "procurement_manual_purchase_orders",
        sa.Column("cancelled_by", sa.Integer(), nullable=True),
    )
    op.add_column(
        "procurement_manual_purchase_orders",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_foreign_key(
        "fk_manual_po_cancelled_by_user",
        "procurement_manual_purchase_orders",
        "users",
        ["cancelled_by"],
        ["id"],
    )

    op.add_column(
        "procurement_manual_purchase_order_items",
        sa.Column("category", sa.String(length=120), nullable=True),
    )

    # RFQ / award purchase orders
    op.add_column(
        "procurement_purchase_orders",
        sa.Column("project_name", sa.String(length=250), nullable=True),
    )
    op.add_column(
        "procurement_purchase_orders",
        sa.Column("cost_center", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "procurement_purchase_orders",
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "procurement_purchase_orders",
        sa.Column("cancelled_by", sa.Integer(), nullable=True),
    )
    op.add_column(
        "procurement_purchase_orders",
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_foreign_key(
        "fk_po_cancelled_by_user",
        "procurement_purchase_orders",
        "users",
        ["cancelled_by"],
        ["id"],
    )

    op.add_column(
        "procurement_purchase_order_items",
        sa.Column("category", sa.String(length=120), nullable=True),
    )


def downgrade():
    op.drop_column(
        "procurement_purchase_order_items",
        "category",
    )

    op.drop_constraint(
        "fk_po_cancelled_by_user",
        "procurement_purchase_orders",
        type_="foreignkey",
    )

    op.drop_column("procurement_purchase_orders", "cancelled_at")
    op.drop_column("procurement_purchase_orders", "cancelled_by")
    op.drop_column("procurement_purchase_orders", "cancellation_reason")
    op.drop_column("procurement_purchase_orders", "cost_center")
    op.drop_column("procurement_purchase_orders", "project_name")

    op.drop_column(
        "procurement_manual_purchase_order_items",
        "category",
    )

    op.drop_constraint(
        "fk_manual_po_cancelled_by_user",
        "procurement_manual_purchase_orders",
        type_="foreignkey",
    )

    op.drop_column("procurement_manual_purchase_orders", "cancelled_at")
    op.drop_column("procurement_manual_purchase_orders", "cancelled_by")
    op.drop_column("procurement_manual_purchase_orders", "cancellation_reason")
    op.drop_column("procurement_manual_purchase_orders", "cost_center")
    op.drop_column("procurement_manual_purchase_orders", "project_name")
