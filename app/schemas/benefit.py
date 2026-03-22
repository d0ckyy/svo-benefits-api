from pydantic import BaseModel, ConfigDict
from app.utils.camel import to_camel


class BenefitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, alias_generator=to_camel, populate_by_name=True)

    id: int
    title: str
    short_description: str
    full_description: str
    category: str
    level: str
    allowed_roles: list[str]
    allowed_service_statuses: list[str]
    requires_disability: bool
    requires_veteran_status: bool
    requires_injury: bool
    requires_loan_or_credit: bool
    requires_own_housing: bool
    min_children_count: int
    required_properties_any: list[str]
    required_region: str | None
    region: str | None
    required_documents: list[str]
    processing_time: str | None
    source_link: str


class BenefitListOut(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    items: list[BenefitOut]
    total: int
    limit: int
    offset: int