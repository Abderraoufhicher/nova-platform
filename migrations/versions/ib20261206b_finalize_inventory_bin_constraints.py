"""Finalize warehouse-bin constraints and merge the inventory migration branch."""

from alembic import op
import sqlalchemy as sa

revision = "ib20261206b"
down_revision = ("nm20261206a", "in20261206a")
branch_labels = None
depends_on = None


def upgrade():
    # The previous migration backfilled every existing balance and movement
    # to its warehouse's DEFAULT bin. Enforce that invariant at the DB layer.
    with op.batch_alter_table("inventory_balances") as batch:
        batch.drop_constraint(
            "uq_inventory_balance_warehouse_item",
            type_="unique",
        )
        batch.create_unique_constraint(
            "uq_inventory_balance_warehouse_item_bin",
            ["warehouse_id", "item_id", "bin_id"],
        )
        batch.create_foreign_key(
            "fk_inventory_balance_bin",
            "inventory_bins",
            ["bin_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.alter_column(
            "bin_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )

    with op.batch_alter_table("inventory_movements") as batch:
        batch.create_foreign_key(
            "fk_inventory_movement_bin",
            "inventory_bins",
            ["bin_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.alter_column(
            "bin_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )

    # A warehouse may have at most one active/default-designated bin.
    op.create_index(
        "uq_inventory_bin_one_default_per_warehouse",
        "inventory_bins",
        ["warehouse_id"],
        unique=True,
        postgresql_where=sa.text("is_default = true"),
        sqlite_where=sa.text("is_default = 1"),
    )


def downgrade():
    op.drop_index(
        "uq_inventory_bin_one_default_per_warehouse",
        table_name="inventory_bins",
    )
    with op.batch_alter_table("inventory_movements") as batch:
        batch.alter_column(
            "bin_id",
            existing_type=sa.String(length=36),
            nullable=True,
        )
        batch.drop_constraint("fk_inventory_movement_bin", type_="foreignkey")

    with op.batch_alter_table("inventory_balances") as batch:
        batch.alter_column(
            "bin_id",
            existing_type=sa.String(length=36),
            nullable=True,
        )
        batch.drop_constraint("fk_inventory_balance_bin", type_="foreignkey")
        batch.drop_constraint(
            "uq_inventory_balance_warehouse_item_bin",
            type_="unique",
        )
        batch.create_unique_constraint(
            "uq_inventory_balance_warehouse_item",
            ["warehouse_id", "item_id"],
        )
