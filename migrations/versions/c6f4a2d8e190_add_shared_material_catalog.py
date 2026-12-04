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
    op.create_table(
        "company_payment_terms",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(40)),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("company_id", "id", name="uq_payment_term_company_id"),
    )
    op.create_index("ix_company_payment_terms_company_id", "company_payment_terms", ["company_id"])
    op.create_table(
        "user_ui_preferences",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("language", sa.String(5)),
        sa.Column("theme", sa.String(10)),
        sa.Column("palette", sa.JSON()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # Nullable scalar reference avoids rebuilding this legacy table on SQLite;
    # the API validates that every referenced catalog item belongs to the company.
    op.add_column("procurement_manual_purchase_order_items", sa.Column("catalog_item_id", sa.String(36), nullable=True))
    op.add_column("procurement_manual_purchase_order_items", sa.Column("item_no", sa.String(80), nullable=True))
    op.create_index("ix_manual_po_item_catalog_item_id", "procurement_manual_purchase_order_items", ["catalog_item_id"])


def downgrade():
    op.drop_index("ix_manual_po_item_catalog_item_id", table_name="procurement_manual_purchase_order_items")
    op.drop_column("procurement_manual_purchase_order_items", "item_no")
    op.drop_column("procurement_manual_purchase_order_items", "catalog_item_id")
    op.drop_table("user_ui_preferences")
    op.drop_index("ix_company_payment_terms_company_id", table_name="company_payment_terms")
    op.drop_table("company_payment_terms")
    op.drop_index("ix_material_catalog_units_company_id", table_name="material_catalog_units")
    op.drop_table("material_catalog_units")
    op.drop_index("ix_material_catalog_categories_company_id", table_name="material_catalog_categories")
    op.drop_table("material_catalog_categories")
    op.drop_index("ix_material_catalog_items_company_id", table_name="material_catalog_items")
    op.drop_table("material_catalog_items")
