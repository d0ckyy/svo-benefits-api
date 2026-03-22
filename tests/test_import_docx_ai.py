import zipfile
from pathlib import Path

from app.db.models.benefit import Benefit
from app.services.docx_ai_import import BenefitExtraction


def _write_docx(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = []
    for line in [x.strip() for x in text.splitlines() if x.strip()]:
        safe = (
            line.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        paragraphs.append(f"<w:p><w:r><w:t>{safe}</w:t></w:r></w:p>")

    if not paragraphs:
        paragraphs = ["<w:p><w:r><w:t></w:t></w:r></w:p>"]

    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        f"{''.join(paragraphs)}"
        "</w:body>"
        "</w:document>"
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml)


def test_import_docx_folder_ai(client, db_session, monkeypatch, tmp_path):
    root = tmp_path / "Льготы"
    federal_file = root / "Федеральные льготы" / "1.docx"
    mordovia_file = root / "Региональные льготы" / "Республика Мордовия" / "1.docx"

    _write_docx(federal_file, "Федеральная выплата участнику СВО")
    _write_docx(mordovia_file, "Региональная льгота на жилье")

    state = {"version": 1}

    class FakeExtractor:
        def extract(self, *, text: str, source_path: str, level_hint: str, region_hint: str | None):
            suffix = f"v{state['version']}"
            if level_hint == "federal":
                return BenefitExtraction(
                    title=f"Федеральная льгота {suffix}",
                    short_description=f"Коротко {suffix}",
                    full_description=f"Полное описание {suffix}",
                    category="financial",
                    allowed_roles=["participant"],
                    allowed_service_statuses=["active"],
                    required_documents=["паспорт"],
                    processing_time="10 дней",
                )
            return BenefitExtraction(
                title=f"Региональная льгота {suffix}",
                short_description=f"Коротко регион {suffix}",
                full_description=f"Полное регион {suffix}",
                category="housing",
                allowed_roles=["familyMember"],
                allowed_service_statuses=["demobilized"],
                requires_own_housing=True,
                required_documents=["паспорт", "справка"],
                processing_time="15 дней",
            )

    monkeypatch.setattr(
        "app.services.docx_ai_import.build_default_extractor",
        lambda settings=None: FakeExtractor(),
    )

    r1 = client.post("/api/v1/admin/benefits/import-docx-folder", json={"folder_path": str(root)})
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["processed"] == 2
    assert body1["imported"] == 2
    assert body1["updated"] == 0
    assert body1["errors"] == []

    all_rows = db_session.query(Benefit).order_by(Benefit.source_link.asc()).all()
    assert len(all_rows) == 2
    assert len({row.id for row in all_rows}) == 2
    assert all_rows[0].source_link == "Региональные льготы/Республика Мордовия/1.docx"
    assert all_rows[0].level == "regional"
    assert all_rows[0].region == "Республика Мордовия"
    assert all_rows[0].required_region == "Республика Мордовия"
    assert all_rows[1].source_link == "Федеральные льготы/1.docx"
    assert all_rows[1].level == "federal"
    assert all_rows[1].region is None
    assert all_rows[1].required_region is None

    state["version"] = 2
    r2 = client.post("/api/v1/admin/benefits/import-docx-folder", json={"folder_path": str(root)})
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["processed"] == 2
    assert body2["imported"] == 0
    assert body2["updated"] == 2
    assert body2["errors"] == []

    federal = db_session.query(Benefit).filter(Benefit.source_link == "Федеральные льготы/1.docx").one()
    regional = (
        db_session.query(Benefit)
        .filter(Benefit.source_link == "Региональные льготы/Республика Мордовия/1.docx")
        .one()
    )
    assert federal.title.endswith("v2")
    assert regional.title.endswith("v2")
