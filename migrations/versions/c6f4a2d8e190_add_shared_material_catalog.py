"""Create shared material catalog and link manual PO lines to catalog items."""

from alembic import op
import sqlalchemy as sa

revision = "c6f4a2d8e190"
down_revision = "e7f3a2c9d410"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "material_catalog_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_no", sa.String(80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("material_category", sa.String(120)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "item_no", name="uq_material_item_company_number"),
    )
    op.create_index("ix_material_catalog_items_company_id", "material_catalog_items", ["company_id"])
    op.create_table(
        "material_catalog_categories",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "name", name="uq_material_category_company_name"),
    )
    op.create_index("ix_material_catalog_categories_company_id", "material_catalog_categories", ["company_id"])
    op.create_table(
        "material_catalog_units",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "name", name="uq_material_unit_company_name"),
    )
    op.create_index("ix_material_catalog_units_company_id", "material_catalog_units", ["company_id"])

    op.add_column("procurement_manual_purchase_order_items", sa.Column("catalog_item_id", sa.String(36), nullable=True))
    op.add_column("procurement_manual_purchase_order_items", sa.Column("item_no", sa.String(80), nullable=True))
    op.create_foreign_key(
        "fk_manual_po_item_catalog_item",
        "procurement_manual_purchase_order_items",
        "material_catalog_items",
        ["catalog_item_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_manual_po_item_catalog_item_id", "procurement_manual_purchase_order_items", ["catalog_item_id"])


def downgrade():
    op.drop_index("ix_manual_po_item_catalog_item_id", table_name="procurement_manual_purchase_order_items")
    op.drop_constraint("fk_manual_po_item_catalog_item", "procurement_manual_purchase_order_items", type_="foreignkey")
    op.drop_column("procurement_manual_purchase_order_items", "item_no")
    op.drop_column("procurement_manual_purchase_order_items", "catalog_item_id")
    op.drop_index("ix_material_catalog_units_company_id", table_name="material_catalog_units")
    op.drop_table("material_catalog_units")
    op.drop_index("ix_material_catalog_categories_company_id", table_name="material_catalog_categories")
    op.drop_table("material_catalog_categories")
    op.drop_index("ix_material_catalog_items_company_id", table_name="material_catalog_items")
    op.drop_table("material_catalog_items")
