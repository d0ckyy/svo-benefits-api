from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.sanatorium import InjuryType, SanatoriumListOut, SanatoriumOut
from app.services.sanatorium_query import (
    SanatoriumQueryParams,
    get_sanatorium_by_id,
    list_sanatoriums,
)

router = APIRouter(prefix="/sanatoriums")


@router.get(
    "",
    response_model=SanatoriumListOut,
    summary="Получить список санаториев",
    description=(
        "Публичный endpoint для мобильного приложения. "
        "Возвращает список санаториев с координатами для карты, текстом для карточки и кодами травм для подбора."
    ),
)
def sanatoriums_list(
    limit: int = Query(100, ge=1, le=500, description="Максимальное число элементов в ответе."),
    offset: int = Query(0, ge=0, description="Смещение по списку."),
    q: str | None = Query(
        None,
        description="Поиск по названию, адресу, направлению лечения и описанию санатория.",
    ),
    injuryType: InjuryType | None = Query(
        None,
        alias="injuryType",
        description="Код травмы или направления лечения пользователя для подбора подходящих санаториев.",
    ),
    db: Session = Depends(get_db),
) -> SanatoriumListOut:
    params = SanatoriumQueryParams(limit=limit, offset=offset, q=q, injury_type=injuryType)
    return list_sanatoriums(db, params)


@router.get(
    "/{id}",
    response_model=SanatoriumOut,
    summary="Получить карточку санатория",
    description="Возвращает один санаторий по идентификатору. Подходит для экрана детальной карточки.",
)
def sanatorium_get(id: int, db: Session = Depends(get_db)) -> SanatoriumOut:
    sanatorium = get_sanatorium_by_id(db, id)
    if not sanatorium:
        raise HTTPException(status_code=404, detail="Sanatorium not found")
    return SanatoriumOut.model_validate(sanatorium)
