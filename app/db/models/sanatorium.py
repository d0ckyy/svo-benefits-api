from sqlalchemy import BigInteger, Float, Identity, Index, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Sanatorium(Base):
    __tablename__ = "sanatoriums"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    treatment_direction: Mapped[str] = mapped_column(Text, nullable=False)
    injury_types: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    __table_args__ = (
        Index("ix_sanatoriums_name", "name"),
        Index("ix_sanatoriums_injury_types_gin", "injury_types", postgresql_using="gin"),
    )
