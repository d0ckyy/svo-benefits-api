from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import httpx
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.services.docx_ai_import import BenefitExtractor, import_benefit_source_text


PRAVO_ALLOWED_HOSTS = {"publication.pravo.gov.ru", "www.publication.pravo.gov.ru"}
PRAVO_DOCUMENT_RE = re.compile(r"/document/(\d+)")
PRAVO_USER_AGENT = "svo-benefits-api/1.0"
PRAVO_SVO_MARKERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("сво", re.compile(r"\bсво\b", re.IGNORECASE)),
    ("специальная военная операция", re.compile(r"специаль\w*\s+военн\w*\s+операц\w*", re.IGNORECASE)),
    ("участники сво", re.compile(r"участник\w*\s+(?:специаль\w*\s+военн\w*\s+операц\w*|сво)\b", re.IGNORECASE)),
    (
        "выполнение задач сво",
        re.compile(r"выполн\w*\s+задач\w*.*(?:специаль\w*\s+военн\w*\s+операц\w*|\bсво\b)", re.IGNORECASE),
    ),
    ("мобилизованные", re.compile(r"мобилизован\w*", re.IGNORECASE)),
    ("добровольческие формирования", re.compile(r"добровольческ\w*\s+формирован\w*", re.IGNORECASE)),
    (
        "территории проведения сво",
        re.compile(
            r"(?:украин\w*|донецк\w+\s+народн\w+\s+республик\w+|луганск\w+\s+народн\w+\s+республик\w+|"
            r"запорожск\w+\s+област\w+|херсонск\w+\s+област\w+).{0,80}"
            r"(?:боев\w+\s+действ\w+|военн\w+\s+операц\w+|выполн\w*\s+задач\w*)",
            re.IGNORECASE,
        ),
    ),
)


def import_pravo_document_url(
    db: Session,
    *,
    url: str,
    level: str = "federal",
    region_hint: str | None = None,
    extractor: BenefitExtractor | None = None,
) -> dict:
    cleaned_url = _validate_pravo_url(url)
    normalized_level = (level or "").strip().lower()
    if normalized_level not in {"federal", "regional"}:
        raise ValueError("level must be 'federal' or 'regional'")
    fetched = fetch_pravo_document(cleaned_url)
    source = {
        "page_url": fetched["page_url"],
        "pdf_url": fetched["pdf_url"],
        "title": fetched["title"],
        "document_id": fetched["document_id"],
    }
    matched_markers = _detect_svo_markers(title=fetched["title"], text=fetched["text"])
    if not matched_markers:
        return {
            "processed": 1,
            "imported": 0,
            "updated": 0,
            "skipped": 1,
            "errors": [],
            "reason": "Документ не содержит явных упоминаний СВО или связанных формулировок, импорт пропущен.",
            "source": source,
        }

    source_name = f"{fetched['document_id'] or 'pravo_document'}.txt"
    source_text = _build_source_text(
        title=fetched["title"],
        page_url=fetched["page_url"],
        pdf_url=fetched["pdf_url"],
        text=fetched["text"],
    )
    result = import_benefit_source_text(
        db,
        source_text=source_text,
        source_link=fetched["page_url"],
        source_name=source_name,
        level=normalized_level,
        region_hint=region_hint,
        extractor=extractor,
    )
    result["skipped"] = 0
    result["matched_markers"] = matched_markers
    result["source"] = source
    return result


def fetch_pravo_document(url: str) -> dict:
    with httpx.Client(
        timeout=60.0,
        follow_redirects=True,
        headers={"User-Agent": PRAVO_USER_AGENT},
    ) as client:
        response = client.get(url)
        response.raise_for_status()

        html = response.text
        page_url = str(response.url)
        document_id = _extract_document_id(page_url)

        soup = BeautifulSoup(html, "html.parser")
        title = _extract_title(soup) or document_id or "Документ pravo.gov.ru"
        html_text = _extract_main_text(soup)
        pdf_url = _extract_pdf_url(soup=soup, page_url=page_url, document_id=document_id)
        pdf_text = ""
        if pdf_url:
            try:
                pdf_text = _fetch_pdf_text(client=client, pdf_url=pdf_url)
            except Exception:
                pdf_text = ""

    extracted_text = pdf_text if len(pdf_text.strip()) >= max(500, len(html_text.strip())) else html_text
    extracted_text = extracted_text.strip()
    if not extracted_text:
        raise ValueError("Could not extract document text from pravo.gov.ru")

    return {
        "page_url": page_url,
        "pdf_url": pdf_url,
        "document_id": document_id,
        "title": title,
        "text": extracted_text,
    }


def _validate_pravo_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL is required")

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http/https URLs are supported")
    if parsed.netloc.lower() not in PRAVO_ALLOWED_HOSTS:
        raise ValueError("Only publication.pravo.gov.ru URLs are supported")
    if not PRAVO_DOCUMENT_RE.search(parsed.path):
        raise ValueError("URL must point to a pravo.gov.ru document page")
    return cleaned


def _extract_document_id(url: str) -> str | None:
    parsed = urlparse(url)
    match = PRAVO_DOCUMENT_RE.search(parsed.path)
    return match.group(1) if match else None


def _extract_title(soup: BeautifulSoup) -> str:
    candidates = [
        soup.find("meta", attrs={"property": "og:title"}),
        soup.find("meta", attrs={"name": "title"}),
    ]
    for meta in candidates:
        if meta and meta.get("content"):
            title = _normalize_text(meta["content"])
            if title:
                return title

    for tag_name in ("h1", "title"):
        tag = soup.find(tag_name)
        if tag:
            title = _normalize_text(tag.get_text(" ", strip=True))
            if title:
                return title
    return ""


def _extract_main_text(soup: BeautifulSoup) -> str:
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    selectors = [
        {"id": "content"},
        {"class": "document-text"},
        {"class": "text-document"},
        {"class": "document-content"},
    ]
    candidates: list[str] = []
    for selector in selectors:
        node = soup.find(attrs=selector)
        if node:
            text = _normalize_text(node.get_text("\n", strip=True))
            if text:
                candidates.append(text)

    if not candidates:
        body = soup.body or soup
        block_candidates = []
        for node in body.find_all(["article", "main", "section", "div"], limit=250):
            text = _normalize_text(node.get_text("\n", strip=True))
            if len(text) >= 400:
                block_candidates.append(text)
        candidates.extend(sorted(block_candidates, key=len, reverse=True)[:5])

    if not candidates:
        return ""

    candidates = [_strip_pravo_boilerplate(text) for text in candidates]
    candidates = [text for text in candidates if len(text) >= 200]
    return max(candidates, key=len) if candidates else ""


def _extract_pdf_url(*, soup: BeautifulSoup, page_url: str, document_id: str | None) -> str | None:
    ranked: list[str] = []
    for link in soup.find_all("a", href=True):
        href = link.get("href", "").strip()
        if not href:
            continue
        absolute = urljoin(page_url, href)
        lowered = absolute.lower()
        link_text = _normalize_text(link.get_text(" ", strip=True)).lower()
        if ".pdf" in lowered or "pdf" in link_text:
            ranked.append(absolute)
            continue
        if document_id and document_id in absolute and absolute != page_url:
            ranked.append(absolute)

    for candidate in ranked:
        if candidate.lower().endswith(".pdf"):
            return candidate
    return ranked[0] if ranked else None


def _fetch_pdf_text(*, client: httpx.Client, pdf_url: str) -> str:
    response = client.get(pdf_url)
    response.raise_for_status()
    reader = PdfReader(BytesIO(response.content))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return _normalize_text("\n".join(pages))


def _build_source_text(*, title: str, page_url: str, pdf_url: str | None, text: str) -> str:
    parts = [
        f"Источник: {page_url}",
    ]
    if pdf_url:
        parts.append(f"PDF: {pdf_url}")
    if title:
        parts.append(f"Название документа: {title}")
    parts.append("Текст документа:")
    parts.append(text.strip())
    return "\n\n".join(parts)


def _detect_svo_markers(*, title: str, text: str) -> list[str]:
    haystack = _normalize_compare_text("\n".join(part for part in (title, text) if part))
    if not haystack:
        return []

    matched: list[str] = []
    for label, pattern in PRAVO_SVO_MARKERS:
        if pattern.search(haystack):
            matched.append(label)
    return matched


def _strip_pravo_boilerplate(text: str) -> str:
    lines = []
    for line in text.splitlines():
        value = line.strip()
        if not value:
            continue
        lowered = value.lower()
        if lowered in {
            "официальное опубликование правовых актов",
            "официальное опубликование",
            "сегодня",
            "неделя",
            "месяц",
            "поиск",
            "календарь опубликования",
        }:
            continue
        lines.append(value)
    return "\n".join(lines)


def _normalize_text(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text or "").replace("\r", "").strip()


def _normalize_compare_text(text: str) -> str:
    value = _normalize_text(text).lower().replace("ё", "е")
    return re.sub(r"\s+", " ", value)
