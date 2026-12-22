"""Add campaigns and an optional association for jobs."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002_campaigns"
down_revision = "0001_jobs_baseline"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "campaigns",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("name", sa.String(255)),
        sa.Column("job_type", sa.String(100), nullable=False),
        sa.Column("params", JSONB(), nullable=False),
        sa.Column("total_photons", sa.BigInteger(), nullable=False),
        sa.Column("n_batches", sa.Integer(), nullable=False),
        sa.Column("root_seed", sa.Numeric(20, 0), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.add_column("jobs", sa.Column("campaign_id", sa.BigInteger()))
    op.create_foreign_key("jobs_campaign_id_fkey", "jobs", "campaigns", ["campaign_id"], ["id"])
    op.create_index("ix_jobs_campaign_id", "jobs", ["campaign_id"])


def downgrade():
    op.drop_index("ix_jobs_campaign_id", table_name="jobs")
    op.drop_constraint("jobs_campaign_id_fkey", "jobs", type_="foreignkey")
    op.drop_column("jobs", "campaign_id")
    op.drop_table("campaigns")
