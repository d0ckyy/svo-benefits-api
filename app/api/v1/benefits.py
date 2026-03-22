from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.schemas.benefit import BenefitOut, BenefitListOut
from app.services.benefit_query import BenefitQueryParams, list_benefits, get_benefit_by_id

router = APIRouter(prefix="/benefits")


@router.get("", response_model=BenefitListOut)
def benefits_list(
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    q: str | None = None,
    category: str | None = None,
    level: str | None = None,
    role: str | None = None,
    serviceStatus: str | None = Query(None, alias="serviceStatus"),
    region: str | None = None,
    requiresDisability: bool | None = Query(None, alias="requiresDisability"),
    requiresVeteranStatus: bool | None = Query(None, alias="requiresVeteranStatus"),
    requiresInjury: bool | None = Query(None, alias="requiresInjury"),
    requiresLoanOrCredit: bool | None = Query(None, alias="requiresLoanOrCredit"),
    requiresOwnHousing: bool | None = Query(None, alias="requiresOwnHousing"),
    minChildrenCount: int | None = Query(None, alias="minChildrenCount", ge=0),
    propertyAny: str | None = Query(None, alias="propertyAny"),
    db: Session = Depends(get_db),
) -> BenefitListOut:
    params = BenefitQueryParams(
        limit=limit,
        offset=offset,
        q=q,
        category=category,
        level=level,
        role=role,
        service_status=serviceStatus,
        region=region,
        requires_disability=requiresDisability,
        requires_veteran_status=requiresVeteranStatus,
        requires_injury=requiresInjury,
        requires_loan_or_credit=requiresLoanOrCredit,
        requires_own_housing=requiresOwnHousing,
        min_children_count=minChildrenCount,
        property_any=propertyAny,
    )
    return list_benefits(db, params)


@router.get("/{id}", response_model=BenefitOut)
def benefit_get(id: int, db: Session = Depends(get_db)) -> BenefitOut:
    benefit = get_benefit_by_id(db, id)
    if not benefit:
        raise HTTPException(status_code=404, detail="Benefit not found")
    return BenefitOut.model_validate(benefit)