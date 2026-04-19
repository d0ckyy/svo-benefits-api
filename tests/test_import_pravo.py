from app.db.models.benefit import Benefit
from app.services.pravo_import import _detect_svo_markers


def test_detect_svo_markers_finds_explicit_reference():
    markers = _detect_svo_markers(
        title="О мерах поддержки участников специальной военной операции",
        text="Гражданам, принимающим участие в специальной военной операции, предоставляются выплаты.",
    )
    assert "специальная военная операция" in markers


def test_import_pravo_url_skips_non_svo_document(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "app.services.pravo_import.fetch_pravo_document",
        lambda url: {
            "page_url": url,
            "pdf_url": None,
            "document_id": "0001202504210021",
            "title": "О внесении изменений в налоговое законодательство",
            "text": "Настоящий федеральный закон регулирует налоговые ставки и порядок представления отчетности.",
        },
    )

    called = {"count": 0}

    def _unexpected_import(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("import_benefit_source_text must not be called for non-SVO documents")

    monkeypatch.setattr("app.services.pravo_import.import_benefit_source_text", _unexpected_import)

    response = client.post(
        "/api/v1/admin/benefits/import-pravo-url",
        json={
            "url": "http://publication.pravo.gov.ru/document/0001202504210021",
            "level": "federal",
        },
    )
    assert response.status_code == 200

    body = response.json()
    assert body["processed"] == 1
    assert body["imported"] == 0
    assert body["updated"] == 0
    assert body["skipped"] == 1
    assert body["errors"] == []
    assert "не содержит явных упоминаний СВО" in body["reason"]
    assert body["source"]["document_id"] == "0001202504210021"
    assert called["count"] == 0
    assert db_session.query(Benefit).count() == 0
