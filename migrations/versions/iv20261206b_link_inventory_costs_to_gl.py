"""Attach inventory valuation entries to draft general-ledger journals."""
from alembic import op
import sqlalchemy as sa

revision = "iv20261206b"
down_revision = "iv20261206a"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {c["name"] for c in sa.inspect(bind).get_columns("inventory_cost_transactions")}
    if "journal_entry_id" not in columns:
        op.add_column("inventory_cost_transactions", sa.Column(
            "journal_entry_id", sa.String(36),
            sa.ForeignKey("ledger_journal_entries.id", ondelete="RESTRICT"),
            nullable=True,
        ))
        op.create_index("ix_inventory_cost_transactions_journal_entry_id", "inventory_cost_transactions", ["journal_entry_id"])
    if "accounting_status" not in columns:
        op.add_column("inventory_cost_transactions", sa.Column(
            "accounting_status", sa.String(24), nullable=False, server_default="pending_period"
        ))


def downgrade():
    with op.batch_alter_table("inventory_cost_transactions") as batch_op:
        batch_op.drop_index("ix_inventory_cost_transactions_journal_entry_id")
        batch_op.drop_column("accounting_status")
        batch_op.drop_column("journal_entry_id")
