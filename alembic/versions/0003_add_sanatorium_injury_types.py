"""add injury types to sanatoriums

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-07
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sanatoriums",
        sa.Column(
            "injury_types",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default="{}",
        ),
    )
    op.create_index("ix_sanatoriums_injury_types_gin", "sanatoriums", ["injury_types"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_sanatoriums_injury_types_gin", table_name="sanatoriums")
    op.drop_column("sanatoriums", "injury_types")
