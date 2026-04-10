from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.core.config import Settings, get_settings
from app.services.docx_ai_import import resolve_benefits_root_path


FEDERAL_DIR_NAME = "Федеральные"
REGIONAL_DIR_NAME = "Региональные"


def get_benefits_docs_root(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    return resolve_benefits_root_path(cfg.benefits_docs_root)


def list_benefit_documents(settings: Settings | None = None) -> dict:
    root = get_benefits_docs_root(settings)
    if not root.exists():
        return {"root_path": str(root), "items": []}

    items = [
        _describe_document(path=path, root=root)
        for path in sorted(root.rglob("*.docx"), key=lambda p: p.as_posix().lower())
    ]
    return {"root_path": str(root), "items": items}


def save_benefit_document(
    *,
    file_bytes: bytes,
    level: str,
    file_name: str,
    region: str | None,
    overwrite: bool,
    settings: Settings | None = None,
) -> dict:
    root = get_benefits_docs_root(settings)
    root.mkdir(parents=True, exist_ok=True)

    relative_path = build_document_relative_path(level=level, file_name=file_name, region=region)
    target = (root / Path(relative_path)).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Target path escapes benefits root") from exc

    if target.exists() and not overwrite:
        raise FileExistsError(f"Document already exists: {relative_path}")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(file_bytes)
    return _describe_document(path=target, root=root)


def build_document_relative_path(*, level: str, file_name: str, region: str | None) -> str:
    normalized_level = (level or "").strip().lower()
    safe_name = _validate_file_name(file_name)

    if normalized_level == "federal":
        return f"{FEDERAL_DIR_NAME}/{safe_name}"
    if normalized_level == "regional":
        safe_region = _validate_segment(region or "", field_name="region")
        return f"{REGIONAL_DIR_NAME}/{safe_region}/{safe_name}"
    raise ValueError("level must be 'federal' or 'regional'")


def build_documents_admin_html() -> str:
    return """<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Админка документов льгот</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f4f6f8;
      --panel: #ffffff;
      --line: #d8dde6;
      --text: #1c2430;
      --muted: #5b6778;
      --accent: #0b5fff;
      --accent-soft: #e8f0ff;
      --danger: #b42318;
      --success: #027a48;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      background: linear-gradient(180deg, #eef3f8 0%, #f7f9fb 100%);
      color: var(--text);
    }
    .page {
      max-width: 1200px;
      margin: 0 auto;
      padding: 24px;
    }
    .hero {
      margin-bottom: 20px;
      padding: 24px;
      border: 1px solid var(--line);
      border-radius: 18px;
      background: linear-gradient(135deg, #ffffff 0%, #eef4ff 100%);
    }
    .hero h1 {
      margin: 0 0 8px;
      font-size: 28px;
    }
    .hero p {
      margin: 0;
      color: var(--muted);
    }
    .grid {
      display: grid;
      grid-template-columns: 360px 1fr;
      gap: 20px;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 12px 30px rgba(16, 24, 40, 0.04);
    }
    .card h2 {
      margin: 0 0 14px;
      font-size: 18px;
    }
    .field {
      margin-bottom: 12px;
    }
    .field label {
      display: block;
      margin-bottom: 6px;
      font-size: 13px;
      color: var(--muted);
    }
    .field input,
    .field select {
      width: 100%;
      padding: 10px 12px;
      border: 1px solid var(--line);
      border-radius: 12px;
      background: #fff;
      font-size: 14px;
    }
    .check {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 10px;
      font-size: 14px;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 12px;
    }
    button {
      border: 0;
      border-radius: 12px;
      padding: 10px 14px;
      font-size: 14px;
      cursor: pointer;
      background: var(--accent);
      color: #fff;
    }
    button.secondary {
      background: var(--accent-soft);
      color: var(--accent);
    }
    button.ghost {
      background: #fff;
      color: var(--text);
      border: 1px solid var(--line);
    }
    .status {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 12px;
      font-size: 14px;
      display: none;
      white-space: pre-wrap;
    }
    .status.show { display: block; }
    .status.info { background: #eef4ff; color: #1447e6; }
    .status.success { background: #ecfdf3; color: var(--success); }
    .status.error { background: #fef3f2; color: var(--danger); }
    .toolbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
      flex-wrap: wrap;
    }
    .muted {
      color: var(--muted);
      font-size: 13px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }
    th, td {
      padding: 12px 10px;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
      text-align: left;
    }
    th {
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .path {
      font-family: Consolas, monospace;
      font-size: 12px;
      word-break: break-word;
    }
    .row-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    .pill {
      display: inline-block;
      padding: 4px 8px;
      border-radius: 999px;
      background: #f1f5f9;
      font-size: 12px;
    }
    @media (max-width: 900px) {
      .grid { grid-template-columns: 1fr; }
      .page { padding: 14px; }
      .hero { padding: 18px; }
    }
  </style>
</head>
<body>
  <div class="page">
    <section class="hero">
      <h1>Документы льгот</h1>
      <p>Загрузка новых .docx, замена существующих документов и сразу импорт в базу.</p>
    </section>

    <div class="grid">
      <section class="card">
        <h2>Загрузка и обновление</h2>
        <form id="upload-form">
          <div class="field">
            <label for="level">Уровень льготы</label>
            <select id="level" name="level">
              <option value="federal">Федеральная</option>
              <option value="regional">Региональная</option>
            </select>
          </div>

          <div class="field" id="region-field" style="display:none;">
            <label for="region">Регион</label>
            <input id="region" name="region" placeholder="Например, Республика Мордовия" />
          </div>

          <div class="field">
            <label for="file_name">Имя файла</label>
            <input id="file_name" name="file_name" placeholder="Например, 1.docx" />
          </div>

          <div class="field">
            <label for="file">DOCX-файл</label>
            <input id="file" name="file" type="file" accept=".docx" required />
          </div>

          <label class="check">
            <input id="overwrite" name="overwrite" type="checkbox" />
            <span>Заменить существующий файл, если уже есть</span>
          </label>

          <label class="check">
            <input id="import_after_upload" name="import_after_upload" type="checkbox" checked />
            <span>Сразу импортировать/обновить льготу в БД</span>
          </label>

          <div class="actions">
            <button type="submit">Загрузить документ</button>
            <button class="secondary" type="button" id="refresh-button">Обновить список</button>
            <button class="ghost" type="button" id="import-all-button">Импортировать все документы</button>
          </div>
        </form>
        <div id="status" class="status"></div>

        <div style="height:1px; background:var(--line); margin:18px 0;"></div>

        <h2>Импорт со страницы закона</h2>
        <form id="pravo-form">
          <div class="field">
            <label for="pravo_url">Ссылка на страницу</label>
            <input
              id="pravo_url"
              name="pravo_url"
              type="url"
              placeholder="http://publication.pravo.gov.ru/document/0001202504210021"
              required
            />
          </div>

          <div class="field">
            <label for="pravo_level">Уровень льготы</label>
            <select id="pravo_level" name="pravo_level">
              <option value="federal">Федеральная</option>
              <option value="regional">Региональная</option>
            </select>
          </div>

          <div class="field" id="pravo-region-field" style="display:none;">
            <label for="pravo_region">Регион</label>
            <input id="pravo_region" name="pravo_region" placeholder="Например, Республика Мордовия" />
          </div>

          <div class="actions">
            <button type="submit">Импортировать по ссылке</button>
          </div>
        </form>
      </section>

      <section class="card">
        <div class="toolbar">
          <div>
            <h2 style="margin:0 0 6px;">Список документов</h2>
            <div class="muted">Корень хранения: <span id="root-path">...</span></div>
          </div>
          <div class="muted" id="count-label"></div>
        </div>
        <div style="overflow:auto;">
          <table>
            <thead>
              <tr>
                <th>Путь</th>
                <th>Уровень</th>
                <th>Регион</th>
                <th>Размер</th>
                <th>Изменен</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody id="documents-body">
              <tr><td colspan="6" class="muted">Загрузка...</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>

  <script>
    const uploadForm = document.getElementById("upload-form");
    const pravoForm = document.getElementById("pravo-form");
    const levelInput = document.getElementById("level");
    const regionField = document.getElementById("region-field");
    const regionInput = document.getElementById("region");
    const pravoUrlInput = document.getElementById("pravo_url");
    const pravoLevelInput = document.getElementById("pravo_level");
    const pravoRegionField = document.getElementById("pravo-region-field");
    const pravoRegionInput = document.getElementById("pravo_region");
    const fileNameInput = document.getElementById("file_name");
    const fileInput = document.getElementById("file");
    const overwriteInput = document.getElementById("overwrite");
    const importAfterUploadInput = document.getElementById("import_after_upload");
    const statusBox = document.getElementById("status");
    const body = document.getElementById("documents-body");
    const rootPath = document.getElementById("root-path");
    const countLabel = document.getElementById("count-label");
    const refreshButton = document.getElementById("refresh-button");
    const importAllButton = document.getElementById("import-all-button");

    function setStatus(kind, text) {
      statusBox.className = "status show " + kind;
      statusBox.innerHTML = text;
    }

    function clearStatus() {
      statusBox.className = "status";
      statusBox.innerHTML  = "";
    }

    function syncRegionField() {
      const isRegional = levelInput.value === "regional";
      regionField.style.display = isRegional ? "block" : "none";
      regionInput.required = isRegional;
      if (!isRegional) {
        regionInput.value = "";
      }
    }

    function syncPravoRegionField() {
      const isRegional = pravoLevelInput.value === "regional";
      pravoRegionField.style.display = isRegional ? "block" : "none";
      pravoRegionInput.required = isRegional;
      if (!isRegional) {
        pravoRegionInput.value = "";
      }
    }

    function formatSize(size) {
      if (size < 1024) return size + " B";
      if (size < 1024 * 1024) return (size / 1024).toFixed(1) + " KB";
      return (size / (1024 * 1024)).toFixed(1) + " MB";
    }

    function renderDocuments(items) {
      countLabel.textContent = "Документов: " + items.length;
      if (!items.length) {
        body.innerHTML = '<tr><td colspan="6" class="muted">Документы еще не загружены.</td></tr>';
        return;
      }

      body.innerHTML = items.map((item) => `
        <tr>
          <td>
            <div class="path">${item.relative_path}</div>
            <div class="muted">${item.file_name}</div>
          </td>
          <td><span class="pill">${item.level === "regional" ? "Региональная" : "Федеральная"}</span></td>
          <td>${item.region || "-"}</td>
          <td>${formatSize(item.size_bytes)}</td>
          <td>${item.modified_at}</td>
          <td>
            <div class="row-actions">
              <button class="secondary" type="button" data-fill="${item.relative_path}">В форму</button>
              <button class="ghost" type="button" data-import="${item.relative_path}">Импорт</button>
            </div>
          </td>
        </tr>
      `).join("");
    }

    async function loadDocuments() {
      const response = await fetch("./documents");
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "Не удалось получить список документов");
      }
      rootPath.textContent = payload.root_path;
      renderDocuments(payload.items);
      return payload.items;
    }

    async function importOne(relativePath) {
      setStatus("info", "Импортируется: " + relativePath);
      const response = await fetch("./documents/import-file", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ relative_path: relativePath })
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "Не удалось импортировать документ");
      }
      setStatus("success", "Импорт завершен.<br>" + JSON.stringify(payload, null, 2));
    }

    async function importAll() {
      setStatus("info", "Импортируются все документы...");
      const response = await fetch("./documents/import-all", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "Не удалось импортировать документы");
      }
      setStatus("success", "Импорт всех документов завершен.<br>" + JSON.stringify(payload, null, 2));
    }

    async function importFromPravoUrl() {
      setStatus("info", "Импортируется льгота со страницы закона...<br>");
      const response = await fetch("./import-pravo-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: pravoUrlInput.value.trim(),
          level: pravoLevelInput.value,
          region_hint: pravoRegionInput.value.trim() || null
        })
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || "Не удалось импортировать льготу со страницы<br>");
      }
      setStatus("success", "Импорт по ссылке завершен.<br>" + JSON.stringify(payload, null, 2));
    }

    function fillFormFromPath(relativePath) {
      const parts = relativePath.split("/");
      if (!parts.length) return;
      if (parts[0].toLowerCase().includes("регион")) {
        levelInput.value = "regional";
        regionInput.value = parts[1] || "";
      } else {
        levelInput.value = "federal";
      }
      fileNameInput.value = parts[parts.length - 1] || "";
      overwriteInput.checked = true;
      syncRegionField();
    }

    uploadForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearStatus();

      if (!fileInput.files.length) {
        setStatus("error", "Выберите .docx файл.");
        return;
      }

      const formData = new FormData();
      formData.append("level", levelInput.value);
      formData.append("region", regionInput.value);
      formData.append("file_name", fileNameInput.value);
      formData.append("overwrite", overwriteInput.checked ? "true" : "false");
      formData.append("import_after_upload", importAfterUploadInput.checked ? "true" : "false");
      formData.append("file", fileInput.files[0]);

      setStatus("info", "Файл загружается...");
      const response = await fetch("./documents/upload", {
        method: "POST",
        body: formData
      });
      const payload = await response.json();
      if (!response.ok) {
        setStatus("error", payload.detail || "Не удалось загрузить документ");
        return;
      }

      setStatus("success", "Документ сохранен.<br>" + JSON.stringify(payload, null, 2));
      await loadDocuments();
      uploadForm.reset();
      levelInput.value = "federal";
      syncRegionField();
    });

    pravoForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearStatus();

      try {
        await importFromPravoUrl();
        await loadDocuments();
      } catch (error) {
        setStatus("error", error.message || String(error));
      }
    });

    body.addEventListener("click", async (event) => {
      const target = event.target;
      if (!(target instanceof HTMLElement)) return;

      const fillPath = target.dataset.fill;
      if (fillPath) {
        fillFormFromPath(fillPath);
        return;
      }

      const importPath = target.dataset.import;
      if (importPath) {
        try {
          await importOne(importPath);
        } catch (error) {
          setStatus("error", error.message || String(error));
        }
      }
    });

    refreshButton.addEventListener("click", async () => {
      try {
        clearStatus();
        await loadDocuments();
      } catch (error) {
        setStatus("error", error.message || String(error));
      }
    });

    importAllButton.addEventListener("click", async () => {
      try {
        await importAll();
      } catch (error) {
        setStatus("error", error.message || String(error));
      }
    });

    levelInput.addEventListener("change", syncRegionField);
    pravoLevelInput.addEventListener("change", syncPravoRegionField);
    fileInput.addEventListener("change", () => {
      if (!fileNameInput.value && fileInput.files.length) {
        fileNameInput.value = fileInput.files[0].name;
      }
    });

    syncRegionField();
    syncPravoRegionField();
    loadDocuments().catch((error) => {
      setStatus("error", error.message || String(error));
      body.innerHTML = '<tr><td colspan="6" class="muted">Не удалось загрузить список документов.</td></tr>';
    });
  </script>
</body>
</html>"""


def _describe_document(*, path: Path, root: Path) -> dict:
    relative_path = path.relative_to(root).as_posix()
    level, region = _extract_level_and_region(relative_path)
    stat = path.stat()
    return {
        "relative_path": relative_path,
        "file_name": path.name,
        "level": level,
        "region": region,
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).astimezone().isoformat(timespec="seconds"),
    }


def _extract_level_and_region(relative_path: str) -> tuple[str, str | None]:
    parts = relative_path.split("/")
    if not parts:
        return "federal", None
    head = _normalize_text(parts[0])
    if "регион" in head:
        return "regional", parts[1] if len(parts) > 2 else None
    return "federal", None


def _validate_file_name(file_name: str) -> str:
    safe_name = _validate_segment(file_name, field_name="file_name")
    if not safe_name.lower().endswith(".docx"):
        raise ValueError("file_name must end with .docx")
    return safe_name


def _validate_segment(value: str, *, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required")
    if cleaned in {".", ".."}:
        raise ValueError(f"{field_name} is invalid")
    if "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"{field_name} must not contain path separators")
    return cleaned


def _normalize_text(value: str) -> str:
    return value.strip().lower().replace("ё", "е")
