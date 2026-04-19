"""create sanatoriums

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-07
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sanatoriums",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("treatment_direction", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
    )
    op.create_index("ix_sanatoriums_name", "sanatoriums", ["name"])


def downgrade() -> None:
    op.drop_index("ix_sanatoriums_name", table_name="sanatoriums")
    op.drop_table("sanatoriums")
