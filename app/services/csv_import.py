import csv
import io
from sqlalchemy.orm import Session
from app.db.models.benefit import Benefit


CSV_COLUMNS = [
    "id",
    "title",
    "shortDescription",
    "category",
    "level",
    "allowedRoles",
    "allowedServiceStatuses",
    "requiresDisability",
    "requiresVeteranStatus",
    "requiresInjury",
    "requiresLoanOrCredit",
    "requiresOwnHousing",
    "minChildrenCount",
    "requiredPropertiesAny",
    "requiredRegion",
]


def _split_multi(value: str | None) -> list[str]:
    if value is None:
        return []
    value = value.strip()
    if not value:
        return []
    return [x.strip() for x in value.split("|") if x.strip()]


def _to_bool(value: str | None) -> bool:
    if value is None:
        return False
    v = value.strip().lower()
    return v in {"1", "true", "yes", "y", "да"}


def _to_int(value: str | None, default: int = 0) -> int:
    if value is None:
        return default
    v = value.strip()
    if not v:
        return default
    try:
        return int(v)
    except ValueError:
        return default


def import_benefits_csv(db: Session, csv_text: str) -> dict:
    buf = io.StringIO(csv_text)
    reader = csv.DictReader(buf)

    missing = [c for c in CSV_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        return {"imported": 0, "updated": 0, "errors": [f"Missing columns: {', '.join(missing)}"]}

    imported = 0
    updated = 0
    errors: list[str] = []

    for i, row in enumerate(reader, start=2):  # header is line 1
        try:
            benefit_id = _to_int(row.get("id"))
            if benefit_id <= 0:
                raise ValueError("Invalid id")

            title = (row.get("title") or "").strip()
            short = (row.get("shortDescription") or "").strip()
            category = (row.get("category") or "").strip()
            level = (row.get("level") or "").strip()

            if not title or not short or not category or not level:
                raise ValueError("title/shortDescription/category/level are required")

            allowed_roles = _split_multi(row.get("allowedRoles"))
            allowed_statuses = _split_multi(row.get("allowedServiceStatuses"))

            requires_disability = _to_bool(row.get("requiresDisability"))
            requires_veteran = _to_bool(row.get("requiresVeteranStatus"))
            requires_injury = _to_bool(row.get("requiresInjury"))
            requires_loan = _to_bool(row.get("requiresLoanOrCredit"))
            requires_own_housing = _to_bool(row.get("requiresOwnHousing"))

            min_children = _to_int(row.get("minChildrenCount"), default=0)
            required_props_any = _split_multi(row.get("requiredPropertiesAny"))

            required_region = (row.get("requiredRegion") or "").strip() or None

            obj = db.get(Benefit, benefit_id)
            if obj is None:
                obj = Benefit(
                    id=benefit_id,
                    title=title,
                    short_description=short,
                    full_description=short,  # если пусто при импорте — подставляем short
                    category=category,
                    level=level,
                    allowed_roles=allowed_roles,
                    allowed_service_statuses=allowed_statuses,
                    requires_disability=requires_disability,
                    requires_veteran_status=requires_veteran,
                    requires_injury=requires_injury,
                    requires_loan_or_credit=requires_loan,
                    requires_own_housing=requires_own_housing,
                    min_children_count=min_children,
                    required_properties_any=required_props_any,
                    required_region=required_region,
                    region=None,
                    required_documents=[],
                    processing_time=None,
                    source_link="",
                )
                db.add(obj)
                imported += 1
            else:
                obj.title = title
                obj.short_description = short
                # full_description не приходит — но если у текущего пусто, заполним short
                if not (obj.full_description or "").strip():
                    obj.full_description = short
                obj.category = category
                obj.level = level
                obj.allowed_roles = allowed_roles
                obj.allowed_service_statuses = allowed_statuses
                obj.requires_disability = requires_disability
                obj.requires_veteran_status = requires_veteran
                obj.requires_injury = requires_injury
                obj.requires_loan_or_credit = requires_loan
                obj.requires_own_housing = requires_own_housing
                obj.min_children_count = min_children
                obj.required_properties_any = required_props_any
                obj.required_region = required_region
                updated += 1

        except Exception as e:
            errors.append(f"Line {i}: {e}")

    db.commit()
    return {"imported": imported, "updated": updated, "errors": errors}