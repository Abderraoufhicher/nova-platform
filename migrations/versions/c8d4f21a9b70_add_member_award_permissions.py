
"""Add individual award approval permission to company memberships."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8d4f21a9b70"
down_revision: Union[str, Sequence[str], None] = "b7c2e91d4a60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "company_memberships",
        sa.Column(
            "can_approve_awards",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "company_memberships",
        "can_approve_awards",
    )
