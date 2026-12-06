"""Create warehouse bins and backfill the legacy stock ledger."""
from uuid import uuid4
import sqlalchemy as sa
from alembic import op

revision = "in20261206a"
down_revision = "nvi20261206a"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    op.create_table(
        "inventory_bins",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_id", sa.String(36), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("inventory_warehouses.id"), nullable=False),
        sa.Column("bin_code", sa.String(60), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("zone", sa.String(80)), sa.Column("aisle", sa.String(80)),
        sa.Column("rack", sa.String(80)), sa.Column("shelf", sa.String(80)),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.UniqueConstraint("warehouse_id", "bin_code", name="uq_inventory_bin_warehouse_code"),
    )
    warehouses = bind.execute(sa.text("SELECT id, company_id, created_by FROM inventory_warehouses")).mappings().all()
    for w in warehouses:
        bid = str(uuid4())
        bind.execute(sa.text("INSERT INTO inventory_bins (id, company_id, warehouse_id, bin_code, name, is_default, is_active, created_by, created_at) VALUES (:id,:company,:warehouse,'DEFAULT','Default',:yes,:yes,:user,CURRENT_TIMESTAMP)"),
            {"id":bid,"company":w["company_id"],"warehouse":w["id"],"yes":True,"user":w["created_by"]})
        for table in ("inventory_balances","inventory_movements"):
            op.add_column(table, sa.Column("bin_id", sa.String(36), nullable=True))
            bind.execute(sa.text(f"UPDATE {table} SET bin_id=:bid WHERE warehouse_id=:wid AND bin_id IS NULL"), {"bid":bid,"wid":w["id"]})
    # Ensure columns exist even when there are no warehouses.
    for table in ("inventory_balances","inventory_movements"):
        if "bin_id" not in {c["name"] for c in sa.inspect(bind).get_columns(table)}:
            op.add_column(table, sa.Column("bin_id", sa.String(36), nullable=True))
    op.create_index("ix_inventory_bins_company_id","inventory_bins",["company_id"])
    op.create_index("ix_inventory_bins_warehouse_id","inventory_bins",["warehouse_id"])
    op.create_index("ix_inventory_balances_bin_id","inventory_balances",["bin_id"])
    op.create_index("ix_inventory_movements_bin_id","inventory_movements",["bin_id"])

def downgrade():
    for idx in ("ix_inventory_movements_bin_id","ix_inventory_balances_bin_id","ix_inventory_bins_warehouse_id","ix_inventory_bins_company_id"):
        op.drop_index(idx)
    op.drop_column("inventory_movements","bin_id")
    op.drop_column("inventory_balances","bin_id")
    op.drop_table("inventory_bins")
