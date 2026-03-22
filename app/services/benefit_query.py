from dataclasses import dataclass
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from app.db.models.benefit import Benefit
from app.schemas.benefit import BenefitListOut, BenefitOut


@dataclass(frozen=True)
class BenefitQueryParams:
    limit: int
    offset: int
    q: str | None = None
    category: str | None = None
    level: str | None = None
    role: str | None = None
    service_status: str | None = None
    region: str | None = None

    requires_disability: bool | None = None
    requires_veteran_status: bool | None = None
    requires_injury: bool | None = None
    requires_loan_or_credit: bool | None = None
    requires_own_housing: bool | None = None

    min_children_count: int | None = None
    property_any: str | None = None


def _apply_filters(stmt, p: BenefitQueryParams):
    if p.q:
        like = f"%{p.q}%"
        stmt = stmt.where(
            or_(
                Benefit.title.ilike(like),
                Benefit.short_description.ilike(like),
                Benefit.full_description.ilike(like),
            )
        )

    if p.category:
        stmt = stmt.where(Benefit.category == p.category)
    if p.level:
        stmt = stmt.where(Benefit.level == p.level)
    if p.region:
        stmt = stmt.where(Benefit.required_region == p.region)

    if p.role:
        stmt = stmt.where(Benefit.allowed_roles.any(p.role))
    if p.service_status:
        stmt = stmt.where(Benefit.allowed_service_statuses.any(p.service_status))
    if p.property_any:
        stmt = stmt.where(Benefit.required_properties_any.any(p.property_any))

    if p.requires_disability is not None:
        stmt = stmt.where(Benefit.requires_disability == p.requires_disability)
    if p.requires_veteran_status is not None:
        stmt = stmt.where(Benefit.requires_veteran_status == p.requires_veteran_status)
    if p.requires_injury is not None:
        stmt = stmt.where(Benefit.requires_injury == p.requires_injury)
    if p.requires_loan_or_credit is not None:
        stmt = stmt.where(Benefit.requires_loan_or_credit == p.requires_loan_or_credit)
    if p.requires_own_housing is not None:
        stmt = stmt.where(Benefit.requires_own_housing == p.requires_own_housing)

    # Интерпретация: у пользователя minChildrenCount детей => подходят льготы с порогом <= этого значения.
    if p.min_children_count is not None:
        stmt = stmt.where(Benefit.min_children_count <= p.min_children_count)

    return stmt


def list_benefits(db: Session, p: BenefitQueryParams) -> BenefitListOut:
    base = select(Benefit)
    base = _apply_filters(base, p)

    total_stmt = select(func.count()).select_from(base.subquery())
    total = int(db.execute(total_stmt).scalar_one())

    items_stmt = base.order_by(Benefit.id.asc()).limit(p.limit).offset(p.offset)
    rows = db.execute(items_stmt).scalars().all()
    items = [BenefitOut.model_validate(x) for x in rows]

    return BenefitListOut(items=items, total=total, limit=p.limit, offset=p.offset)


def get_benefit_by_id(db: Session, benefit_id: int) -> Benefit | None:
    stmt = select(Benefit).where(Benefit.id == benefit_id)
    return db.execute(stmt).scalars().first()