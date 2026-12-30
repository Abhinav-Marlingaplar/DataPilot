"""add analysis_jobs.preset_plan

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("analysis_jobs", sa.Column("preset_plan", postgresql.JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("analysis_jobs", "preset_plan")
