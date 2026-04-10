from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import time
from typing import Protocol
import zipfile
from xml.etree import ElementTree as ET

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.models.benefit import Benefit


CATEGORY_VALUES = {"financial", "tax", "housing", "medical", "social"}
ALLOWED_ROLE_VALUES = {"participant", "familyOfDeceased", "familyMember"}
SERVICE_STATUS_VALUES = {"active", "demobilized", "veteran", "deceased"}
EXTRACTION_REQUIRED_FIELDS = {
    "title",
    "short_description",
    "full_description",
    "category",
    "allowed_roles",
    "allowed_service_statuses",
    "requires_disability",
    "requires_veteran_status",
    "requires_injury",
    "requires_loan_or_credit",
    "requires_own_housing",
    "min_children_count",
    "required_properties_any",
    "required_region",
    "region",
    "required_documents",
    "processing_time",
}

EXTRACTION_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "short_description": {"type": "string"},
        "full_description": {"type": "string"},
        "category": {"type": "string"},
        "allowed_roles": {"type": "array", "items": {"type": "string"}},
        "allowed_service_statuses": {"type": "array", "items": {"type": "string"}},
        "requires_disability": {"type": "boolean"},
        "requires_veteran_status": {"type": "boolean"},
        "requires_injury": {"type": "boolean"},
        "requires_loan_or_credit": {"type": "boolean"},
        "requires_own_housing": {"type": "boolean"},
        "min_children_count": {"type": "integer"},
        "required_properties_any": {"type": "array", "items": {"type": "string"}},
        "required_region": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "region": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "required_documents": {"type": "array", "items": {"type": "string"}},
        "processing_time": {"anyOf": [{"type": "string"}, {"type": "null"}]},
    },
    "required": sorted(EXTRACTION_REQUIRED_FIELDS),
}


SYSTEM_PROMPT = """
Ты анализируешь документ с описанием льготы для участников СВО и членов их семей.
Верни только один JSON-объект без markdown, без пояснений и без лишних полей.

Главное правило языка:
- Все текстовые поля для пользователя должны быть заполнены на русском языке.
- Это относится к полям: `title`, `short_description`, `full_description`, `required_documents`, `processing_time`, `region`, `required_region`, `required_properties_any`.
- Не возвращай английские формулировки в пользовательских текстовых полях, если только это не официальное название документа или термина из источника.

Обязательные поля JSON:
- title: string
- short_description: string (1-2 предложения)
- full_description: string
- category: string, одно из: financial, tax, housing, medical, social
- allowed_roles: string[] и массив не должен быть пустым.
  Допустимые значения только: participant, familyOfDeceased, familyMember.
- allowed_service_statuses: string[] и массив не должен быть пустым.
  Допустимые значения только: active, demobilized, veteran, deceased.
- requires_disability: boolean
- requires_veteran_status: boolean
- requires_injury: boolean
- requires_loan_or_credit: boolean
- requires_own_housing: boolean
- min_children_count: integer (>=0)
- required_properties_any: string[]
- required_region: string|null
- region: string|null
- required_documents: string[]
- processing_time: string|null

Требования к качеству:
- `title` должен быть коротким, понятным, пользовательским названием льготы по смыслу документа, а не копией названия файла и не длинной цитатой из закона.
- `short_description` должно быть настоящим кратким описанием для пользователя:
  кто может получить льготу, что именно предоставляется, и при каком ключевом условии.
- `full_description` должно содержать подробное описание льготы по содержанию документа и важные детали для пользователя, а также способ получения, если он описан.
- Не возвращай заглушки вроде: "не указано", "неизвестно", "n/a", "unknown".
- Не копируй длинные фрагменты документа в `title` и `short_description`.

Правила заполнения:
- `required_documents`: извлекай только явно упомянутые документы, на русском языке.
- `processing_time`: укажи срок оказания услуги или рассмотрения, если он явно есть в тексте.
- булевы поля ставь в `true` только если условие явно следует из документа.
- `min_children_count`: укажи точный минимальный порог, если он есть, иначе 0.
- `required_properties_any`: укажи имущественные критерии, если они явно есть в документе.
- Если льгота федеральная, `region` и `required_region` обычно должны быть null.
- Если льгота региональная, используй регион из контекста папки и из текста документа максимально точно.

Правила полноты:
- Если льгота относится и к участникам СВО, и к членам семьи, укажи несколько значений в `allowed_roles`.
- Если льгота относится к семье погибшего, обязательно используй `familyOfDeceased`.
- Если из текста неочевиден статус службы, сделай максимально точный вывод по контексту, но не оставляй `allowed_service_statuses` пустым.
- Если из текста неочевидна группа получателей, сделай максимально точный вывод по контексту, но не оставляй `allowed_roles` пустым.

Важно:
- Не возвращай поля `source_path`, `level_hint`, `region_hint`, `document_text`.
- Верни именно структуру льготы, а не пересказ входных данных.
"""


REPAIR_PROMPT = """
Предыдущий ответ был невалидным.
Верни только корректный JSON-объект нужной структуры.
Не дублируй входные поля `source_path`, `level_hint`, `region_hint`, `document_text`.
Все пользовательские текстовые поля должны быть на русском языке.
"""


class BenefitExtraction(BaseModel):
    title: str = ""
    short_description: str = ""
    full_description: str = ""
    category: str = "social"

    allowed_roles: list[str] = Field(default_factory=list)
    allowed_service_statuses: list[str] = Field(default_factory=list)

    requires_disability: bool = False
    requires_veteran_status: bool = False
    requires_injury: bool = False
    requires_loan_or_credit: bool = False
    requires_own_housing: bool = False

    min_children_count: int = 0
    required_properties_any: list[str] = Field(default_factory=list)
    required_region: str | None = None
    region: str | None = None
    required_documents: list[str] = Field(default_factory=list)
    processing_time: str | None = None


class BenefitExtractor(Protocol):
    def extract(
        self,
        *,
        text: str,
        source_path: str,
        level_hint: str,
        region_hint: str | None,
    ) -> BenefitExtraction:
        ...


def _build_user_message_content(
    *,
    source_path: str,
    level_hint: str,
    region_hint: str | None,
    text: str,
) -> str:
    region_text = region_hint or "null"
    return (
        "Extract benefit data into the required JSON fields.\n"
        f"source_path: {source_path}\n"
        f"level_hint: {level_hint}\n"
        f"region_hint: {region_text}\n"
        "document_text:\n"
        f"{text}"
    )


def _validate_extraction_payload(raw_json: dict, source_text: str) -> tuple[bool, str]:
    if not isinstance(raw_json, dict):
        return False, "response is not an object"

    keys = set(raw_json.keys())
    if keys and keys.issubset({"source_path", "level_hint", "region_hint", "document_text"}):
        return False, "model echoed request context instead of extraction fields"

    missing = [field for field in EXTRACTION_REQUIRED_FIELDS if field not in raw_json]
    if missing:
        return False, f"missing required fields: {', '.join(sorted(missing))}"

    title = str(raw_json.get("title", "")).strip()
    short = str(raw_json.get("short_description", "")).strip()
    full = str(raw_json.get("full_description", "")).strip()
    if not title:
        return False, "title is empty"
    if not short:
        return False, "short_description is empty"
    if not full:
        return False, "full_description is empty"

    if len(short) > 320:
        return False, "short_description is too long"
    if len(title) > 180:
        return False, "title is too long"

    normalized_source = _normalize_free_text(source_text)
    normalized_title = _normalize_free_text(title)
    normalized_short = _normalize_free_text(short)
    if normalized_source and normalized_title and normalized_title in normalized_source and len(normalized_title) > 90:
        return False, "title looks like a copied fragment from source"
    if normalized_source and normalized_short and normalized_short in normalized_source and len(normalized_short) > 220:
        return False, "short_description looks like copied source text"

    roles = raw_json.get("allowed_roles")
    if not isinstance(roles, list) or not roles:
        return False, "allowed_roles must be a non-empty array"
    statuses = raw_json.get("allowed_service_statuses")
    if not isinstance(statuses, list) or not statuses:
        return False, "allowed_service_statuses must be a non-empty array"

    return True, ""


class _BaseHTTPBenefitExtractor:
    def __init__(
        self,
        *,
        timeout_seconds: float,
        max_retries: int,
        retry_base_delay_seconds: float,
        request_interval_seconds: float,
        response_log_enabled: bool,
        response_log_dir: str,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._retry_base_delay_seconds = max(0.1, retry_base_delay_seconds)
        self._request_interval_seconds = max(0.0, request_interval_seconds)
        self._next_request_monotonic = 0.0
        self._response_log_enabled = response_log_enabled
        self._response_log_dir = response_log_dir

    def _post_json_with_retries(
        self,
        *,
        url: str,
        payload: dict,
        headers: dict[str, str] | None,
        provider_name: str,
    ) -> dict:
        with httpx.Client(timeout=self._timeout_seconds) as client:
            for attempt in range(self._max_retries + 1):
                self._wait_for_request_slot()
                response = client.post(url=url, headers=headers, json=payload)

                if response.status_code == 429 or 500 <= response.status_code <= 599:
                    if attempt >= self._max_retries:
                        _raise_provider_http_error(response=response, provider_name=provider_name)
                    sleep_seconds = _compute_retry_sleep_seconds(
                        response=response,
                        attempt=attempt,
                        base_delay_seconds=self._retry_base_delay_seconds,
                    )
                    time.sleep(sleep_seconds)
                    continue

                if response.status_code >= 400:
                    _raise_provider_http_error(response=response, provider_name=provider_name)

                return response.json()

        raise RuntimeError(f"{provider_name} request failed after retries")

    def _wait_for_request_slot(self) -> None:
        if self._request_interval_seconds <= 0:
            return
        now = time.monotonic()
        if now < self._next_request_monotonic:
            time.sleep(self._next_request_monotonic - now)
            now = time.monotonic()
        self._next_request_monotonic = now + self._request_interval_seconds

    def _log_model_response(
        self,
        *,
        provider_name: str,
        model: str,
        source_path: str,
        response_json: dict,
        response_content: str,
    ) -> None:
        if not self._response_log_enabled:
            return
        if not self._response_log_dir.strip():
            return

        try:
            _write_ai_response_log(
                log_dir=self._response_log_dir,
                provider_name=provider_name,
                model=model,
                source_path=source_path,
                response_json=response_json,
                response_content=response_content,
            )
        except Exception:
            # Logging must never break import flow.
            return


class OpenAIBenefitExtractor(_BaseHTTPBenefitExtractor):
    def __init__(
        self,
        *,
        provider_name: str,
        provider_log_name: str,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
        max_retries: int,
        retry_base_delay_seconds: float,
        request_interval_seconds: float,
        response_log_enabled: bool,
        response_log_dir: str,
    ) -> None:
        super().__init__(
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_base_delay_seconds=retry_base_delay_seconds,
            request_interval_seconds=request_interval_seconds,
            response_log_enabled=response_log_enabled,
            response_log_dir=response_log_dir,
        )
        self._provider_name = provider_name
        self._provider_log_name = provider_log_name
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")

    def extract(
        self,
        *,
        text: str,
        source_path: str,
        level_hint: str,
        region_hint: str | None,
    ) -> BenefitExtraction:
        user_content = _build_user_message_content(
            source_path=source_path,
            level_hint=level_hint,
            region_hint=region_hint,
            text=text,
        )
        payload = {
            "model": self._model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        }

        data = self._post_json_with_retries(
            url=f"{self._base_url}/chat/completions",
            payload=payload,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            provider_name=self._provider_name,
        )
        raw_content = ""
        try:
            raw_content = _extract_openai_message_content(data)
        finally:
            self._log_model_response(
                provider_name=self._provider_log_name,
                model=self._model,
                source_path=source_path,
                response_json=data,
                response_content=raw_content,
            )
        raw_json = _extract_json_object(raw_content)
        valid, reason = _validate_extraction_payload(raw_json, text)
        if not valid:
            repair_payload = {
                "model": self._model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "system", "content": REPAIR_PROMPT},
                    {"role": "user", "content": user_content},
                    {"role": "assistant", "content": raw_content},
                    {"role": "user", "content": f"Fix the output. Validation error: {reason}"},
                ],
            }
            repair_data = self._post_json_with_retries(
                url=f"{self._base_url}/chat/completions",
                payload=repair_payload,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                provider_name=f"{self._provider_name}-repair",
            )
            repair_raw_content = ""
            try:
                repair_raw_content = _extract_openai_message_content(repair_data)
            finally:
                self._log_model_response(
                    provider_name=f"{self._provider_log_name}-repair",
                    model=self._model,
                    source_path=source_path,
                    response_json=repair_data,
                    response_content=repair_raw_content,
                )
            raw_json = _extract_json_object(repair_raw_content)
            valid, reason = _validate_extraction_payload(raw_json, text)
            if not valid:
                raise ValueError(f"{self._provider_name} returned invalid extraction payload: {reason}")
        return BenefitExtraction.model_validate(raw_json)


class OllamaBenefitExtractor(_BaseHTTPBenefitExtractor):
    def __init__(
        self,
        *,
        model: str,
        base_url: str,
        timeout_seconds: float,
        max_retries: int,
        retry_base_delay_seconds: float,
        request_interval_seconds: float,
        num_gpu: int,
        num_ctx: int,
        cpu_fallback_on_gpu_oom: bool,
        response_log_enabled: bool,
        response_log_dir: str,
    ) -> None:
        super().__init__(
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            retry_base_delay_seconds=retry_base_delay_seconds,
            request_interval_seconds=request_interval_seconds,
            response_log_enabled=response_log_enabled,
            response_log_dir=response_log_dir,
        )
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._num_gpu = num_gpu
        self._num_ctx = num_ctx
        self._cpu_fallback_on_gpu_oom = cpu_fallback_on_gpu_oom

    def extract(
        self,
        *,
        text: str,
        source_path: str,
        level_hint: str,
        region_hint: str | None,
    ) -> BenefitExtraction:
        payload = self._build_payload(
            text=text,
            source_path=source_path,
            level_hint=level_hint,
            region_hint=region_hint,
            force_cpu=False,
            repair_reason=None,
            previous_output=None,
        )

        try:
            data = self._post_json_with_retries(
                url=f"{self._base_url}/api/chat",
                payload=payload,
                headers={"Content-Type": "application/json"},
                provider_name="Ollama",
            )
        except RuntimeError as exc:
            if not self._should_retry_on_cpu(exc):
                raise
            cpu_payload = self._build_payload(
                text=text,
                source_path=source_path,
                level_hint=level_hint,
                region_hint=region_hint,
                force_cpu=True,
                repair_reason=None,
                previous_output=None,
            )
            data = self._post_json_with_retries(
                url=f"{self._base_url}/api/chat",
                payload=cpu_payload,
                headers={"Content-Type": "application/json"},
                provider_name="Ollama (cpu-fallback)",
            )

        raw_content = ""
        try:
            raw_content = _extract_ollama_message_content(data)
        finally:
            self._log_model_response(
                provider_name="ollama",
                model=self._model,
                source_path=source_path,
                response_json=data,
                response_content=raw_content,
            )
        raw_json = _extract_json_object(raw_content)
        valid, reason = _validate_extraction_payload(raw_json, text)
        if not valid:
            repair_payload = self._build_payload(
                text=text,
                source_path=source_path,
                level_hint=level_hint,
                region_hint=region_hint,
                force_cpu=False,
                repair_reason=reason,
                previous_output=raw_content,
            )
            repair_data = self._post_json_with_retries(
                url=f"{self._base_url}/api/chat",
                payload=repair_payload,
                headers={"Content-Type": "application/json"},
                provider_name="Ollama-repair",
            )
            repair_raw_content = ""
            try:
                repair_raw_content = _extract_ollama_message_content(repair_data)
            finally:
                self._log_model_response(
                    provider_name="ollama-repair",
                    model=self._model,
                    source_path=source_path,
                    response_json=repair_data,
                    response_content=repair_raw_content,
                )
            raw_json = _extract_json_object(repair_raw_content)
            valid, reason = _validate_extraction_payload(raw_json, text)
            if not valid:
                raise ValueError(f"Ollama returned invalid extraction payload: {reason}")
        return BenefitExtraction.model_validate(raw_json)

    def _build_payload(
        self,
        *,
        text: str,
        source_path: str,
        level_hint: str,
        region_hint: str | None,
        force_cpu: bool,
        repair_reason: str | None,
        previous_output: str | None,
    ) -> dict:
        user_content = _build_user_message_content(
            source_path=source_path,
            level_hint=level_hint,
            region_hint=region_hint,
            text=text,
        )

        options: dict[str, object] = {
            "temperature": 0,
        }
        if self._num_ctx > 0:
            options["num_ctx"] = self._num_ctx

        if force_cpu:
            options["num_gpu"] = 0
        elif self._num_gpu >= 0:
            options["num_gpu"] = self._num_gpu

        messages: list[dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

        if repair_reason is not None:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "system", "content": REPAIR_PROMPT},
                {"role": "user", "content": user_content},
                {"role": "assistant", "content": previous_output or ""},
                {"role": "user", "content": f"Fix the output. Validation error: {repair_reason}"},
            ]

        return {
            "model": self._model,
            "stream": False,
            "format": EXTRACTION_JSON_SCHEMA,
            "messages": messages,
            "options": options,
        }

    def _should_retry_on_cpu(self, exc: RuntimeError) -> bool:
        if not self._cpu_fallback_on_gpu_oom:
            return False
        if self._num_gpu == 0:
            return False
        return _is_ollama_gpu_oom_error(str(exc))


def build_default_extractor(settings: Settings | None = None) -> BenefitExtractor:
    cfg = settings or get_settings()
    provider = cfg.llm_provider.strip().lower()

    if provider == "proxyapi":
        api_key = cfg.proxyapi_api_key.strip()
        if not api_key:
            raise ValueError("PROXYAPI_API_KEY is not configured")
        return OpenAIBenefitExtractor(
            provider_name="ProxyAPI",
            provider_log_name="proxyapi",
            api_key=api_key,
            model=cfg.proxyapi_model,
            base_url=cfg.proxyapi_base_url,
            timeout_seconds=cfg.proxyapi_timeout_seconds,
            max_retries=cfg.proxyapi_max_retries,
            retry_base_delay_seconds=cfg.proxyapi_retry_base_delay_seconds,
            request_interval_seconds=cfg.proxyapi_request_interval_seconds,
            response_log_enabled=cfg.ai_response_log_enabled,
            response_log_dir=cfg.ai_response_log_dir,
        )

    if provider == "openai":
        api_key = cfg.openai_api_key.strip()
        if not api_key:
            raise ValueError("OPENAI_API_KEY is not configured")
        return OpenAIBenefitExtractor(
            provider_name="OpenAI",
            provider_log_name="openai",
            api_key=api_key,
            model=cfg.openai_model,
            base_url=cfg.openai_base_url,
            timeout_seconds=cfg.openai_timeout_seconds,
            max_retries=cfg.openai_max_retries,
            retry_base_delay_seconds=cfg.openai_retry_base_delay_seconds,
            request_interval_seconds=cfg.openai_request_interval_seconds,
            response_log_enabled=cfg.ai_response_log_enabled,
            response_log_dir=cfg.ai_response_log_dir,
        )

    if provider == "ollama":
        return OllamaBenefitExtractor(
            model=cfg.ollama_model,
            base_url=cfg.ollama_base_url,
            timeout_seconds=cfg.ollama_timeout_seconds,
            max_retries=cfg.ollama_max_retries,
            retry_base_delay_seconds=cfg.ollama_retry_base_delay_seconds,
            request_interval_seconds=cfg.ollama_request_interval_seconds,
            num_gpu=cfg.ollama_num_gpu,
            num_ctx=cfg.ollama_num_ctx,
            cpu_fallback_on_gpu_oom=cfg.ollama_cpu_fallback_on_gpu_oom,
            response_log_enabled=cfg.ai_response_log_enabled,
            response_log_dir=cfg.ai_response_log_dir,
        )

    raise ValueError("LLM_PROVIDER must be 'proxyapi', 'openai' or 'ollama'")


def resolve_benefits_root_path(folder_path: str) -> Path:
    root = Path(folder_path).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    return root.resolve()


def import_benefits_docx_folder(
    db: Session,
    folder_path: str,
    extractor: BenefitExtractor | None = None,
) -> dict:
    root = resolve_benefits_root_path(folder_path)

    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {root}")
    if not root.is_dir():
        raise ValueError(f"Path is not a folder: {root}")

    docx_files = sorted(root.rglob("*.docx"), key=lambda p: p.as_posix().lower())
    if not docx_files:
        return {"processed": 0, "imported": 0, "updated": 0, "errors": ["No .docx files found"]}

    extractor = extractor or build_default_extractor()
    return _import_benefits_docx_files(db=db, root=root, docx_files=docx_files, extractor=extractor)


def import_benefits_docx_paths(
    db: Session,
    folder_path: str,
    relative_paths: list[str],
    extractor: BenefitExtractor | None = None,
) -> dict:
    root = resolve_benefits_root_path(folder_path)
    if not root.exists():
        raise FileNotFoundError(f"Folder not found: {root}")
    if not root.is_dir():
        raise ValueError(f"Path is not a folder: {root}")

    docx_files: list[Path] = []
    seen: set[str] = set()
    errors: list[str] = []
    for relative_path in relative_paths:
        rel = (relative_path or "").strip().replace("\\", "/")
        if not rel:
            errors.append("Empty relative path")
            continue
        if rel in seen:
            continue
        seen.add(rel)
        path = (root / Path(rel)).resolve()
        try:
            path.relative_to(root)
        except ValueError:
            errors.append(f"Path escapes benefits root: {relative_path}")
            continue
        if not path.exists():
            errors.append(f"File not found: {relative_path}")
            continue
        if not path.is_file():
            errors.append(f"Path is not a file: {relative_path}")
            continue
        if path.suffix.lower() != ".docx":
            errors.append(f"Unsupported file type: {relative_path}")
            continue
        docx_files.append(path)

    if not docx_files and errors:
        return {"processed": 0, "imported": 0, "updated": 0, "errors": errors}

    extractor = extractor or build_default_extractor()
    result = _import_benefits_docx_files(db=db, root=root, docx_files=docx_files, extractor=extractor)
    result["errors"] = errors + result["errors"]
    return result


def import_benefit_source_text(
    db: Session,
    *,
    source_text: str,
    source_link: str,
    source_name: str,
    level: str,
    region_hint: str | None = None,
    extractor: BenefitExtractor | None = None,
) -> dict:
    text = source_text.strip()
    if not text:
        raise ValueError("Source text is empty")

    extractor = extractor or build_default_extractor()
    operation = _import_single_benefit_source(
        db=db,
        text=text,
        source_name=source_name,
        source_link=source_link,
        level=level,
        region_hint=region_hint,
        extractor=extractor,
    )
    db.commit()
    return {
        "processed": 1,
        "imported": 1 if operation == "imported" else 0,
        "updated": 1 if operation == "updated" else 0,
        "errors": [],
    }


def _import_benefits_docx_files(
    *,
    db: Session,
    root: Path,
    docx_files: list[Path],
    extractor: BenefitExtractor,
) -> dict:

    imported = 0
    updated = 0
    errors: list[str] = []

    for path in docx_files:
        try:
            level, region_hint = _detect_level_and_region(path, root)
            source_link = path.relative_to(root).as_posix()
            text = read_docx_text(path)
            if not text.strip():
                raise ValueError("Document is empty")
            operation = _import_single_benefit_source(
                db=db,
                text=text,
                source_name=path.name,
                source_link=source_link,
                level=level,
                region_hint=region_hint,
                extractor=extractor,
            )
            if operation == "imported":
                imported += 1
            elif operation == "updated":
                updated += 1

        except Exception as exc:
            errors.append(f"{path}: {exc}")

    db.commit()
    return {
        "processed": len(docx_files),
        "imported": imported,
        "updated": updated,
        "errors": errors,
    }


def _import_single_benefit_source(
    *,
    db: Session,
    text: str,
    source_name: str,
    source_link: str,
    level: str,
    region_hint: str | None,
    extractor: BenefitExtractor,
) -> str:
    extracted = extractor.extract(
        text=text,
        source_path=source_link,
        level_hint=level,
        region_hint=region_hint,
    )
    payload = _normalize_payload(
        source_file=Path(source_name),
        text=text,
        extracted=extracted,
        level=level,
        region_hint=region_hint,
        source_link=source_link,
    )

    with db.begin_nested():
        obj = db.execute(select(Benefit).where(Benefit.source_link == source_link)).scalars().first()
        operation = ""
        if obj is None:
            benefit_id = _make_deterministic_id(db=db, source_link=source_link)
            obj = Benefit(id=benefit_id, **payload)
            db.add(obj)
            operation = "imported"
        else:
            _apply_payload(obj, payload)
            operation = "updated"

        db.flush()
        return operation


def read_docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            xml_bytes = zf.read("word/document.xml")
    except KeyError as exc:
        raise ValueError("word/document.xml not found in DOCX") from exc
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid DOCX file") from exc

    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines: list[str] = []
    for paragraph in root.findall(".//w:p", ns):
        parts = [node.text for node in paragraph.findall(".//w:t", ns) if node.text]
        if parts:
            lines.append("".join(parts).strip())
    return "\n".join([line for line in lines if line])


def _detect_level_and_region(path: Path, root: Path) -> tuple[str, str | None]:
    rel_parts = path.relative_to(root).parts
    if len(rel_parts) < 2:
        raise ValueError("File must be inside a level folder")

    level_folder = _normalize_text(rel_parts[0])
    if "федерал" in level_folder:
        return "federal", None
    if "регион" in level_folder:
        if len(rel_parts) < 3:
            raise ValueError("Regional doc must be in 'Региональные льготы/<Регион>/*.docx'")
        region_name = rel_parts[1].strip()
        if not region_name:
            raise ValueError("Region folder name is empty")
        return "regional", region_name
    raise ValueError(
        "Cannot detect level: expected first folder with 'Федеральные' or 'Региональные' in name"
    )


def _normalize_payload(
    *,
    source_file: Path,
    text: str,
    extracted: BenefitExtraction,
    level: str,
    region_hint: str | None,
    source_link: str,
) -> dict:
    title = extracted.title.strip() or _build_fallback_title(text, source_file.stem)
    short_description = extracted.short_description.strip() or _build_fallback_short_description(text, title)
    full_description = extracted.full_description.strip() or text.strip()
    category = _normalize_category(extracted.category)
    allowed_roles = _normalize_allowed_roles(extracted.allowed_roles, text)
    allowed_service_statuses = _normalize_service_statuses(extracted.allowed_service_statuses, text)

    region_value: str | None = None
    required_region_value: str | None = None
    if level == "regional":
        region_value = (region_hint or extracted.region or extracted.required_region or "").strip() or None
        required_region_value = (extracted.required_region or region_value or "").strip() or None

    return {
        "title": title,
        "short_description": short_description,
        "full_description": full_description,
        "category": category,
        "level": level,
        "allowed_roles": allowed_roles,
        "allowed_service_statuses": allowed_service_statuses,
        "requires_disability": bool(extracted.requires_disability),
        "requires_veteran_status": bool(extracted.requires_veteran_status),
        "requires_injury": bool(extracted.requires_injury),
        "requires_loan_or_credit": bool(extracted.requires_loan_or_credit),
        "requires_own_housing": bool(extracted.requires_own_housing),
        "min_children_count": max(0, int(extracted.min_children_count)),
        "required_properties_any": _clean_list(extracted.required_properties_any),
        "required_region": required_region_value,
        "region": region_value,
        "required_documents": _clean_list(extracted.required_documents),
        "processing_time": (extracted.processing_time or "").strip() or None,
        "source_link": source_link,
    }


def _build_fallback_title(text: str, default: str) -> str:
    normalized = _normalize_free_text(text)
    if not normalized:
        return default

    sentences = _split_sentences(normalized)
    if sentences:
        candidate = sentences[0]
    else:
        candidate = normalized

    candidate = candidate.strip(" .,:;!-")
    if len(candidate) > 120:
        candidate = candidate[:117].rstrip() + "..."
    return candidate or default


def _build_fallback_short_description(text: str, title: str) -> str:
    normalized = _normalize_free_text(text)
    if not normalized:
        return title

    sentences = _split_sentences(normalized)
    if not sentences:
        return title

    summary_parts: list[str] = []
    for sentence in sentences:
        if sentence and sentence.lower() != title.lower():
            summary_parts.append(sentence)
        if len(summary_parts) >= 2:
            break

    if not summary_parts:
        summary_parts = [sentences[0]]

    summary = " ".join(summary_parts).strip()
    if len(summary) > 280:
        summary = summary[:277].rstrip() + "..."
    return summary


def _normalize_allowed_roles(values: list[str], text: str) -> list[str]:
    normalized_values: list[str] = []
    for value in values:
        mapped = _map_role_value(value)
        if mapped:
            normalized_values.append(mapped)

    normalized_values = [x for x in _clean_list(normalized_values) if x in ALLOWED_ROLE_VALUES]
    if normalized_values:
        return normalized_values

    inferred = _infer_roles_from_text(text)
    if inferred:
        return inferred
    return ["participant"]


def _normalize_service_statuses(values: list[str], text: str) -> list[str]:
    normalized_values: list[str] = []
    for value in values:
        mapped = _map_service_status_value(value)
        if mapped:
            normalized_values.append(mapped)

    normalized_values = _clean_list(normalized_values)
    if normalized_values:
        return normalized_values

    inferred = _infer_service_statuses_from_text(text)
    if inferred:
        return inferred
    return ["active"]


def _map_role_value(value: str) -> str | None:
    v = _normalize_text(value)
    if not v:
        return None

    direct_map = {
        "participant": "participant",
        "familyofdeceased": "familyOfDeceased",
        "familymember": "familyMember",
    }
    if v in direct_map:
        return direct_map[v]

    if any(token in v for token in {"погиб", "умерш", "deceased", "widow", "widower"}):
        return "familyOfDeceased"
    if any(token in v for token in {"сем", "родствен", "family", "spouse", "child", "parent"}):
        return "familyMember"
    if any(token in v for token in {"участ", "военнослуж", "ветеран", "participant", "soldier", "svo"}):
        return "participant"
    return None


def _map_service_status_value(value: str) -> str | None:
    v = _normalize_text(value)
    if not v:
        return None

    if v in SERVICE_STATUS_VALUES:
        return v

    if any(token in v for token in {"демоб", "уволен", "reserve", "retired", "demobil"}):
        return "demobilized"
    if any(token in v for token in {"ветеран", "veteran"}):
        return "veteran"
    if any(token in v for token in {"погиб", "умерш", "deceased", "fallen", "killed"}):
        return "deceased"
    if any(token in v for token in {"active", "служб", "контракт", "mobilized", "действующ"}):
        return "active"
    return None


def _infer_roles_from_text(text: str) -> list[str]:
    t = _normalize_text(text)
    roles: list[str] = []
    if any(token in t for token in {"погиб", "умерш", "посмерт", "семь погиб"}):
        roles.append("familyOfDeceased")
    if any(token in t for token in {"семь", "член сем", "супруг", "дет", "родител", "вдов"}):
        roles.append("familyMember")
    if any(token in t for token in {"участ", "военнослуж", "ветеран", "сво", "мобилиз"}):
        roles.append("participant")

    roles = _clean_list(roles)
    if roles:
        return roles
    return []


def _infer_service_statuses_from_text(text: str) -> list[str]:
    t = _normalize_text(text)
    statuses: list[str] = []
    if any(token in t for token in {"демоб", "уволен с военной", "после службы", "запас"}):
        statuses.append("demobilized")
    if any(token in t for token in {"ветеран"}):
        statuses.append("veteran")
    if any(token in t for token in {"погиб", "умерш", "посмерт", "павш"}):
        statuses.append("deceased")
    if any(token in t for token in {"проходящ", "действующ", "военную службу", "контракт", "мобилиз"}):
        statuses.append("active")

    statuses = _clean_list(statuses)
    if statuses:
        return statuses
    return []


def _normalize_free_text(text: str) -> str:
    return " ".join(text.split())


def _split_sentences(text: str) -> list[str]:
    raw = (
        text.replace("!", ".")
        .replace("?", ".")
        .replace(";", ".")
        .replace("\n", " ")
    )
    parts = [x.strip(" .") for x in raw.split(".")]
    return [x for x in parts if x]


def _clean_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        item = value.strip()
        if not item:
            continue
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _normalize_category(value: str) -> str:
    v = _normalize_text(value)
    if not v:
        return "social"
    if v in CATEGORY_VALUES:
        return v

    if any(token in v for token in {"финанс", "выплат", "денеж", "financial"}):
        return "financial"
    if any(token in v for token in {"налог", "tax"}):
        return "tax"
    if any(token in v for token in {"жиль", "ипотек", "housing"}):
        return "housing"
    if any(token in v for token in {"мед", "лекар", "реабил", "medical"}):
        return "medical"
    return "social"


def _normalize_text(value: str) -> str:
    return value.strip().lower().replace("ё", "е")


def _cut_text(text: str, limit: int) -> str:
    if limit <= 3:
        return text[:limit]
    value = " ".join(text.split())
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def _make_deterministic_id(*, db: Session, source_link: str) -> int:
    for nonce in range(1000):
        base = source_link if nonce == 0 else f"{source_link}#{nonce}"
        digest = hashlib.sha1(base.encode("utf-8")).hexdigest()
        candidate = int(digest[:15], 16) or 1

        existing = db.get(Benefit, candidate)
        if existing is None or existing.source_link == source_link:
            return candidate
    raise RuntimeError(f"Unable to generate unique id for source_link={source_link}")


def _apply_payload(obj: Benefit, payload: dict) -> None:
    obj.title = payload["title"]
    obj.short_description = payload["short_description"]
    obj.full_description = payload["full_description"]
    obj.category = payload["category"]
    obj.level = payload["level"]
    obj.allowed_roles = payload["allowed_roles"]
    obj.allowed_service_statuses = payload["allowed_service_statuses"]
    obj.requires_disability = payload["requires_disability"]
    obj.requires_veteran_status = payload["requires_veteran_status"]
    obj.requires_injury = payload["requires_injury"]
    obj.requires_loan_or_credit = payload["requires_loan_or_credit"]
    obj.requires_own_housing = payload["requires_own_housing"]
    obj.min_children_count = payload["min_children_count"]
    obj.required_properties_any = payload["required_properties_any"]
    obj.required_region = payload["required_region"]
    obj.region = payload["region"]
    obj.required_documents = payload["required_documents"]
    obj.processing_time = payload["processing_time"]
    obj.source_link = payload["source_link"]


def _extract_openai_message_content(response_json: dict) -> str:
    choices = response_json.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("OpenAI response does not contain choices")
    message = choices[0].get("message", {})
    content = message.get("content", "")

    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for chunk in content:
            if isinstance(chunk, dict) and chunk.get("type") == "text":
                parts.append(str(chunk.get("text", "")))
        return "\n".join(parts).strip()

    raise ValueError("Unexpected OpenAI message content format")


def _extract_ollama_message_content(response_json: dict) -> str:
    message = response_json.get("message")
    if not isinstance(message, dict):
        raise ValueError("Ollama response does not contain message")
    content = message.get("content")
    if not isinstance(content, str):
        raise ValueError("Ollama response does not contain text content")
    return content


def _extract_json_object(text: str) -> dict:
    text = text.strip()
    if not text:
        raise ValueError("Empty model response")

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Model response is not valid JSON")
        return json.loads(text[start : end + 1])


def _compute_retry_sleep_seconds(
    *,
    response: httpx.Response,
    attempt: int,
    base_delay_seconds: float,
) -> float:
    retry_after = response.headers.get("retry-after")
    retry_after_seconds = _parse_retry_after_seconds(retry_after)
    if retry_after_seconds is not None:
        return max(0.1, retry_after_seconds)

    exponential = base_delay_seconds * math.pow(2, max(0, attempt))
    return max(0.1, min(exponential, 60.0))


def _parse_retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None

    raw = value.strip()
    if not raw:
        return None

    try:
        seconds = float(raw)
        if seconds >= 0:
            return seconds
    except ValueError:
        pass

    try:
        dt = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None

    wait = dt.timestamp() - time.time()
    if wait < 0:
        return 0.0
    return wait


def _raise_provider_http_error(*, response: httpx.Response, provider_name: str) -> None:
    detail = _extract_error_text(response)
    raise RuntimeError(f"{provider_name} HTTP {response.status_code}: {detail}")


def _extract_error_text(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except Exception:
        text = (response.text or "").strip()
        return text or "Unknown error"

    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            message = err.get("message")
            if isinstance(message, str) and message.strip():
                return message
        if isinstance(err, str) and err.strip():
            return err

    text = (response.text or "").strip()
    return text or "Unknown error"


def _write_ai_response_log(
    *,
    log_dir: str,
    provider_name: str,
    model: str,
    source_path: str,
    response_json: dict,
    response_content: str,
) -> None:
    root = Path(log_dir).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    root.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    safe_source = _to_safe_filename(source_path)[:120]
    file_name = f"{ts}_{provider_name}_{safe_source}.json"
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "provider": provider_name,
        "model": model,
        "source_path": source_path,
        "response_content": response_content,
        "response_json": response_json,
    }
    (root / file_name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _to_safe_filename(value: str) -> str:
    safe_chars = []
    for char in value:
        if char.isalnum() or char in {"-", "_", "."}:
            safe_chars.append(char)
        else:
            safe_chars.append("_")
    result = "".join(safe_chars).strip("._")
    return result or "response"


def _is_ollama_gpu_oom_error(message: str) -> bool:
    text = message.lower()
    return (
        "unable to allocate cuda" in text
        or "cuda out of memory" in text
        or "error loading model" in text and "cuda" in text
    )
