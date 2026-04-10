from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Form
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.core.config import get_settings
from app.services.benefit_documents_admin import (
    build_documents_admin_html,
    get_benefits_docs_root,
    list_benefit_documents,
    save_benefit_document,
)
from app.services.csv_import import import_benefits_csv
from app.services.docx_ai_import import import_benefits_docx_folder, import_benefits_docx_paths
from app.services.pravo_import import import_pravo_document_url

router = APIRouter(prefix="/benefits")


class ImportDocxFolderRequest(BaseModel):
    folder_path: str = Field(..., min_length=1)


class ImportDocxFileRequest(BaseModel):
    relative_path: str = Field(..., min_length=1)


class ImportPravoUrlRequest(BaseModel):
    url: str = Field(..., min_length=1)
    level: str = "federal"
    region_hint: str | None = None


@router.post("/import-csv")
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    if file.content_type not in {"text/csv", "application/vnd.ms-excel", "application/csv", "text/plain"}:
        raise HTTPException(status_code=415, detail="Unsupported file type, expected CSV")

    content = await file.read()
    result = import_benefits_csv(db, content.decode("utf-8", errors="replace"))
    return result


@router.post("/import-docx-folder")
def import_docx_folder(payload: ImportDocxFolderRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return import_benefits_docx_folder(db, payload.folder_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Docx import failed: {exc}") from exc


@router.post("/import-pravo-url")
def import_pravo_url(payload: ImportPravoUrlRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return import_pravo_document_url(
            db,
            url=payload.url,
            level=payload.level,
            region_hint=payload.region_hint,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pravo import failed: {exc}") from exc


@router.get("/documents-ui", response_class=HTMLResponse)
def documents_ui() -> str:
    return build_documents_admin_html()


@router.get("/documents")
def documents_list() -> dict:
    return list_benefit_documents()


@router.post("/documents/upload")
async def documents_upload(
    level: str = Form(...),
    region: str | None = Form(None),
    file_name: str | None = Form(None),
    overwrite: bool = Form(False),
    import_after_upload: bool = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    provided_name = (file_name or "").strip() or file.filename or ""
    if not provided_name:
        raise HTTPException(status_code=400, detail="file_name is required")
    if not provided_name.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Only .docx files are supported")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        saved = save_benefit_document(
            file_bytes=content,
            level=level,
            file_name=provided_name,
            region=region,
            overwrite=overwrite,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = {"document": saved, "import_result": None}
    if import_after_upload:
        settings = get_settings()
        try:
            result["import_result"] = import_benefits_docx_paths(
                db,
                settings.benefits_docs_root,
                [saved["relative_path"]],
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"File uploaded, but import failed: {exc}") from exc

    return result


@router.post("/documents/import-file")
def documents_import_file(payload: ImportDocxFileRequest, db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    try:
        return import_benefits_docx_paths(
            db,
            settings.benefits_docs_root,
            [payload.relative_path],
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Docx import failed: {exc}") from exc


@router.post("/documents/import-all")
def documents_import_all(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    docs_root = get_benefits_docs_root(settings)
    try:
        return import_benefits_docx_folder(db, str(docs_root))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Docx import failed: {exc}") from exc
