"""Create infrastructure plan tables before execution records."""

from alembic import op
import sqlalchemy as sa

revision = "ip20261206a"
down_revision = "if20261206a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "company_infrastructure_plans" not in inspector.get_table_names():
        op.create_table(
        "company_infrastructure_plans",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("environment_name", sa.String(length=80), nullable=False),
        sa.Column("provider_key", sa.String(length=60), nullable=False),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("plan_digest", sa.String(length=64), nullable=False),
        sa.Column("plan_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
        op.create_index("ix_company_infrastructure_plans_company_id", "company_infrastructure_plans", ["company_id"])
        op.create_index("ix_company_infrastructure_plans_plan_digest", "company_infrastructure_plans", ["plan_digest"])
        op.create_index("ix_company_infrastructure_plans_status", "company_infrastructure_plans", ["status"])

    if "company_infrastructure_plan_audits" not in inspector.get_table_names():
        op.create_table(
        "company_infrastructure_plan_audits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", sa.String(length=36), sa.ForeignKey("company_infrastructure_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
        op.create_index("ix_company_infrastructure_plan_audits_company_id", "company_infrastructure_plan_audits", ["company_id"])
        op.create_index("ix_company_infrastructure_plan_audits_plan_id", "company_infrastructure_plan_audits", ["plan_id"])


def downgrade() -> None:
    op.drop_index("ix_company_infrastructure_plan_audits_plan_id", table_name="company_infrastructure_plan_audits")
    op.drop_index("ix_company_infrastructure_plan_audits_company_id", table_name="company_infrastructure_plan_audits")
    op.drop_table("company_infrastructure_plan_audits")
    op.drop_index("ix_company_infrastructure_plans_status", table_name="company_infrastructure_plans")
    op.drop_index("ix_company_infrastructure_plans_plan_digest", table_name="company_infrastructure_plans")
    op.drop_index("ix_company_infrastructure_plans_company_id", table_name="company_infrastructure_plans")
    op.drop_table("company_infrastructure_plans")
