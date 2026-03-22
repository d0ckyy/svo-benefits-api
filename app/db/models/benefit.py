from sqlalchemy import BigInteger, Text, Boolean, Integer, Index
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Benefit(Base):
    __tablename__ = "benefits"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    short_description: Mapped[str] = mapped_column(Text, nullable=False)
    full_description: Mapped[str] = mapped_column(Text, nullable=False)

    category: Mapped[str] = mapped_column(Text, nullable=False)  # financial|tax|housing|medical|social
    level: Mapped[str] = mapped_column(Text, nullable=False)     # federal|regional

    allowed_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    allowed_service_statuses: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)

    requires_disability: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_veteran_status: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_injury: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_loan_or_credit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_own_housing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    min_children_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    required_properties_any: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)

    required_region: Mapped[str | None] = mapped_column(Text, nullable=True)
    region: Mapped[str | None] = mapped_column(Text, nullable=True)

    required_documents: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    processing_time: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_link: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (
        Index("ix_benefits_category", "category"),
        Index("ix_benefits_level", "level"),
        Index("ix_benefits_required_region", "required_region"),

        # GIN indexes for array filters
        Index("ix_benefits_allowed_roles_gin", "allowed_roles", postgresql_using="gin"),
        Index("ix_benefits_allowed_service_statuses_gin", "allowed_service_statuses", postgresql_using="gin"),
        Index("ix_benefits_required_properties_any_gin", "required_properties_any", postgresql_using="gin"),
    )