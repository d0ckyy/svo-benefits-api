from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.sanatorium import Sanatorium
from app.schemas.sanatorium import InjuryType, SanatoriumCreate, SanatoriumListOut, SanatoriumOut, SanatoriumUpdate


@dataclass(frozen=True)
class SanatoriumQueryParams:
    limit: int
    offset: int
    q: str | None = None
    injury_type: InjuryType | None = None


def _apply_filters(stmt, params: SanatoriumQueryParams):
    if params.q:
        like = f"%{params.q}%"
        stmt = stmt.where(
            or_(
                Sanatorium.name.ilike(like),
                Sanatorium.address.ilike(like),
                Sanatorium.treatment_direction.ilike(like),
                Sanatorium.description.ilike(like),
            )
        )
    if params.injury_type:
        stmt = stmt.where(Sanatorium.injury_types.any(params.injury_type.value))
    return stmt


def list_sanatoriums(db: Session, params: SanatoriumQueryParams) -> SanatoriumListOut:
    base = _apply_filters(select(Sanatorium), params)

    total_stmt = select(func.count()).select_from(base.subquery())
    total = int(db.execute(total_stmt).scalar_one())

    items_stmt = base.order_by(Sanatorium.name.asc(), Sanatorium.id.asc()).limit(params.limit).offset(params.offset)
    rows = db.execute(items_stmt).scalars().all()
    items = [SanatoriumOut.model_validate(row) for row in rows]

    return SanatoriumListOut(items=items, total=total, limit=params.limit, offset=params.offset)


def get_sanatorium_by_id(db: Session, sanatorium_id: int) -> Sanatorium | None:
    stmt = select(Sanatorium).where(Sanatorium.id == sanatorium_id)
    return db.execute(stmt).scalars().first()


def create_sanatorium(db: Session, payload: SanatoriumCreate) -> Sanatorium:
    sanatorium = Sanatorium(**payload.model_dump())
    db.add(sanatorium)
    db.commit()
    db.refresh(sanatorium)
    return sanatorium


def update_sanatorium(db: Session, sanatorium: Sanatorium, payload: SanatoriumUpdate) -> Sanatorium:
    for field, value in payload.model_dump().items():
        setattr(sanatorium, field, value)
    db.commit()
    db.refresh(sanatorium)
    return sanatorium


def delete_sanatorium(db: Session, sanatorium: Sanatorium) -> None:
    db.delete(sanatorium)
    db.commit()
