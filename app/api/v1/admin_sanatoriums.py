from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.sanatorium import InjuryType, SanatoriumCreate, SanatoriumListOut, SanatoriumOut, SanatoriumUpdate
from app.services.sanatorium_admin import build_sanatoriums_admin_html
from app.services.sanatorium_query import (
    SanatoriumQueryParams,
    create_sanatorium,
    delete_sanatorium,
    get_sanatorium_by_id,
    list_sanatoriums,
    update_sanatorium,
)

router = APIRouter(prefix="/sanatoriums")


@router.get(
    "",
    response_model=SanatoriumListOut,
    summary="Получить список санаториев для админки",
    description="Админский endpoint для страницы управления санаториями.",
)
def admin_sanatoriums_list(
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    q: str | None = None,
    injuryType: InjuryType | None = Query(None, alias="injuryType"),
    db: Session = Depends(get_db),
) -> SanatoriumListOut:
    return list_sanatoriums(db, SanatoriumQueryParams(limit=limit, offset=offset, q=q, injury_type=injuryType))


@router.post(
    "",
    response_model=SanatoriumOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать санаторий",
    description="Создаёт новую запись в таблице sanatoriums.",
)
def admin_sanatoriums_create(payload: SanatoriumCreate, db: Session = Depends(get_db)) -> SanatoriumOut:
    sanatorium = create_sanatorium(db, payload)
    return SanatoriumOut.model_validate(sanatorium)


@router.put(
    "/{id}",
    response_model=SanatoriumOut,
    summary="Обновить санаторий",
    description="Полностью обновляет существующий санаторий.",
)
def admin_sanatoriums_update(id: int, payload: SanatoriumUpdate, db: Session = Depends(get_db)) -> SanatoriumOut:
    sanatorium = get_sanatorium_by_id(db, id)
    if not sanatorium:
        raise HTTPException(status_code=404, detail="Sanatorium not found")
    sanatorium = update_sanatorium(db, sanatorium, payload)
    return SanatoriumOut.model_validate(sanatorium)


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удалить санаторий",
    description="Удаляет санаторий по идентификатору.",
)
def admin_sanatoriums_delete(id: int, db: Session = Depends(get_db)) -> Response:
    sanatorium = get_sanatorium_by_id(db, id)
    if not sanatorium:
        raise HTTPException(status_code=404, detail="Sanatorium not found")
    delete_sanatorium(db, sanatorium)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/ui",
    response_class=HTMLResponse,
    summary="Открыть страницу администрирования санаториев",
    description="HTML-страница для ручного добавления, редактирования и удаления санаториев.",
)
def admin_sanatoriums_ui() -> str:
    return build_sanatoriums_admin_html()
