
"""Add email authentication and action tokens.

Revision ID: b7c2e91d4a60
Revises: 1a345cce3354
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c2e91d4a60"
down_revision: Union[str, Sequence[str], None] = "1a345cce3354"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add nullable email to preserve existing user records.
    op.add_column(
        "users",
        sa.Column(
            "email",
            sa.String(length=254),
            nullable=True,
        ),
    )

    # Existing accounts remain unverified until verified separately.
    op.add_column(
        "users",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_index(
        "ix_users_email",
        "users",
        ["email"],
        unique=True,
    )

    # Secure, single-use email verification and password reset tokens.
    op.create_table(
        "auth_action_tokens",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "purpose",
            sa.String(length=30),
            nullable=False,
        ),
        sa.Column(
            "token_hash",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "used_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
    )

    op.create_index(
        "ix_auth_action_tokens_user_id",
        "auth_action_tokens",
        ["user_id"],
        unique=False,
    )

    op.create_index(
        "ix_auth_action_tokens_purpose",
        "auth_action_tokens",
        ["purpose"],
        unique=False,
    )

    op.create_index(
        "ix_auth_action_tokens_token_hash",
        "auth_action_tokens",
        ["token_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_auth_action_tokens_token_hash",
        table_name="auth_action_tokens",
    )

    op.drop_index(
        "ix_auth_action_tokens_purpose",
        table_name="auth_action_tokens",
    )

    op.drop_index(
        "ix_auth_action_tokens_user_id",
        table_name="auth_action_tokens",
    )

    op.drop_table("auth_action_tokens")

    op.drop_index(
        "ix_users_email",
        table_name="users",
    )

    op.drop_column("users", "email_verified")
    op.drop_column("users", "email")
