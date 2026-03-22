"""create benefits

Revision ID: 0001
Revises:
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "benefits",
        sa.Column("id", sa.BigInteger(), primary_key=True, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("short_description", sa.Text(), nullable=False),
        sa.Column("full_description", sa.Text(), nullable=False),

        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("level", sa.Text(), nullable=False),

        sa.Column("allowed_roles", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("allowed_service_statuses", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),

        sa.Column("requires_disability", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requires_veteran_status", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requires_injury", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requires_loan_or_credit", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("requires_own_housing", sa.Boolean(), nullable=False, server_default=sa.text("false")),

        sa.Column("min_children_count", sa.Integer(), nullable=False, server_default="0"),

        sa.Column("required_properties_any", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),

        sa.Column("required_region", sa.Text(), nullable=True),
        sa.Column("region", sa.Text(), nullable=True),

        sa.Column("required_documents", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("processing_time", sa.Text(), nullable=True),
        sa.Column("source_link", sa.Text(), nullable=False, server_default=""),
    )

    op.create_index("ix_benefits_category", "benefits", ["category"])
    op.create_index("ix_benefits_level", "benefits", ["level"])
    op.create_index("ix_benefits_required_region", "benefits", ["required_region"])

    op.create_index("ix_benefits_allowed_roles_gin", "benefits", ["allowed_roles"], postgresql_using="gin")
    op.create_index(
        "ix_benefits_allowed_service_statuses_gin",
        "benefits",
        ["allowed_service_statuses"],
        postgresql_using="gin",
    )
    op.create_index(
        "ix_benefits_required_properties_any_gin",
        "benefits",
        ["required_properties_any"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_benefits_required_properties_any_gin", table_name="benefits")
    op.drop_index("ix_benefits_allowed_service_statuses_gin", table_name="benefits")
    op.drop_index("ix_benefits_allowed_roles_gin", table_name="benefits")

    op.drop_index("ix_benefits_required_region", table_name="benefits")
    op.drop_index("ix_benefits_level", table_name="benefits")
    op.drop_index("ix_benefits_category", table_name="benefits")

    op.drop_table("benefits")