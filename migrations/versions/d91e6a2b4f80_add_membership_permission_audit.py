
"""Add audit history for employee award permissions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d91e6a2b4f80"
down_revision: Union[str, Sequence[str], None] = "c8d4f21a9b70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "membership_permission_audits",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("membership_id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=False),
        sa.Column("target_user_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("before_state", sa.JSON(), nullable=False),
        sa.Column("after_state", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["company_memberships.id"],
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["target_user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_membership_permission_audits_company_id",
        "membership_permission_audits",
        ["company_id"],
    )

    op.create_index(
        "ix_membership_permission_audits_membership_id",
        "membership_permission_audits",
        ["membership_id"],
    )

    op.create_index(
        "ix_membership_permission_audits_created_at",
        "membership_permission_audits",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_membership_permission_audits_created_at",
        table_name="membership_permission_audits",
    )

    op.drop_index(
        "ix_membership_permission_audits_membership_id",
        table_name="membership_permission_audits",
    )

    op.drop_index(
        "ix_membership_permission_audits_company_id",
        table_name="membership_permission_audits",
    )

    op.drop_table("membership_permission_audits")
