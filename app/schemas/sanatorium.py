from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.camel import to_camel


class InjuryType(str, Enum):
    musculoskeletal = "musculoskeletal"
    joints = "joints"
    spine = "spine"
    central_nervous_system = "central_nervous_system"
    nervous_system = "nervous_system"
    traumatic_brain_injury = "traumatic_brain_injury"
    peripheral_nervous_system = "peripheral_nervous_system"
    upper_limb = "upper_limb"
    lower_limb = "lower_limb"
    amputation = "amputation"
    burns_and_scars = "burns_and_scars"
    respiratory_system = "respiratory_system"
    cardiovascular_system = "cardiovascular_system"
    digestive_system = "digestive_system"
    endocrine_system = "endocrine_system"
    metabolic_disorders = "metabolic_disorders"
    allergy = "allergy"
    skin_diseases = "skin_diseases"
    genitourinary_system = "genitourinary_system"
    psychotherapy = "psychotherapy"
    general_rehabilitation = "general_rehabilitation"
    post_traumatic_rehabilitation = "post_traumatic_rehabilitation"
    post_stroke_rehabilitation = "post_stroke_rehabilitation"
    vision = "vision"
    hearing = "hearing"
    ptsd = "ptsd"
    polytrauma = "polytrauma"


INJURY_TYPE_LABELS: dict[InjuryType, str] = {
    InjuryType.musculoskeletal: "Опорно-двигательный аппарат",
    InjuryType.joints: "Суставы",
    InjuryType.spine: "Травмы позвоночника",
    InjuryType.central_nervous_system: "Центральная нервная система",
    InjuryType.nervous_system: "Нервная система",
    InjuryType.traumatic_brain_injury: "Черепно-мозговая травма",
    InjuryType.peripheral_nervous_system: "Поражение периферической нервной системы",
    InjuryType.upper_limb: "Травмы верхних конечностей",
    InjuryType.lower_limb: "Травмы нижних конечностей",
    InjuryType.amputation: "Ампутация",
    InjuryType.burns_and_scars: "Ожоги и рубцовые изменения",
    InjuryType.respiratory_system: "Органы дыхания",
    InjuryType.cardiovascular_system: "Сердечно-сосудистая система",
    InjuryType.digestive_system: "Желудочно-кишечный тракт",
    InjuryType.endocrine_system: "Эндокринная система",
    InjuryType.metabolic_disorders: "Нарушение обмена веществ",
    InjuryType.allergy: "Аллергия",
    InjuryType.skin_diseases: "Кожные заболевания",
    InjuryType.genitourinary_system: "Мочеполовая система",
    InjuryType.psychotherapy: "Психотерапия",
    InjuryType.general_rehabilitation: "Общая реабилитация",
    InjuryType.post_traumatic_rehabilitation: "Реабилитация после травм",
    InjuryType.post_stroke_rehabilitation: "Реабилитация после инсульта",
    InjuryType.vision: "Нарушение зрения",
    InjuryType.hearing: "Нарушение слуха",
    InjuryType.ptsd: "ПТСР",
    InjuryType.polytrauma: "Политравма",
}


def get_injury_type_options() -> list[dict[str, str]]:
    return [{"value": item.value, "label": INJURY_TYPE_LABELS[item]} for item in InjuryType]


_SANATORIUM_EXAMPLE = {
    "id": 1,
    "name": "Санаторий Волжские берега",
    "address": "Республика Мордовия, Саранск, ул. Курортная, 10",
    "latitude": 54.1838,
    "longitude": 45.1749,
    "treatmentDirection": "Опорно-двигательный аппарат, восстановительная терапия",
    "injuryTypes": ["musculoskeletal", "lower_limb"],
    "description": "Санаторий с круглогодичным размещением, лечебными ваннами, физиотерапией и программами реабилитации.",
}


class SanatoriumBase(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str = Field(..., min_length=1, max_length=300, description="Название санатория.")
    address: str = Field(..., min_length=1, description="Полный адрес санатория.")
    latitude: float = Field(..., ge=-90, le=90, description="Широта для отображения на карте.")
    longitude: float = Field(..., ge=-180, le=180, description="Долгота для отображения на карте.")
    treatment_direction: str = Field(..., min_length=1, description="Отображаемое направление лечения.")
    injury_types: list[InjuryType] = Field(
        default_factory=list,
        description="Список кодов травм и направлений лечения, при которых санаторий должен предлагаться пользователю.",
    )
    description: str = Field(..., min_length=1, description="Описание санатория для карточки в приложении.")

    @field_validator("name", "address", "treatment_direction", "description", mode="before")
    @classmethod
    def strip_string_fields(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned

    @field_validator("injury_types")
    @classmethod
    def deduplicate_injury_types(cls, value: list[InjuryType]) -> list[InjuryType]:
        result: list[InjuryType] = []
        seen: set[InjuryType] = set()
        for item in value:
            if item in seen:
                continue
            seen.add(item)
            result.append(item)
        return result


class SanatoriumCreate(SanatoriumBase):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        json_schema_extra={"example": {k: v for k, v in _SANATORIUM_EXAMPLE.items() if k != "id"}},
    )


class SanatoriumUpdate(SanatoriumBase):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        json_schema_extra={"example": {k: v for k, v in _SANATORIUM_EXAMPLE.items() if k != "id"}},
    )


class SanatoriumOut(SanatoriumBase):
    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
        json_schema_extra={"example": _SANATORIUM_EXAMPLE},
    )

    id: int


class SanatoriumListOut(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "items": [_SANATORIUM_EXAMPLE],
                "total": 1,
                "limit": 100,
                "offset": 0,
            }
        },
    )

    items: list[SanatoriumOut]
    total: int
    limit: int
    offset: int
